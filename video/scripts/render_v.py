"""Card vertical (Shorts 1080x1920). Mesmo visual do render.py. Conteudo entre y=200 e y=1560 (rodape fora da area de UI do Shorts)."""
import os
from PIL import Image, ImageDraw
import render as R
LOGO = Image.open(os.path.join(R.RAIZ, 'assets', 'logo-hoje-tem-jogo.png')).convert('RGB')

def fit(d, t, size, maxw):
    while d.textlength(t, font=R.fD(size)) > maxw and size > 20: size -= 2
    return R.fD(size)
W, H, FPS = 1080, 1920, 30

def base(info):
    im = Image.new('RGB', (W, H), R.WH); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 300], fill=R.O)
    logo = LOGO.resize((150, 150), Image.LANCZOS); m = Image.new('L', logo.size, 0); ImageDraw.Draw(m).ellipse([4, 4, 146, 146], fill=255)
    im.paste(logo, ((W - 150) // 2, 22), m)
    f = R.fA(92); t1 = 'HOJE TEM '; w = d.textlength(t1 + 'JOGO', font=f); x = (W - w) / 2
    d.text((x, 168), t1, font=f, fill=R.K); d.text((x + d.textlength(t1, font=f), 168), 'JOGO', font=f, fill=R.G)
    R.ctext(d, W / 2, 340, info['competicao'].upper(), R.fD(44), R.GR)
    R.ctext(d, W / 2, 400, info['data'] + '  ·  ' + info['hora'] + ' (Brasília)', R.fD(36), R.GR)
    fn = min((fit(d, info[k], 48, 460) for k in ('nome_casa', 'nome_fora')), key=lambda f: f.size)
    for key, nk, cx in (('escudo_casa', 'nome_casa', 280), ('escudo_fora', 'nome_fora', W - 280)):
        c = R.crest(os.path.join(R.RAIZ, info[key]), 300); im.paste(c, (int(cx - c.width / 2), 480 + (300 - c.height) // 2), c)
        R.ctext(d, cx, 800, info[nk], fn, R.K)
    R.ctext(d, W / 2, 600, 'x', R.fA(90), R.GR)
    d.rectangle([0, 1600, W, H], fill=R.GD)
    R.ctext(d, W / 2, 1620, 'PREVISÕES DE FUTEBOL', R.fM(72), R.WH)
    return im

def linhas(data, info):
    hc, af = info.get('curto_casa', info['nome_casa']), info.get('curto_fora', info['nome_fora'])
    return [('PLACAR MAIS PROVÁVEL', data['placar'], 0),
            (hc, f"{data['p_casa']}%", 1), ('Empate', f"{data['p_empate']}%", 1), (af, f"{data['p_fora']}%", 1),
            ('Gols previstos', str(data['gols']).replace('.', ','), 1), ('Chance de 3 ou mais', f"{data['p_3mais']}%", 1)]

def frames(info, data, secs, espera=0.0):
    b = base(info); L = linhas(data, info); total = int(secs * FPS)
    per = max(0.5, min(1.4, (secs - espera - 3.0) / len(L) - 0.4))
    for fi in range(total):
        t = fi / FPS; im = b.copy(); d = ImageDraw.Draw(im)
        for n, (lab, val, kind) in enumerate(L):
            st = espera + 0.5 + n * (per + 0.4)
            if t < st: break
            k = min(len(val), int((t - st) / per * len(val)) + 1); txt = val[:k]
            if kind == 0:
                R.ctext(d, W / 2, 900, txt, R.fA(180), R.RED); R.ctext(d, W / 2, 1140, lab, R.fD(34), R.GR)
            else:
                y = 1250 + (n - 1) * 70
                d.text((120, y), lab.upper(), font=R.fD(38), fill=R.G, anchor='ls')
                d.text((W - 120, y), txt, font=R.fA(58), fill=R.K, anchor='rs')
        yield im

def capa(texto='Até a próxima!'):
    im = Image.new('RGB', (W, H), R.GD); d = ImageDraw.Draw(im)
    logo = LOGO.resize((520, 520), Image.LANCZOS); m = Image.new('L', logo.size, 0); ImageDraw.Draw(m).ellipse([12, 12, 508, 508], fill=255)
    im.paste(logo, ((W - 520) // 2, 520), m)
    f = R.fA(130); t1 = 'HOJE TEM '; w = d.textlength(t1 + 'JOGO', font=f); x = (W - w) / 2
    d.text((x, 1090), t1, font=f, fill=R.WH); d.text((x + d.textlength(t1, font=f), 1090), 'JOGO', font=f, fill=R.O)
    R.ctext(d, W / 2, 1300, texto, R.fM(80), R.WH)
    return im
