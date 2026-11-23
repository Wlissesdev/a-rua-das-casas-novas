"""
criaturas.py - bichos e criaturas da serie (construidos sobre lib.py).
"""
import bpy, math
from lib import *
from lib import _finish


def local_tree(parent, loc=(0, 0, 0), s=1.0, color='#3FA34D'):
    """Arvore parenteada (segue o pai). Usada no jardim da tartaruga."""
    root = empty('Tree', loc)
    root.parent = parent
    cyl('Trunk', 0.16 * s, 1.4 * s, (0, 0, 0.7 * s), '#7A4B2A', parent=root, verts=12)
    for dx, dy, dz, r in ((0, 0, 2.0, 0.95), (0.5, 0.2, 1.75, 0.7), (-0.45, -0.2, 1.8, 0.72), (0.1, 0.4, 2.35, 0.6)):
        sphere('Leaf', r * s, (dx * s, dy * s, dz * s), color, parent=root, rough=0.55, seg=16)
    return root


def hard_hat(parent, color='#FFC107', r=0.52):
    return sphere('helmet', r, (0, 0, 0.78), color, scale=(1, 1, 0.72), parent=parent, rough=0.35)


def tiny_worker(name, loc=(0, 0, 0), scale=0.5, shirt='#F2A63B', pants='#4A5568', hat='#FFC107'):
    """Operario pequeno de capacete (pedreiro da tartaruga)."""
    C = make_character(name, skin='medio', shirt=shirt, pants=pants, shoes='#3A2E22',
                       hair='#2B1B12', hair_style='short', scale=scale, loc=loc)
    hard_hat(C['head'], hat)
    return C


def _turtle_garden(root, s, name):
    """Jardim + obra + operarios sobre o casco (tudo parenteado na tartaruga)."""
    top = 1.68 * s
    sphere('Grass', 1.0 * s, (0, 0.10 * s, top), '#4CA64C', scale=(0.95, 1.28, 0.2), parent=root, rough=0.9, seg=32)
    # arvores do jardim
    for dx, dy in ((-0.55, 0.6), (0.6, 0.35), (0.0, -0.85), (-0.6, -0.35), (0.55, 0.95)):
        local_tree(root, (dx * s, dy * s, top + 0.05 * s), 0.85, '#3FA34D')
    # flores
    for dx, dy, col in ((-0.3, 0.2, '#FF6FA5'), (0.25, 0.55, '#FFD23F'), (0.45, -0.2, '#FF6FA5'),
                        (-0.15, 0.9, '#FFFFFF'), (0.7, 0.7, '#FFD23F')):
        sphere('flower', 0.1 * s, (dx * s, dy * s, top + 0.16 * s), col, parent=root, rough=0.5, seg=10)
    # casa em construcao (paredes parciais + telhado que falta)
    hx, hy, hz = 0.0, 0.1 * s, top + 0.05 * s
    box('bwall', (0.7 * s, 0.55 * s, 0.5 * s), (hx, hy, hz + 0.25 * s), '#E9C79A', 0.05, parent=root)
    box('bwall2', (0.34 * s, 0.55 * s, 0.34 * s), (hx + 0.5 * s, hy, hz + 0.5 * s), '#E9C79A', 0.05, parent=root)
    bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=0.55 * s, depth=0.42 * s,
                                    location=(hx - 0.05 * s, hy, hz + 0.75 * s), rotation=(0, 0, math.radians(45)))
    rf = bpy.context.object; rf.scale = (1, 0.85, 1); rf.name = 'broof'
    bpy.ops.object.transform_apply(scale=True); _finish(rf, mat('broof', '#8E2F2F', 0.6), 0.03); rf.parent = root
    # andaime
    for sx in (-0.75, 0.75):
        for sy in (-0.6, 0.75):
            cyl('scaff', 0.05 * s, 1.0 * s, (sx * s, sy * s, hz + 0.5 * s), '#B58B57', parent=root, verts=8)
    # pilha de tijolos
    for i in range(3):
        for j in range(2):
            box('brick', (0.2 * s, 0.11 * s, 0.09 * s), ((0.9 + j * 0.22) * s, (-0.5 - i * 0.13) * s, hz + 0.06 * s),
                '#C0522F', 0.01, parent=root)
    # operarios
    workers = []
    spots = [(-0.45, -0.2, 0.9), (0.35, -0.4, 0.95), (0.55, 0.55, 0.85), (-0.7, 0.35, 1.0),
             (0.15, 0.75, 0.9), (-0.25, 0.55, 0.95), (0.75, 0.0, 0.8), (-0.75, -0.55, 0.9)]
    for i, (dx, dy, sc) in enumerate(spots):
        w = tiny_worker(f'w{i}', loc=(dx * s, dy * s, top + 0.02 * s), scale=sc * 0.16 * s,
                        shirt=['#F2A63B', '#E04646', '#3A7BD5', '#59B24B'][i % 4])
        w['root'].parent = root
        workers.append(w)
    return workers


def giant_turtle(name='Tartaruga', loc=(0, 0, 0), size=7.0, rot=0.0, garden=True):
    """Tartaruga gigante com jardim/obra nas costas. Frente = -Y (gire via rot/root)."""
    s = size
    root = empty(name, loc)
    root.rotation_euler = (0, 0, rot)
    legs = []
    for i, (sx, sy) in enumerate(((-0.82, -0.9), (0.82, -0.9), (-0.82, 1.0), (0.82, 1.0))):
        piv = empty(f'{name}_leg{i}', (sx * s, sy * s, 0.55 * s), root)
        cyl('leg', 0.3 * s, 1.15 * s, (0, 0, -0.28 * s), '#86A85A', parent=piv, bevel=0.06, verts=18)
        box('foot', (0.6 * s, 0.72 * s, 0.24 * s), (0, -0.05 * s, -0.9 * s), '#6A8747', 0.05, parent=piv)
        legs.append(piv)
    sphere('belly', 1.0 * s, (0, 0.10 * s, 0.78 * s), '#C9B88A', scale=(1.0, 1.3, 0.5), parent=root, rough=0.7, seg=28)
    sphere('shell', 1.0 * s, (0, 0.10 * s, 1.05 * s), '#7BA050', scale=(1.06, 1.4, 0.66), parent=root, rough=0.62, seg=40)
    for dx, dy in ((0, 0), (0.34, -0.5), (-0.34, -0.5), (0.34, 0.5), (-0.34, 0.5), (0, 0.75), (0, -0.9), (0.62, 0), (-0.62, 0)):
        sphere('plate', 0.3 * s, (dx * s, dy * s, 1.63 * s), '#688C42', scale=(1.25, 1.25, 0.3), parent=root, rough=0.68, seg=14)
    head = empty(f'{name}_head', (0, -1.2 * s, 1.28 * s), root)
    cyl('neck', 0.4 * s, 1.25 * s, (0, -0.35 * s, -0.15 * s), '#86A85A', parent=head, rot=(math.radians(72), 0, 0), bevel=0.05, verts=18)
    sphere('skull', 0.55 * s, (0, -1.1 * s, 0.05 * s), '#86A85A', scale=(1.0, 1.15, 0.92), parent=head, seg=30, rough=0.55)
    box('jaw', (0.72 * s, 0.85 * s, 0.34 * s), (0, -1.25 * s, -0.16 * s), '#9DBE72', 0.07, parent=head)
    for sx in (-0.24, 0.24):
        sphere('eye', 0.11 * s, (sx * s, -1.55 * s, 0.16 * s), '#141414', parent=head, rough=0.05, seg=14)
        sphere('glint', 0.035 * s, (sx * s - 0.03 * s, -1.61 * s, 0.2 * s), '#FFFFFF', parent=head, rough=0.05, seg=10)
    cyl('tail', 0.16 * s, 0.85 * s, (0, 1.6 * s, 0.55 * s), '#86A85A', parent=root, rot=(math.radians(72), 0, 0), verts=14)
    workers = _turtle_garden(root, s, name) if garden else []
    parts = dict(root=root, head=head, legs=legs, workers=workers)
    # aliases para in_frame() (que espera head/legL/legR/armL/armR)
    parts['legL'], parts['legR'], parts['armL'], parts['armR'] = legs[0], legs[1], legs[2], legs[3]
    return parts
