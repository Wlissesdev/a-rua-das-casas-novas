#!/usr/bin/env python
"""
make_episode.py  -  fabrica um episodio completo.
Uso:  python engine/make_episode.py episodios/ep01 [--quality draft|final] [--scale 100] [--step 1]
                                      [--seconds N] [--engine CYCLES|EEVEE] [--no-render]
Le:   <ep>/input/narracao.(mp3|wav|m4a|ogg)   <ep>/input/texto.txt   (opcional) tema.txt
      <ep>/cena.py  -> deve definir  build(ctx)  (voce escreve esse arquivo)
Gera: <ep>/frames/*.png  <ep>/saida/episodio.mp4
"""
import sys, os, re, json, glob, subprocess, argparse, importlib.util, math
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
FPS = 30

def sh(cmd): return subprocess.run(cmd, capture_output=True, text=True, check=True)

# ---------------------------------------------------------------- audio
def load_audio(path):
    audio_path = os.fspath(path)
    dur = float(sh([
        'ffprobe', '-v', 'error', '-show_entries', 'format=duration',
        '-of', 'csv=p=0', audio_path
    ]).stdout.strip())
    raw = subprocess.run([
        'ffmpeg', '-v', 'error', '-i', audio_path,
        '-ac', '1', '-ar', '16000', '-f', 's16le', '-'
    ], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768
    return dur, x

def envelope(x, dur, fps=FPS):
    n = int(math.ceil(dur * fps)); spf = 16000 // fps
    env = np.array([np.sqrt(np.mean(x[i * spf:(i + 1) * spf] ** 2)) if len(x[i * spf:(i + 1) * spf]) else 0 for i in range(n)])
    if env.max() > 0: env = env / np.percentile(env, 95)
    return np.clip(env, 0, 1)

def speech_bounds(env, thr=0.08):
    idx = np.where(env > thr)[0]
    return (idx[0] / FPS, (idx[-1] + 1) / FPS) if len(idx) else (0.0, len(env) / FPS)

def word_timings(text, t0, t1, env):
    """Distribui as palavras no intervalo da fala, proporcional ao tamanho, com pausas em pontuacao.
    Depois ajusta as pausas reais usando os silencios do audio (envelope)."""
    words = re.findall(r"\S+", text)
    w = []
    for tok in words:
        weight = len(re.sub(r"\W", "", tok)) + 1.5
        pause = 0.0
        if re.search(r"[.!?…]$", tok): pause = 3.2
        elif re.search(r"[,;:]$", tok): pause = 1.6
        w.append([tok, weight, pause])
    total = sum(a[1] + a[2] for a in w)
    t = t0; out = []
    for tok, weight, pause in w:
        d = (t1 - t0) * weight / total
        out.append({'word': tok, 'start': t, 'end': t + d})
        t += d + (t1 - t0) * pause / total
    # estica para cobrir ate o fim
    return out

class Ctx:
    def __init__(self, ep, dur, env, words, text, step=1):
        self.ep, self.duration, self.env, self.words, self.text = ep, dur, env, words, text
        self.fps = FPS; self.nframes = int(math.ceil(dur * FPS)) + FPS  # +1s de respiro final
        self.overlays = []; self.choice_cfg = None
    def frame(self, seconds): return max(1, int(round(seconds * FPS)) + 1)
    def find(self, phrase):
        """Frame em que a frase (trecho do texto) comeca a ser falada."""
        toks = [re.sub(r"\W", "", t).lower() for t in phrase.split()]
        ws = [re.sub(r"\W", "", w['word']).lower() for w in self.words]
        for i in range(len(ws) - len(toks) + 1):
            if ws[i:i + len(toks)] == toks: return self.frame(self.words[i]['start'])
        raise ValueError(f'frase nao encontrada: {phrase}')
    def env_slice(self, f0, f1): return list(self.env[max(0, f0 - 1): max(0, f1)])
    def choice(self, a, b, start_seconds=None, title='E AGORA?'):
        """Mostra a votacao A/B no final (ou a partir de start_seconds)."""
        self.choice_cfg = dict(a=a, b=b, title=title, start=start_seconds)

def load_cena(ep):
    spec = importlib.util.spec_from_file_location('cena', os.path.join(ep, 'cena.py'))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

# ---------------------------------------------------------------- legendas
FONTS = ['/usr/share/fonts/truetype/google-fonts/Poppins-ExtraBold.ttf', '/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf',
         'C:/Windows/Fonts/impact.ttf', 'C:/Windows/Fonts/arialbd.ttf', '/System/Library/Fonts/Supplemental/Arial Bold.ttf',
         '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf']
def font(size):
    from PIL import ImageFont
    for f in FONTS:
        if os.path.exists(f): return ImageFont.truetype(f, size)
    return ImageFont.load_default()

def draw_sub(img, word, age_frames=99):
    """Legenda palavra-a-palavra: bold grande, contorno grosso, pop 0.85->1.0 em 4 frames,
    dentro da area segura (10% laterais, 18% embaixo)."""
    from PIL import ImageDraw
    d = ImageDraw.Draw(img); W, H = img.size
    word = word.strip()
    if not word: return
    pop = 0.85 + 0.15 * max(0.0, min(1.0, age_frames / 3.0))
    size = max(24, int(H * 0.062 * pop))
    f = font(size)
    while d.textlength(word, font=f) > W * 0.80 and size > 22:
        size -= 3; f = font(size)
    d.text((W / 2, H * 0.70), word, font=f, fill=(255, 255, 255), anchor='mm',
           stroke_width=max(5, size // 7), stroke_fill=(0, 0, 0))


def draw_choice(img, cfg, t_in):
    """Votacao A/B com paineis animados; tudo ACIMA de safe_bottom (nao cobre o rosto)."""
    from PIL import ImageDraw, Image
    W, H = img.size
    ov = Image.new('RGBA', img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    sb = float(cfg.get('safe_bottom', 0.45)); sb = max(0.34, min(0.62, sb))
    top = 0.030; bot = sb - 0.010; span = max(0.28, bot - top)
    gh = max(1, int(H * bot))
    grad = Image.new('RGBA', (1, gh)); gp = grad.load()
    for yy in range(gh):
        gp[0, yy] = (0, 0, 0, int(90 * max(0.0, 1.0 - yy / gh) ** 1.15))
    ov.alpha_composite(grad.resize((W, gh), Image.BILINEAR))
    ft = font(int(H * 0.052)); fc = font(int(H * 0.040))
    p0 = max(0.0, min(1.0, t_in / 0.30))
    d.text((W / 2, H * (top + span * 0.07)), cfg.get('title', 'E AGORA?'), font=ft,
           fill=(255, 224, 80, int(255 * p0)), anchor='mm',
           stroke_width=6, stroke_fill=(0, 0, 0, 255))
    ph = span * 0.26; gap = span * 0.06
    ay0 = top + span * 0.18; ay1 = ay0 + ph
    by0 = ay1 + gap; by1 = by0 + ph

    def panel(idx, y0, y1, lab, txt, col):
        p = max(0.0, min(1.0, (t_in - 0.10 * idx) / 0.38))
        e = 1 - (1 - p) ** 3
        dx = (1 - e) * W * 0.22 * (1 if idx == 0 else -1)
        a = int(235 * e)
        x0 = W * 0.08 + dx; x1 = W * 0.92 + dx
        d.rounded_rectangle([x0, y0 * H, x1, y1 * H], radius=int(W * 0.05),
                            fill=col + (a,), outline=(255, 255, 255, int(255 * e)), width=6)
        d.text((x0 + W * 0.085, (y0 + y1) / 2 * H), lab, font=ft,
               fill=(255, 255, 255, int(255 * e)), anchor='mm',
               stroke_width=5, stroke_fill=(0, 0, 0, 255))
        fsz = int(H * 0.032); ff = font(fsz); maxw = W * 0.56
        def wrap(fnt):
            ws, lines, cur = txt.split(), [], ''
            for w in ws:
                q = (cur + ' ' + w).strip()
                if d.textlength(q, font=fnt) <= maxw: cur = q
                else:
                    if cur: lines.append(cur)
                    cur = w
            if cur: lines.append(cur)
            return lines
        lines = wrap(ff)
        while len(lines) > 2 and fsz > 34:
            fsz -= 3; ff = font(fsz); lines = wrap(ff)
        lines = lines[:3]; lh = fsz * 1.18
        cy = (y0 + y1) / 2 * H - (len(lines) - 1) * lh / 2
        for j, ln in enumerate(lines):
            d.text((W * 0.57 + dx, cy + j * lh), ln, font=ff,
                   fill=(255, 255, 255, int(255 * e)), anchor='mm',
                   stroke_width=4, stroke_fill=(0, 0, 0, 255))

    panel(0, ay0, ay1, 'A', cfg['a'], (60, 160, 255))
    panel(1, by0, by1, 'B', cfg['b'], (255, 90, 110))
    pc = max(0.0, min(1.0, (t_in - 0.55) / 0.35))
    d.text((W / 2, H * (by1 + span * 0.085)), 'COMENTE A ou B', font=fc,
           fill=(255, 255, 255, int(255 * pc)), anchor='mm',
           stroke_width=5, stroke_fill=(0, 0, 0, 255))
    img.alpha_composite(ov)


def apply_fade(img, f, nfr):
    """Fade-in de 0,3 s (9 frames) e fade-out de 0,5 s (15 frames)."""
    from PIL import Image
    fi, fo = 10, 15
    if f <= fi:
        k = (f - 1) / (fi - 1)
    elif f > nfr - fo:
        k = (nfr - f) / fo
    else:
        return img
    if k >= 1.0: return img
    black = Image.new('RGBA', img.size, (0, 0, 0, 255))
    return Image.blend(black, img, max(0.0, k))


def probe_media(path):
    try:
        out = sh('ffprobe -v error -show_entries stream=codec_type,width,height,duration '
                 '-show_entries format=duration,size -of json "%s"' % path).stdout
        j = json.loads(out)
        st = j.get('streams', [])
        v = next((x for x in st if x.get('codec_type') == 'video'), {})
        a = next((x for x in st if x.get('codec_type') == 'audio'), {})
        return dict(duration=float(j.get('format', {}).get('duration', 0)),
                    size=int(j.get('format', {}).get('size', 0)),
                    w=v.get('width'), h=v.get('height'),
                    adur=float(a.get('duration', 0) or 0))
    except Exception:
        return {}


def ensure_legenda(ep, ctx):
    """Legenda do post (texto + opcoes A/B + hashtags)."""
    p = os.path.join(ep, 'saida', 'legenda.txt')
    ch = ctx.choice_cfg or {}
    a = ch.get('a', 'Entrar na casa da porta vermelha')
    b = ch.get('b', 'Acordar a cidade inteira')
    txt = ("Todo dia de manha, a rua do Tito ganha uma casa nova. E ninguem sabe quem constroi...\n"
           "Ate a tartaruga gigante aparecer com um jardim nas costas! \U0001F422\U0001F3E0\n\n"
           "E agora? Comenta A ou B! \U0001F447\n"
           "A) %s\n"
           "B) %s\n\n"
           "#ARuaDasCasasNovas #Tito #Animacao #SerieInfantil #Misterio #TartarugaGigante "
           "#Roblox #FYP #ParaVoce #Animacao3D\n" % (a, b))
    with open(p, 'w', encoding='utf-8') as f: f.write(txt)
    print('[legenda]', p)

# ---------------------------------------------------------------- principal
def prepare(ep, quality='final', scale=100, engine='CYCLES'):
    """Constroi a cena inteira e deixa o render pronto. NAO renderiza nada."""
    inp = os.path.join(ep, 'input')
    auds = [p for e in ('mp3', 'wav', 'm4a', 'ogg', 'aac')
            for p in glob.glob(os.path.join(inp, 'narracao*.%s' % e))]
    if not auds: sys.exit('ERRO: coloque input/narracao.mp3 (ou wav/m4a)')
    text = open(os.path.join(inp, 'texto.txt'), encoding='utf-8').read().strip()
    dur, x = load_audio(auds[0]); env = envelope(x, dur); t0, t1 = speech_bounds(env)
    words = word_timings(text, t0, t1, env)
    os.makedirs(os.path.join(ep, 'saida'), exist_ok=True)
    with open(os.path.join(ep, 'saida', 'timings.json'), 'w', encoding='utf-8') as f:
        json.dump({'duration': dur, 'speech': [t0, t1], 'words': words}, f, ensure_ascii=False, indent=1)
    ctx = Ctx(ep, dur, env, words, text)
    import lib, bpy
    lib.reset(1080, 1920)
    cena = load_cena(ep); cena.build(ctx)
    nfr = ctx.nframes
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, nfr
    lib.setup_render(quality, engine)
    if scale: sc.render.resolution_percentage = scale
    lib.make_all_bezier()
    return ctx, cena, nfr, sc, auds[0]


def render_episode(ep, step=1, samples=None, frames_dir=None, engine='CYCLES'):
    """Render final RESUMIVEL (pula frames existentes) + barra de progresso + ETA a cada 50.
    frames_dir permite guardar o cache numa pasta com hash (nunca reaproveita frames velhos)."""
    import time as _t, bpy
    ctx, cena, nfr, sc, audio = prepare(ep, 'final', 100, engine)
    if samples: sc.cycles.samples = int(samples)
    fdir = frames_dir or os.path.join(ep, 'frames')
    os.makedirs(fdir, exist_ok=True)
    todo = [f for f in range(1, nfr + 1, step)
            if not os.path.exists(os.path.join(fdir, 'f_%05d.png' % f))]
    print('[render] %d/%d frames a renderizar (step=%d) em %s'
          % (len(todo), nfr, step, fdir), flush=True)
    try:
        from tqdm.auto import tqdm
    except Exception:
        tqdm = None
    t0 = _t.time()
    it = tqdm(todo, desc='render', unit='frame') if tqdm else todo
    for k, f in enumerate(it, 1):
        sc.frame_set(f); sc.render.filepath = os.path.join(fdir, 'f_%05d.png' % f)
        bpy.ops.render.render(write_still=True)
        if k % 50 == 0 or k == len(todo):
            el = _t.time() - t0; per = el / k; eta = per * (len(todo) - k)
            print('[render] %d/%d (%.1f%%) %.1fs/frame  ETA %.0f min'
                  % (k, len(todo), 100.0 * k / max(1, len(todo)), per, eta / 60), flush=True)
    compose(ep, ctx, nfr, fdir, step, audio)
    return nfr


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('ep')
    ap.add_argument('--quality', default='draft'); ap.add_argument('--scale', type=int, default=None)
    ap.add_argument('--step', type=int, default=1, help='renderiza 1 a cada N frames (2 = 15fps, depois duplicados)')
    ap.add_argument('--seconds', type=float, default=None, help='limita a N segundos (teste)')
    ap.add_argument('--engine', default='CYCLES'); ap.add_argument('--no-render', action='store_true')
    a = ap.parse_args(); ep = a.ep
    import lib
    ctx, cena, nfr, sc, audio = prepare(ep, a.quality, a.scale or 100, a.engine)
    if a.seconds is not None:
        nfr = int(a.seconds * FPS) + 1
        sc.frame_end = nfr
    fdir = os.path.join(ep, 'frames')
    if not a.no_render:
        lib.render_frames(1, nfr, fdir, a.step)
        compose(ep, ctx, nfr, fdir, a.step, audio)
    else:
        print('--no-render: cena construida, sem render/encode.')


def compose(ep, ctx, nfr, fdir, step, audio):
    """Legendas/fades + encode. Manda os frames por pipe (nao grava PNG intermediario)."""
    from PIL import Image
    ch = ctx.choice_cfg
    ch_start = None
    if ch and ch.get('start') is not None: ch_start = ch['start']
    elif ch: ch_start = max(0, ctx.duration - 6.0)
    out = os.path.join(ep, 'saida', 'episodio.mp4')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    fade_st = max(0.0, ctx.duration - 0.5)
    cmd = ['ffmpeg', '-y', '-v', 'error',
           '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '1080x1920', '-r', str(FPS), '-i', '-',
           '-i', audio,
           '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '17', '-preset', 'medium',
           '-af', 'apad,afade=t=out:st=%.2f:d=0.5' % fade_st,
           '-t', '%.3f' % (nfr / FPS), '-c:a', 'aac', '-b:a', '192k',
           '-movflags', '+faststart', out]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    last = None
    try:
        for f in range(1, nfr + 1):
            src = os.path.join(fdir, 'f_%05d.png' % f)
            if not os.path.exists(src):     # step>1: repete o ultimo frame renderizado
                src = last
            else:
                last = src
            if src is None:
                raise RuntimeError('sem frame para %d em %s' % (f, fdir))
            img = Image.open(src).convert('RGBA'); t = (f - 1) / FPS
            if img.size != (1080, 1920): img = img.resize((1080, 1920), Image.LANCZOS)
            cur = next((w for w in ctx.words if w['start'] <= t < max(w['end'], w['start'] + 0.12)), None)
            if ch and ch_start is not None and t >= ch_start:
                draw_choice(img, ch, t - ch_start)
            elif cur:
                draw_sub(img, cur['word'], (t - cur['start']) * FPS)
            img = apply_fade(img, f, nfr)
            pr.stdin.write(img.convert('RGB').tobytes())
            if f % 300 == 0: print('[compose] %d/%d' % (f, nfr), flush=True)
    finally:
        try: pr.stdin.close()
        except Exception: pass
    rc = pr.wait()
    if rc != 0: print('[compose] ffmpeg retornou', rc)
    ensure_legenda(ep, ctx)
    nfo = probe_media(out)
    print('PRONTO:', out)
    if nfo:
        print('[compose] duracao=%.2fs (audio=%.2fs +1s=%.2fs)  %sx%s  %.1f MB  audio=%.2fs'
              % (nfo['duration'], ctx.duration, ctx.duration + 1, nfo.get('w'), nfo.get('h'),
                 nfo['size'] / 1e6, nfo['adur']))
        if abs(nfo['duration'] - (ctx.duration + 1)) > 0.15:
            print('[compose] AVISO: duracao do video difere de audio+1s')
        if nfo['adur'] and nfo['adur'] < ctx.duration - 0.05:
            print('[compose] AVISO: audio pode ter sido cortado')


if __name__ == '__main__': main()
