#!/usr/bin/env python
"""
render_local.py  -  render LOCAL do episodio na CPU, em blocos (RETOMAVEL).
Renderiza 1080x1920 direto para video (nao guarda PNG em disco), aplicando as
legendas/fades/votacao iguais ao acabamento do projeto.

Se cair no meio, rode de novo: os blocos ja prontos sao pulados.

Uso:
  python engine/render_local.py                 # ep01 completo, 16 amostras
  python engine/render_local.py --frames 90     # teste curto (3 s)
  python engine/render_local.py --samples 24
"""
import os, sys, glob, argparse, subprocess, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import make_episode as me
from make_episode import FPS, draw_sub, draw_choice, apply_fade


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ep', default=os.path.join(ROOT, 'episodios', 'ep01'))
    ap.add_argument('--samples', type=int, default=16)
    ap.add_argument('--seg', type=int, default=200, help='frames por bloco')
    ap.add_argument('--frames', type=int, default=0, help='limita o total (teste)')
    ap.add_argument('--work', default=os.path.join(os.environ.get('TEMP', '/tmp'), 'render_ep01'))
    ap.add_argument('--out', default=None)
    a = ap.parse_args()
    ep = a.ep
    os.makedirs(a.work, exist_ok=True)
    out = a.out or os.path.join(ep, 'saida', 'episodio.mp4')

    import bpy
    t_build = time.time()
    ctx, cena, nfr, sc, audio = me.prepare(ep, 'final', 100, 'CYCLES')
    print('[build] cena pronta em %.0f s' % (time.time() - t_build), flush=True)

    sc.cycles.device = 'CPU'
    sc.cycles.samples = a.samples
    sc.cycles.use_denoising = True
    try: sc.render.use_persistent_data = True
    except Exception: pass
    try:
        sc.render.image_settings.file_format = 'PNG'
        sc.render.image_settings.color_mode = 'RGB'
        sc.render.image_settings.compression = 15
    except Exception: pass

    if a.frames:
        nfr = min(nfr, a.frames)
        sc.frame_end = nfr
    print('[cfg] %dx%d  %d amostras + denoise  CPU  frames=%d  out=%s'
          % (sc.render.resolution_x, sc.render.resolution_y, a.samples, nfr, out), flush=True)

    ch = ctx.choice_cfg
    ch_start = ch['start'] if (ch and ch.get('start') is not None) else (
        max(0.0, ctx.duration - 6.0) if ch else None)
    tmp_png = os.path.join(a.work, '_frame.png')

    from PIL import Image
    estado = {'done': 0, 't0': time.time()}

    def bloco(x, y):
        part = os.path.join(a.work, 'part_%05d_%05d.mp4' % (x, y))
        if os.path.exists(part):
            estado['done'] += (y - x + 1)
            print('[bloco] %d-%d ja pronto, pulando' % (x, y), flush=True)
            return part
        tmp = part + '.parcial'
        cmd = ['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
               '-s', '1080x1920', '-r', str(FPS), '-i', '-',
               '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '17', '-preset', 'medium',
               '-t', '%.3f' % ((y - x + 1) / FPS), '-f', 'mp4', tmp]
        pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for f in range(x, y + 1):
            sc.frame_set(f); sc.render.filepath = tmp_png
            bpy.ops.render.render(write_still=True)
            img = Image.open(tmp_png).convert('RGBA')
            t = (f - 1) / FPS
            cur = next((w for w in ctx.words
                        if w['start'] <= t < max(w['end'], w['start'] + 0.12)), None)
            if ch and ch_start is not None and t >= ch_start:
                draw_choice(img, ch, t - ch_start)
            elif cur:
                draw_sub(img, cur['word'], (t - cur['start']) * FPS)
            img = apply_fade(img, f, nfr)
            pr.stdin.write(img.convert('RGB').tobytes())
            estado['done'] += 1
            if estado['done'] % 50 == 0:
                el = time.time() - estado['t0']
                per = el / estado['done']
                eta = per * (nfr - estado['done'])
                print('[render] %d/%d  %.1f%%  %.1f s/frame  ETA %.0f min'
                      % (estado['done'], nfr, 100.0 * estado['done'] / nfr, per, eta / 60), flush=True)
        try: pr.stdin.close()
        except Exception: pass
        rc = pr.wait()
        if rc != 0:
            raise SystemExit('>>> ffmpeg falhou no bloco %d-%d (codigo %d)' % (x, y, rc))
        os.replace(tmp, part)
        return part

    t0 = time.time()
    for x in range(1, nfr + 1, a.seg):
        y = min(x + a.seg - 1, nfr)
        print('[bloco] %d-%d ...' % (x, y), flush=True)
        bloco(x, y)
        print('[bloco] %d-%d OK (%.1f min desde o inicio)'
              % (x, y, (time.time() - t0) / 60), flush=True)
    print('[render] frames prontos em %.1f h' % ((time.time() - t0) / 3600), flush=True)

    # ---- junta os blocos + audio + fades finais, numa unica passada (sem re-encodar) ----
    parts = sorted(glob.glob(os.path.join(a.work, 'part_*.mp4')))
    if len(parts) * a.seg < nfr - a.seg:
        raise SystemExit('>>> faltam blocos (%d) para %d frames' % (len(parts), nfr))
    lst = os.path.join(a.work, 'lista.txt')
    with open(lst, 'w', encoding='utf-8') as fh:
        for p in parts:
            fh.write("file '%s'\n" % p.replace('\\', '/'))
    print('[junta] %d blocos + audio...' % len(parts), flush=True)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    fade_st = max(0.0, ctx.duration - 0.5)
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', lst,
                    '-i', audio, '-af', 'apad,afade=t=out:st=%.2f:d=0.5' % fade_st,
                    '-t', '%.3f' % (nfr / FPS), '-c:v', 'copy',
                    '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', out], check=True)
    for p in parts:                      # libera espaco: os blocos ja cumpriram o papel
        try: os.remove(p)
        except Exception: pass

    me.ensure_legenda(ep, ctx)
    nfo = me.probe_media(out)
    print('PRONTO:', out)
    if nfo:
        print('[final] duracao=%.2fs (audio=%.2fs +1s=%.2fs)  %sx%s  %.1f MB  audio=%.2fs'
              % (nfo['duration'], ctx.duration, ctx.duration + 1, nfo.get('w'), nfo.get('h'),
                 nfo['size'] / 1e6, nfo['adur']))
        if abs(nfo['duration'] - (ctx.duration + 1)) > 0.15:
            print('[final] AVISO: duracao difere de audio+1s')
        if nfo['adur'] and nfo['adur'] < ctx.duration - 0.05:
            print('[final] AVISO: audio pode ter sido cortado')


if __name__ == '__main__':
    main()
