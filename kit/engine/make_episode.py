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

def sh(cmd): return subprocess.run(cmd, shell=True, capture_output=True, text=True)

# ---------------------------------------------------------------- audio
def load_audio(path):
    dur = float(sh(f'ffprobe -v error -show_entries format=duration -of csv=p=0 "{path}"').stdout.strip())
    raw = subprocess.run(f'ffmpeg -v error -i "{path}" -ac 1 -ar 16000 -f s16le -', shell=True, capture_output=True).stdout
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

def draw_sub(img, word):
    from PIL import ImageDraw
    d = ImageDraw.Draw(img); W, H = img.size
    word = word.strip(); size = int(H * 0.055)
    f = font(size)
    while d.textlength(word, font=f) > W * 0.9 and size > 20: size -= 4; f = font(size)
    x = W / 2; y = H * 0.70
    d.text((x, y), word, font=f, fill=(255, 255, 255), anchor='mm', stroke_width=max(3, size // 9), stroke_fill=(0, 0, 0))

def draw_choice(img, cfg, t_in):
    from PIL import ImageDraw, Image
    W, H = img.size; ov = Image.new('RGBA', img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    a = min(1, t_in / 0.4)
    d.rectangle([0, 0, W, H], fill=(0, 0, 0, int(110 * a)))
    ft, fb = font(int(H * 0.05)), font(int(H * 0.034))
    d.text((W / 2, H * 0.22), cfg['title'], font=ft, fill=(255, 224, 80, int(255 * a)), anchor='mm', stroke_width=5, stroke_fill=(0, 0, 0, 255))
    for i, (lab, txt, col) in enumerate((('A', cfg['a'], (60, 160, 255)), ('B', cfg['b'], (255, 90, 110)))):
        y0 = H * (0.32 + i * 0.2); y1 = y0 + H * 0.16
        d.rounded_rectangle([W * 0.08, y0, W * 0.92, y1], radius=int(W * 0.05), fill=col + (int(235 * a),), outline=(255, 255, 255, int(255 * a)), width=6)
        d.text((W * 0.17, (y0 + y1) / 2), lab, font=ft, fill=(255, 255, 255, int(255 * a)), anchor='mm', stroke_width=4, stroke_fill=(0, 0, 0, 255))
        # quebra de linha simples
        words, lines, cur = txt.split(), [], ''
        for w in words:
            if d.textlength((cur + ' ' + w).strip(), font=fb) < W * 0.58: cur = (cur + ' ' + w).strip()
            else: lines.append(cur); cur = w
        lines.append(cur)
        for j, ln in enumerate(lines[:3]):
            d.text((W * 0.55, (y0 + y1) / 2 + (j - (len(lines[:3]) - 1) / 2) * fb.size * 1.15), ln, font=fb,
                   fill=(255, 255, 255, int(255 * a)), anchor='mm', stroke_width=3, stroke_fill=(0, 0, 0, 255))
    d.text((W / 2, H * 0.76), 'COMENTE  A  ou  B', font=fb, fill=(255, 255, 255, int(255 * a)), anchor='mm', stroke_width=4, stroke_fill=(0, 0, 0, 255))
    img.alpha_composite(ov)

# ---------------------------------------------------------------- principal
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('ep')
    ap.add_argument('--quality', default='draft'); ap.add_argument('--scale', type=int, default=None)
    ap.add_argument('--step', type=int, default=1, help='renderiza 1 a cada N frames (2 = 15fps, depois duplicados)')
    ap.add_argument('--seconds', type=float, default=None, help='limita a N segundos (teste)')
    ap.add_argument('--engine', default='CYCLES'); ap.add_argument('--no-render', action='store_true')
    a = ap.parse_args(); ep = a.ep
    inp = os.path.join(ep, 'input')
    auds = [p for e in ('mp3', 'wav', 'm4a', 'ogg', 'aac') for p in glob.glob(os.path.join(inp, f'narracao*.{e}'))]
    if not auds: sys.exit('ERRO: coloque input/narracao.mp3 (ou wav/m4a)')
    text = open(os.path.join(inp, 'texto.txt'), encoding='utf-8').read().strip()
    dur, x = load_audio(auds[0]); env = envelope(x, dur); t0, t1 = speech_bounds(env)
    words = word_timings(text, t0, t1, env)
    os.makedirs(os.path.join(ep, 'saida'), exist_ok=True)
    json.dump({'duration': dur, 'speech': [t0, t1], 'words': words}, open(os.path.join(ep, 'saida', 'timings.json'), 'w'), ensure_ascii=False, indent=1)
    ctx = Ctx(ep, dur, env, words, text)
    import lib, bpy
    lib.reset(1080, 1920)
    cena = load_cena(ep); cena.build(ctx)
    nfr = ctx.nframes if a.seconds is None else int(a.seconds * FPS) + 1
    bpy.context.scene.frame_start, bpy.context.scene.frame_end = 1, nfr
    lib.setup_render(a.quality, a.engine)
    if a.scale: bpy.context.scene.render.resolution_percentage = a.scale
    lib.make_all_bezier()
    fdir = os.path.join(ep, 'frames')
    if not a.no_render: lib.render_frames(1, nfr, fdir, a.step)
    compose(ep, ctx, nfr, fdir, a.step, auds[0])

def compose(ep, ctx, nfr, fdir, step, audio):
    from PIL import Image
    cdir = os.path.join(ep, 'frames_final'); os.makedirs(cdir, exist_ok=True)
    for f in glob.glob(cdir + '/*.png'): os.remove(f)
    ch = ctx.choice_cfg; ch_start = (ch['start'] if ch and ch['start'] is not None else ctx.duration - 0) if ch else None
    if ch and ch['start'] is None: ch_start = max(0, ctx.duration - 6.0)
    last = None
    for f in range(1, nfr + 1):
        src = os.path.join(fdir, f'f_{f:05d}.png')
        if not os.path.exists(src):   # step>1: repete o frame anterior renderizado
            src = last
        else: last = src
        img = Image.open(src).convert('RGBA'); t = (f - 1) / FPS
        if img.size != (1080, 1920): img = img.resize((1080, 1920), Image.LANCZOS)
        cur = next((w for w in ctx.words if w['start'] <= t < max(w['end'], w['start'] + 0.12)), None)
        if ch and t >= ch_start: draw_choice(img, ch, t - ch_start)
        elif cur: draw_sub(img, cur['word'])
        img.convert('RGB').save(os.path.join(cdir, f'c_{f:05d}.png'))
    out = os.path.join(ep, 'saida', 'episodio.mp4')
    sh(f'ffmpeg -y -v error -framerate {FPS} -i "{cdir}/c_%05d.png" -i "{audio}" -c:v libx264 -pix_fmt yuv420p -crf 17 -preset medium '
       f'-af apad -t {nfr / FPS} -c:a aac -b:a 192k -movflags +faststart "{out}"')
    print('PRONTO:', out)

if __name__ == '__main__': main()
