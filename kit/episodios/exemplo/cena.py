import math
from lib import *

def build(ctx):
    street_world('day')
    leo = make_character('Leo', skin='escuro', shirt='#D63B3B', pants='#2D4F9E', hair='#1A1A1A', hat='cap', glasses=True, loc=(-1.0, -2, 0))
    cida = make_character('Cida', skin='claro', shirt='#C9A7E8', pants='#8E6BBF', hair='#EEEEEE', hair_style='puffy', accessory='necklace', loc=(1.0, -2, 0))
    leo['root'].rotation_euler = (0, 0, math.radians(25)); cida['root'].rotation_euler = (0, 0, math.radians(-25))
    N = ctx.nframes
    f_wave = ctx.find('acenou'); f_surp = ctx.find('ficou'); f_smile = ctx.find('sorriu')
    set_expr(leo, 'neutral', 1); set_expr(cida, 'neutral', 1)
    set_expr(leo, 'happy', f_wave); wave(leo, f_wave, f_surp)
    set_expr(cida, 'surprised', f_surp); jump(cida, f_surp, f_surp + 12, 0.3)
    set_expr(cida, 'happy', f_smile)
    lipsync(leo, ctx.env_slice(1, f_surp), 1, f_surp, 'happy')
    idle(leo, 1, N); idle(cida, 1, N)
    # plano 1 aberto, plano 2 close na Cida (corte seco: f1+1)
    shot(1, f_surp - 1, (0, -11, 1.9), (0, -10, 1.9), (0, -2, 1.5), (0, -2, 1.5), lens=30, fstop=8)
    shot(f_surp, N, (1.8, -6.5, 2.4), (1.4, -6.0, 2.4), (1.0, -2, 2.5), (1.0, -2, 2.5), lens=38, fstop=4)
    print('enquadra Leo/Cida plano1:', in_frame(leo, frame=1), in_frame(cida, frame=1))
    ctx.choice('Leo corre atras dela', 'Cida chama os vizinhos', start_seconds=3.0)
