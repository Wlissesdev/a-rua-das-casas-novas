#!/usr/bin/env python
"""
render_modal.py  -  PONTE para renderizar na nuvem (Modal), sem depender do PC do usuario.

Renderiza o episodio em GPUs da Modal (varias em paralelo) e baixa o MP4 pronto.
Reaproveita o MESMO codigo validado localmente (prepare / render_frames / compose),
entao o resultado e identico ao render local.

Uso (uma vez so):
    pip install modal
    modal setup                      # abre o navegador, faz login (1x)
Depois, sempre que quiser renderizar:
    python engine/render_modal.py                 # ep01 completo, 64 amostras, 6 fatias
    python engine/render_modal.py --samples 24 --shards 8
    python engine/render_modal.py --teste         # so 90 frames (barato, rapido)

Custo: cabe no credito gratis (US$30/mes). Uma T4 custa ~US$0.59/h.
"""
import argparse, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

try:
    import modal
except Exception:
    print('>>> Falta instalar o Modal. Rode:  pip install modal')
    print('>>> Depois:  modal setup   (faz login no navegador, so uma vez)')
    sys.exit(1)

VOLUME = os.environ.get('CASAS_VOLUME', 'casas-novas')
REMOTE = '/app/proj'

app = modal.App('casas-novas-render')

# Python 3.11 + bpy 5.0.1 = exatamente a versao em que o projeto foi validado.
# As libs de sistema sao o que o Blender (bpy) precisa para iniciar em modo headless.
image = (
    modal.Image.debian_slim(python_version='3.11')
    .apt_install('ffmpeg', 'libgl1', 'libglu1-mesa', 'libxi6', 'libxrender1',
                 'libxkbcommon0', 'libsm6', 'libice6', 'libgomp1', 'libfreetype6',
                 'libfontconfig1', 'libxfixes3', 'libxxf86vm1', 'fonts-dejavu')
    .pip_install('bpy==5.0.1', 'pillow', 'numpy', 'tqdm')
    .add_local_dir(ROOT, remote_path=REMOTE,
                   ignore=['.venv', '.venv/**', '**/__pycache__', '**/*.pyc', '**/frames/**',
                           '*.zip', '.git/**', '**/saida/*.mp4', 'historia1/**', 'motion-project/**'])
)

volume = modal.Volume.from_name(VOLUME, create_if_missing=True)
VOL = '/dados'          # ponto de montagem do Volume dentro do container


def _nframes(ep):
    """Mesmo calculo do motor: ceil(duracao*fps) + fps (1 s de respiro no fim)."""
    import glob, math
    mp3 = sorted(glob.glob(os.path.join(ep, 'input', 'narracao.*')))[0]
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                          '-of', 'csv=p=0', mp3], capture_output=True, text=True).stdout
    return int(math.ceil(float(out.strip()) * 30)) + 30


def _ctx(a, b, step, samples, limite):
    """Prepara a cena (igual ao local) e devolve os objetos do Blender."""
    if REMOTE not in sys.path:
        sys.path.insert(0, REMOTE)
    eng = os.path.join(REMOTE, 'engine')
    if eng not in sys.path:
        sys.path.insert(0, eng)
    import make_episode as me
    ep = os.path.join(REMOTE, 'episodios', 'ep01')
    ctx, cena, nfr, sc, audio = me.prepare(ep, 'final', 100, 'CYCLES')
    sc.cycles.samples = samples
    if limite:
        nfr = min(nfr, limite)
        sc.frame_end = nfr
    return me, ep, ctx, nfr, sc, audio


@app.function(image=image, gpu='T4', volumes={VOL: volume}, timeout=6 * 3600, max_containers=10)
def fatia(a: int, b: int, step: int, samples: int, limite: int, tag: str):
    """Renderiza os frames [a, b] (alinhados ao step) para o Volume."""
    import lib
    me, ep, ctx, nfr, sc, audio = _ctx(a, b, step, samples, limite)
    fdir = os.path.join(VOL, 'frames_' + tag)
    a = min(a, nfr); b = min(b, nfr)
    print('[fatia] frames %d..%d (step %d, %d amostras) -> %s' % (a, b, step, samples, fdir), flush=True)
    lib.render_frames(a, b, fdir, step)
    volume.commit()
    return b


@app.function(image=image, volumes={VOL: volume}, timeout=3 * 3600)
def montar(step: int, samples: int, limite: int, tag: str):
    """Junta os frames (Volume) em MP4 com legendas/fades/votacao + audio (mesmo compose local)."""
    import glob
    me, ep, ctx, nfr, sc, audio = _ctx(1, 0, step, samples, limite)
    fdir = os.path.join(VOL, 'frames_' + tag)
    n = len(glob.glob(os.path.join(fdir, 'f_*.png')))
    print('[montar] %d frames prontos; gerando video...' % n, flush=True)
    # o compose grava em <ep>/saida/episodio.mp4; copiamos para o Volume
    me.compose(ep, ctx, nfr, fdir, step, audio)
    src = os.path.join(ep, 'saida', 'episodio.mp4')
    dst = os.path.join(VOL, 'episodio.mp4')
    import shutil
    shutil.copy(src, dst)
    volume.commit()
    return os.path.getsize(dst)


@app.local_entrypoint()
def main(samples: int = 64, step: int = 1, shards: int = 6, teste: bool = False):
    import hashlib, time
    limite = 90 if teste else 0
    ep = os.path.join(ROOT, 'episodios', 'ep01')
    # tag = hash da cena+audio (garante que nao reaproveita frames velhos)
    h = hashlib.md5()
    for p in (os.path.join(ep, 'cena.py'), os.path.join(ROOT, 'engine', 'lib.py'),
              os.path.join(ep, 'input', 'texto.txt')):
        with open(p, 'rb') as f:
            h.update(f.read())
    for p in __import__('glob').glob(os.path.join(ep, 'input', 'narracao.*')):
        with open(p, 'rb') as f:
            h.update(f.read())
    tag = h.hexdigest()[:12]

    nfr = limite or _nframes(ep)
    base = (nfr + shards - 1) // shards
    chunk = ((base + step - 1) // step) * step or 1
    fatias = []
    for i in range(shards):
        a = 1 + i * chunk
        if a > nfr:
            break
        fatias.append((a, min(a + chunk - 1, nfr)))

    print('tag=%s  frames=%d  shards=%d  amostras=%d  step=%d' % (tag, nfr, len(fatias), samples, step))
    print('renderizando em %d GPUs T4 em paralelo...' % len(fatias), flush=True)
    t0 = time.time()
    list(fatia.starmap([(a, b, step, samples, limite, tag) for a, b in fatias]))
    print('frames prontos em %.1f min' % ((time.time() - t0) / 60), flush=True)

    print('montando o video (legendas/fades/votacao + audio)...', flush=True)
    tam = montar.remote(step, samples, limite, tag)

    os.makedirs(os.path.join(ep, 'saida'), exist_ok=True)
    local = os.path.join(ep, 'saida', ('teste.mp4' if teste else 'episodio.mp4'))
    print('baixando do Volume (%d bytes)...' % tam, flush=True)
    subprocess.run(['modal', 'volume', 'get', VOLUME, 'episodio.mp4', local], check=False)
    print('PRONTO:', local)
