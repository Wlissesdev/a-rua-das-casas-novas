#!/usr/bin/env python
"""timings_preview.py <ep_dir> - imprime em que frame cada palavra e falada (sem renderizar)."""
import sys, os, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_episode import load_audio, envelope, speech_bounds, word_timings, FPS

ep = sys.argv[1]
inp = os.path.join(ep, 'input')
auds = [p for e in ('mp3', 'wav', 'm4a', 'ogg', 'aac') for p in glob.glob(os.path.join(inp, f'narracao*.{e}'))]
text = open(os.path.join(inp, 'texto.txt'), encoding='utf-8').read().strip()
dur, x = load_audio(auds[0]); env = envelope(x, dur); t0, t1 = speech_bounds(env)
words = word_timings(text, t0, t1, env)
print(f'duracao={dur:.2f}s  fala=[{t0:.2f},{t1:.2f}]  nframes={int(dur*FPS)+FPS}')
for w in words:
    print(f'  frame {int(round(w["start"]*FPS))+1:5d}  t={w["start"]:6.2f}  {w["word"]}')
