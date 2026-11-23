#!/usr/bin/env python
"""time_test.py <ep_dir> <frame>... --samples N --scale N --bounces N
Mede segundos por frame em qualidade final, com ajustes de custo."""
import sys, os, glob, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_episode import load_audio, envelope, speech_bounds, word_timings, Ctx, load_cena
import lib, bpy

argv = sys.argv[1:]
def opt(name, default):
    global argv
    if name in argv:
        i = argv.index(name); v = int(argv[i + 1]); del argv[i:i + 2]; return v
    return default
samples = opt('--samples', 64); scale = opt('--scale', 100); bounces = opt('--bounces', 4); threads = opt('--threads', 0)
ep = argv[0]; frames = [int(x) for x in argv[1:]] or [60]
inp = os.path.join(ep, 'input')
auds = [p for e in ('mp3', 'wav', 'm4a', 'ogg', 'aac') for p in glob.glob(os.path.join(inp, f'narracao*.{e}'))]
text = open(os.path.join(inp, 'texto.txt'), encoding='utf-8').read().strip()
dur, x = load_audio(auds[0]); env = envelope(x, dur); t0, t1 = speech_bounds(env)
ctx = Ctx(ep, dur, env, word_timings(text, t0, t1, env), text)
lib.reset(1080, 1920)
load_cena(ep).build(ctx)
sc = bpy.context.scene
sc.frame_start, sc.frame_end = 1, ctx.nframes
lib.setup_render('final')
sc.cycles.samples = samples; sc.cycles.max_bounces = bounces
sc.render.resolution_percentage = scale
if threads > 0:
    sc.render.threads_mode = 'FIXED'; sc.render.threads = threads
lib.make_all_bezier()
print(f'[t] samples={samples} scale={scale}% bounces={bounces} device={sc.cycles.device}')
outdir = os.path.abspath(os.path.join(ep, '_timetest')); os.makedirs(outdir, exist_ok=True)
print('[t] outdir=', outdir)
tot = 0.0
for f in frames:
    sc.frame_set(f); sc.render.filepath = os.path.join(outdir, f'f_{f:05d}.png')
    t = time.time(); bpy.ops.render.render(write_still=True); dt = time.time() - t
    tot += dt
    print(f'[t]   frame {f}: {dt:.1f}s  existe={os.path.exists(sc.render.filepath)}')
m = tot / len(frames)
print(f'[t] MEDIA {m:.1f}s/frame  =>  {ctx.nframes} frames = {m*ctx.nframes/3600:.1f} h')
