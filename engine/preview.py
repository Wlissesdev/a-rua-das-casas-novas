#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
preview.py <ep_dir> [--scale 35] [--samples 12] [--cols 4]

1) Renderiza 1 frame do MEIO de cada plano em baixa qualidade (35% / 12 amostras),
   monta uma FOLHA DE CONTATO numerada (numero do plano + trecho do texto) e marca em
   VERMELHO os quadros muito escuros ("PRETO") ou estourados ("ESTOURADO").
2) Renderiza 1 frame em qualidade FINAL para medir o tempo por frame e estimar o total.

Imprime uma linha "PREVIEW_JSON={...}" para o notebook decidir o STEP sozinho.
NAO toca no cache de frames finais.
"""
import sys, os, math, time, json, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_episode import prepare, FPS
from PIL import Image, ImageDraw


def snippet(ctx, t, n=7):
    mid = min(range(len(ctx.words)), key=lambda i: abs(ctx.words[i]['start'] - t))
    lo = max(0, mid - n // 2)
    hi = min(len(ctx.words), lo + n)
    return ' '.join(w['word'] for w in ctx.words[lo:hi])


def lum(img):
    g = img.convert('L')
    px = list(g.getdata())
    n = len(px)
    avg = sum(px) / n
    dark = sum(1 for v in px if v < 10) / n
    blown = sum(1 for v in px if v > 247) / n
    return avg, dark, blown


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('ep')
    ap.add_argument('--scale', type=int, default=35)
    ap.add_argument('--samples', type=int, default=12)
    ap.add_argument('--cols', type=int, default=4)
    ap.add_argument('--out', default=None)
    a = ap.parse_args()
    ep = a.ep

    ctx, cena, nfr, sc, audio = prepare(ep, 'final', 100)
    outdir = a.out or os.path.join(ep, 'preview')
    os.makedirs(outdir, exist_ok=True)
    import bpy
    shots = sorted(cena.AUDIT['shots'], key=lambda s: s[0])

    # ---------- calibracao: 1 frame em qualidade final (100% / 64 amostras)
    ms = shots[len(shots) // 2]
    fcal = (ms[0] + ms[1]) // 2
    sc.frame_set(fcal)
    sc.render.filepath = os.path.join(outdir, 'calib.png')
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    calib = time.time() - t0
    print('[preview] calibracao: frame %d em %.1fs (100%%, %d amostras)'
          % (fcal, calib, sc.cycles.samples), flush=True)

    # ---------- miniaturas (1 por plano)
    sc.render.resolution_percentage = a.scale
    sc.cycles.samples = a.samples
    rows = []
    times = []
    for i, (f0, f1, label, check) in enumerate(shots, 1):
        f = (f0 + f1) // 2
        sc.frame_set(f)
        p = os.path.join(outdir, 'p%02d.png' % i)
        sc.render.filepath = p
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        dt = time.time() - t0
        times.append(dt)
        im = Image.open(p).convert('RGB')
        avg, dark, blown = lum(im)
        bad = (avg < 6 or dark > 0.55)
        hot = (avg > 250 or blown > 0.25)
        rows.append(dict(i=i, f0=f0, f1=f1, f=f, img=im, avg=avg, dark=dark,
                         blown=blown, bad=bad, hot=hot, txt=snippet(ctx, (f - 1) / FPS), t=dt))
        print('[preview] plano %02d frame %4d %.1fs  luz=%3.0f  preto=%.0f%%  estourado=%.0f%%  %s'
              % (i, f, dt, avg, dark * 100, blown * 100,
                 (('PRETO ' if bad else '') + ('ESTOURADO' if hot else '')).strip()), flush=True)

    # ---------- folha de contato
    cw = 240
    ch = int(cw * 1920 / 1080)
    band = 82
    cols = a.cols
    rowsn = int(math.ceil(len(rows) / cols))
    sheet = Image.new('RGB', (cw * cols, (ch + band) * rowsn), (18, 18, 22))
    d = ImageDraw.Draw(sheet)
    for k, r in enumerate(rows):
        cx = (k % cols) * cw
        cy = (k // cols) * (ch + band)
        sheet.paste(r['img'].resize((cw, ch), Image.LANCZOS), (cx, cy))
        col = (255, 70, 70) if (r['bad'] or r['hot']) else (235, 235, 235)
        d.rectangle([cx, cy, cx + cw - 1, cy + ch - 1], outline=col)
        d.text((cx + 5, cy + ch + 3), 'P%02d  f%d-%d' % (r['i'], r['f0'], r['f1']), fill=col)
        d.text((cx + 5, cy + ch + 26), r['txt'][:30], fill=(205, 205, 205))
        d.text((cx + 5, cy + ch + 50), 'luz %.0f  p%.0f%% e%.0f%%' % (r['avg'], r['dark'] * 100, r['blown'] * 100), fill=col)
    spath = os.path.join(outdir, 'folha_contato.jpg')
    sheet.save(spath, quality=88)
    print('[preview] folha de contato:', spath)

    # ---------- estimativa total
    nv1 = nfr
    enc = 240.0   # encode + legendas (s)
    est1 = calib * nv1 / 3600.0 + enc / 3600.0
    est2 = calib * math.ceil(nv1 / 2.0) / 3600.0 + enc / 3600.0
    step = 1 if est1 <= 4.0 else 2
    med = sorted(times)[len(times) // 2] if times else 0.0
    res = dict(calib=round(calib, 2), frames=nfr, shots=len(rows),
               preview_median=round(med, 2), est_hours_step1=round(est1, 2),
               est_hours_step2=round(est2, 2), step=step, sheet=spath)
    print('[preview] estimativa: %.2f h com STEP=1  |  %.2f h com STEP=2  ->  STEP=%d'
          % (est1, est2, step))
    print('PREVIEW_JSON=' + json.dumps(res))
    return 0


if __name__ == '__main__':
    sys.exit(main())
