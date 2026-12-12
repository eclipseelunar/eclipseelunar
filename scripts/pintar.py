"""Pinta as artes fixas do perfil (capa, mapa, névoa e chão) com Pillow.

Uso: python scripts/pintar.py   (gera os arquivos em arte/)

Tudo é procedural: ruído fractal, gradientes, brilho e silhuetas desenhadas por código.
Nenhuma imagem do jogo é usada: é fan art original inspirada em Elden Ring.
Estas imagens não mudam com os dados, então são pintadas uma vez e ficam no repositório;
o scripts/gerar.py as embute nos SVGs animados todos os dias.
"""
import math
import os
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter

BIC = Image.Resampling.BICUBIC
LAN = Image.Resampling.LANCZOS
PASTA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "arte")


# ------------------------------------------------------------ ferramentas
class Tela:
    """Pinta em coordenadas da imagem final (em px de tela) numa tela K vezes maior, para suavizar."""

    def __init__(self, w, h, k):
        self.w, self.h, self.k = w, h, k
        self.W, self.H = int(w * k), int(h * k)

    def p(self, pts):
        return [(x * self.k, y * self.k) for x, y in pts]

    def cinza(self, v=0):
        return Image.new("L", (self.W, self.H), v)

    def cor(self, c=(0, 0, 0)):
        return Image.new("RGB", (self.W, self.H), c)

    def ruido(self, cel, rnd, oitavas=5, esticar=(1, 1), contraste=True):
        """Ruído fractal: soma de grades aleatórias ampliadas (cel = tamanho da maior célula, em px de tela)."""
        ex, ey = esticar
        w, h = int(self.W / ex), int(self.H / ey)
        total, peso = None, 0.0
        amp = 1.0
        for o in range(oitavas):
            c = max(cel * self.k / (2 ** o), 2)
            gw, gh = int(w / c) + 4, int(h / c) + 4
            g = Image.frombytes("L", (gw, gh), rnd.randbytes(gw * gh))
            g = g.resize((int(gw * c), int(gh * c)), BIC)
            dx, dy = rnd.randint(0, int(c)), rnd.randint(0, int(c))
            g = g.crop((dx, dy, dx + w, dy + h))
            total = g if total is None else Image.blend(total, g, amp / (peso + amp))
            peso += amp
            amp *= 0.55
        if (ex, ey) != (1, 1):
            total = total.resize((self.W, self.H), BIC)
        if contraste:
            lo, hi = total.getextrema()
            total = total.point(lambda v: int((v - lo) * 255 / max(hi - lo, 1)))
        return total

    def brilho(self, cx, cy, rx, ry, curva=2.0, forca=255):
        g = Image.radial_gradient("L").resize((max(int(2 * rx * self.k), 2), max(int(2 * ry * self.k), 2)), BIC)
        g = g.point(lambda v: int(forca * max(0.0, 1 - v / 181) ** curva))
        m = self.cinza()
        m.paste(g, (int((cx - rx) * self.k), int((cy - ry) * self.k)))
        return m

    def faixa(self, y0, sigma, forca=255):
        """Máscara horizontal com perfil gaussiano em torno de y0."""
        col = Image.new("L", (1, self.H))
        col.putdata([int(forca * math.exp(-((y / self.k - y0) / sigma) ** 2)) for y in range(self.H)])
        return col.resize((self.W, self.H))

    def vertical(self, paradas):
        col = Image.new("L", (1, self.H))
        col.putdata([int(y * 255 / (self.H - 1)) for y in range(self.H)])
        return mapa_cor(col.resize((self.W, self.H)), paradas)

    def final(self, img, escala=2):
        return img.resize((self.w * escala, self.h * escala), LAN)


def mapa_cor(g, paradas):
    """Gradient map: tons de cinza viram cores seguindo as paradas [(0..255, (r, g, b)), ...]."""
    luts = [[], [], []]
    for v in range(256):
        c0 = c1 = paradas[-1][1]
        t = 0.0
        for (p0, a), (p1, b) in zip(paradas, paradas[1:]):
            if v <= p1:
                c0, c1, t = a, b, min(max((v - p0) / max(p1 - p0, 1), 0), 1)
                break
        for k in range(3):
            luts[k].append(int(c0[k] + (c1[k] - c0[k]) * t))
    return Image.merge("RGB", [g.point(lut) for lut in luts])


def tingir(m, cor):
    return Image.merge("RGB", [m.point(lambda v, c=c: v * c // 255) for c in cor])


def curva(m, f):
    return m.point(lambda v: int(max(0, min(255, f(v / 255) * 255))))


def mult(m, fator):
    return m.point(lambda v: int(min(255, v * fator)))


def pintar_sobre(base, cor_img, mascara):
    return Image.composite(cor_img, base, mascara)


def bezier(p0, p1, p2, n=24):
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]) for t in (i / n for i in range(n + 1))]


def crista(rnd, x0, x1, base, amp, passo=3.0, aspero=0.55, picos=True):
    """Linha de montanha por deslocamento do ponto médio; devolve pontos (x, y)."""
    n = 2 ** int(math.ceil(math.log2(max((x1 - x0) / passo, 2))))
    ys = [0.0] * (n + 1)
    ys[0], ys[n] = rnd.uniform(-1, 1), rnd.uniform(-1, 1)
    passo_i, escala = n, 1.0
    while passo_i > 1:
        meio = passo_i // 2
        for i in range(meio, n, passo_i):
            ys[i] = (ys[i - meio] + ys[i + meio]) / 2 + rnd.uniform(-1, 1) * escala
        passo_i, escala = meio, escala * aspero
    if picos:
        ys = [1 - abs(v) * 1.6 for v in ys]
    return [(x0 + (x1 - x0) * i / n, base - amp * v) for i, v in enumerate(ys)]


# ================================================================ CAPA
def capa():
    rnd = random.Random(1618)
    T = Tela(854, 380, 4)
    TX, TY = 596, 104            # centro da copa da árvore
    HOR = 238                    # linha do horizonte

    # céu: noite fria em cima, horizonte aquecido pela árvore
    img = T.vertical([(0, (5, 7, 11)), (70, (13, 16, 20)), (130, (34, 34, 33)), (165, (88, 76, 52)), (180, (150, 124, 74)), (255, (60, 50, 34))])
    luz_ceu = T.brilho(TX, TY + 30, 470, 260, curva=1.6)
    img = ImageChops.screen(img, tingir(luz_ceu, (150, 112, 52)))

    estrelas = T.cinza()
    d = ImageDraw.Draw(estrelas)
    for _ in range(260):
        x, y, r = rnd.uniform(0, 854), rnd.uniform(0, 150), rnd.choice([.35, .45, .6, .8])
        d.ellipse(T.p([(x - r, y - r), (x + r, y + r)]), fill=rnd.randint(90, 230))
    estrelas = ImageChops.multiply(estrelas, ImageChops.invert(mult(luz_ceu, 1.4)))
    img = ImageChops.screen(img, tingir(estrelas, (235, 232, 220)))

    # nuvens longas, iluminadas por baixo pela árvore
    nuv = T.ruido(150, rnd, oitavas=6, esticar=(4, 1))
    dens = curva(nuv, lambda v: max(0, v - .48) * 2.6)
    dens = ImageChops.multiply(dens, T.vertical([(0, (150,) * 3), (120, (255,) * 3), (175, (90,) * 3), (200, (0,) * 3)]).convert("L"))
    cor_nuv = Image.composite(T.cor((176, 140, 80)), T.cor((24, 26, 30)), mult(luz_ceu, 1.15))
    img = pintar_sobre(img, cor_nuv, mult(dens, .85))

    # ------------------------------------------------ a Árvore Dourada
    # galhos crescem por passos: sobem, abrem para os lados e caem nas pontas (copa chorona);
    # as folhas são pontos de luz espalhados em volta dos galhos finos
    arv, folhas = T.cinza(), T.cinza()
    d, dfo = ImageDraw.Draw(arv), ImageDraw.Draw(folhas)
    base_tronco, topo_tronco = (TX, HOR + 8), (TX, TY + 50)

    def dentro(x, y):
        return ((x - TX) / 300) ** 2 + ((y - TY - 4) / (98 if y < TY + 4 else 70)) ** 2 < 1.0

    def crescer(x, y, a, comp, larg, nivel, lado):
        passos = max(int(comp / 3), 2)
        for i in range(passos):
            t = i / passos
            a += lado * (.5 + nivel * .55) * rnd.uniform(.3, 1.7) + rnd.uniform(-2.5, 2.5)
            a = max(-175, min(175, a))
            nx, ny = x + 3 * math.sin(math.radians(a)), y - 3 * math.cos(math.radians(a))
            if not dentro(nx, ny):
                break
            w = larg * (1 - t * .65)
            perto = 1 - min(math.dist((nx, ny), topo_tronco) / 330, 1)
            d.line(T.p([(x, y), (nx, ny)]), fill=int(110 + 120 * perto), width=max(1, int(w * T.k)))
            if nivel >= 1 and rnd.random() < .35:
                fx, fy = nx + rnd.gauss(0, 4), ny + rnd.gauss(0, 3)
                r = rnd.uniform(.3, .8)
                dfo.ellipse(T.p([(fx - r, fy - r), (fx + r, fy + r)]), fill=rnd.randint(60, 170))
            x, y = nx, ny
            if nivel < 3 and i > 2 and rnd.random() < .09 + nivel * .05:
                crescer(x, y, a + lado * rnd.uniform(-38, 22), comp * rnd.uniform(.35, .62), w * .62, nivel + 1, lado)
        if nivel >= 1:                                   # tufo de folhas na ponta do galho
            for _ in range(rnd.randint(25, 70)):
                fx, fy = x + rnd.gauss(0, 7), y + rnd.gauss(0, 4.5)
                r = rnd.uniform(.3, 1.0)
                dfo.ellipse(T.p([(fx - r, fy - r), (fx + r, fy + r)]), fill=rnd.randint(50, 235))
        if nivel >= 2:                                   # fio que pende da ponta
            comp_f = rnd.uniform(6, 26)
            for k in range(6):
                d.line(T.p([(x, y + comp_f * k / 6), (x + lado * .4, y + comp_f * (k + 1) / 6)]),
                       fill=int(rnd.uniform(60, 150) * (1 - k / 6)), width=max(1, int(.5 * T.k)))

    for i in range(15):
        lado = -1 if i < 7 else (1 if i > 7 else rnd.choice([-1, 1]))
        a0 = lado * rnd.uniform(8, 62) if i != 7 else rnd.uniform(-6, 6)
        crescer(TX + rnd.uniform(-5, 5), topo_tronco[1] + rnd.uniform(-2, 6), a0, rnd.uniform(170, 300), rnd.uniform(2.2, 3.6), 0, lado)

    for i in range(60):                                  # tronco: fios entrelaçados que se abrem em raízes
        fase, larg = rnd.uniform(0, 6.3), rnd.uniform(3, 8)
        pts = []
        for j in range(51):
            t = j / 50
            y = base_tronco[1] + (topo_tronco[1] - base_tronco[1]) * t
            abre = (1 - t) ** 2.4 * 30 + 6
            x = TX + math.sin(t * 6.5 + fase) * larg * abre / 12
            pts.append((x, y))
        d.line(T.p(pts), fill=rnd.randint(120, 235), width=int(rnd.uniform(1.0, 2.4) * T.k))

    massa = T.cinza()
    ImageDraw.Draw(massa).ellipse(T.p([(TX - 270, TY - 82), (TX + 270, TY + 64)]), fill=95)
    massa = ImageChops.multiply(massa.filter(ImageFilter.GaussianBlur(30 * T.k)), curva(T.ruido(40, rnd, oitavas=5), lambda v: .35 + v * .8))
    arv = ImageChops.lighter(ImageChops.lighter(arv, folhas), massa)
    cor_arv = mapa_cor(arv, [(0, (0, 0, 0)), (50, (52, 30, 6)), (120, (160, 104, 30)), (190, (226, 176, 84)), (255, (255, 236, 186))])
    img = ImageChops.screen(img, mult(cor_arv.filter(ImageFilter.GaussianBlur(34 * T.k)), .8))
    img = ImageChops.screen(img, mult(cor_arv.filter(ImageFilter.GaussianBlur(8 * T.k)), .7))
    img = ImageChops.screen(img, cor_arv)
    fiapos = T.ruido(70, rnd, oitavas=6, esticar=(9, 1))          # nuvens finas passando na frente da copa
    fiapos = ImageChops.multiply(curva(fiapos, lambda v: max(0, v - .5) * 2.2), T.faixa(TY + 46, 16, 255))
    img = pintar_sobre(img, T.cor((40, 34, 26)), mult(fiapos, .75))

    # ------------------------------------------------ montanhas e cidade, com perspectiva aérea
    luz_larga = T.brilho(TX, HOR - 20, 380, 120, curva=1.3)

    def camada(pts, fria, quente, base=None):
        m = T.cinza()
        ImageDraw.Draw(m).polygon(T.p(pts + [(860, 400), (-6, 400)]), fill=255)
        cor = Image.composite(T.cor(quente), T.cor(fria), luz_larga)
        if base is not None:
            cor = Image.blend(cor, base, .35)
        return pintar_sobre(img, cor, m), m

    img, _ = camada(crista(rnd, -6, 860, HOR - 4, 20, aspero=.58), (58, 60, 58), (150, 128, 84))
    nev = T.ruido(60, rnd, oitavas=5, esticar=(6, 1))
    img = pintar_sobre(img, T.cor((170, 148, 104)), ImageChops.multiply(curva(nev, lambda v: v * .9), T.faixa(HOR + 2, 9, 200)))

    # cidade fortificada aos pés da árvore
    cid = T.cinza()
    dcid = ImageDraw.Draw(cid)
    janelas = []
    x = 486
    while x < 664:
        w = rnd.uniform(6, 14)
        h = rnd.uniform(10, 26) * (1.35 - abs(x - TX) / 160)
        dcid.rectangle(T.p([(x, HOR + 6 - h), (x + w, HOR + 30)]), fill=255)
        if rnd.random() < .55:
            ph = rnd.uniform(6, 16)
            dcid.polygon(T.p([(x - .6, HOR + 6 - h), (x + w / 2, HOR + 6 - h - ph), (x + w + .6, HOR + 6 - h)]), fill=255)
        if rnd.random() < .5:
            janelas.append((x + rnd.uniform(1.5, w - 1.5), HOR + 6 - h * rnd.uniform(.2, .7)))
        x += w * rnd.uniform(.55, .95)
    dcid.pieslice(T.p([(TX - 18, HOR - 34), (TX + 18, HOR - 2)]), 180, 360, fill=255)          # cúpula
    dcid.rectangle(T.p([(TX - 18, HOR - 18), (TX + 18, HOR + 30)]), fill=255)
    dcid.polygon(T.p([(TX - 1.4, HOR - 34), (TX, HOR - 56), (TX + 1.4, HOR - 34)]), fill=255)
    for sx in (-30, 30):
        dcid.rectangle(T.p([(TX + sx - 4, HOR - 30), (TX + sx + 4, HOR + 30)]), fill=255)
        dcid.polygon(T.p([(TX + sx - 4.6, HOR - 30), (TX + sx, HOR - 54), (TX + sx + 4.6, HOR - 30)]), fill=255)
    img = pintar_sobre(img, Image.composite(T.cor((92, 80, 58)), T.cor((44, 44, 42)), luz_larga), cid)
    jan = T.cinza()
    dj = ImageDraw.Draw(jan)
    for x, y in janelas:
        dj.ellipse(T.p([(x - .5, y - .5), (x + .5, y + .5)]), fill=255)
    img = ImageChops.screen(img, tingir(jan.filter(ImageFilter.GaussianBlur(.6 * T.k)), (255, 196, 110)))

    img, _ = camada(crista(rnd, -6, 860, HOR + 14, 22, aspero=.6), (36, 38, 37), (96, 84, 60))
    nev = T.ruido(45, rnd, oitavas=5, esticar=(7, 1))
    img = pintar_sobre(img, T.cor((148, 132, 100)), ImageChops.multiply(curva(nev, lambda v: v * .85), T.faixa(HOR + 20, 12, 210)))
    img, _ = camada(crista(rnd, -6, 860, HOR + 40, 18, aspero=.62), (22, 23, 23), (52, 47, 38))
    nev = T.ruido(35, rnd, oitavas=5, esticar=(8, 1))
    img = pintar_sobre(img, T.cor((120, 110, 90)), ImageChops.multiply(curva(nev, lambda v: max(0, v - .2) * 1.1), T.faixa(HOR + 50, 16, 190)))

    # raios de luz que descem da copa
    raios = T.cinza()
    dr = ImageDraw.Draw(raios)
    for _ in range(9):
        a = rnd.uniform(-.75, .55)
        comp, larg = rnd.uniform(240, 360), rnd.uniform(.02, .06)
        x0, y0 = TX + rnd.uniform(-120, 120), TY + 40
        dr.polygon(T.p([(x0, y0), (x0 + comp * math.sin(a - larg), y0 + comp * math.cos(a - larg)),
                        (x0 + comp * math.sin(a + larg), y0 + comp * math.cos(a + larg))]), fill=rnd.randint(30, 70))
    raios = ImageChops.multiply(raios.filter(ImageFilter.GaussianBlur(6 * T.k)), ImageChops.invert(T.vertical([(0, (0,) * 3), (255, (255,) * 3)]).convert("L")))
    img = ImageChops.screen(img, tingir(raios, (255, 214, 140)))

    # ------------------------------------------------ penhasco em primeiro plano
    topo = crista(rnd, -6, 330, 286, 5, passo=2, aspero=.7, picos=False)
    pen_pts = topo + [(338, 290), (346, 299), (352, 316), (366, 344), (384, 382), (-6, 382)]
    pen = T.cinza()
    ImageDraw.Draw(pen).polygon(T.p(pen_pts), fill=255)
    vale = T.vertical([(0, (8, 8, 8)), (180, (14, 13, 12)), (200, (22, 20, 17)), (255, (10, 9, 8))])
    chao_m = T.cinza()
    ImageDraw.Draw(chao_m).polygon(T.p(crista(rnd, -6, 860, 300, 8, aspero=.5, picos=False) + [(860, 400), (-6, 400)]), fill=255)
    img = pintar_sobre(img, vale, chao_m)
    nev = T.ruido(40, rnd, oitavas=5, esticar=(6, 1))
    img = pintar_sobre(img, T.cor((96, 88, 72)), ImageChops.multiply(curva(nev, lambda v: max(0, v - .25)), T.faixa(312, 14, 170)))
    rocha = mapa_cor(T.ruido(14, rnd, oitavas=5), [(0, (7, 7, 7)), (140, (16, 15, 14)), (255, (34, 31, 27))])
    img = pintar_sobre(img, rocha, pen)
    borda = ImageChops.subtract(pen, ImageChops.offset(pen, 0, int(3 * T.k)))
    borda = ImageChops.multiply(borda.filter(ImageFilter.GaussianBlur(1.2 * T.k)), mult(T.brilho(330, 270, 360, 90, curva=.8), 1.3))
    img = ImageChops.screen(img, tingir(borda, (210, 160, 86)))

    capim = T.cinza()
    dcap = ImageDraw.Draw(capim)
    for x, y in topo[::2]:
        for _ in range(3):
            h = rnd.uniform(2, 7)
            dcap.line(T.p([(x + rnd.uniform(-1, 1), y + 1), (x + rnd.uniform(-2.5, 2.5), y - h)]), fill=255, width=max(1, int(.5 * T.k)))
    img = pintar_sobre(img, T.cor((10, 9, 8)), capim)
    img = ImageChops.screen(img, tingir(ImageChops.subtract(capim, ImageChops.offset(capim, int(-.6 * T.k), int(.5 * T.k))), (120, 92, 50)))

    # ------------------------------------------------ o Maculado, de costas, olhando para a árvore
    FX, FY, E = 248, 288, 1.0
    corpo = [(-1, -76), (3, -75.5), (6, -73), (7.2, -68), (6.8, -63), (9, -60), (12, -57.5), (14, -54), (14.6, -48),
             (15, -40), (16, -31), (16.5, -27), (14.2, -26.5), (12.6, -31), (11.5, -38), (10.5, -30), (9.6, -20),
             (9, -14), (8.2, -7), (8.8, -1.5), (10, 0), (4.2, 0), (3.6, -8), (2, -13), (.5, -14), (-1.5, -13),
             (-3.2, -8), (-3.6, 0), (-9.5, 0), (-8.2, -2), (-7.6, -9), (-9, -9.5), (-12.5, -5.5), (-15, -10.5),
             (-18.5, -6), (-21, -12), (-25.5, -9), (-27, -15), (-31, -13.5), (-30.5, -19), (-27, -27), (-22.5, -37),
             (-17.5, -47), (-13, -54), (-9.5, -58.5), (-7.5, -63), (-7.2, -68), (-5.5, -72.5), (-3.5, -75)]
    fig = T.cinza()
    df = ImageDraw.Draw(fig)
    df.polygon(T.p([(FX + x * E, FY + y * E) for x, y in corpo]), fill=255)
    df.line(T.p([(FX + 13.4, FY - 33), (FX + 27, FY - 2)]), fill=255, width=int(1.7 * T.k))     # lâmina
    df.line(T.p([(FX + 12.2, FY - 27.5), (FX + 18.6, FY - 30.5)]), fill=255, width=int(1.6 * T.k))  # guarda
    img = pintar_sobre(img, T.cor((9, 8, 7)), fig)
    contorno = ImageChops.subtract(fig, ImageChops.offset(fig, int(-1.3 * T.k), int(.9 * T.k)))
    img = ImageChops.screen(img, tingir(contorno.filter(ImageFilter.GaussianBlur(.5 * T.k)), (236, 186, 104)))
    fio = T.cinza()
    ImageDraw.Draw(fio).line(T.p([(FX + 14.2, FY - 30), (FX + 26.6, FY - 3)]), fill=200, width=max(1, int(.5 * T.k)))
    img = ImageChops.screen(img, tingir(fio, (255, 236, 190)))

    # sítio de graça
    GX, GY = 296, 287
    graca = ImageChops.lighter(T.brilho(GX, GY - 4, 34, 18, curva=2.2, forca=170), T.brilho(GX, GY - 6, 6, 9, curva=1.2))
    chama = T.cinza()
    ImageDraw.Draw(chama).polygon(T.p([(GX, GY - 20), (GX + 2.4, GY - 9), (GX + 1.6, GY - 2), (GX - 1.6, GY - 2), (GX - 2.4, GY - 9)]), fill=255)
    graca = ImageChops.lighter(graca, chama.filter(ImageFilter.GaussianBlur(.8 * T.k)))
    img = ImageChops.screen(img, mapa_cor(graca, [(0, (0, 0, 0)), (80, (120, 78, 20)), (180, (240, 190, 90)), (255, (255, 248, 220))]))

    # acabamento: escurece a base para o texto, vinheta e granulado
    base = T.vertical([(0, (255,) * 3), (190, (255,) * 3), (232, (120,) * 3), (255, (60,) * 3)]).convert("L")
    vin = T.brilho(427, 170, 560, 300, curva=.7, forca=150).point(lambda v: v + 105)
    img = ImageChops.multiply(img, Image.merge("RGB", [ImageChops.multiply(base, vin)] * 3))
    img = T.final(img)
    grao = Image.effect_noise(img.size, 5)
    img = ImageChops.add(img, Image.merge("RGB", [grao] * 3), scale=1, offset=-128)
    img.save(os.path.join(PASTA, "capa.jpg"), quality=84, optimize=True, progressive=True)


# ================================================================ MAPA
def mapa():
    """Mapa em relevo (pergaminho escuro) e a névoa que cobre o que ainda não foi explorado."""
    rnd = random.Random(1999)
    T = Tela(798, 214, 4)
    alt = T.ruido(120, rnd, oitavas=7)
    queda = T.brilho(399, 112, 470, 150, curva=.55)
    alt = ImageChops.multiply(alt, curva(queda, lambda v: min(1, v * 1.15)))
    alt = alt.filter(ImageFilter.GaussianBlur(.8 * T.k))
    NIVEL = 92
    terra = alt.point(lambda v: 255 if v > NIVEL else 0)

    cor_terra = mapa_cor(alt, [(0, (60, 66, 58)), (NIVEL, (86, 88, 66)), (120, (112, 108, 80)), (160, (132, 122, 92)),
                               (200, (150, 138, 106)), (255, (190, 180, 150))])
    relevo = Image.blend(alt, T.ruido(16, rnd, oitavas=4), .22).filter(ImageFilter.GaussianBlur(.6 * T.k))
    sombra = ImageChops.subtract(relevo, ImageChops.offset(relevo, int(1.5 * T.k), int(1.5 * T.k)), scale=1, offset=128)
    sombra = curva(sombra, lambda v: .5 + (v - .5) * 9)
    luz = Image.merge("RGB", [sombra.point(lambda v: min(255, int(105 + v * .75)))] * 3)
    cor_terra = ImageChops.multiply(cor_terra, luz)
    cor_terra = ImageChops.add(cor_terra, cor_terra.point(lambda v: v // 6))

    floresta = curva(T.ruido(18, rnd, oitavas=4), lambda v: max(0, v - .58) * 3)
    floresta = ImageChops.multiply(floresta, alt.point(lambda v: 255 if NIVEL + 6 < v < 150 else 0))
    pontos = T.ruido(2.2, rnd, oitavas=2).point(lambda v: 255 if v > 150 else 90)
    cor_terra = pintar_sobre(cor_terra, ImageChops.multiply(T.cor((62, 72, 48)), Image.merge("RGB", [pontos] * 3)), mult(floresta, .8))

    mar = mapa_cor(alt, [(0, (24, 32, 34)), (NIVEL, (46, 60, 60))])
    raso = curva(terra.filter(ImageFilter.GaussianBlur(5 * T.k)), lambda v: min(1, v * 1.8))
    mar = pintar_sobre(mar, T.cor((70, 88, 84)), mult(raso, .55))
    img = Image.composite(cor_terra, mar, terra)
    costa = terra.filter(ImageFilter.FIND_EDGES).filter(ImageFilter.MaxFilter(3))
    img = pintar_sobre(img, T.cor((28, 30, 26)), mult(costa, .8))

    d = ImageDraw.Draw(img)
    for _ in range(5):                                     # rios descendo para o mar
        x, y = rnd.uniform(200, 600), rnd.uniform(60, 150)
        pts = [(x, y)]
        ang = rnd.uniform(0, 6.3)
        for _ in range(60):
            ang += rnd.uniform(-.5, .5)
            x, y = x + 4 * math.cos(ang), y + 4 * math.sin(ang)
            if not (0 < x < 798 and 0 < y < 214) or terra.getpixel((int(x * T.k), int(y * T.k))) == 0:
                break
            pts.append((x, y))
        if len(pts) > 6:
            d.line(T.p(pts), fill=(58, 76, 76), width=int(1.1 * T.k))
    ruinas = [(rnd.uniform(60, 740), rnd.uniform(30, 190)) for _ in range(40)]
    ruinas = [(x, y) for x, y in ruinas if terra.getpixel((int(x * T.k), int(y * T.k)))][:12]
    for (x0, y0), (x1, y1) in zip(ruinas, ruinas[1:]):
        if math.dist((x0, y0), (x1, y1)) < 150:
            mid = ((x0 + x1) / 2 + rnd.uniform(-20, 20), (y0 + y1) / 2 + rnd.uniform(-15, 15))
            pts = bezier((x0, y0), mid, (x1, y1), 30)
            for a, b in zip(pts[::2], pts[1::2]):
                d.line(T.p([a, b]), fill=(150, 132, 96), width=int(.6 * T.k))
    for x, y in ruinas:
        d.rectangle(T.p([(x - 1.6, y - 1.6), (x + 1.6, y + 1.6)]), outline=(40, 36, 28), fill=(170, 150, 108), width=int(.5 * T.k))

    papel = T.ruido(30, rnd, oitavas=6).point(lambda v: int(205 + v * .2))
    img = ImageChops.multiply(img, Image.merge("RGB", [papel] * 3))
    vin = T.brilho(399, 107, 470, 160, curva=.9, forca=110).point(lambda v: v + 145)
    img = ImageChops.multiply(img, Image.merge("RGB", [vin] * 3))
    T.final(img).save(os.path.join(PASTA, "mapa.jpg"), quality=86, optimize=True, progressive=True)

    # névoa: mais larga que o mapa, para poder derivar devagar
    Tn = Tela(500, 130, 1)            # metade da resolução: a névoa é macia e o navegador amplia
    rn = random.Random(77)
    n1 = Tn.ruido(45, rn, oitavas=5, esticar=(2.5, 1))
    n2 = Tn.ruido(15, rn, oitavas=4)
    dens = Image.blend(n1, n2, .3)
    alfa = dens.point(lambda v: int(118 + v * .42))
    cor = mapa_cor(dens, [(0, (16, 16, 15)), (150, (34, 33, 30)), (220, (64, 61, 55)), (255, (92, 88, 78))])
    nevoa = cor.convert("RGBA")
    nevoa.putalpha(alfa)
    nevoa.save(os.path.join(PASTA, "nevoa.png"), optimize=True)


# ================================================================ CHÃO (mensagem)
def chao():
    rnd = random.Random(404)
    T = Tela(560, 110, 2)
    pedra = mapa_cor(T.ruido(22, rnd, oitavas=6), [(0, (10, 10, 10)), (130, (24, 23, 21)), (255, (46, 43, 38))])
    rachas = T.ruido(10, rnd, oitavas=3).filter(ImageFilter.FIND_EDGES).point(lambda v: 255 if v > 22 else 0)
    pedra = pintar_sobre(pedra, T.cor((8, 8, 8)), mult(rachas.filter(ImageFilter.GaussianBlur(.6 * T.k)), .5))
    luz = T.brilho(280, 55, 300, 70, curva=1.2, forca=190)
    pedra = ImageChops.screen(pedra, tingir(luz, (140, 84, 30)))
    borda = ImageChops.invert(T.brilho(280, 55, 330, 90, curva=.5, forca=255))
    pedra = ImageChops.multiply(pedra, Image.merge("RGB", [ImageChops.invert(borda)] * 3))
    T.final(pedra).save(os.path.join(PASTA, "chao.jpg"), quality=84, optimize=True, progressive=True)


if __name__ == "__main__":
    os.makedirs(PASTA, exist_ok=True)
    capa()
    mapa()
    chao()
    for f in sorted(os.listdir(PASTA)):
        print(f, os.path.getsize(os.path.join(PASTA, f)) // 1024, "KB")
