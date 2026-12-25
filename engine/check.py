#!/usr/bin/env python
"""check.py <ep_dir>  - verificacoes OBJETIVAS (voce nao enxerga imagens): frames pretos/estourados, duracao, resolucao."""
import sys, os, glob, subprocess, numpy as np
from PIL import Image
ep = sys.argv[1]; bad = 0
fr = sorted(glob.glob(os.path.join(ep, 'frames_final', 'c_*.png')))
print('frames:', len(fr))
for p in fr[::max(1, len(fr) // 25)]:
    a = np.asarray(Image.open(p).convert('L'), dtype=np.float32) / 255
    m, sd = a.mean(), a.std()
    flag = 'PRETO/VAZIO' if m < 0.06 else 'ESTOURADO' if m > 0.90 else 'SEM CONTRASTE' if sd < 0.04 else ''
    if flag: bad += 1; print(os.path.basename(p), f'media={m:.2f} desvio={sd:.2f}', flag)
v = os.path.join(ep, 'saida', 'episodio.mp4')
if os.path.exists(v):
    o = subprocess.run([
        'ffprobe', '-v', 'error', '-show_entries', 'stream=width,height,duration',
        '-of', 'csv=p=0', str(v)
    ], capture_output=True, text=True, check=True).stdout
    print('mp4:', o.strip().replace('\n', ' | '))
print('PROBLEMAS:', bad)
