"""
lib.py - biblioteca 3D (Blender 'bpy' como modulo Python) para a serie.
Estilo: bonecos blocky tipo Roblox com acabamento premium.
TESTADA com bpy 5.0.1 / Python 3.11.  Todas as funcoes usam metros e frames (30 fps).
"""
import bpy, math, random, os
from mathutils import Vector, Euler

FPS = 30
_mats = {}

# ----------------------------------------------------------------- basico
def reset(width=1080, height=1920, fps=FPS):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = width, height
    sc.render.resolution_percentage = 100
    sc.render.fps = fps
    sc.render.image_settings.file_format = 'PNG'
    for vt in ('AgX', 'Filmic', 'Standard'):
        try: sc.view_settings.view_transform = vt; break
        except Exception: continue
    sc.view_settings.exposure = -0.3
    _mats.clear()
    return sc

def rgb(hexstr):
    h = hexstr.lstrip('#')
    if len(h) == 3: h = ''.join(ch * 2 for ch in h)
    c = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
    c = [(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in c]  # sRGB->linear
    return (c[0], c[1], c[2], 1)

def mat(name, color, rough=0.45, metal=0.0, emit=0.0, coat=0.15, alpha=1.0):
    key = (name, color, rough, metal, emit, coat, alpha)
    if key in _mats: return _mats[key]
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = rgb(color)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    for k, v in (('Coat Weight', coat), ('Coat Roughness', 0.2)):
        if k in b.inputs: b.inputs[k].default_value = v
    if emit > 0:
        b.inputs['Emission Color'].default_value = rgb(color)
        b.inputs['Emission Strength'].default_value = emit
    if alpha < 1: b.inputs['Alpha'].default_value = alpha
    _mats[key] = m
    return m

def _finish(o, m, bevel=0.0, smooth=True):
    o.data.materials.append(m)
    if smooth:
        for p in o.data.polygons: p.use_smooth = True
    if bevel > 0:
        md = o.modifiers.new('bev', 'BEVEL'); md.width = bevel; md.segments = 3
        md.limit_method = 'ANGLE'
    return o

def box(name, size, loc, color, bevel=0.04, rough=0.45, parent=None, rot=(0, 0, 0), **kw):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object; o.name = name; o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    _finish(o, mat(name + color, color, rough, **kw), bevel)
    if parent: o.parent = parent
    return o

def sphere(name, r, loc, color, scale=(1, 1, 1), parent=None, rough=0.4, seg=24, **kw):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=seg, ring_count=seg // 2)
    o = bpy.context.object; o.name = name; o.scale = scale
    _finish(o, mat(name + color, color, rough, **kw))
    if parent: o.parent = parent
    return o

def cyl(name, r, h, loc, color, parent=None, rot=(0, 0, 0), bevel=0.0, verts=32, rough=0.4, **kw):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, location=loc, rotation=rot, vertices=verts)
    o = bpy.context.object; o.name = name
    _finish(o, mat(name + color, color, rough, **kw), bevel)
    if parent: o.parent = parent
    return o

def empty(name, loc=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(o)
    o.location = loc
    if parent: o.parent = parent
    return o

# ----------------------------------------------------------------- mundo
def sky_and_sun(time_of_day='day', sun_strength=2.6):
    sc = bpy.context.scene
    w = bpy.data.worlds.new('w'); w.use_nodes = True; sc.world = w
    nt = w.node_tree; nt.nodes.clear()
    sky = nt.nodes.new('ShaderNodeTexSky'); sky.sky_type = 'MULTIPLE_SCATTERING'
    sky.sun_disc = False
    elev = {'day': 38, 'golden': 9, 'dusk': 3, 'night': -20, 'overcast': 55}[time_of_day]
    sky.sun_elevation = math.radians(elev); sky.sun_rotation = math.radians(210)
    bg = nt.nodes.new('ShaderNodeBackground'); bg.inputs['Strength'].default_value = 0.6
    out = nt.nodes.new('ShaderNodeOutputWorld')
    nt.links.new(sky.outputs[0], bg.inputs[0]); nt.links.new(bg.outputs[0], out.inputs[0])
    bpy.ops.object.light_add(type='SUN')
    s = bpy.context.object; s.name = 'Sun'
    s.data.energy = sun_strength if time_of_day != 'night' else 0.3
    s.data.angle = math.radians(2.5)
    s.rotation_euler = (math.radians(90 - elev), 0, math.radians(210 + 180))
    s.data.color = {'day': (1, .96, .88), 'golden': (1, .62, .35), 'dusk': (1, .45, .35),
                    'night': (.5, .6, 1), 'overcast': (.9, .93, 1)}[time_of_day]
    return s

def ground(size=200, color='#5DBB46'):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, 0))
    o = bpy.context.object; o.name = 'Grass'; o.data.materials.append(mat('grass', color, 0.9, coat=0))
    return o

def brick_floor(name, size, loc, c1='#B8785A', c2='#E3C7AE', scale=14):
    """Calcada/praca com textura procedural de tijolo (detalhe barato e bonito)."""
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc)
    o = bpy.context.object; o.name = name; o.scale = (size[0], size[1], 1)
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']; b.inputs['Roughness'].default_value = 0.7
    br = nt.nodes.new('ShaderNodeTexBrick'); br.inputs['Color1'].default_value = rgb(c1)
    br.inputs['Color2'].default_value = rgb(c2); br.inputs['Mortar'].default_value = rgb('#8A8178')
    br.inputs['Scale'].default_value = scale; br.inputs['Mortar Size'].default_value = 0.02
    br.inputs['Brick Width'].default_value = 0.5; br.inputs['Row Height'].default_value = 0.25
    nt.links.new(br.outputs['Color'], b.inputs['Base Color'])
    o.data.materials.append(m)
    return o

def road(length=80, width=7, y=0):
    r = box('Road', (length, width, 0.06), (0, y, 0.03), '#3A3D44', bevel=0.0, rough=0.85, coat=0)
    for i in range(-int(length // 4), int(length // 4) + 1):
        box('Dash', (1.6, 0.18, 0.02), (i * 4, y, 0.07), '#F2F2F2', bevel=0.0, coat=0)
    return r

def house(loc=(0, 0, 0), w=6, d=5, h=3.2, wall='#C96B4A', roof='#8E2F2F', door='#B3202E',
          trim='#F5F0E6', facing=-1, floors=1, awning=None):
    """Casa estilo cidade de brinquedo. facing=-1 => porta voltada para -Y."""
    root = empty('House', loc)
    H = h * floors
    box('Wall', (w, d, H), (0, 0, H / 2), wall, bevel=0.06, parent=root)
    # telhado em duas aguas (prisma)
    bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=w * 0.78, depth=1.8, location=(0, 0, H + 0.9),
                                    rotation=(0, 0, math.radians(45)))
    rf = bpy.context.object; rf.scale = (1, d / w, 1); rf.name = 'Roof'
    bpy.ops.object.transform_apply(scale=True); _finish(rf, mat('roof' + roof, roof, 0.6), 0.03)
    rf.parent = root
    fy = facing * d / 2
    box('Door', (1.1, 0.12, 2.1), (-w * 0.2, fy + facing * 0.02, 1.05), door, 0.03, parent=root)
    box('DoorFrame', (1.35, 0.1, 2.3), (-w * 0.2, fy, 1.15), trim, 0.03, parent=root)
    sphere('Knob', 0.07, (-w * 0.2 + 0.4, fy + facing * 0.1, 1.0), '#E8C14B', parent=root, metal=1, rough=0.25)
    for f in range(floors):
        for wx in (w * 0.18, w * 0.38):
            z = 1.6 + f * h
            box('WinFrame', (1.2, 0.1, 1.2), (wx, fy, z), trim, 0.03, parent=root)
            box('Glass', (1.0, 0.12, 1.0), (wx, fy + facing * 0.02, z), '#8FD3F4', 0.01, rough=0.05, parent=root,
                emit=0.15)
    if awning:
        box('Awning', (1.8, 0.8, 0.1), (-w * 0.2, fy + facing * 0.5, 2.45), awning, 0.02, parent=root,
            rot=(math.radians(15 * facing), 0, 0))
    box('Chimney', (0.5, 0.5, 1.2), (w * 0.25, 0, H + 1.4), '#8A5A44', 0.03, parent=root)
    return root

def tree(loc=(0, 0, 0), s=1.0, color='#3FA34D'):
    root = empty('Tree', loc)
    cyl('Trunk', 0.18 * s, 1.6 * s, (0, 0, 0.8 * s), '#7A4B2A', parent=root)
    for dx, dy, dz, r in ((0, 0, 2.3, 1.1), (0.55, 0.2, 2.0, 0.8), (-0.5, -0.25, 2.05, 0.85), (0.1, 0.45, 2.75, 0.7)):
        sphere('Leaf', r * s, (dx * s, dy * s, dz * s), color, parent=root, rough=0.55)
    return root

def lamp(loc=(0, 0, 0)):
    root = empty('Lamp', loc)
    cyl('Pole', 0.1, 3.6, (0, 0, 1.8), '#2E3138', parent=root, metal=0.6)
    box('LampHead', (0.8, 0.5, 0.25), (0.3, 0, 3.6), '#F7F1D0', 0.04, parent=root, emit=6.0)
    return root

def cloud(loc, s=1.0):
    root = empty('Cloud', loc)
    for dx, dz, r in ((0, 0, 3), (3.2, -0.4, 2.3), (-3.0, -0.5, 2.1), (1.4, 1.2, 2.2)):
        sphere('c', r * s, (dx * s, 0, dz * s), '#FFFFFF', scale=(1.3, 0.9, 0.75), parent=root, rough=1, coat=0, seg=16)
    return root

def street_world(time_of_day='day', seed=1):
    """Rua de bairro completa: ceu, grama, rua, calcadas, casas, arvores, postes, nuvens."""
    random.seed(seed)
    sky_and_sun(time_of_day)
    ground()
    road(140, 7, 0)
    brick_floor('Sidewalk', (140, 3.2), (0, -5.1, 0.05))
    brick_floor('Sidewalk2', (140, 3.2), (0, 5.1, 0.05))
    walls = ['#C96B4A', '#F3D9B1', '#E9B6C8', '#9FC9E8', '#F2E7C9', '#B5D9A8']
    roofs = ['#8E2F2F', '#4A5A80', '#5A3A2A', '#2F5D50']
    x = -50
    while x < 50:
        w = random.choice([6, 7, 8])
        house((x, 12, 0), w, 5, 3.2, random.choice(walls), random.choice(roofs), facing=-1,
              floors=random.choice([1, 1, 2]), awning=random.choice([None, '#E04646', '#3A7BD5']))
        house((x + 3, -12, 0), w, 5, 3.2, random.choice(walls), random.choice(roofs), facing=1)
        tree((x + w / 2 + 1.5, -7.6, 0), random.uniform(.9, 1.3)); lamp((x + 4, 6.9, 0))
        x += w + random.choice([3, 4])
    for i in range(8): cloud((random.uniform(-60, 60), random.uniform(30, 80), random.uniform(25, 45)),
                             random.uniform(1.5, 3))
    return True

# ----------------------------------------------------------------- personagem
SKIN = {'claro': '#F3C9A5', 'medio': '#D99B6C', 'escuro': '#8D5A3B', 'amarelo': '#F5D04C'}

def make_character(name, skin='medio', shirt='#D63B3B', pants='#2D4F9E', shoes='#F2F2F2', hair=None,
                   hair_style='short', hat=None, glasses=False, accessory=None, scale=1.0, loc=(0, 0, 0)):
    """Boneco blocky articulado. Eixo: frente = -Y. Retorna dict com 'root' e partes."""
    sc = scale; C = {}
    root = empty(name, loc); C['root'] = root; C['name'] = name; C['scale'] = sc
    sk = SKIN.get(skin, skin)
    rig = empty(name + '_rig', (0, 0, 0), root); rig.scale = (sc, sc, sc); C['rig'] = rig
    # pernas / quadril em z=0.9
    for side, sx in (('L', -0.22), ('R', 0.22)):
        piv = empty(f'{name}_leg{side}', (sx, 0, 0.95), rig)
        box('leg', (0.38, 0.4, 0.95), (0, 0, -0.475), pants, 0.05, parent=piv)
        box('shoe', (0.4, 0.55, 0.16), (0, -0.07, -0.88), shoes, 0.05, parent=piv)
        C['leg' + side] = piv
    box('torso', (0.9, 0.45, 1.05), (0, 0, 1.475), shirt, 0.08, parent=rig)
    box('hem', (0.92, 0.47, 0.1), (0, 0, 0.98), pants, 0.04, parent=rig)
    for side, sx in (('L', -0.66), ('R', 0.66)):
        piv = empty(f'{name}_arm{side}', (sx, 0, 1.92), rig)
        box('sleeve', (0.4, 0.4, 0.55), (0, 0, -0.275), shirt, 0.06, parent=piv)
        box('hand', (0.36, 0.36, 0.5), (0, 0, -0.78), sk, 0.06, parent=piv)
        C['arm' + side] = piv
    head = empty(name + '_head', (0, 0, 2.05), rig); C['head'] = head
    cyl('skull', 0.42, 0.75, (0, 0, 0.4), sk, parent=head, bevel=0.1, verts=40, rough=0.5)
    # rosto (frente = -Y)
    for side, sx in (('L', -0.17), ('R', 0.17)):
        eyep = empty(f'{name}_eye{side}', (sx, -0.395, 0.5), head)
        sphere('eyew', 0.095, (0, 0, 0), '#FFFFFF', scale=(1, 0.35, 1.15), parent=eyep, rough=0.2)
        sphere('pupil', 0.05, (0, -0.03, 0), '#14141A', scale=(1, 0.4, 1), parent=eyep, rough=0.1)
        brow = box('brow', (0.18, 0.04, 0.035), (sx, -0.41, 0.64), '#2B1B12', 0.01, parent=head)
        C['eye' + side] = eyep; C['brow' + side] = brow
    mouth = sphere('mouth', 0.1, (0, -0.4, 0.27), '#4A1F1F', scale=(1.0, 0.25, 0.28), parent=head, rough=0.5)
    C['mouth'] = mouth
    hc = hair
    if hair_style != 'bald' and hc:
        if hair_style == 'short':
            sphere('hair', 0.45, (0, 0.04, 0.6), hc, scale=(1, 1, 0.55), parent=head, rough=0.6)
        elif hair_style == 'puffy':
            for dx in (-0.25, 0, 0.25):
                sphere('hair', 0.25, (dx, 0.02, 0.8), hc, parent=head, rough=0.6)
        elif hair_style == 'pigtails':
            sphere('hair', 0.45, (0, 0.04, 0.6), hc, scale=(1, 1, 0.55), parent=head, rough=0.6)
            for sx in (-0.5, 0.5): sphere('tail', 0.15, (sx, 0.05, 0.55), hc, parent=head, rough=0.6)
        elif hair_style == 'long':
            sphere('hair', 0.46, (0, 0.06, 0.58), hc, scale=(1, 1.05, 0.7), parent=head, rough=0.6)
            box('hairback', (0.8, 0.2, 0.9), (0, 0.32, 0.3), hc, 0.08, parent=head)
    if hat == 'cap':
        cyl('cap', 0.46, 0.22, (0, 0, 0.82), '#222831', parent=head, bevel=0.05)
        box('brim', (0.5, 0.35, 0.05), (0, -0.4, 0.74), '#222831', 0.02, parent=head)
    elif hat == 'beanie':
        sphere('beanie', 0.46, (0, 0, 0.66), '#E04646', scale=(1, 1, 0.8), parent=head)
    elif hat == 'crown':
        cyl('crown', 0.3, 0.25, (0, 0, 0.88), '#FFD23F', parent=head, metal=1, rough=0.25)
    if glasses:
        for sx in (-0.17, 0.17):
            bpy.ops.mesh.primitive_torus_add(location=(sx, -0.42, 0.5), rotation=(math.radians(90), 0, 0),
                                             major_radius=0.12, minor_radius=0.022)
            g = bpy.context.object; g.name = 'glasses'; _finish(g, mat('gl', '#111111', 0.3)); g.parent = head
        box('bridge', (0.1, 0.03, 0.03), (0, -0.42, 0.52), '#111111', 0.005, parent=head)
    if accessory == 'scarf':
        box('scarf', (0.95, 0.5, 0.22), (0, 0, 1.97), '#E8B53C', 0.08, parent=rig)
    elif accessory == 'sash':
        box('sash', (1.0, 0.5, 0.18), (0, 0, 1.5), '#1E8A4C', 0.04, parent=rig, rot=(0, math.radians(35), 0))
    elif accessory == 'necklace':
        sphere('pendant', 0.12, (0, -0.25, 1.78), '#35C8D8', scale=(1, 0.5, 1.2), parent=rig, metal=0.3, rough=0.1)
    for k in ('root',): pass
    # contorno da armadura: mantem todas as partes filhas do rig
    set_expr(C, 'neutral', 0)
    return C

EXPR = {  # (mouth_scale_xyz, brow_rot_deg, brow_z_offset, eye_scale_z)
    'neutral':   ((1.0, .25, .28), 0, 0.0, 1.0),
    'happy':     ((1.5, .25, .22), -8, 0.02, 0.9),
    'sad':       ((0.8, .25, .15), 18, 0.0, 1.0),
    'angry':     ((1.0, .25, .18), -22, -0.02, 0.85),
    'surprised': ((0.7, .25, .7), 0, 0.07, 1.35),
    'scared':    ((0.9, .25, .6), 14, 0.07, 1.35),
    'thinking':  ((0.7, .25, .2), 8, 0.03, 1.0),
}

def set_expr(C, expr, frame, mouth_open=0.0):
    ms, br, bz, ez = EXPR[expr]
    m = C['mouth']; m.scale = (ms[0], ms[1], ms[2] + mouth_open * 0.9)
    m.keyframe_insert('scale', frame=frame)
    for s, sg in (('L', 1), ('R', -1)):
        b = C['brow' + s]; b.rotation_euler = (0, math.radians(br * sg), 0)
        b.location.z = 0.64 + bz
        b.keyframe_insert('rotation_euler', frame=frame); b.keyframe_insert('location', index=2, frame=frame)
        e = C['eye' + s]; e.scale = (1, 1, ez); e.keyframe_insert('scale', frame=frame)

def key(obj, frame, **kw):
    """key(obj, 10, loc=(..), rot_deg=(..), scale=(..)) com interpolacao suave."""
    if 'loc' in kw: obj.location = kw['loc']; obj.keyframe_insert('location', frame=frame)
    if 'rot_deg' in kw:
        obj.rotation_euler = [math.radians(a) for a in kw['rot_deg']]
        obj.keyframe_insert('rotation_euler', frame=frame)
    if 'scale' in kw: obj.scale = kw['scale']; obj.keyframe_insert('scale', frame=frame)

def walk(C, f0, f1, start, end, speed_steps=None, run=False, face=None):
    """Anda de 'start' ate 'end' (x,y) entre frames f0..f1 com ciclo de caminhada/corrida e quique."""
    root = C['root']; sx, sy = start; ex, ey = end
    ang = math.atan2(ey - sy, ex - sx)               # direcao do movimento
    yaw = ang + math.radians(90)                      # frente do boneco = -Y -> gira para o destino
    root.rotation_euler = (0, 0, yaw); root.keyframe_insert('rotation_euler', frame=f0)
    root.location = (sx, sy, 0); root.keyframe_insert('location', frame=f0)
    root.location = (ex, ey, 0); root.keyframe_insert('location', frame=f1)
    dist = math.hypot(ex - sx, ey - sy); n = f1 - f0
    steps = speed_steps or max(2, dist / (1.2 if run else 0.85))
    amp = 55 if run else 32; bob = 0.13 if run else 0.07
    for f in range(f0, f1 + 1, 2):
        ph = (f - f0) / n * steps * 2 * math.pi
        for s, off in (('L', 0), ('R', math.pi)):
            C['leg' + s].rotation_euler = (math.sin(ph + off) * math.radians(amp), 0, 0)
            C['leg' + s].keyframe_insert('rotation_euler', frame=f)
            C['arm' + s].rotation_euler = (-math.sin(ph + off) * math.radians(amp * 0.9), 0, math.radians(8 if s == 'L' else -8))
            C['arm' + s].keyframe_insert('rotation_euler', frame=f)
        C['rig'].location = (0, 0, abs(math.sin(ph)) * bob); C['rig'].keyframe_insert('location', frame=f)
    return f1

def idle(C, f0, f1, breathe=0.015):
    for f in range(f0, f1 + 1, 6):
        t = (f - f0) / 30.0
        C['rig'].location = (0, 0, math.sin(t * 2.2) * breathe); C['rig'].keyframe_insert('location', frame=f)
        C['head'].rotation_euler = (0, math.radians(math.sin(t * 1.3) * 2), math.radians(math.sin(t * 0.9) * 3))
        C['head'].keyframe_insert('rotation_euler', frame=f)

def wave(C, f0, f1, side='R'):
    arm = C['arm' + side]
    for i, f in enumerate(range(f0, f1 + 1, 4)):
        arm.rotation_euler = (0, math.radians(-150 if side == 'R' else 150), math.radians((25 if i % 2 else -5)))
        arm.keyframe_insert('rotation_euler', frame=f)

def jump(C, f0, f1, h=0.9, arms_up=True):
    n = f1 - f0
    for i in range(0, n + 1, 2):
        t = i / n; z = 4 * h * t * (1 - t)
        C['rig'].location = (0, 0, z); C['rig'].keyframe_insert('location', frame=f0 + i)
        if arms_up:
            for s, sg in (('L', 1), ('R', -1)):
                C['arm' + s].rotation_euler = (0, math.radians(sg * 160 * min(1, 3 * t * (1 - t) * 2)), 0)
                C['arm' + s].keyframe_insert('rotation_euler', frame=f0 + i)

def face_towards(C, target_xy, frame):
    root = C['root']; x, y = root.location.x, root.location.y
    yaw = math.atan2(target_xy[1] - y, target_xy[0] - x) + math.radians(90)
    root.rotation_euler = (0, 0, yaw); root.keyframe_insert('rotation_euler', frame=frame)

def lipsync(C, envelope, f0, f1, expr='neutral'):
    """envelope: lista de valores 0..1 (um por frame a partir de f0)."""
    for i, f in enumerate(range(f0, f1 + 1, 2)):
        v = envelope[min(i * 2, len(envelope) - 1)] if len(envelope) else 0
        set_expr(C, expr, f, mouth_open=min(1.0, v * 1.4))

# ----------------------------------------------------------------- criatura peluda
def fur_creature(name, loc=(0, 0, 0), body='#C98A4B', belly='#F3E1C4', size=1.0, ears='long', spots=None,
                 hair_count=6000, hair_len=0.12):
    """Animal felpudo (coelho/gato/onca). Pelo real com particle hair."""
    root = empty(name, loc); s = size
    def furry(o, color, count):
        ps = o.modifiers.new('fur', 'PARTICLE_SYSTEM').particle_system
        st = ps.settings; st.type = 'HAIR'; st.count = count; st.hair_length = hair_len * s
        st.use_advanced_hair = True; st.child_type = 'INTERPOLATED'; st.child_percent = 8 if count < 8000 else 4
        st.rendered_child_count = 8; st.child_length = 1.0
        st.radius_scale = 0.01; st.root_radius = 1.6; st.tip_radius = 0.2     # espessura do fio (~1.5 cm)
        try: st.hair_step = 3; st.child_radius = 0.08 * s; st.clump_factor = 0.45
        except Exception: pass
        st.use_hair_bspline = True
        st.hair_length = hair_len * s      # definir POR ULTIMO (normal_factor altera o comprimento)
        hm = bpy.data.materials.new(name + 'hair'); hm.use_nodes = True
        b = hm.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = rgb(color)
        b.inputs['Roughness'].default_value = 0.8
        o.data.materials.append(hm); ps.settings.material = len(o.data.materials)
    b = sphere('body', 1.0 * s, (0, 0, 1.0 * s), body, scale=(1.0, 1.35, 0.95), parent=root, seg=32)
    furry(b, body, hair_count)
    h = sphere('head', 0.68 * s, (0, -1.35 * s, 1.35 * s), body, parent=root, seg=32); furry(h, body, hair_count // 2)
    sphere('muzzle', 0.3 * s, (0, -1.95 * s, 1.2 * s), belly, scale=(1.2, 1, 0.8), parent=root)
    sphere('nose', 0.09 * s, (0, -2.2 * s, 1.28 * s), '#F2A0B4', parent=root)
    for sx in (-0.28, 0.28):
        sphere('eye', 0.12 * s, (sx * s, -2.0 * s, 1.55 * s), '#111111', parent=root, rough=0.05)
        sphere('eyeglint', 0.035 * s, (sx * s - 0.03 * s, -2.1 * s, 1.6 * s), '#FFFFFF', parent=root, rough=0.05)
        if ears == 'long':
            e = sphere('ear', 0.22 * s, (sx * 1.3 * s, -1.2 * s, 2.35 * s), body, scale=(0.5, 0.5, 2.2), parent=root); furry(e, body, 1500)
        else:
            sphere('ear', 0.2 * s, (sx * 1.9 * s, -1.2 * s, 1.95 * s), body, scale=(1, 0.5, 1.1), parent=root)
    for sx in (-0.55, 0.55):
        for sy in (-0.7, 0.8):
            sphere('paw', 0.28 * s, (sx * s, sy * s, 0.28 * s), body, scale=(1, 1.2, 1), parent=root)
    sphere('tail', 0.3 * s, (0, 1.75 * s, 1.0 * s), belly, parent=root)
    return root

# ----------------------------------------------------------------- camera
def make_camera(lens=32):
    cam = bpy.data.cameras.new('Cam'); co = bpy.data.objects.new('Cam', cam)
    bpy.context.collection.objects.link(co); bpy.context.scene.camera = co
    cam.lens = lens; cam.sensor_fit = 'HORIZONTAL'; cam.sensor_width = 36  # lens 24=muito aberto, 35=normal, 50=close
    tgt = empty('CamTarget'); tc = co.constraints.new('TRACK_TO'); tc.target = tgt
    tc.track_axis = 'TRACK_NEGATIVE_Z'; tc.up_axis = 'UP_Y'
    cam.dof.use_dof = True; cam.dof.focus_object = tgt; cam.dof.aperture_fstop = 4.0
    return co, tgt

_cam = {}
def cam():
    if 'c' not in _cam or _cam['c'].name not in bpy.data.objects:
        _cam['c'], _cam['t'] = make_camera()
    return _cam['c'], _cam['t']

def shot(f0, f1, cam_from, cam_to, look_from, look_to, lens=32, lens_to=None, fstop=3.2):
    """Plano de camera animado de f0 a f1. Posicoes em metros. Retorna f1."""
    c, t = cam()
    for f, p, l, ln in ((f0, cam_from, look_from, lens), (f1, cam_to, look_to, lens_to or lens)):
        c.location = p; c.keyframe_insert('location', frame=f)
        t.location = l; t.keyframe_insert('location', frame=f)
        c.data.lens = ln; c.data.keyframe_insert('lens', frame=f)
        c.data.dof.aperture_fstop = fstop; c.data.dof.keyframe_insert('aperture_fstop', frame=f)
    # CORTE SECO: o proximo plano deve comecar em f1+1 (a transicao dura 1 frame)
    return f1

def _fcurves(action):
    if hasattr(action, 'fcurves'): return action.fcurves
    out = []
    try:
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags: out.extend(bag.fcurves)
    except Exception: pass
    return out

def make_all_bezier():
    for a in bpy.data.actions:
        for fc in _fcurves(a):
            for kp in fc.keyframe_points:
                kp.interpolation = 'BEZIER'; kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'

# ----------------------------------------------------------------- render
def setup_render(quality='draft', engine='CYCLES'):
    """quality: draft (teste rapido) | final. Usa GPU se existir; senao CPU + denoise."""
    sc = bpy.context.scene
    q = {'draft': dict(samples=16, scale=50), 'final': dict(samples=64, scale=100)}[quality]
    sc.render.resolution_percentage = q['scale']
    if engine == 'EEVEE':
        sc.render.engine = 'BLENDER_EEVEE'
        try: sc.eevee.taa_render_samples = 48
        except Exception: pass
        return sc
    sc.render.engine = 'CYCLES'; cy = sc.cycles
    cy.samples = q['samples']; cy.use_denoising = True
    try: cy.denoiser = 'OPENIMAGEDENOISE'
    except Exception: pass
    cy.max_bounces = 4; cy.diffuse_bounces = 2; cy.glossy_bounces = 2; cy.transmission_bounces = 2
    cy.sample_clamp_indirect = 8
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        for dev_type in ('OPTIX', 'CUDA', 'HIP', 'METAL', 'ONEAPI'):
            try:
                prefs.compute_device_type = dev_type; prefs.get_devices()
                devs = [d for d in prefs.devices if d.type == dev_type]
                if devs:
                    for d in prefs.devices: d.use = (d.type == dev_type)
                    cy.device = 'GPU'; print('[render] GPU:', dev_type); break
            except Exception: continue
    except Exception: pass
    sc.cycles.use_adaptive_sampling = True
    return sc

def render_frames(f0, f1, outdir, step=1):
    os.makedirs(outdir, exist_ok=True)
    sc = bpy.context.scene
    import time as _t; t0 = _t.time(); done = 0
    for f in range(f0, f1 + 1, step):
        p = os.path.join(outdir, f'f_{f:05d}.png')
        if os.path.exists(p): continue          # cache: retoma de onde parou
        sc.frame_set(f); sc.render.filepath = p
        bpy.ops.render.render(write_still=True)
        done += 1
        if done % 5 == 0 or f == f1:
            el = _t.time() - t0
            print(f'[render] frame {f}/{f1}  ({done} novos, {el/60:.1f} min, {el/max(done,1):.1f}s/frame)', flush=True)


# ----------------------------------------------------------------- verificacao de enquadramento
def in_frame(obj_or_char, margin=0.04, frame=None):
    """True se TODOS os pontos principais do objeto/boneco aparecem no quadro (0..1) no frame dado.
    Essencial porque o video e VERTICAL (campo de visao horizontal estreito)."""
    from bpy_extras.object_utils import world_to_camera_view
    sc = bpy.context.scene
    if frame is not None: sc.frame_set(frame)
    bpy.context.view_layer.update()
    c, _ = cam()
    objs = [obj_or_char] if not isinstance(obj_or_char, dict) else [obj_or_char['head'], obj_or_char['legL'],
                                                                   obj_or_char['legR'], obj_or_char['armL'], obj_or_char['armR']]
    for o in objs:
        v = world_to_camera_view(sc, c, o.matrix_world.translation)
        if not (margin <= v.x <= 1 - margin and margin <= v.y <= 1 - margin and v.z > 0): return False
    return True

def screen_pos(obj, frame):
    """(x,y,profundidade) em coordenadas de tela 0..1 - use para checar posicao/tamanho."""
    from bpy_extras.object_utils import world_to_camera_view
    sc = bpy.context.scene; sc.frame_set(frame); bpy.context.view_layer.update()
    c, _ = cam(); v = world_to_camera_view(sc, c, obj.matrix_world.translation)
    return (round(v.x, 3), round(v.y, 3), round(v.z, 2))
