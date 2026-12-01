import json, os, subprocess, sys
from PIL import Image, ImageDraw, ImageFont
W, H, FPS = 1920, 1080, 30
G = (20, 92, 52); GD = (14, 70, 40); O = (240, 128, 64); WH = (255, 255, 255); K = (25, 25, 25); RED = (190, 30, 45); GR = (110, 110, 110)
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = os.path.join(RAIZ, 'assets', 'Anton-Regular.ttf'); M = os.path.join(RAIZ, 'assets', 'PermanentMarker-Regular.ttf'); DJ = os.path.join(RAIZ, 'assets', 'DejaVuSans-Bold.ttf')
fA = lambda s: ImageFont.truetype(A, s)
fM = lambda s: ImageFont.truetype(M, s)
fD = lambda s: ImageFont.truetype(DJ, s)
LOGO = Image.open(os.path.join(RAIZ, 'assets', 'logo-hoje-tem-jogo.png')).convert('RGB').resize((110, 110))

def ctext(d, cx, y, t, f, fill, **k):
    w = d.textlength(t, font=f); d.text((cx - w / 2, y), t, font=f, fill=fill, **k)

def crest(path, size):
    im = Image.open(path).convert('RGBA'); im.thumbnail((size, size)); return im

def base(info, data):
    im = Image.new('RGB', (W, H), WH); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 170], fill=O)
    _m = Image.new('L', LOGO.size, 0); ImageDraw.Draw(_m).ellipse([3, 3, 106, 106], fill=255); im.paste(LOGO, (40, 30), _m)
    f = fA(96); t1 = 'HOJE TEM '; w = d.textlength(t1 + 'JOGO', font=f); x = (W - w) / 2
    d.text((x, 18), t1, font=f, fill=K); d.text((x + d.textlength(t1, font=f), 18), 'JOGO', font=f, fill=G)
    d.text((W - 300, 62), info['data'], font=fD(40), fill=K)
    d.rectangle([0, H - 140, W, H], fill=GD)
    ctext(d, W / 2, H - 125, 'PREVISÕES DE FUTEBOL', fM(80), WH)
    ctext(d, W / 2, 195, info['competicao'].upper(), fD(38), GR)
    # crests and names
    for side, key, cx in (('home', 'escudo_casa', 330), ('away', 'escudo_fora', W - 330)):
        c = crest(os.path.join(RAIZ, info[key]), 230); im.paste(c, (int(cx - c.width / 2), 270 + (230 - c.height) // 2), c)
        ctext(d, cx, 520, info['nome_casa' if side == 'home' else 'nome_fora'], fD(46), K)
    ctext(d, W / 2, 255, info['hora'] + ' (Brasília)', fD(34), GR)
    return im

def lines(data, info):
    hc, af = info.get('curto_casa', info['nome_casa']), info.get('curto_fora', info['nome_fora'])
    return [
        ('Placar mais provável', data['placar'], 0),
        ('Chances', f"{hc} {data['p_casa']}%  ·  Empate {data['p_empate']}%  ·  {af} {data['p_fora']}%", 1),
        ('Gols previstos', f"{str(data['gols']).replace('.', ',')}  (chance de 3 ou mais: {data['p_3mais']}%)", 1),
    ] + ([('Escanteios previstos', f"{int(round(data['esc']))}  (faixa provável: {data['esc_faixa']})", 1)] if 'esc' in data else [])

def frames_for(info, data, secs, espera=0.0):
    """Card do jogo por `secs` segundos; a digitacao so comeca depois de `espera` (abertura falada sobre o 1o card)."""
    b = base(info, data); L = lines(data, info)
    total = int(secs * FPS); per = max(0.7, min(1.6, (secs - espera - 3.0) / max(1, len(L)) - 0.5))  # seconds per line typing
    big = fA(135)
    for fi in range(total):
        t = fi / FPS; im = b.copy(); d = ImageDraw.Draw(im)
        for n, (lab, val, kind) in enumerate(L):
            start = espera + 0.6 + n * (per + 0.5)
            if t < start: break
            k = min(len(val), int((t - start) / per * len(val)) + 1)
            txt = val[:k]
            if kind == 0:
                ctext(d, W / 2, 292, txt, big, RED)
                ctext(d, W / 2, 512, lab.upper(), fD(28), GR)
            else:
                yb = 680 + (n - 1) * 95  # shared baseline
                d.text((140, yb), lab.upper() + ':', font=fD(34), fill=G, anchor='ls')
                d.text((140 + d.textlength(lab.upper() + ':  ', font=fD(34)), yb), txt, font=fA(52), fill=K, anchor='ls')
        yield im


def capa(texto=None):
    im = Image.open(os.path.join(RAIZ, 'assets', 'banner-hoje-tem-jogo.png')).convert('RGB').resize((W, int(W * 1440 / 2560)))
    top = (im.height - H) // 2; im = im.crop((0, top, W, top + H)); d = ImageDraw.Draw(im)
    if texto:
        ctext(d, W / 2, 800, texto, fM(64), WH, stroke_width=3, stroke_fill=K)
    return im
