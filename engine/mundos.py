"""
mundos.py - cenarios extras da serie, construidos com as primitivas de lib.py.
Cresce a cada episodio e e reaproveitado pelos proximos.
"""
import bpy, math, random
from lib import *


def keyframe_time(sun, keys):
    """Anima o tempo do dia inteiro.
    keys: lista de tuplas (frame, elev_graus, sun_energy, cor_sol_rgb, forca_do_ceu)."""
    sc = bpy.context.scene
    w = sc.world
    bg = next(n for n in w.node_tree.nodes if n.bl_idname == 'ShaderNodeBackground')
    sky = next((n for n in w.node_tree.nodes if n.bl_idname == 'ShaderNodeTexSky'), None)
    for f, elev, energy, color, wstr in keys:
        sun.rotation_euler = (math.radians(90 - elev), 0, math.radians(210 + 180))
        sun.keyframe_insert('rotation_euler', frame=f)
        sun.data.energy = energy
        sun.data.keyframe_insert('energy', frame=f)
        sun.data.color = color
        sun.data.keyframe_insert('color', frame=f)
        bg.inputs['Strength'].default_value = wstr
        bg.inputs['Strength'].keyframe_insert('default_value', frame=f)
        if sky is not None:                      # o ceu acompanha a hora
            sky.sun_elevation = math.radians(elev)
            sky.keyframe_insert('sun_elevation', frame=f)


def village(time_of_day='day', seed=1, length=170):
    """Rua do bairro. Retorna dict com sol, casas, arvores e postes (com referencias
    para animar depois). Casas: lista de dicts {root, side, loc}."""
    random.seed(seed)
    sun = sky_and_sun(time_of_day)
    ground()
    road(length, 8, 0)
    brick_floor('Sidewalk', (length, 3.6), (0, -6.0, 0.05))
    brick_floor('Sidewalk2', (length, 3.6), (0, 6.0, 0.05))
    walls = ['#C96B4A', '#F3D9B1', '#E9B6C8', '#9FC9E8', '#F2E7C9', '#B5D9A8', '#D98E6A', '#E7C07A']
    roofs = ['#8E2F2F', '#4A5A80', '#5A3A2A', '#2F5D50', '#6B3FA0', '#3E6B8A']
    houses, trees, lamps = [], [], []
    x = -int(length / 2) + 4
    while x < int(length / 2) - 4:
        w = random.choice([6, 7, 8])
        r = house((x, 12, 0), w, 5.5, 3.4, random.choice(walls), random.choice(roofs), facing=-1,
                  floors=random.choice([1, 1, 2]), awning=random.choice([None, '#E04646', '#3A7BD5']))
        houses.append(dict(root=r, side='far', loc=(x, 12, 0)))
        r2 = house((x + 3, -20, 0), w, 5.5, 3.4, random.choice(walls), random.choice(roofs), facing=1)
        houses.append(dict(root=r2, side='near', loc=(x + 3, -20, 0)))
        trees.append(tree((x + w / 2 + 2.0, -10.5, 0), random.uniform(1.0, 1.4)))
        lamps.append(lamp((x + 5, 7.4, 0)))
        x += w + random.choice([3, 4])
    for _ in range(10):
        cloud((random.uniform(-75, 75), random.uniform(32, 95), random.uniform(28, 50)), random.uniform(1.6, 3.2))
    return dict(sun=sun, houses=houses, trees=trees, lamps=lamps)


def new_house(loc=(0, 12, 0), door='#FF1030'):
    """A casa nova/recem-construida: porta vermelha viva, destaque no bairro.
    Retorna dict com root e a janela do sotao (a que apaga quando alguem chega perto)."""
    r = house(loc, 7, 5.5, 3.8, '#F7E7C6', '#8E2F2F', facing=-1, floors=2,
              door=door, trim='#FFFFFF', awning='#E04646')
    glass = box('AtticGlass', (1.1, 0.14, 1.1), (2.66, -2.80, 5.4), '#FFE9A8', 0.01,
                rough=0.05, emit=3.0, parent=r)
    frame = box('AtticFrame', (1.34, 0.1, 1.34), (2.66, -2.74, 5.4), '#FFFFFF', 0.03, parent=r)
    return dict(root=r, glass=glass, frame=frame)


def plaza_clock(loc=(0, 10, 0)):
    """Relogio da praca (para a batida das duas horas)."""
    root = empty('Clock', loc)
    cyl('Post', 0.22, 4.0, (0, 0, 2.0), '#2E3138', parent=root, metal=0.5, bevel=0.03)
    cyl('Face', 0.9, 0.22, (0, 0, 4.2), '#F7F1D0', parent=root, rot=(math.radians(90), 0, 0), bevel=0.04)
    cyl('Rim', 1.0, 0.16, (0, 0, 4.2), '#B08A2E', parent=root, rot=(math.radians(90), 0, 0), bevel=0.04)
    box('H1', (0.08, 0.12, 0.62), (0, -0.06, 4.45), '#222', 0.01, parent=root)
    box('H2', (0.52, 0.12, 0.08), (0.24, -0.06, 4.2), '#222', 0.01, parent=root)
    return root


def fence(loc=(0, 0, 0), n=6, color='#F5F0E6', parent=None):
    root = empty('Fence', loc)
    if parent:
        root.parent = parent
    for i in range(n):
        cyl('picket', 0.06, 0.9, (i * 0.35 - n * 0.17, 0, 0.45), color, parent=root, verts=10)
    box('rail', (n * 0.35, 0.06, 0.08), (0, 0, 0.62), color, 0.02, parent=root)
    return root
