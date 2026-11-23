# =============================================================================
# ep01 - "A Rua das Casas Novas"  (Tito e a tartaruga que constroi casas)
# =============================================================================
# BATIDAS (frame aprox | trecho do texto | o que se VE | camera)
#  S1    1-111   "Todo dia de manha, a rua do Tito ganha uma casa nova"  aereo desce sobre a rua  | aereo->medio
#  S2  112-210   "Ninguem sabe quem constroi. Ninguem sabe quando."     a casa nova misteriosa      | medio
#  S3  211-310   "Ontem eram doze casas. Hoje sao treze. A Dona Cida"   rua, contagem, entra Cida  | geral
#  S4  311-437   "Dona Cida... jura que a casa nova tem a porta mais vermelha"  close na Cida      | close
#  S5  438-510   "a porta mais vermelha que ela ja viu"                 insercao da porta vermelha  | insercao
#  S6  511-573   "O prefeito disse que e normal"                        prefeito ao longe          | medio
#  S7  574-630   "Mas o Tito sabe que nao e"                            close no Tito (desconfiado) | close
#  S8  631-787   "as casas novas nunca tem ninguem... nem moveis, nem luz" interior vazio           | interior
#  S9  788-849   "So uma janela acesa la em cima"                       janela acesa no sotao       | insercao
#  S10 850-923   "que apaga quando alguem chega perto"                  Tito se aproxima, luz apaga | medio
#  S11 924-1007  "Naquela noite, o Tito decidiu nao dormir"             noite cai; rua escura      | geral
#  S12 1008-1093 "Pegou a lanterna, colocou o bone da sorte"            close: lanterna + bone     | close
#  S13 1094-1172 "se escondeu atras da arvore da esquina"               Tito escondido, espiando    | medio
#  S14 1173-1211 "Meia-noite. Nada."                                    relogio/rua escura          | insercao
#  S15 1212-1257 "Uma da manha. Nada."                                  rua escura, poste            | medio
#  S16 1258-1346 "Quando o relogio da praca bateu duas horas"           relogio marca 2h             | insercao
#  S17 1347-1437 "o chao comecou a tremer. As casas balancaram"         tremor (camera treme)        | baixa
#  S18 1438-1535 "As luzes dos postes piscaram"                         postes piscando              | medio
#  S19 1536-1628 "surgiu uma sombra enorme, andando bem devagar"        silhueta no fim da rua       | geral
#  S20 1629-1742 "Era uma tartaruga gigante, do tamanho de um predio"   REVELACAO da tartaruga       | geral
#  S21 1743-1845 "com um jardim inteiro nas costas"                     o jardim no casco            | aereo
#  S22 1846-2018 "dezenas de pequenos operarios construiam... tijolo"   detalhe: obra + operarios    | close
#  S23 2019-2095 "A tartaruga parou bem na frente do Tito"              tartaruga para na frente     | geral
#  S24 2096-2166 "Abaixou a cabeca enorme e sussurrou"                  cabeca desce ate Tito        | medio
#  S25 2167-2263 "finalmente alguem acordou. Eu preciso de ajuda"       close no rosto da tartaruga  | close
#  S26 2264-2330 "A cidade inteira esta em perigo"                      tartaruga + cidade           | geral
#  S27 2331-2418 "O Tito engoliu seco"                                  close no Tito (medo)         | close
#  S28 2419-2599 "atras dela, a rua comecou a afundar... uma por uma"   casas afundando              | geral
#  S29 2600-2733 "a ultima casa, de porta vermelha, brilhou e se abriu" porta vermelha brilha      | medio
#  S30 2734-2828 "De dentro dela, uma voz chamou o nome do Tito"        luz na porta, voz            | close
#  S31 2829-3088 "E agora? ... Comenta A ou B!"                         votacao A/B                  | medio
# =============================================================================
import math, random
from lib import *
from mundos import village, keyframe_time, new_house, plaza_clock
from criaturas import giant_turtle

DBG = True
SHOTS = []
_SHOTMETA = {}      # frame_inicial -> {lens, target} (para a auditoria)
AUDIT = {}          # contrato lido por engine/auditoria.py (nao interfere no render)
FAR_CX = -3         # x local da porta das casas do lado 'far' (w=6, porta em -w*0.2)


def anim_emit(obj, keys):
    """keys: lista de (frame, valor) para a forca de emissao do material."""
    b = obj.data.materials[0].node_tree.nodes['Principled BSDF']
    inp = b.inputs['Emission Strength']
    for f, v in keys:
        inp.default_value = v
        inp.keyframe_insert('default_value', frame=f)


def shot_shake(f0, f1, ca, cb, la, lb, lens=30, fstop=8, amp=0.09, seed=3):
    """Plano com camera tremendo (terremoto)."""
    random.seed(seed)
    c, t = cam()
    n = max(1, f1 - f0)
    for f in range(f0, f1 + 1, 3):
        u = (f - f0) / n
        c.location = (ca[0] + (cb[0] - ca[0]) * u + random.uniform(-amp, amp),
                      ca[1] + (cb[1] - ca[1]) * u + random.uniform(-amp, amp),
                      ca[2] + (cb[2] - ca[2]) * u + random.uniform(-amp, amp))
        c.keyframe_insert('location', frame=f)
        t.location = (la[0] + (lb[0] - la[0]) * u, la[1] + (lb[1] - la[1]) * u, la[2] + (lb[2] - la[2]) * u)
        t.keyframe_insert('location', frame=f)
    c.data.lens = lens
    c.data.keyframe_insert('lens', frame=f0); c.data.keyframe_insert('lens', frame=f1)
    c.data.dof.aperture_fstop = fstop
    c.data.dof.keyframe_insert('aperture_fstop', frame=f0); c.data.dof.keyframe_insert('aperture_fstop', frame=f1)
    return f1


def use(f0, f1, ca, cb, la, lb, lens=32, fstop=8, label='', check=(), target=None):
    shot(f0, f1, ca, cb, la, lb, lens=lens, fstop=fstop)
    SHOTS.append((f0, f1, label, check))
    _SHOTMETA[f0] = {'lens': lens, 'target': target}
    return f1


def build(ctx):
    N = ctx.nframes
    T = lambda w: ctx.find(w)          # atalho: frame da palavra

    # ---------------------------------------------------------- cenario
    M = village('day', seed=7)
    sun, houses = M['sun'], M['houses']

    nova = new_house((5, 12, 0))
    clock = plaza_clock((0, 8.6, 0))
    big_tree = tree((10.8, -8.3, 0), 1.9, '#2F8F3F')     # arvore do esconderijo
    # cabana vazia (interior sem morador) para a batida S8
    room = empty('Room', (0, -40, 0))
    box('rfloor', (7, 6, 0.2), (0, 0, 0.1), '#8A6B4A', 0.02, parent=room, coat=0)
    box('rw1', (7, 0.2, 3.2), (0, -3, 1.6), '#C8B08A', 0.03, parent=room)
    box('rw2', (0.2, 6, 3.2), (-3.5, 0, 1.6), '#C8B08A', 0.03, parent=room)
    box('rw3', (0.2, 6, 3.2), (3.5, 0, 1.6), '#C8B08A', 0.03, parent=room)
    box('rceil', (7, 6, 0.2), (0, 0, 3.1), '#B69C78', 0.02, parent=room)

    # ---------------------------------------------------------- personagens
    tito = make_character('Tito', skin='medio', shirt='#D63B3B', pants='#2D4F9E', shoes='#3A3A3A',
                          hair='#2B1B12', hair_style='short', hat='cap', glasses=True, loc=(-1.5, -1.5, 0))
    cida = make_character('Cida', skin='claro', shirt='#C9A7E8', pants='#8E6BBF', shoes='#F2F2F2',
                          hair='#EEEEEE', hair_style='puffy', accessory='necklace', loc=(1.7, -1.5, 0))
    prefeito = make_character('Prefeito', skin='claro', shirt='#2E3A59', pants='#1E2436', shoes='#111',
                              hair='#6B6B6B', hair_style='short', accessory='sash', loc=(5.4, -1.5, 0))
    tito['root'].rotation_euler = (0, 0, math.radians(16))
    cida['root'].rotation_euler = (0, 0, math.radians(-16))

    # lanterna na mao direita do Tito
    fl = cyl('Lanterna', 0.09, 0.34, (0, 0, -0.85), '#1E1E24', parent=tito['armR'], rot=(math.radians(90), 0, 0))
    fl_gl = cyl('Luz', 0.1, 0.05, (0, -0.19, -0.85), '#FFF3C0', parent=tito['armR'], rot=(math.radians(90), 0, 0), emit=6.0)

    # tartaruga gigante (comeca no fim da rua, escondida sob o chao)
    t = giant_turtle('Tartaruga', loc=(46, 1, -40), size=7.0, rot=math.radians(-90))
    troot, thead = t['root'], t['head']
    t['garden'] = 1.68                                  # altura local do jardim (p/ auditoria)

    # ---------------------------------------------------------- luz: dia -> noite
    f_noite = T('Naquela noite')
    keyframe_time(sun, [(1, 38, 2.7, (1, .96, .88), 0.6),
                        (f_noite - 40, 38, 2.6, (1, .82, .6), 0.55),
                        (f_noite + 20, 38, 2.0, (1, .6, .35), 0.42),
                        (f_noite + 60, 38, 1.3, (.50, .60, 1.0), 0.25),
                        (N, 38, 1.3, (.50, .60, 1.0), 0.25)])

    # ---------------------------------------------------------- animacoes
    set_expr(tito, 'neutral', 1); set_expr(cida, 'neutral', 1); set_expr(prefeito, 'neutral', 1)
    idle(tito, 1, N); idle(cida, 1, N); idle(prefeito, 1, N)

    # S1-S3: manha tranquila
    set_expr(tito, 'thinking', T('ganha'))
    set_expr(tito, 'thinking', T('Hoje'))
    # S4: Cida curiosa / animada
    set_expr(cida, 'surprised', T('jura'))
    set_expr(cida, 'happy', T('vermelha'))
    # S5: porta vermelha (insercao)
    # S6: prefeito
    set_expr(prefeito, 'happy', T('prefeito'))
    set_expr(prefeito, 'neutral', T('normal'))
    # S7: Tito desconfiado
    set_expr(tito, 'thinking', T('Mas'))
    set_expr(tito, 'angry', T('não é'))
    # S8: interior vazio / S9 janela
    set_expr(tito, 'surprised', T('janela'))
    # S10: contato visual com a janela -> luz apaga
    f_apaga = T('apaga')
    anim_emit(nova['glass'], [(1, 3.0), (f_apaga, 3.0), (f_apaga + 40, 0.15)])

    # S11-S13: a noite do Tito
    f_p_tito = T('Pegou')          # ele pega a lanterna
    tito['root'].location = (-1.5, -1.5, 0); tito['root'].keyframe_insert('location', frame=1)
    tito['root'].location = (-1.5, -1.5, 0); tito['root'].keyframe_insert('location', frame=T('se escondeu') - 1)
    tito['root'].location = (9.5, -9.2, 0); tito['root'].keyframe_insert('location', frame=T('se escondeu'))
    tito['root'].rotation_euler = (0, 0, math.radians(16)); tito['root'].keyframe_insert('rotation_euler', frame=1)
    tito['root'].rotation_euler = (0, 0, math.radians(16)); tito['root'].keyframe_insert('rotation_euler', frame=T('se escondeu') - 1)
    tito['root'].rotation_euler = (0, 0, math.radians(180)); tito['root'].keyframe_insert('rotation_euler', frame=T('se escondeu'))
    set_expr(tito, 'scared', T('Meia-noite'))
    idle(tito, T('se escondeu'), N)

    # S16-S17: relogio + tremor
    f_chao = T('chão começou')
    for h in houses:
        if h['side'] == 'far':
            x, y, z = h['loc']
            for i in range(0, 5):
                key(h['root'], f_chao + i * 6, rot_deg=(0, 0, (1.6 if i % 2 else -1.6)))

    # S20+: tartaruga anda pela rua
    f_sombra = T('surgiu uma sombra')
    f_tart = T('tartaruga gigante')
    f_parou = T('tartaruga parou')
    troot.location = (46, 1, -40); troot.keyframe_insert('location', frame=f_sombra - 1)
    troot.location = (46, 1, 0);   troot.keyframe_insert('location', frame=f_sombra)
    troot.location = (30, 0, 0);   troot.keyframe_insert('location', frame=f_tart)
    troot.location = (24, -1, 0);  troot.keyframe_insert('location', frame=f_parou)
    troot.rotation_euler = (0, 0, math.radians(-90)); troot.keyframe_insert('rotation_euler', frame=f_sombra)
    troot.rotation_euler = (0, 0, math.radians(-64)); troot.keyframe_insert('rotation_euler', frame=f_parou)
    # pernas andando
    for leg in t['legs']:
        for i, f in enumerate(range(f_sombra, f_parou, 8)):
            leg.rotation_euler = (math.radians(14 if i % 2 else -14), 0, 0)
            leg.keyframe_insert('rotation_euler', frame=f)
    # cabeca abaixa ate o Tito (S24)
    f_abaixou = T('Abaixou')
    thead.rotation_euler = (0, 0, 0); thead.keyframe_insert('rotation_euler', frame=f_abaixou)
    thead.rotation_euler = (math.radians(74), 0, 0); thead.keyframe_insert('rotation_euler', frame=f_abaixou + 42)
    thead.rotation_euler = (math.radians(74), 0, 0); thead.keyframe_insert('rotation_euler', frame=N)
    # operarios martelando (so comecam quando a camera ja esta na obra)
    for i, w in enumerate(t['workers']):
        for f in range(f_parou - 20, N, 12):
            a = 22 if (f // 12 + i) % 2 else 0
            w['armR'].rotation_euler = (math.radians(-a - 20), 0, 0)
            w['armR'].keyframe_insert('rotation_euler', frame=f)
            w['armL'].rotation_euler = (math.radians(-a - 10), 0, 0)
            w['armL'].keyframe_insert('rotation_euler', frame=f)
        # obra terminada -> bracos baixam (planos gerais seguintes)
        w['armR'].rotation_euler = (0, 0, 0); w['armR'].keyframe_insert('rotation_euler', frame=f_parou + 45)
        w['armL'].rotation_euler = (0, 0, 0); w['armL'].keyframe_insert('rotation_euler', frame=f_parou + 45)

    # S27: Tito engole seco
    set_expr(tito, 'scared', T('engoliu'))
    jump(tito, T('engoliu'), T('engoliu') + 10, 0.12)
    # S28: casas afundando
    f_afundar = T('rua começou a afundar')
    for i, h in enumerate([h for h in houses if h['side'] == 'far']):
        x, y, z = h['loc']
        key(h['root'], f_afundar + i * 16, loc=(x, y, z), rot_deg=(0, 0, 0))
        key(h['root'], f_afundar + i * 16 + 70, loc=(x, y - 1.5, z - 9.0), rot_deg=(0, 0, 9 * (1 if i % 2 else -1)))
    # S29: porta vermelha brilha e abre
    f_brilhou = T('brilhou')
    door_glow = box('DoorGlow', (1.2, 0.12, 2.1), (3.6, 9.2, 1.05), '#FF2030', 0.02, emit=0.0)
    bm = door_glow.data.materials[0]; bmn = bm.node_tree.nodes['Principled BSDF']
    bmn.inputs['Emission Color'].default_value = rgb('#FF3540')
    anim_emit(door_glow, [(1, 0.0), (f_brilhou, 0.0), (f_brilhou + 40, 9.0), (N, 9.0)])
    key(door_glow, f_brilhou, scale=(0.2, 0.2, 0.2))
    key(door_glow, f_brilhou + 40, scale=(1, 1, 1))
    set_expr(tito, 'surprised', T('última casa'))
    # S30: voz chama o Tito
    set_expr(tito, 'scared', T('voz chamou'))

    nframes_end = N

    # =========================================================== CAMERAS
    # S1 aereo descendo
    use(1, T('Ninguém sabe quem') - 1, (0, -24, 18), (1, -14, 8.5), (2, 8, 3.2), (2, 10, 2.4), lens=26, fstop=8)
    # S2 a casa nova misteriosa
    use(T('Ninguém sabe quem'), T('Ontem') - 1, (13, -1.5, 5.0), (11, -0.5, 4.2), (5, 9.2, 4.0), (5, 9.2, 4.2), lens=34, fstop=6)
    # S3 a rua / contagem -> Cida
    use(T('Ontem'), T('Dona Cida') - 1, (2, -12, 5.5), (3, -10, 3.0), (4, 6, 2.5), (2, 8, 2.2), lens=27, fstop=8)
    # S4 close na Cida (2 angulos)
    _f4 = T('Dona Cida'); _m4 = (_f4 + T('porta mais') - 1) // 2
    use(_f4, _m4, (0.95, -4.6, 2.6), (1.1, -4.3, 2.5), (1.7, -1.5, 1.95), (1.7, -1.5, 1.95), lens=46, fstop=3.5, check=(cida,))
    use(_m4 + 1, T('porta mais') - 1, (-0.6, -4.6, 2.6), (-0.4, -4.3, 2.5), (1.7, -1.5, 1.95), (1.7, -1.5, 1.95), lens=46, fstop=3.5, check=(cida,))
    # S5 insercao da porta vermelha
    use(T('porta mais'), T('O prefeito') - 1, (5.2, 8.4, 1.7), (5.0, 8.6, 1.7), (3.6, 9.25, 1.3), (3.6, 9.25, 1.4), lens=30, fstop=4,
        target=(3.6, 9.25, 1.3, 0.6))
    # S6 o prefeito
    use(T('O prefeito'), T('Mas o Tito') - 1, (5.4, -7.5, 2.2), (5.4, -7.0, 2.2), (5.4, -1.5, 1.9), (5.4, -1.5, 1.9), lens=34, fstop=5, check=(prefeito,))
    # S7 close no Tito
    use(T('Mas o Tito'), T('Porque') - 1, (-1.5, -5.4, 2.4), (-1.2, -5.0, 2.4), (-1.5, -1.5, 1.95), (-1.5, -1.5, 1.95), lens=46, fstop=3.5, check=(tito,))
    # S8 interior vazio (2 angulos)
    _f8 = T('Porque'); _m8 = (_f8 + T('Só uma janela') - 1) // 2
    use(_f8, _m8, (0, -36.4, 1.9), (0, -36.1, 1.8), (0, -41.5, 1.3), (0, -41.5, 1.3), lens=24, fstop=5)
    use(_m8 + 1, T('Só uma janela') - 1, (2.3, -36.6, 1.85), (2.1, -36.3, 1.8), (0, -41.5, 1.3), (0, -41.5, 1.3), lens=24, fstop=5)
    # S9 janela acesa no sotao
    use(T('Só uma janela'), T('que apaga') - 1, (8, 4, 6.0), (8, 4.5, 5.6), (7.7, 9.2, 5.4), (7.7, 9.2, 5.4), lens=45, fstop=4)
    # S10 Tito se aproxima, a luz apaga
    use(T('que apaga'), T('Naquela noite') - 1, (0.1, -7.0, 2.6), (0.1, -6.4, 2.6), (0.0, -1.5, 2.4), (0.0, -1.5, 2.4), lens=32, fstop=4, check=(tito, cida))
    # S11 a noite cai
    use(T('Naquela noite'), T('Pegou') - 1, (4, -14, 4.5), (4, -12, 3.0), (6, 10, 3.0), (2, 6, 2.0), lens=27, fstop=8)
    # S12 close: lanterna + bone
    use(T('Pegou'), T('se escondeu') - 1, (-1.5, -6.2, 2.5), (-1.5, -5.8, 2.5), (-1.5, -1.5, 1.95), (-1.5, -1.5, 1.95), lens=34, fstop=3.6, check=(tito,))
    # S13 escondido atras da arvore
    use(T('se escondeu'), T('Meia-noite') - 11, (10, -3.5, 2.3), (9.4, -3.5, 2.2), (9.6, -9.0, 1.7), (9.6, -9.0, 1.7), lens=36, fstop=4, check=(tito,))
    # S14 Meia-noite. Nada.
    use(T('Meia-noite') - 10, T('Uma da manhã') - 1, (0, 3.6, 4.3), (0, 3.6, 4.3), (0, 8.6, 4.2), (0, 8.6, 4.2), lens=45, fstop=4.5)
    # S15 Uma da manha. Nada.
    use(T('Uma da manhã'), T('relógio da praça') - 1, (2, -8, 2.4), (4, -7, 2.5), (6, 7.4, 3.4), (12, 7.4, 3.4), lens=28, fstop=6)
    # S16 relogio bate 2h
    use(T('relógio da praça'), T('chão começou') - 1, (0, 3.0, 4.4), (0, 3.4, 4.3), (0, 8.6, 4.2), (0, 8.6, 4.15), lens=48, fstop=4.5)
    # S17 tremor (camera treme)
    shot_shake(T('chão começou'), T('As luzes') - 1, (2, -13, 2.0), (2.5, -11.5, 2.2), (3, 6, 2.5), (3, 6, 2.5), lens=28, fstop=6, amp=0.11)
    SHOTS.append((T('chão começou'), T('As luzes') - 1, 'tremor', ()))
    _SHOTMETA[T('chão começou')] = {'lens': 28, 'target': None}
    # S18 postes piscando
    use(T('As luzes'), T('surgiu uma sombra') - 1, (0, -5, 3.2), (4, -4, 3.0), (6, 7.4, 3.5), (12, 7.4, 3.5), lens=28, fstop=6)
    # S19 sombra no fim da rua
    use(T('surgiu uma sombra'), T('tartaruga gigante') - 1, (-2, -3.0, 2.4), (-1, -3.2, 2.6), (40, 0, 6.5), (38, 0, 6.5), lens=40, fstop=5.5)
    # S20 revelacao da tartaruga
    use(T('tartaruga gigante'), T('jardim inteiro') - 1, (0, -13, 9), (3, -12, 8.5), (29, 0, 7.0), (28, 0, 7.5), lens=26, fstop=8)
    # S21 jardim no casco
    use(T('jardim inteiro'), T('dezenas') - 1, (16, -16, 15), (20, -15, 14), (28, 0, 11), (27, 0, 12), lens=30, fstop=8)
    # S22 operarios construindo (2 angulos, camera fora da AABB da tartaruga)
    _f22 = T('dezenas'); _m22 = (_f22 + T('tartaruga parou') - 1) // 2
    use(_f22, _m22, (21.0, -13.5, 14.5), (21.5, -12.5, 14.0), (26.0, 0.0, 12.2), (25.0, 0.0, 12.2), lens=52, fstop=5)
    use(_m22 + 1, T('tartaruga parou') - 1, (29.5, -13.5, 14.5), (29.0, -12.5, 14.0), (25.0, 0.0, 12.2), (26.0, 0.0, 12.2), lens=52, fstop=5)
    # S23 a tartaruga para na frente do Tito
    use(T('tartaruga parou'), T('Abaixou') - 1, (2, -16, 8.0), (4, -15, 7.3), (16, -4, 6.0), (14, -5, 6.5), lens=24, fstop=7, check=(tito,))
    # S24 abaixa a cabeca
    use(T('Abaixou'), T('finalmente') - 1, (3.5, -6.0, 4.2), (4.0, -5.5, 4.1), (13, -5.5, 4.2), (12.5, -5.8, 4.0), lens=30, fstop=5)
    # S25 close no rosto da tartaruga
    use(T('finalmente'), T('cidade inteira') - 1, (11.5, -13.0, 3.6), (11.8, -12.4, 3.5), (14.2, -5.8, 1.9), (14.2, -5.8, 2.0), lens=40, fstop=4)
    # S26 ameaca a cidade
    use(T('cidade inteira'), T('engoliu') - 1, (4, -13, 9), (6, -12, 8), (26, -2, 8), (24, 0, 8), lens=26, fstop=8)
    # S27 close no Tito (medo)
    use(T('engoliu'), T('rua começou') - 1, (7.2, -6.4, 2.6), (7.6, -6.0, 2.6), (9.5, -9.2, 1.8), (9.5, -9.2, 1.8), lens=48, fstop=3.4, check=(tito,))
    # S28 casas afundando (2 angulos)
    _f28 = T('rua começou'); _m28 = (_f28 + T('última casa') - 1) // 2
    use(_f28, _m28, (0, -16, 7), (2, -15, 6.5), (10, 9.3, 3.0), (6, 9.3, 2.0), lens=27, fstop=8)
    use(_m28 + 1, T('última casa') - 1, (4, -14.5, 8.5), (5, -13.5, 8.0), (6, 10, 3.5), (4, 10, 2.5), lens=27, fstop=8)
    # S29 porta vermelha brilha (2 angulos)
    _f29 = T('última casa'); _m29 = (_f29 + T('voz chamou') - 1) // 2
    use(_f29, _m29, (3.6, 4.0, 1.6), (3.6, 4.6, 1.6), (3.6, 9.2, 1.3), (3.6, 9.2, 1.4), lens=44, fstop=4)
    use(_m29 + 1, T('voz chamou') - 1, (7.5, 5.0, 2.0), (7.0, 5.5, 2.1), (3.6, 9.2, 1.6), (3.6, 9.2, 1.7), lens=44, fstop=4)
    # S30 a voz chama o Tito
    use(T('voz chamou'), T('E agora') - 1, (3.0, 3.6, 2.2), (3.6, 3.9, 2.2), (3.6, 9.2, 1.6), (3.6, 9.2, 1.7), lens=40, fstop=4)
    # S31 votacao (Tito de frente; UI acima do rosto) - 3 angulos
    f_vote = T('E agora'); f_lit = T('entrava na casa')
    use(f_vote, f_lit - 1, (6.8, -5.2, 2.7), (7.0, -5.3, 2.7), (9.5, -9.2, 1.8), (9.5, -9.2, 1.85), lens=30, fstop=6, check=(tito,))
    use(f_lit, f_lit + 96, (7.0, -6.4, 2.8), (7.2, -6.0, 2.8), (9.5, -9.2, 1.8), (9.5, -9.2, 1.8), lens=32, fstop=6, check=(tito,))
    use(f_lit + 97, nframes_end, (5.8, -7.4, 3.2), (6.2, -7.0, 3.2), (9.5, -9.2, 1.8), (9.5, -9.2, 1.8), lens=36, fstop=6, check=(tito,))

    # ---------------------------------------------------------- contrato da auditoria
    AUDIT.clear()
    AUDIT['shots'] = list(SHOTS)
    AUDIT['meta'] = dict(_SHOTMETA)
    AUDIT['chars'] = {'tito': tito, 'cida': cida, 'prefeito': prefeito}
    AUDIT['turtle'] = t
    AUDIT['sun'] = sun
    AUDIT['end'] = N
    # area segura da UI de votacao: tem que ficar ACIMA do rosto do Tito
    _hy = []
    for _f in (f_vote, f_lit, f_lit + 60, max(1, nframes_end - 5)):
        _v = screen_pos(tito['head'], frame=_f)
        if _v[2] > 0: _hy.append(_v[1])
    _safe = (min(_hy) if _hy else 0.5) - 0.14
    AUDIT['vote_head_y'] = round(min(_hy) if _hy else 0.5, 3)
    AUDIT['vote_safe_bottom'] = round(_safe, 3)

    # votacao A/B no final
    ctx.choice('Entrar na casa da porta vermelha', 'Acordar a cidade inteira', start_seconds=(f_vote - 1) / FPS)
    ctx.choice_cfg['safe_bottom'] = _safe

    # ---------------------------------------------------------- verificacao
    if DBG:
        print('=== ANCORAS ===')
        for name, ph in (('ninguem', 'Ninguém sabe quem'), ('ontem', 'Ontem'), ('cida', 'Dona Cida'),
                         ('porta', 'porta mais'), ('prefeito', 'O prefeito'), ('tito', 'Mas o Tito'),
                         ('janela', 'Só uma janela'), ('apaga', 'apaga'), ('noite', 'Naquela noite'),
                         ('esconde', 'se escondeu'), ('meianoite', 'Meia-noite'), ('duas', 'relógio da praça'),
                         ('chao', 'chão começou'), ('sombra', 'surgiu uma sombra'),
                         ('tartaruga', 'tartaruga gigante'), ('parou', 'tartaruga parou'),
                         ('abaixou', 'Abaixou'), ('afundar', 'rua começou a afundar'),
                         ('voz', 'voz chamou'), ('agora', 'E agora')):
            print(f'  {name:10s} {T(ph)}')
        print('=== FRAME CHECKS ===')
        print('  tartaruga: head', screen_pos(thead, frame=f_parou + 40), 'root', screen_pos(troot, frame=f_parou + 40))
        for f0, f1, label, check in SHOTS:
            mid = (f0 + f1) // 2
            ok = all(in_frame(c_, frame=mid) for c_ in check) if check else True
            print(f'  {label or "?":16s} {f0:4d}-{f1:4d} ({(f1-f0+1)/30:4.1f}s)  frame-medio ok={ok}')
