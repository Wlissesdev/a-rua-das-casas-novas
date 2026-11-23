#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
auditoria.py <ep_dir>
Revisao ESTATICA da cena (NAO renderiza). Constroi o episodio e verifica,
para cada plano e 3 frames (inicio/meio/fim):
  (a) camera nao esta dentro de nenhum solido (AABB do mundo + folga de 0,3 m)
  (b) nada bloqueia a linha camera->alvo (raycast)
  (c) personagens de 'check' aparecem (in_frame) e estao virados p/ a camera
  (d) tamanho na tela (close: rosto >=25% da largura; medio: cabeca y em .45-.85)
  (e) luz (sol >0; noite = lua azulada + emissivos + brilho minimo)
  (f) cobertura/tempo dos planos, ctx.find e expressao inicial no frame 1.
Sai com codigo != 0 se houver FALHA.
"""
import sys, os, glob, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_episode import load_audio, envelope, speech_bounds, word_timings, Ctx, load_cena
import lib, bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

FPS = 30
CAM_MARGIN = 0.30      # folga minima da camera em relacao aos solidos
LOS_TOL = 1.00         # acerto a menos de 1 m do alvo = chegou no alvo
CLOSE_LENS = 44.0      # lente >= isso = close
MED_LENS = 28.0        # lente >= isso = plano medio
NIGHT_SCORE_MIN = 0.80


# ------------------------------------------------------------------ helpers
def aabb(o):
    cs = [o.matrix_world @ Vector(c) for c in o.bound_box]
    xs = [v.x for v in cs]; ys = [v.y for v in cs]; zs = [v.z for v in cs]
    return (min(xs), min(ys), min(zs), max(xs), max(ys), max(zs))


def inside(bb, p, m=0.0):
    return (bb[0] - m <= p.x <= bb[3] + m and bb[1] - m <= p.y <= bb[4] + m and
            bb[2] - m <= p.z <= bb[5] + m)


def desc(o):
    out = set(); st = [o]
    while st:
        x = st.pop()
        if x is None: continue
        out.add(x.name); st.extend(list(x.children))
    return out


def los(sc, origin, target, tol, allow):
    d = target - origin; dist = d.length
    if dist < 1e-4: return None
    dg = bpy.context.evaluated_depsgraph_get()
    res = sc.ray_cast(dg, origin, d / dist, distance=dist)
    hit, loc = res[0], res[1]; obj = res[4]
    if not hit: return None
    hd = (loc - origin).length
    if hd >= dist - tol: return None           # o acerto foi no proprio alvo
    if obj is not None and obj.name in allow: return None
    return (obj.name if obj else '?', hd, dist)


def dot_face(ch, camloc):
    y = ch['root'].matrix_world.to_euler('XYZ')[2]
    fx, fy = math.sin(y), -math.cos(y)
    p = ch['root'].matrix_world.translation
    dx, dy = camloc.x - p.x, camloc.y - p.y
    n = math.hypot(dx, dy) or 1.0
    return (fx * dx + fy * dy) / n


def face_center(ch):
    return ch['head'].matrix_world @ Vector((0, 0, 0.4))


def face_y(sc, c, ch):
    return world_to_camera_view(sc, c, face_center(ch)).y


def face_width(sc, c, ch):
    skull = next((o for o in ch['head'].children if o.name.startswith('skull')), None)
    r = 0.42 * ch.get('scale', 1.0)
    if skull is not None:
        try:
            if skull.dimensions.x > 0.01: r = skull.dimensions.x / 2.0
        except Exception:
            pass
    right = (c.matrix_world.to_3x3() @ Vector((1, 0, 0))).normalized()
    pc = face_center(ch)
    a = world_to_camera_view(sc, c, pc + right * r)
    b = world_to_camera_view(sc, c, pc - right * r)
    return abs(a.x - b.x)


def world_strength(sc):
    w = sc.world
    nt = getattr(w, 'node_tree', None) if w is not None else None
    if not nt: return 1.0
    for n in nt.nodes:
        if n.bl_idname == 'ShaderNodeBackground':
            return float(n.inputs['Strength'].default_value)
    return 1.0


def light_report(sc, sun):
    e = float(sun.data.energy)
    col = (float(sun.data.color[0]), float(sun.data.color[1]), float(sun.data.color[2]))
    q = sun.matrix_world.to_quaternion() @ Vector((0, 0, -1))
    up = max(0.0, -q.z)
    w = world_strength(sc)
    ne = 0
    for m in bpy.data.materials:
        try:
            nt = m.node_tree
            if not nt: continue
            b = nt.nodes.get('Principled BSDF')
            if b and float(b.inputs['Emission Strength'].default_value) > 0.5: ne += 1
        except Exception:
            pass
    return e, col, up, w, ne


def has_key(obj, path='scale', frame=1):
    ad = obj.animation_data
    if not ad or not ad.action: return False
    for fc in lib._fcurves(ad.action):
        if fc.data_path == path:
            for kp in fc.keyframe_points:
                if abs(kp.co.x - frame) < 0.5: return True
    return False


# ------------------------------------------------------------------ build
def build(ep):
    inp = os.path.join(ep, 'input')
    auds = [p for e in ('mp3', 'wav', 'm4a', 'ogg', 'aac')
            for p in glob.glob(os.path.join(inp, 'narracao*.%s' % e))]
    if not auds: sys.exit('ERRO: coloque %s/narracao.mp3' % inp)
    texto = open(os.path.join(inp, 'texto.txt'), encoding='utf-8').read().strip()
    dur, x = load_audio(auds[0])
    env = envelope(x, dur)
    t0, t1 = speech_bounds(env)
    ctx = Ctx(ep, dur, env, word_timings(texto, t0, t1, env), texto)
    finds = []
    _of = ctx.find
    def find(p):
        f = _of(p); finds.append((p, f)); return f
    ctx.find = find
    lib.reset(1080, 1920)
    cena = load_cena(ep)
    cena.build(ctx)
    N = ctx.nframes
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, N
    lib.make_all_bezier()
    return ctx, cena, N, finds


# ------------------------------------------------------------------ main
def main():
    ep = sys.argv[1] if len(sys.argv) > 1 else 'episodios/ep01'
    ctx, cena, N, finds = build(ep)
    sc = bpy.context.scene
    c, t = lib.cam()
    A = cena.AUDIT
    sun = A['sun']; chars = A['chars']; meta = A['meta']
    shots = sorted(A['shots'], key=lambda s: s[0])
    solids = [o for o in bpy.data.objects if o.type == 'MESH' and not o.name.startswith('Cam')]

    rows = []; fails = []
    for i, (f0, f1, label, check) in enumerate(shots, 1):
        md = meta.get(f0, {})
        lens = md.get('lens', 30); ov = md.get('target')
        st = dict(cam=True, los=True, frame=True, face=True, size=True, light=True)
        frames = sorted(set([f0, (f0 + f1) // 2, f1]))
        for f in frames:
            sc.frame_set(f); bpy.context.view_layer.update()
            camloc = c.matrix_world.translation.copy()
            # (a) camera dentro de solido
            for o in solids:
                bb = aabb(o)
                if bb[5] - bb[2] < 0.2: continue
                if (bb[3] - bb[0]) * (bb[4] - bb[1]) * (bb[5] - bb[2]) < 1e-3: continue
                if inside(bb, camloc, CAM_MARGIN):
                    st['cam'] = False
                    fails.append('cam   S%02d f%4d  camera dentro de "%s"' % (i, f, o.name))
            # (b) linha de visao
            tgt = t.matrix_world.translation.copy(); tol = LOS_TOL
            if ov:
                tgt = Vector((ov[0], ov[1], ov[2]))
                if len(ov) > 3: tol = ov[3]
            allow = set(desc(A['turtle']['root']))
            for ch in check: allow |= desc(ch['root'])
            bl = los(sc, camloc, tgt, tol, allow)
            if bl:
                st['los'] = False
                fails.append('los   S%02d f%4d  bloqueado por "%s" (%.2f m < alvo %.2f m)' % (i, f, bl[0], bl[1], bl[2]))
            # (c) enquadramento + virado
            for ch in check:
                if not lib.in_frame(ch):
                    st['frame'] = False
                    fails.append('frame S%02d f%4d  %s fora do quadro' % (i, f, ch['name']))
            if check and lens >= MED_LENS:
                for ch in check:
                    d = dot_face(ch, camloc)
                    if d <= 0:
                        st['face'] = False
                        fails.append('face  S%02d f%4d  %s de costas (dot=%.2f)' % (i, f, ch['name'], d))
            # (d) tamanho
            if check and lens >= CLOSE_LENS:
                for ch in check:
                    fw = face_width(sc, c, ch)
                    if fw < 0.25:
                        st['size'] = False
                        fails.append('size  S%02d f%4d  rosto de %s = %.0f%% da largura (<25%%)' % (i, f, ch['name'], fw * 100))
            elif check and lens >= MED_LENS:
                for ch in check:
                    hy = face_y(sc, c, ch)
                    if not (0.45 <= hy <= 0.85):
                        st['size'] = False
                        fails.append('size  S%02d f%4d  cabeca de %s y=%.2f fora de [0.45,0.85]' % (i, f, ch['name'], hy))
            # (e) luz
            e, col, up, w, ne = light_report(sc, sun)
            night = col[2] > col[0] + 0.1
            score = e * up + 2.0 * w
            if e <= 0 or w <= 0:
                st['light'] = False
                fails.append('luz   S%02d f%4d  sem luz (sol=%.2f ceu=%.2f)' % (i, f, e, w))
            elif night and not (e >= 0.5 and w >= 0.15 and ne >= 1 and score >= NIGHT_SCORE_MIN):
                st['light'] = False
                fails.append('luz   S%02d f%4d  noite fraca (sol=%.2f ceu=%.2f emissivos=%d score=%.2f)' % (i, f, e, w, ne, score))
        rows.append((i, label or '?', f0, f1, (f1 - f0 + 1) / FPS, st))

    # ---- tabela
    print()
    print('================== AUDITORIA  %s  (N=%d) ==================' % (ep, N))
    print('plano   frames      dur   camera  visao  quadro  virado  tamanho  luz')
    def mk(b): return 'OK   ' if b else 'FALHA'
    for (i, label, f0, f1, d, st) in rows:
        print('S%02d %-8s %4d-%-4d %4.1fs  %-6s  %-5s  %-6s  %-6s  %-7s  %s'
              % (i, label[:8], f0, f1, d, mk(st['cam']), mk(st['los']), mk(st['frame']),
                 mk(st['face']), mk(st['size']), mk(st['light'])))

    # ---- cobertura / tempo
    cov = []
    if shots:
        if shots[0][0] != 1: cov.append('primeiro plano comeca em %d (esperado 1)' % shots[0][0])
        for k in range(len(shots) - 1):
            if shots[k][1] + 1 != shots[k + 1][0]:
                cov.append('buraco/sobreposicao entre %d e %d' % (shots[k][1], shots[k + 1][0]))
        if shots[-1][1] != N: cov.append('ultimo plano termina em %d (N=%d)' % (shots[-1][1], N))
        for (f0, f1, label, check) in shots:
            d = (f1 - f0 + 1) / FPS
            if d < 1.5 or d > 4.5:
                cov.append('plano "%s" %d-%d = %.1fs fora de [1.5,4.5]' % (label or '?', f0, f1, d))

    # ---- finds + expressao
    bad_find = [(p, f) for p, f in finds if not (1 <= f <= N)]
    no_expr = [nm for nm, ch in chars.items() if not has_key(ch['mouth'], 'scale', 1)]

    # ---- resumo
    print()
    print('--- cobertura/tempo: %s' % ('OK' if not cov else 'FALHA'))
    for m in cov[:40]: print('    ', m)
    print('--- ctx.find: %d chamadas, %d frases distintas, %s'
          % (len(finds), len(set(p for p, _ in finds)), 'OK' if not bad_find else 'FALHA'))
    for p, f in bad_find[:10]: print('     fora de [1,%d]: %r -> %d' % (N, p, f))
    print('--- expressao inicial (frame 1): %s%s'
          % ('OK' if not no_expr else 'FALHA  ', ','.join(no_expr)))
    print('--- area segura da votacao: rosto y=%.2f  UI termina em y=%.2f'
          % (A.get('vote_head_y', 0), A.get('vote_safe_bottom', 0)))
    print()
    if fails or cov or bad_find or no_expr:
        print('==== FALHAS: %d ====' % len(fails))
        for m in fails: print('  ', m)
        print('AUDITORIA: FALHA')
        sys.exit(1)
    print('AUDITORIA: OK')


if __name__ == '__main__':
    main()
