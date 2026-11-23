#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
gpu_check.py  -  confere se o Blender/Cycles tem uma GPU de verdade ativa.
Imprime DEVICE=GPU ou DEVICE=CPU e sai com codigo 2 se estiver em CPU.
Uso: python engine/gpu_check.py
"""
import sys, os, time, tempfile


def pick_gpu(prefs):
    for t in ('OPTIX', 'CUDA', 'HIP', 'METAL', 'ONEAPI'):
        try:
            prefs.compute_device_type = t
            prefs.get_devices()
        except Exception:
            continue
        gpus = [d for d in prefs.devices if d.type != 'CPU']
        if gpus:
            for d in prefs.devices:
                d.use = (d.type != 'CPU')
            return t, [d.name for d in gpus]
    return None, []


def main():
    try:
        import bpy
    except Exception as e:
        print('DEVICE=CPU')
        print('ERRO: Blender (bpy) nao esta instalado:', e)
        return 2
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
    except Exception as e:
        print('DEVICE=CPU')
        print('ERRO: Cycles indisponivel:', e)
        return 2
    t, names = pick_gpu(prefs)
    if not t:
        print('DEVICE=CPU')
        print('ATENCAO: o Cycles nao encontrou nenhuma GPU (so CPU).')
        print('ATIVE GPU T4 EM:  Ambiente de execucao > Alterar o tipo de ambiente de execucao > T4 GPU')
        print('depois rode esta celula de novo.')
        return 2
    sc.cycles.device = 'GPU'
    sc.cycles.samples = 8
    sc.render.resolution_x = 96
    sc.render.resolution_y = 96
    sc.render.resolution_percentage = 100
    sc.render.filepath = os.path.join(tempfile.gettempdir(), 'gpu_check_')
    t0 = time.time()
    try:
        bpy.ops.render.render(write_still=False)
    except Exception as e:
        print('DEVICE=CPU')
        print('ERRO no render de teste:', e)
        return 2
    dt = time.time() - t0
    print('DEVICE=GPU')
    print('TYPE=%s' % t)
    for n in names:
        print('GPU=%s' % n)
    print('RENDER_TESTE=%.2fs (96x96, 8 amostras)' % dt)
    print('GPU_CHECK=OK')
    return 0


if __name__ == '__main__':
    sys.exit(main())
