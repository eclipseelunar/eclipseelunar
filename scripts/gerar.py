"""Gera os SVGs animados do perfil (tema inspirado em Elden Ring) com dados ao vivo do GitHub.

Uso: GITHUB_TOKEN=... python scripts/gerar.py assets

Roda todo dia pelo GitHub Actions (.github/workflows/perfil.yml): consulta a API GraphQL,
agrega commits, repositórios e linguagens e redesenha as imagens. Sem token, o script para
com erro e as imagens anteriores continuam no ar.

A arte é original, feita em SVG à mão (fan art): nenhuma imagem, logo ou fonte do jogo é usada.
"""
import json
import math
import os
import random
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from xml.sax.saxutils import escape

LOGIN = os.environ.get("GITHUB_REPOSITORY_OWNER", "eclipseelunar")
BRT = timezone(timedelta(hours=-3))

SERIF = "font-family=\"'Cinzel', 'Trajan Pro', Georgia, 'Times New Roman', serif\""
SANS = "font-family=\"system-ui, -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif\""
MONO = "font-family=\"ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace\""
OURO, OURO_CLARO, OURO2, BRONZE = "#e8c66a", "#fff1bf", "#a8842c", "#5e4a1e"
PERGAMINHO, AREIA, NEVOA, NOITE, PEDRA = "#ece3cc", "#b9ad8f", "#9aa595", "#0b0a0c", "#17150f"
PALETA_LING = ["#e8c66a", "#9aa595", "#c98b3a", "#ece3cc"]
REDUZ = "@media (prefers-reduced-motion: reduce) { * { animation: none !important; } }"
DEFS_OURO = f"""<linearGradient id="ouro" x1="0" x2="0" y1="0" y2="1">
<stop offset="0" stop-color="{OURO_CLARO}"/><stop offset=".45" stop-color="{OURO}"/><stop offset="1" stop-color="{OURO2}"/></linearGradient>
<linearGradient id="brilhoMove" x1="0" x2="1">
<stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".55"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>"""

# título do chefe, repositório, descrição, tecnologias, runas obtidas
CHEFES = [
    ("O Tesoureiro Duplicado", "accounts-payable-sql",
     "conciliação bancária, aging e pagamento duplicado em SQL · 9 consultas testadas",
     "SQL · SQLite · window functions · Python", "+SQL  +finanças  +testes"),
    ("O Devorador da Moeda", "brazil-inflation-analysis",
     "IPCA x meta, juro real e repasse do dólar · Banco Central, atualizado todo mês",
     "Python · pandas · matplotlib · API BCB", "+séries temporais  +API"),
    ("O Senhor do Diploma", "brazil-labor-market",
     "vantagem do diploma por estado e desemprego desde 2012 · PNAD Contínua",
     "Python · pandas · matplotlib · API IBGE", "+pandas  +dados públicos"),
    ("O Cartógrafo das Três Fontes", "geo-raster-pipeline",
     "IBGE + NASA + AWS numa só grade de coordenadas · reprojeção com NumPy",
     "Python · NumPy · Pillow · pytest", "+ETL  +geodados  +testes"),
    ("O Guardião da Fortaleza", "server-authoritative-backend",
     "schema versionado, migração sem perda, contador idempotente e rate limiting",
     "Luau · Rojo · StyLua · selene", "+consistência  +estatística"),
    ("O Ferreiro das Cenas", "procedural-render-pipeline",
     "roteiro JSON vira cena 3D por código · cache por hash · fala alinhada",
     "Python · Blender API · Whisper · ffmpeg", "+automação  +cache"),
]
RUNAS = [("1M", "1 milhão", "de sorteios testados"), ("9", "9 consultas", "SQL com testes"),
         ("27", "27 UFs", "analisadas (IBGE)"), ("III", "3 fontes", "públicas unidas"),
         ("0", "0 avisos", "no lint")]
EQUIPAMENTO = [("Arma", "Python · pandas"), ("Escudo", "SQL · NoSQL"), ("Catalisador", "Power BI · Excel"),
               ("Talismã", "Git · Docker"), ("Cinzas", "Scrum · Kanban")]


def romano(n):
    tabela = [(10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    out = ""
    for v, s in tabela:
        while n >= v:
            out, n = out + s, n - v
    return out


# ------------------------------------------------------------------ dados
CONSULTA = """query($login: String!) { user(login: $login) {
  contributionsCollection { contributionCalendar { totalContributions
    weeks { contributionDays { date contributionCount weekday } } } }
  repositories(first: 50, ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false,
               orderBy: {field: PUSHED_AT, direction: DESC}) {
    totalCount
    nodes { name pushedAt
      defaultBranchRef { target { ... on Commit { history { totalCount } } } }
      languages(first: 10, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name } } } } } } }"""


def buscar_dados():
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        sys.exit("sem GITHUB_TOKEN: as imagens não foram atualizadas")
    corpo = json.dumps({"query": CONSULTA, "variables": {"login": LOGIN}}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", data=corpo, headers={
        "Authorization": f"bearer {token}", "User-Agent": "perfil-maculado-dos-dados"})
    with urllib.request.urlopen(req, timeout=30) as r:
        resp = json.load(r)
    if "errors" in resp:
        sys.exit(f"erro da API: {resp['errors']}")
    return resp["data"]["user"]


def resumir(u, agora):
    repos = [r for r in u["repositories"]["nodes"] if r["name"] != LOGIN]   # o próprio perfil não conta
    por_repo, linguas = {}, {}
    for r in repos:
        ref = r["defaultBranchRef"]
        commits = ref["target"]["history"]["totalCount"] if ref else 0
        pushed = datetime.fromisoformat(r["pushedAt"].replace("Z", "+00:00")).astimezone(BRT)
        por_repo[r["name"]] = {"commits": commits, "pushed": pushed}
        for e in r["languages"]["edges"]:
            linguas[e["node"]["name"]] = linguas.get(e["node"]["name"], 0) + e["size"]
    total = sum(linguas.values()) or 1
    ordem = sorted(linguas.items(), key=lambda kv: -kv[1])
    top = [(n, s / total) for n, s in ordem[:4]]
    resto = 1 - sum(p for _, p in top)
    if resto > 0.005:
        top.append(("Outras", resto))
    cal = u["contributionsCollection"]["contributionCalendar"]
    calendario = [[(datetime.fromisoformat(dd["date"]).date(), dd["contributionCount"], dd["weekday"])
                   for dd in w["contributionDays"]] for w in cal["weeks"]]
    ultimo = repos[0] if repos else None
    dias = (agora.date() - por_repo[ultimo["name"]]["pushed"].date()).days if ultimo else 0
    return {
        "contribuicoes": u["contributionsCollection"]["contributionCalendar"]["totalContributions"],
        "repos": u["repositories"]["totalCount"],
        "por_repo": por_repo,
        "linguas": top,
        "ultimo_repo": ultimo["name"] if ultimo else "—",
        "dias": dias,
        "agora": agora,
        "calendario": [s for s in calendario if s],
    }


def ha_dias(n):
    return "hoje" if n == 0 else ("ontem" if n == 1 else f"há {n} dias")


# ------------------------------------------------------------ utilidades SVG
def salvar(pasta, nome, txt):
    with open(os.path.join(pasta, nome), "w", encoding="utf-8", newline="\n") as f:
        f.write(txt)


def arvore(rnd):
    """A Árvore Dourada: uma copa enorme feita de tufos de luz, com galhos que sobem e caem nas pontas."""
    cx, topo = 427, 172
    tufos = [f'<ellipse cx="{cx}" cy="92" rx="150" ry="62" fill="url(#tufo)"/>']
    for i in range(18):
        ang = math.radians(182 + i / 17 * 176)
        ex = cx + 230 * math.cos(ang) * rnd.uniform(.72, 1.0)
        ey = 122 + 100 * math.sin(ang) * rnd.uniform(.65, 1.0)
        tufos.append(f'<ellipse cx="{ex:.0f}" cy="{ey:.0f}" rx="{rnd.uniform(52, 84):.0f}" ry="{rnd.uniform(26, 42):.0f}" fill="url(#tufo)"/>')
    galhos = []
    for i in range(44):
        ang = math.radians(194 + i / 43 * 152)
        px = cx + rnd.uniform(130, 245) * math.cos(ang)
        py = 122 + rnd.uniform(65, 118) * math.sin(ang)
        ex, ey = px + (px - cx) * .16, py + rnd.uniform(22, 62)          # a ponta cai, como um salgueiro
        c1x, c1y = cx + (px - cx) * .2, topo - rnd.uniform(25, 70)
        galhos.append(f'<path d="M{cx + rnd.uniform(-7, 7):.0f} {topo + 6} C{c1x:.0f} {c1y:.0f} {px:.0f} {py - rnd.uniform(4, 18):.0f} {ex:.0f} {ey:.0f}" '
                      f'stroke="url(#galho)" stroke-width="{rnd.uniform(.6, 2):.1f}" fill="none" '
                      f'opacity="{rnd.uniform(.35, .85):.2f}"/>')
    galhos = tufos + galhos
    tronco = (f'<path d="M409 318 C415 280 404 230 417 {topo} L437 {topo} C450 230 439 280 445 318Z" fill="url(#tronco)"/>'
              f'<path d="M418 312 C424 270 414 220 425 {topo + 4}" stroke="{OURO_CLARO}" stroke-opacity=".35" fill="none"/>'
              f'<path d="M436 312 C430 268 442 222 431 {topo + 4}" stroke="{OURO_CLARO}" stroke-opacity=".25" fill="none"/>')
    folhas = "".join(
        f'<circle class="folha" cx="{rnd.uniform(200, 654):.0f}" cy="{rnd.uniform(20, 150):.0f}" r="{rnd.choice([1, 1.3, 1.7])}" '
        f'fill="{OURO_CLARO}" style="animation-delay:{rnd.uniform(0, 9):.1f}s; animation-duration:{rnd.uniform(7, 12):.1f}s"/>'
        for _ in range(34))
    return "".join(galhos) + tronco + folhas


def ruinas():
    """Silhuetas de um castelo à esquerda e de uma ponte quebrada à direita."""
    castelo = ("M0 318 V236 H14 V226 H22 V236 H30 V226 H38 V236 H46 V250 H70 V196 H78 V186 H86 V196 H94 V186 H102 V196 H110 V250"
               " H132 V270 C140 258 152 258 160 270 V318Z")
    torre = "M150 318 V214 L162 198 L174 214 V318Z"
    ponte = ("M640 318 V282 C652 262 676 262 688 282 V318 H700 V276 C712 256 736 256 748 276 V318 H760 V284"
             " L772 272 L778 290 L790 270 V318Z M800 318 V262 H812 V252 H820 V262 H832 V240 H842 V262 H854 V318Z")
    return (f'<path d="{castelo}" fill="#100f0d"/><path d="{torre}" fill="#100f0d"/>'
            f'<path d="{ponte}" fill="#100f0d"/>')


def graca(x, y, rnd):
    """Sítio de Graça: uma chama dourada no chão, com faíscas subindo."""
    faiscas = "".join(
        f'<circle class="faisca" cx="{x + rnd.uniform(-10, 10):.1f}" cy="{y - 8}" r="{rnd.choice([.9, 1.2, 1.5])}" '
        f'fill="{OURO_CLARO}" style="animation-delay:{rnd.uniform(0, 3):.1f}s; animation-duration:{rnd.uniform(2.2, 3.6):.1f}s"/>'
        for _ in range(14))
    raios = "".join(
        f'<line x1="{x}" y1="{y - 12}" x2="{x + 30 * math.cos(math.radians(a)):.1f}" y2="{y - 12 + 30 * math.sin(math.radians(a)):.1f}" '
        f'stroke="{OURO}" stroke-opacity=".35" stroke-width="1"/>'
        for a in range(200, 345, 18))
    return (f'<ellipse cx="{x}" cy="{y}" rx="80" ry="20" fill="url(#luzGraca)"/>'
            f'<g class="halo">{raios}</g>'
            f'<g class="chama"><path d="M{x} {y} C{x - 6} {y - 9} {x - 4} {y - 20} {x} {y - 30} C{x + 4} {y - 20} {x + 6} {y - 9} {x} {y}Z" fill="{OURO}"/>'
            f'<path d="M{x} {y} C{x - 3} {y - 6} {x - 2} {y - 13} {x} {y - 19} C{x + 2} {y - 13} {x + 3} {y - 6} {x} {y}Z" fill="{OURO_CLARO}"/></g>'
            f'{faiscas}')


def maculado(x, y):
    """O Maculado: silhueta encapuzada, com capa ao vento e espada, contornada pela luz da graça."""
    contorno = f'stroke="{OURO2}" stroke-width=".7" stroke-opacity=".8"'
    return (f'<g transform="translate({x} {y}) scale(1.25)">'
            f'<g class="capa"><path d="M-5 -45 C-13 -32 -22 -14 -30 -1 L-14 -4 L-20 1 L3 0 C1 -14 1 -30 4 -45Z" fill="#0d0c0a" {contorno}/></g>'
            f'<path d="M-7 -46 L7 -46 L9 -22 L5 0 L1 0 L0 -18 L-1 0 L-5 0 L-9 -22Z" fill="{PEDRA}" {contorno}/>'
            f'<path d="M-7 -45 C-9 -60 9 -60 7 -45 L4 -42 L-4 -42Z" fill="{PEDRA}" {contorno}/>'
            f'<line x1="8" y1="-31" x2="23" y2="-3" stroke="#d7dbde" stroke-width="1.7"/>'
            f'<line x1="6" y1="-34" x2="12" y2="-27" stroke="{OURO}" stroke-width="2.2"/>'
            '</g>')


# ===================================================================== CAPA
def capa(d):
    W, H = 854, 384
    rnd = random.Random(11)
    estrelas = "".join(
        f'<circle class="est" cx="{rnd.uniform(10, W - 10):.0f}" cy="{rnd.uniform(8, 120):.0f}" '
        f'r="{rnd.choice([.5, .8, 1])}" fill="#fff" style="animation-delay:{rnd.uniform(0, 4):.1f}s"/>'
        for _ in range(50))
    nevoa = "".join(
        f'<g class="nevoa" style="animation-delay:{atraso}s"><g transform="translate(0 {y}) scale({s})">'
        f'<ellipse cx="0" cy="0" rx="120" ry="12" fill="{NEVOA}" opacity=".16"/>'
        f'<ellipse cx="60" cy="-6" rx="80" ry="10" fill="{NEVOA}" opacity=".12"/></g></g>'
        for y, s, atraso in [(276, 1.2, -10), (296, 1.5, -48), (258, .9, -80)])
    nome = "RICHARD CARLO MISSI"
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Richard Carlo Missi, Maculado dos Dados: Análise de Dados, Engenharia de Dados e BI">
<title>Richard Carlo Missi · Maculado dos Dados</title>
<defs>{DEFS_OURO}
<linearGradient id="ceu" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#07080b"/><stop offset=".42" stop-color="#1a1b19"/><stop offset=".74" stop-color="#4b3d1c"/><stop offset=".83" stop-color="#7a5f24"/><stop offset="1" stop-color="#0c0b09"/></linearGradient>
<radialGradient id="copa" cx=".5" cy=".55"><stop offset="0" stop-color="{OURO_CLARO}" stop-opacity=".75"/><stop offset=".35" stop-color="{OURO}" stop-opacity=".35"/><stop offset="1" stop-color="{OURO}" stop-opacity="0"/></radialGradient>
<linearGradient id="galho" x1="0" x2="0" y1="1" y2="0"><stop offset="0" stop-color="{OURO}"/><stop offset="1" stop-color="{OURO_CLARO}"/></linearGradient>
<linearGradient id="tronco" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="{OURO_CLARO}" stop-opacity=".95"/><stop offset=".6" stop-color="{OURO}" stop-opacity=".55"/><stop offset="1" stop-color="{OURO2}" stop-opacity=".25"/></linearGradient>
<radialGradient id="tufo" cx=".5" cy=".5"><stop offset="0" stop-color="{OURO}" stop-opacity=".42"/><stop offset=".6" stop-color="{OURO}" stop-opacity=".16"/><stop offset="1" stop-color="{OURO}" stop-opacity="0"/></radialGradient>
<radialGradient id="luzGraca" cx=".5" cy=".5"><stop offset="0" stop-color="{OURO}" stop-opacity=".55"/><stop offset="1" stop-color="{OURO}" stop-opacity="0"/></radialGradient>
<linearGradient id="chao" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#2a2313"/><stop offset=".35" stop-color="#151209"/><stop offset="1" stop-color="#0a0907"/></linearGradient>
<clipPath id="txt"><text x="427" y="300" text-anchor="middle" font-size="40" font-weight="700" letter-spacing="6" {SERIF}>{nome}</text></clipPath>
<clipPath id="moldura"><rect width="{W}" height="{H}" rx="14"/></clipPath>
<style>
.est {{ animation: pisca 3s ease-in-out infinite alternate; }}
.pulsa {{ animation: pulsa 5s ease-in-out infinite alternate; }}
.folha {{ animation: cai 9s linear infinite; }}
.nevoa {{ animation: vento 110s linear infinite; }}
.halo {{ animation: pulso 2.4s ease-in-out infinite alternate; }}
.chama {{ transform-box: fill-box; transform-origin: bottom; animation: fogo .4s ease-in-out infinite alternate; }}
.faisca {{ animation: sobe 3s ease-out infinite; }}
.capa {{ transform-box: fill-box; transform-origin: right top; animation: tremula 1.1s ease-in-out infinite alternate; }}
.varre {{ animation: varre 5s ease-in-out infinite; }}
@keyframes pisca {{ from {{ opacity: .1; }} to {{ opacity: .7; }} }}
@keyframes pulsa {{ from {{ opacity: .65; }} to {{ opacity: 1; }} }}
@keyframes cai {{ 0% {{ transform: translate(0, 0); opacity: 0; }} 15% {{ opacity: .9; }} 100% {{ transform: translate(-40px, 170px); opacity: 0; }} }}
@keyframes vento {{ from {{ transform: translateX(-260px); }} to {{ transform: translateX(1100px); }} }}
@keyframes pulso {{ from {{ opacity: .35; }} to {{ opacity: .95; }} }}
@keyframes fogo {{ from {{ transform: scale(1, 1); }} to {{ transform: scale(.85, 1.14); }} }}
@keyframes sobe {{ 0% {{ transform: translateY(0); opacity: 0; }} 25% {{ opacity: 1; }} 100% {{ transform: translateY(-46px); opacity: 0; }} }}
@keyframes tremula {{ from {{ transform: skewX(0deg); }} to {{ transform: skewX(-9deg) scaleX(1.06); }} }}
@keyframes varre {{ 0% {{ transform: translateX(-500px); }} 60%, 100% {{ transform: translateX(900px); }} }}
text {{ font-variant-numeric: lining-nums; }}
{REDUZ}
</style></defs>
<g clip-path="url(#moldura)">
<rect width="{W}" height="{H}" fill="url(#ceu)"/>
{estrelas}
<g class="pulsa"><ellipse cx="427" cy="120" rx="300" ry="150" fill="url(#copa)"/></g>
{arvore(rnd)}
<path d="M0 318 L0 270 L50 254 L110 266 L170 242 L240 262 L300 248 L360 266 L400 256 L460 268 L520 246 L590 262 L650 240 L720 258 L790 244 L854 262 L854 318Z" fill="#22211b" opacity=".92"/>
{nevoa}
{ruinas()}
<rect x="190" y="150" width="474" height="94" rx="6" fill="{NOITE}" fill-opacity=".74" stroke="{OURO2}" stroke-opacity=".55"/>
<text x="427" y="182" text-anchor="middle" font-size="13" letter-spacing="5" fill="{OURO}" {SERIF}>— MACULADO DOS DADOS —</text>
<text x="427" y="212" text-anchor="middle" font-size="17" fill="{PERGAMINHO}" {SANS}>Análise de Dados · Engenharia de Dados · BI</text>
<text x="427" y="234" text-anchor="middle" font-size="12" fill="{AREIA}" {SANS}>Ciência da Computação · UNIFESP · semestre VIII de XII</text>
<text x="427" y="300" text-anchor="middle" font-size="40" font-weight="700" letter-spacing="6" fill="url(#ouro)" stroke="#4a3a12" stroke-width=".6" {SERIF}>{nome}</text>
<g clip-path="url(#txt)"><rect class="varre" x="0" y="262" width="160" height="50" fill="url(#brilhoMove)"/></g>
<rect x="0" y="318" width="{W}" height="{H - 318}" fill="url(#chao)"/>
<line x1="0" x2="{W}" y1="318.5" y2="318.5" stroke="{OURO}" stroke-opacity=".45"/>
{graca(178, 370, rnd)}
{maculado(118, 372)}
</g>
<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="14" fill="none" stroke="{OURO2}" stroke-opacity=".5"/>
</svg>
'''


# ================================================================== DIÁRIO
def diario(d):
    CW, TOTAL = 8.43, 24.0
    rotulo = "#a9b8a4"
    linhas = [
        [("> ", OURO), ("origem ", rotulo), ("UNIFESP · Ciência da Computação + BCT", PERGAMINHO)],
        [("> ", OURO), ("classe ", rotulo), ("Analista de Dados & BI · nível VIII", PERGAMINHO)],
        [("> ", OURO), ("armas ", rotulo), ("Python · SQL · Power BI · pandas · NumPy", PERGAMINHO)],
        [("> ", OURO), ("runas ", rotulo), (f"{d['contribuicoes']} contribuições no último ano · {d['repos']} repositórios", PERGAMINHO)],
        [("> ", OURO), ("último sítio ", rotulo), (f"{d['ultimo_repo']} · {ha_dias(d['dias'])}", PERGAMINHO)],
        [("> ", OURO), ("próxima jornada ", rotulo), ("estágio em Dados", OURO)],
    ]

    def pct(t):
        return f"{t / TOTAL * 100:.2f}%"

    css, corpo = [], []
    y, t = 74, 0.8
    for i, partes in enumerate(linhas):
        n = sum(len(p) for p, _ in partes)
        dur = n * 0.045
        css.append(f"@keyframes d{i} {{ 0%, {pct(t)} {{ width: 0; animation-timing-function: steps({n}, end); }} "
                   f"{pct(t + dur)}, 94% {{ width: {n * CW + 6:.0f}px; }} 100% {{ width: 0; }} }}")
        corpo.append(f'<clipPath id="c{i}"><rect x="28" y="{y - 16}" height="22" width="0" '
                     f'style="animation: d{i} {TOTAL}s linear infinite"/></clipPath>')
        spans = "".join(f'<tspan fill="{c}">{escape(p)}</tspan>' for p, c in partes)
        corpo.append(f'<text x="28" y="{y}" clip-path="url(#c{i})" xml:space="preserve">{spans}</text>')
        y += 30
        t += dur + 0.45
    n_ult = sum(len(p) for p, _ in linhas[-1])
    css.append(f"@keyframes fim {{ 0%, {pct(t - .4)} {{ opacity: 0; }} {pct(t - .3)}, 94% {{ opacity: 1; }} 100% {{ opacity: 0; }} }}")
    corpo.append(f'<g style="animation: fim {TOTAL}s linear infinite"><rect class="cur" x="{28 + n_ult * CW + 4:.0f}" '
                 f'y="{y - 30 - 13}" width="9" height="16" fill="{OURO}"/></g>')
    H = y + 6
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="854" height="{H}" viewBox="0 0 854 {H}" {MONO} font-size="14" role="img" aria-label="Sítio de graça: origem UNIFESP, classe Analista de Dados e BI, {d['contribuicoes']} contribuições no último ano, próxima jornada estágio em Dados">
<title>Sítio de graça</title>
<defs><radialGradient id="g" cx=".5" cy=".5"><stop offset="0" stop-color="{OURO}" stop-opacity=".9"/><stop offset="1" stop-color="{OURO}" stop-opacity="0"/></radialGradient></defs>
<style>{chr(10).join(css)}
.cur {{ animation: pisca 1s steps(1) infinite; }}
.brasa {{ animation: brasa 1.6s ease-in-out infinite alternate; }}
@keyframes pisca {{ 50% {{ opacity: 0; }} }}
@keyframes brasa {{ from {{ opacity: .45; }} to {{ opacity: 1; }} }}
@media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; }} clipPath rect {{ width: 900px; }} }}</style>
<rect x="1" y="1" width="852" height="{H - 2}" rx="12" fill="#0e0d0b" stroke="{OURO2}" stroke-opacity=".7"/>
<path d="M1 36 V13 Q1 1 13 1 H841 Q853 1 853 13 V36Z" fill="#1a1710"/>
<line x1="1" x2="853" y1="36" y2="36" stroke="{OURO2}" stroke-opacity=".5"/>
<g class="brasa"><circle cx="26" cy="18" r="9" fill="url(#g)"/><path d="M26 25 C22 21 23 15 26 10 C29 15 30 21 26 25Z" fill="{OURO}"/></g>
<text x="427" y="23" text-anchor="middle" fill="{AREIA}" font-size="12" letter-spacing="3" {SERIF}>SÍTIO DE GRAÇA · DESCANSAR</text>
{chr(10).join(corpo)}
</svg>
'''


# =================================================================== FICHA
ICONES = {
    "Arma": '<path d="M0 -11 L3 4 L0 7 L-3 4Z" fill="#dfe3e6"/><rect x="-6" y="5" width="12" height="2.5" fill="{o}"/><rect x="-1.2" y="7" width="2.4" height="5" fill="#6b4f22"/>',
    "Escudo": '<path d="M-8 -9 H8 V0 C8 6 4 9 0 11 C-4 9 -8 6 -8 0Z" fill="#2a261c" stroke="{o}" stroke-width="1.5"/><path d="M0 -6 V7 M-5 0 H5" stroke="{o}"/>',
    "Catalisador": '<line x1="-7" y1="10" x2="5" y2="-6" stroke="#8a6a35" stroke-width="2"/><circle cx="6" cy="-8" r="4" fill="#bfe3ff" stroke="{o}"/>',
    "Talismã": '<circle r="8" fill="none" stroke="{o}" stroke-width="1.6"/><circle r="4" fill="{o}" fill-opacity=".35" stroke="{o}"/><path d="M0 -8 V8" stroke="{o}"/>',
    "Cinzas": '<path d="M0 10 C-7 5 -5 -3 0 -10 C5 -3 7 5 0 10Z" fill="#c98b3a"/><path d="M0 9 C-3 6 -2 1 0 -3 C2 1 3 6 0 9Z" fill="{o}"/>',
}


def sigilo(r=58):
    """Emblema circular com a árvore no centro e marcas de runa em volta."""
    marcas = "".join(
        f'<line x1="{(r - 8) * math.cos(math.radians(a)):.1f}" y1="{(r - 8) * math.sin(math.radians(a)):.1f}" '
        f'x2="{(r - 3) * math.cos(math.radians(a)):.1f}" y2="{(r - 3) * math.sin(math.radians(a)):.1f}" stroke="{OURO}" stroke-width="{2 if a % 45 == 0 else 1}"/>'
        for a in range(0, 360, 15))
    galhos = "".join(
        f'<path d="M0 6 Q{18 * math.cos(math.radians(a)) * .4:.1f} -6 {26 * math.cos(math.radians(a)):.1f} {-8 + 24 * math.sin(math.radians(a)):.1f}" stroke="url(#ouro)" stroke-width="1.6" fill="none"/>'
        for a in range(200, 345, 18))
    return (f'<circle r="{r}" fill="#14120d" stroke="url(#ouro)" stroke-width="3"/>'
            f'<g class="gira">{marcas}</g>'
            f'<circle r="{r - 14}" fill="none" stroke="{OURO2}" stroke-opacity=".6"/>'
            f'<g class="halo"><circle cy="-6" r="26" fill="url(#brilho)"/></g>{galhos}'
            f'<path d="M-4 30 C-2 20 -3 12 -1 4 L1 4 C3 12 2 20 4 30Z" fill="url(#ouro)"/>')


def ficha(d):
    W, H = 854, 356
    xp = 8 / 12
    seg, leg, x = [], [], 548.0
    for i, (nome, p) in enumerate(d["linguas"]):
        w = 278 * p
        cor = PALETA_LING[i] if nome != "Outras" else "#5e5646"
        seg.append(f'<rect class="lang" style="animation-delay:{i * .25:.2f}s" x="{x:.1f}" y="200" width="{max(w, 1.5):.1f}" height="12" fill="{cor}"/>')
        x += w
        lx = 548 + (i % 3) * 96
        ly = 232 + (i // 3) * 18
        leg.append(f'<circle cx="{lx + 4}" cy="{ly - 4}" r="4" fill="{cor}"/>'
                   f'<text x="{lx + 12}" y="{ly}" fill="{AREIA}" font-size="11" {SANS}>{escape(nome)} {p * 100:.0f}%</text>')
    stats = [("Runas (contribuições no ano)", str(d["contribuicoes"])),
             ("Repositórios públicos", str(d["repos"])),
             ("Último sítio de graça", ha_dias(d["dias"]))]
    linhas_st = "".join(
        f'<text x="548" y="{108 + i * 24}" fill="{AREIA}" font-size="12.5" {SANS}>{rot}</text>'
        f'<text x="826" y="{108 + i * 24}" text-anchor="end" fill="{OURO}" font-size="14" font-weight="700" {SANS}>{val}</text>'
        f'<line x1="548" x2="826" y1="{115 + i * 24}" y2="{115 + i * 24}" stroke="#2e2a1e"/>'
        for i, (rot, val) in enumerate(stats))
    chips, css_chip = [], []
    for i, (nome, desc) in enumerate(EQUIPAMENTO):
        cx = 24 + i * 163
        ini, fim = i * 20, i * 20 + 16
        css_chip.append(f"@keyframes g{i} {{ 0%, {ini}% {{ opacity: 0; }} {ini + 3}%, {fim - 3}% {{ opacity: 1; }} {fim}%, 100% {{ opacity: 0; }} }}")
        ic = ICONES[nome].replace("{o}", OURO)
        chips.append(f'<rect x="{cx}" y="284" width="154" height="50" rx="7" fill="#15130e" stroke="#3a3220"/>'
                     f'<rect x="{cx}" y="284" width="154" height="50" rx="7" fill="{OURO}" fill-opacity=".08" stroke="{OURO}" '
                     f'stroke-width="1.5" style="animation: g{i} 10s linear infinite"/>'
                     f'<g transform="translate({cx + 20} 309)">{ic}</g>'
                     f'<text x="{cx + 38}" y="304" fill="{OURO}" font-size="13" font-weight="700" {SERIF}>{nome}</text>'
                     f'<text x="{cx + 38}" y="322" fill="#d6cdb4" font-size="11" {SANS}>{desc}</text>')
    atualizado = d["agora"].strftime("%d/%m/%Y")
    chefes = romano(len(CHEFES))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Status do Maculado: Analista de Dados e BI, nível VIII, {d['contribuicoes']} contribuições no último ano, {d['repos']} repositórios públicos">
<title>Status do Maculado</title>
<defs>{DEFS_OURO}
<linearGradient id="fundo" x1="0" x2="1" y1="0" y2="1"><stop offset="0" stop-color="#14120d"/><stop offset="1" stop-color="#211d14"/></linearGradient>
<linearGradient id="xp" x1="0" x2="1"><stop offset="0" stop-color="{BRONZE}"/><stop offset="1" stop-color="{OURO}"/></linearGradient>
<radialGradient id="brilho" cx=".5" cy=".5"><stop offset="0" stop-color="{OURO_CLARO}" stop-opacity=".8"/><stop offset="1" stop-color="{OURO}" stop-opacity="0"/></radialGradient>
<clipPath id="cxp"><rect x="190" y="200" width="320" height="18" rx="9"/></clipPath>
<clipPath id="clang"><rect x="548" y="200" width="278" height="12" rx="6"/></clipPath>
<style>
.barra {{ transform-box: fill-box; transform-origin: left; animation: enche 9s cubic-bezier(.2,.7,.2,1) infinite; }}
.lang {{ transform-box: fill-box; transform-origin: left; animation: enche 9s ease-out infinite; }}
.gira {{ animation: gira 30s linear infinite; transform-box: fill-box; transform-origin: center; }}
.halo {{ animation: pulso 2.6s ease-in-out infinite alternate; }}
.varre {{ animation: varre 3s ease-in-out infinite; }}
.vivo {{ animation: pulso 1.4s ease-in-out infinite alternate; }}
@keyframes enche {{ 0% {{ transform: scaleX(0); }} 22%, 88% {{ transform: scaleX(1); }} 100% {{ transform: scaleX(0); }} }}
@keyframes gira {{ to {{ transform: rotate(360deg); }} }}
@keyframes varre {{ 0% {{ transform: translateX(-120px); }} 60%, 100% {{ transform: translateX(400px); }} }}
@keyframes pulso {{ from {{ opacity: .3; }} to {{ opacity: 1; }} }}
{chr(10).join(css_chip)}
text {{ font-variant-numeric: lining-nums; }}
{REDUZ}
</style></defs>
<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="14" fill="url(#fundo)" stroke="{OURO2}" stroke-width="2"/>
<rect x="9" y="9" width="{W - 18}" height="{H - 18}" rx="10" fill="none" stroke="{OURO2}" stroke-opacity=".3"/>
<text x="28" y="44" fill="{OURO}" font-size="14" letter-spacing="4" {SERIF}>STATUS DO MACULADO</text>
<text x="826" y="44" text-anchor="end" fill="#8a7d5e" font-size="11" {SANS}>atualizado em {atualizado}</text>
<line x1="28" x2="826" y1="56" y2="56" stroke="{OURO2}" stroke-opacity=".4"/>
<g transform="translate(96 166)">{sigilo()}</g>
<text x="190" y="96" fill="{PERGAMINHO}" font-size="25" font-weight="700" {SERIF}>Richard Carlo Missi</text>
<text x="190" y="122" fill="{AREIA}" font-size="13" {SANS}>Classe: <tspan fill="{OURO}" font-weight="700">Analista de Dados &amp; BI</tspan></text>
<text x="190" y="144" fill="{AREIA}" font-size="13" {SANS}>Origem: <tspan fill="{PERGAMINHO}">UNIFESP · Computação + BCT</tspan></text>
<text x="190" y="166" fill="{AREIA}" font-size="13" {SANS}>Idiomas: <tspan fill="{PERGAMINHO}">Português · Inglês (B2)</tspan></text>
<text x="190" y="192" fill="{OURO}" font-size="12" font-weight="700" letter-spacing="2" {SANS}>NÍVEL VIII</text>
<text x="510" y="192" text-anchor="end" fill="{AREIA}" font-size="11" {SANS}>runas: semestre 8 de 12</text>
<rect x="190" y="200" width="320" height="18" rx="9" fill="#0b0a07" stroke="#3a3220"/>
<g clip-path="url(#cxp)"><rect class="barra" x="190" y="200" width="{320 * xp:.0f}" height="18" fill="url(#xp)"/>
<rect class="varre" x="190" y="200" width="60" height="18" fill="url(#brilhoMove)"/></g>
<text x="350" y="213" text-anchor="middle" fill="#14120d" font-size="11" font-weight="700" {SANS}>{xp * 100:.0f}%</text>
<text x="190" y="248" fill="{AREIA}" font-size="12" {SANS}>Chefes derrotados: <tspan fill="{OURO}" font-weight="700">{chefes}</tspan>  ·  Próxima jornada: <tspan fill="{PERGAMINHO}">estágio em Dados</tspan></text>
<circle class="vivo" cx="552" cy="76" r="4" fill="{OURO}"/>
<text x="562" y="80" fill="{OURO}" font-size="12" letter-spacing="2" {SERIF}>JORNADA · AO VIVO</text>
{linhas_st}
<text x="548" y="190" fill="{AREIA}" font-size="12" {SANS}>Linguagens nos repositórios</text>
<rect x="548" y="200" width="278" height="12" rx="6" fill="#0b0a07"/>
<g clip-path="url(#clang)">{"".join(seg)}</g>
{"".join(leg)}
<line x1="28" x2="826" y1="270" y2="270" stroke="{OURO2}" stroke-opacity=".3"/>
{"".join(chips)}
</svg>
'''


# ================================================================== CHEFES
def chefe(k, c, d):
    titulo, repo, desc, techs, runas = c
    num = romano(k)
    info = d["por_repo"].get(repo)
    vivo = (f"{info['commits']} commit{'s' if info['commits'] != 1 else ''} · último sítio de graça {info['pushed'].strftime('%d/%m/%Y')}"
            if info else "repositório não encontrado")
    W, H = 854, 146
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Chefe {num}: {titulo} ({repo}), derrotado. {vivo}">
<title>Chefe {num}: {titulo}</title>
<defs>{DEFS_OURO}
<linearGradient id="pedra" x1="0" x2="1"><stop offset="0" stop-color="#16140f"/><stop offset=".55" stop-color="#1f1c14"/><stop offset="1" stop-color="#14120d"/></linearGradient>
<linearGradient id="faixa" x1="0" x2="1"><stop offset="0" stop-color="#000" stop-opacity="0"/><stop offset=".25" stop-color="#000" stop-opacity=".75"/><stop offset=".75" stop-color="#000" stop-opacity=".75"/><stop offset="1" stop-color="#000" stop-opacity="0"/></linearGradient>
<radialGradient id="aura" cx=".5" cy=".5"><stop offset="0" stop-color="{OURO}" stop-opacity=".45"/><stop offset="1" stop-color="{OURO}" stop-opacity="0"/></radialGradient>
<style>
.aura {{ animation: aura 2.4s ease-in-out infinite alternate; }}
.abatido {{ animation: abatido 8s {k * .7:.1f}s ease-in-out infinite; opacity: 0; }}
.letras {{ animation: abre 8s {k * .7:.1f}s ease-out infinite; }}
.trilha {{ animation: anda 1.6s linear infinite; }}
@keyframes aura {{ from {{ opacity: .35; }} to {{ opacity: 1; }} }}
@keyframes abatido {{ 0% {{ opacity: 0; }} 10%, 82% {{ opacity: 1; }} 94%, 100% {{ opacity: 0; }} }}
@keyframes abre {{ 0% {{ letter-spacing: 0px; }} 30%, 100% {{ letter-spacing: 2px; }} }}
@keyframes anda {{ to {{ stroke-dashoffset: -24; }} }}
text {{ font-variant-numeric: lining-nums; }}
{REDUZ}
@media (prefers-reduced-motion: reduce) {{ .abatido {{ opacity: 1; }} }}
</style></defs>
<path d="M14 6 H840 Q848 6 848 14 V132 Q848 140 840 140 H14 Q6 140 6 132 V14 Q6 6 14 6Z" fill="url(#pedra)" stroke="{OURO2}" stroke-opacity=".7" stroke-width="1.5"/>
<g class="aura"><circle cx="66" cy="70" r="50" fill="url(#aura)"/></g>
<circle cx="66" cy="70" r="36" fill="#0d0c09" stroke="url(#ouro)" stroke-width="2.5"/>
<circle cx="66" cy="70" r="29" fill="none" stroke="{OURO2}" stroke-opacity=".6" stroke-dasharray="2 4"/>
<text x="66" y="80" text-anchor="middle" font-size="26" font-weight="700" fill="url(#ouro)" {SERIF}>{num}</text>
<text x="124" y="34" fill="{OURO2}" font-size="11" font-weight="700" letter-spacing="3" {SANS}>CHEFE {num}</text>
<text x="124" y="60" fill="{PERGAMINHO}" font-size="21" font-weight="700" {SERIF}>{escape(titulo)}</text>
<text x="124" y="82" fill="{AREIA}" font-size="12.5" {SANS}>{escape(desc)}</text>
<text x="124" y="103" fill="#9a8f74" font-size="12" {SANS}><tspan font-weight="700" fill="{AREIA}">{repo}</tspan>  ·  {escape(techs)}</text>
<text x="124" y="124" fill="{OURO}" font-size="11.5" font-weight="600" {SANS}>✦ {vivo}</text>
<text x="826" y="34" text-anchor="end" fill="#8a7d5e" font-size="11" {SANS}>Runas obtidas</text>
<text x="826" y="52" text-anchor="end" fill="{OURO}" font-size="12" font-weight="700" {SANS}>{escape(runas)}</text>
<g class="abatido"><rect x="640" y="66" width="200" height="44" fill="url(#faixa)"/>
<text x="826" y="82" text-anchor="end" fill="{AREIA}" font-size="10" letter-spacing="3" {SERIF}>GRANDE</text>
<text class="letras" x="826" y="102" text-anchor="end" fill="url(#ouro)" font-size="16" font-weight="700" {SERIF}>INIMIGO ABATIDO</text></g>
<line class="trilha" x1="440" x2="836" y1="131" y2="131" stroke="{OURO2}" stroke-width="2" stroke-dasharray="2 10" stroke-linecap="round" opacity=".6"/>
</svg>
'''


# =================================================================== RUNAS
def runas():
    W, H = 854, 200
    med, clips = [], []
    for i, (sim, t1, t2) in enumerate(RUNAS):
        cx = 95 + i * 166
        marcas = "".join(
            f'<line x1="{cx + 38 * math.cos(math.radians(a)):.1f}" y1="{86 + 38 * math.sin(math.radians(a)):.1f}" '
            f'x2="{cx + 44 * math.cos(math.radians(a)):.1f}" y2="{86 + 44 * math.sin(math.radians(a)):.1f}" stroke="{OURO}" stroke-width="{2 if a % 90 == 0 else 1}"/>'
            for a in range(0, 360, 12))
        clips.append(f'<clipPath id="m{i}"><circle cx="{cx}" cy="86" r="34"/></clipPath>')
        med.append(f'<g class="flutua" style="animation-delay:{-i * .5:.2f}s">'
                   f'<circle class="aura" cx="{cx}" cy="86" r="52" fill="url(#aura)" style="animation-delay:{-i * .4:.1f}s"/>'
                   f'<circle cx="{cx}" cy="86" r="46" fill="#100e0a" stroke="{OURO2}" stroke-width="1.5"/>{marcas}'
                   f'<circle cx="{cx}" cy="86" r="34" fill="url(#ouro)"/>'
                   f'<circle cx="{cx}" cy="86" r="28" fill="none" stroke="#7a5f1e" stroke-width="1.2"/>'
                   f'<text x="{cx}" y="{93 if len(sim) < 3 else 92}" text-anchor="middle" font-size="{20 if len(sim) < 3 else 17}" font-weight="700" fill="#3e300c" {SERIF}>{sim}</text>'
                   f'<g clip-path="url(#m{i})"><rect class="varre" x="{cx - 80}" y="50" width="34" height="72" fill="url(#brilhoMove)" style="animation-delay:{i * .5:.1f}s"/></g></g>'
                   f'<text x="{cx}" y="160" text-anchor="middle" font-size="14" font-weight="700" fill="{OURO}" {SERIF}>{t1}</text>'
                   f'<text x="{cx}" y="178" text-anchor="middle" font-size="11.5" fill="{AREIA}" {SANS}>{t2}</text>')
    descricao = ", ".join(f"{t1} {t2}" for _, t1, t2 in RUNAS)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Runas maiores: {descricao}">
<title>Runas maiores</title>
<defs>{DEFS_OURO}{"".join(clips)}
<radialGradient id="aura" cx=".5" cy=".5"><stop offset=".55" stop-color="{OURO}" stop-opacity=".35"/><stop offset="1" stop-color="{OURO}" stop-opacity="0"/></radialGradient>
<style>
.flutua {{ animation: flutua 3s ease-in-out infinite alternate; }}
.aura {{ animation: aura 2.2s ease-in-out infinite alternate; }}
.varre {{ animation: varre 3.4s ease-in-out infinite; }}
@keyframes flutua {{ from {{ transform: translateY(0); }} to {{ transform: translateY(-5px); }} }}
@keyframes aura {{ from {{ opacity: .25; }} to {{ opacity: .9; }} }}
@keyframes varre {{ 0% {{ transform: translateX(0); }} 50%, 100% {{ transform: translateX(160px); }} }}
text {{ font-variant-numeric: lining-nums; }}
{REDUZ}
</style></defs>
<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="14" fill="#12100c" stroke="{OURO2}" stroke-opacity=".6"/>
<line x1="20" x2="834" y1="22" y2="22" stroke="{OURO2}" stroke-opacity=".45" stroke-width="1.5"/>
{"".join(med)}
</svg>
'''


# ==================================================================== MAPA
MESES = ["JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ"]


def linha(pts, fechar=False):
    return "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts) + ("Z" if fechar else "")


def suave(pts):
    """Curva que passa por todos os pontos (Catmull-Rom convertida em Bézier cúbica)."""
    d = f"M{pts[0][0]:.1f} {pts[0][1]:.1f}"
    for i in range(len(pts) - 1):
        p0, p1, p2 = pts[max(i - 1, 0)], pts[i], pts[i + 1]
        p3 = pts[min(i + 2, len(pts) - 1)]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += f" C{c1[0]:.1f} {c1[1]:.1f} {c2[0]:.1f} {c2[1]:.1f} {p2[0]:.1f} {p2[1]:.1f}"
    return d


def terreno(X0, Y0, X1, Y1):
    """Relevo do mapa: curvas de nível, rio, montanhas, bosques, ruínas e a árvore ao longe.
    A semente é fixa, então o terreno é sempre o mesmo: o que muda todo dia é a névoa."""
    rnd = random.Random(7)
    out = []
    for _ in range(13):
        cx, cy = rnd.uniform(X0 + 60, X1 - 60), rnd.uniform(Y0 + 40, Y1 - 30)
        base, f1, f2 = rnd.uniform(16, 34), rnd.uniform(0, 6.3), rnd.uniform(0, 6.3)
        for k in range(3):
            r0 = base * (1 - k * .3)
            pts = []
            for i in range(40):
                a = i / 40 * 2 * math.pi
                r = r0 * (1 + .22 * math.sin(3 * a + f1) + .1 * math.sin(5 * a + f2))
                pts.append((cx + 1.7 * r * math.cos(a), cy + .8 * r * math.sin(a)))
            out.append(f'<path d="{linha(pts, True)}" fill="none" stroke="{OURO2}" stroke-opacity="{.34 - k * .08:.2f}" stroke-width=".8"/>')
    rio = [(x, 196 + 24 * math.sin(x / 80 + 1.3) + 8 * math.sin(x / 27)) for x in range(X0 - 8, X1 + 16, 8)]
    out.append(f'<path d="{linha(rio)}" fill="none" stroke="#45585a" stroke-width="3.2" stroke-opacity=".75"/>'
               f'<path d="{linha(rio)}" fill="none" stroke="#8aa3a1" stroke-width=".8" stroke-opacity=".55"/>')
    for _ in range(9):
        mx, my = rnd.uniform(X0 + 40, X1 - 40), rnd.uniform(Y0 + 45, 165)
        for _ in range(rnd.randint(4, 7)):
            x, y, h = mx + rnd.uniform(-34, 34), my + rnd.uniform(-10, 10), rnd.uniform(7, 12)
            out.append(f'<path d="M{x - h * .75:.1f} {y:.1f} L{x:.1f} {y - h:.1f} L{x + h * .75:.1f} {y:.1f}" fill="#16140f" '
                       f'stroke="{AREIA}" stroke-opacity=".55" stroke-width=".9" stroke-linejoin="round"/>'
                       f'<path d="M{x:.1f} {y - h:.1f} L{x + 1.8:.1f} {y:.1f}" stroke="{AREIA}" stroke-opacity=".28" stroke-width=".8"/>')
    for _ in range(14):
        bx, by = rnd.uniform(X0 + 30, X1 - 30), rnd.uniform(Y0 + 30, Y1 - 20)
        for _ in range(rnd.randint(6, 11)):
            out.append(f'<circle cx="{bx + rnd.uniform(-18, 18):.1f}" cy="{by + rnd.uniform(-7, 7):.1f}" '
                       f'r="{rnd.uniform(1.6, 2.8):.1f}" fill="#3e4832" fill-opacity=".9"/>')
    ruinas_ = sorted((rnd.uniform(X0 + 40, X1 - 40), rnd.uniform(Y0 + 30, Y1 - 25)) for _ in range(9))
    out.append(f'<path d="{suave(ruinas_)}" fill="none" stroke="{AREIA}" stroke-opacity=".32" stroke-width=".9" stroke-dasharray="3 3"/>')
    for x, y in ruinas_:
        out.append(f'<path d="M{x - 5:.1f} {y + 3:.1f} V{y - 4:.1f} M{x:.1f} {y + 3:.1f} V{y - 7:.1f} M{x + 5:.1f} {y + 3:.1f} V{y - 2:.1f} '
                   f'M{x - 7:.1f} {y + 3:.1f} H{x + 7:.1f}" stroke="{AREIA}" stroke-opacity=".6" stroke-width="1.2"/>')
    tx, ty = (X0 + X1) / 2, Y0 + 66
    galhos = "".join(
        f'<path d="M{tx:.1f} {ty:.1f} Q{tx + 6 * math.cos(math.radians(a)):.1f} {ty - 10:.1f} '
        f'{tx + 16 * math.cos(math.radians(a)):.1f} {ty - 8 + 12 * math.sin(math.radians(a)):.1f}" stroke="{OURO}" stroke-opacity=".75" fill="none"/>'
        for a in range(200, 345, 20))
    out.append(f'{galhos}<path d="M{tx - 1.6:.1f} {ty + 14:.1f} L{tx - .8:.1f} {ty:.1f} H{tx + .8:.1f} L{tx + 1.6:.1f} {ty + 14:.1f}Z" fill="{OURO}" fill-opacity=".75"/>')
    return "".join(out)


def chama(x, y, escala=1.0):
    e = escala
    return (f'<path d="M{x:.1f} {y:.1f} C{x - 4 * e:.1f} {y - 5 * e:.1f} {x - 3 * e:.1f} {y - 12 * e:.1f} {x:.1f} {y - 18 * e:.1f} '
            f'C{x + 3 * e:.1f} {y - 12 * e:.1f} {x + 4 * e:.1f} {y - 5 * e:.1f} {x:.1f} {y:.1f}Z" fill="{OURO}"/>'
            f'<path d="M{x:.1f} {y:.1f} C{x - 2 * e:.1f} {y - 3 * e:.1f} {x - 1.5 * e:.1f} {y - 7 * e:.1f} {x:.1f} {y - 11 * e:.1f} '
            f'C{x + 1.5 * e:.1f} {y - 7 * e:.1f} {x + 2 * e:.1f} {y - 3 * e:.1f} {x:.1f} {y:.1f}Z" fill="{OURO_CLARO}"/>')


def mapa(d):
    """O calendário de contribuições como um mapa coberto de névoa.
    Cada ponto é um dia do último ano; um dia com código dissipa a névoa em volta dele,
    os dias mais fortes viram sítios de graça e uma trilha dourada liga a jornada em ordem."""
    W, H = 854, 318
    X0, Y0, X1, Y1 = 28, 52, 826, 266
    semanas = d["calendario"]
    gx0, gx1, gy0, py = 48, 806, 92, 25.5
    px = (gx1 - gx0) / max(len(semanas) - 1, 1)

    def xy(wi, wd):
        return gx0 + wi * px, gy0 + wd * py

    dias = [(data, c, wi, wd) for wi, sem in enumerate(semanas) for data, c, wd in sem]
    ativos = [t for t in dias if t[1] > 0]
    maximo = max((t[1] for t in ativos), default=1)

    furos, pontos, luzes = [], [], []
    for data, c, wi, wd in dias:
        x, y = xy(wi, wd)
        if c == 0:
            pontos.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="1.2" fill="{AREIA}" fill-opacity=".3"/>')
            continue
        k = math.sqrt(c / maximo)
        furos.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{38 + 18 * k:.0f}" fill="url(#furo)"/>')
        luzes.append(f'<circle class="pulsa" cx="{x:.1f}" cy="{y:.1f}" r="{15 + 9 * k:.1f}" fill="url(#luzDia)" '
                     f'style="animation-delay:{-(wi * .37 + wd * .21) % 3:.2f}s"/>'
                     f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{2.2 + 2.4 * k:.1f}" fill="url(#ouro)" stroke="#3e300c" stroke-width=".6"/>')

    gracas = sorted(ativos, key=lambda t: (t[1], t[0]), reverse=True)[:3]
    fogos = "".join(f'<g class="chama" style="animation-delay:{-i * .13:.2f}s">{chama(*xy(wi, wd - .18))}</g>'
                    for i, (_, _, wi, wd) in enumerate(gracas))

    trilha = ""
    cron = sorted(ativos)
    if len(cron) >= 2:
        pts = [xy(wi, wd) for _, _, wi, wd in cron]
        caminho = suave(pts)
        comp = sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)) * 1.15 + 20
        trilha = (f'<path d="{caminho}" fill="none" stroke="{OURO}" stroke-opacity=".8" stroke-width="1.5" stroke-dasharray="1 5" stroke-linecap="round"/>'
                  f'<path class="luz" d="{caminho}" fill="none" stroke="{OURO_CLARO}" stroke-width="2.6" stroke-linecap="round" '
                  f'stroke-dasharray="16 {comp + 60:.0f}"/>')
    css_luz = f"@keyframes viaja {{ from {{ stroke-dashoffset: 16; }} to {{ stroke-dashoffset: -{comp if trilha else 0:.0f}; }} }}"

    anel = ""
    if cron:
        ux, uy = xy(cron[-1][2], cron[-1][3])
        anel = f'<circle class="anel" cx="{ux:.1f}" cy="{uy:.1f}" r="16" fill="none" stroke="{OURO_CLARO}" stroke-width="1.5"/>'

    inicios, mes_ant = [], None
    for wi, sem in enumerate(semanas):
        if sem[0][0].month != mes_ant:
            mes_ant = sem[0][0].month
            inicios.append((wi, mes_ant))
    if len(inicios) > 1 and inicios[1][0] - inicios[0][0] < 3:   # mês cortado no começo: sem espaço para o nome
        inicios = inicios[1:]
    rotulos = [f'<text x="{xy(wi, 0)[0] - 2:.1f}" y="76" fill="{AREIA}" font-size="10" letter-spacing="2" {SERIF}>{MESES[m - 1]}</text>'
               for wi, m in inicios]

    rnd = random.Random(3)
    nuvens = "".join(
        f'<ellipse class="neb" cx="{rnd.uniform(X0, X1):.0f}" cy="{rnd.uniform(Y0, Y1):.0f}" rx="{rnd.uniform(60, 130):.0f}" '
        f'ry="{rnd.uniform(16, 36):.0f}" fill="url(#nuvem)" style="animation-duration:{rnd.uniform(9, 18):.1f}s; '
        f'animation-delay:{-rnd.uniform(0, 18):.1f}s"/>' for _ in range(36))

    def canto(x, y, sx, sy):
        return (f'<path d="M{x} {y + sy * 20} V{y} H{x + sx * 20}" stroke="{OURO}" stroke-width="2" fill="none"/>'
                f'<rect x="{x - 3.5}" y="{y - 3.5}" width="7" height="7" transform="rotate(45 {x} {y})" fill="{OURO}"/>')

    itens = [("p", "dia coberto pela névoa"), ("o", "dia com código: a névoa some"),
             ("g", "sítio de graça: os dias mais fortes"), ("t", "trilha da graça: a ordem da jornada")]
    larg = [20 + len(t) * 5.6 for _, t in itens]
    x = (W - sum(larg) - 22 * (len(itens) - 1)) / 2
    legenda = []
    for (tipo, txt), w in zip(itens, larg):
        ic = {"p": f'<circle cx="{x + 6:.1f}" cy="292" r="1.6" fill="{AREIA}" fill-opacity=".5"/>',
              "o": f'<circle cx="{x + 6:.1f}" cy="292" r="4" fill="url(#ouro)"/>',
              "g": chama(x + 6, 298, .62),
              "t": f'<line x1="{x}" x2="{x + 14:.1f}" y1="292" y2="292" stroke="{OURO}" stroke-width="1.5" stroke-dasharray="1 4" stroke-linecap="round"/>'}[tipo]
        legenda.append(f'{ic}<text x="{x + 20:.1f}" y="296" fill="{AREIA}" font-size="10.5" {SANS}>{txt}</text>')
        x += w + 22

    total = len(dias)
    if cron:
        status = (f"{len(ativos)} dia{'s' if len(ativos) != 1 else ''} explorado{'s' if len(ativos) != 1 else ''} no último ano · "
                  f"último sítio de graça {cron[-1][0].strftime('%d/%m')}")
    else:
        status = "nenhum dia explorado ainda · a jornada vai começar"
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Mapa do último ano: {len(ativos)} de {total} dias com contribuições revelam o mapa coberto de névoa">
<title>Mapa das Terras Intermédias</title>
<defs>{DEFS_OURO}
<filter id="papel" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency=".85" numOctaves="2" seed="4"/>
<feColorMatrix values="0 0 0 0 .62  0 0 0 0 .53  0 0 0 0 .34  .55 0 0 0 -.18"/></filter>
<radialGradient id="furo"><stop offset="0" stop-color="#000"/><stop offset=".5" stop-color="#000" stop-opacity=".95"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>
<radialGradient id="nuvem"><stop offset="0" stop-color="#5b5950" stop-opacity=".5"/><stop offset="1" stop-color="#5b5950" stop-opacity="0"/></radialGradient>
<radialGradient id="luzDia"><stop offset="0" stop-color="{OURO}" stop-opacity=".55"/><stop offset="1" stop-color="{OURO}" stop-opacity="0"/></radialGradient>
<radialGradient id="vinheta" cx=".5" cy=".5" r=".75"><stop offset=".6" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".55"/></radialGradient>
<clipPath id="area"><rect x="{X0}" y="{Y0}" width="{X1 - X0}" height="{Y1 - Y0}" rx="4"/></clipPath>
<mask id="revela" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}"><rect x="{X0}" y="{Y0}" width="{X1 - X0}" height="{Y1 - Y0}" fill="#fff"/>{"".join(furos)}</mask>
<style>
.neb {{ animation: deriva 12s ease-in-out infinite alternate; }}
.pulsa {{ animation: pulsa 3s ease-in-out infinite alternate; }}
.chama {{ transform-box: fill-box; transform-origin: bottom; animation: fogo .45s ease-in-out infinite alternate; }}
.luz {{ animation: viaja 7s linear infinite; }}
.anel {{ transform-box: fill-box; transform-origin: center; animation: anel 2.8s ease-out infinite; }}
@keyframes deriva {{ from {{ transform: translate(-34px, 2px); }} to {{ transform: translate(34px, -3px); }} }}
@keyframes pulsa {{ from {{ opacity: .45; }} to {{ opacity: 1; }} }}
@keyframes fogo {{ from {{ transform: scale(1, 1); }} to {{ transform: scale(.86, 1.12); }} }}
@keyframes anel {{ 0% {{ transform: scale(.2); opacity: 1; }} 100% {{ transform: scale(1.6); opacity: 0; }} }}
{css_luz}
text {{ font-variant-numeric: lining-nums; }}
{REDUZ}
</style></defs>
<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="14" fill="#100e0b" stroke="{OURO2}" stroke-opacity=".6"/>
<text x="{X0}" y="36" fill="{OURO}" font-size="14" letter-spacing="4" {SERIF}>MAPA DAS TERRAS INTERMÉDIAS</text>
<text x="{X1}" y="36" text-anchor="end" fill="{AREIA}" font-size="11.5" {SANS}>{status}</text>
<g clip-path="url(#area)">
<rect x="{X0}" y="{Y0}" width="{X1 - X0}" height="{Y1 - Y0}" fill="#1d1a13"/>
<rect x="{X0}" y="{Y0}" width="{X1 - X0}" height="{Y1 - Y0}" filter="url(#papel)"/>
{terreno(X0, Y0, X1, Y1)}
<g mask="url(#revela)"><rect x="{X0}" y="{Y0}" width="{X1 - X0}" height="{Y1 - Y0}" fill="#211f1b" fill-opacity=".8"/>{nuvens}</g>
{"".join(pontos)}
{trilha}
{"".join(luzes)}
{fogos}
{anel}
<rect x="{X0}" y="{Y0}" width="{X1 - X0}" height="{Y1 - Y0}" fill="url(#vinheta)"/>
{"".join(rotulos)}
</g>
<rect x="{X0}" y="{Y0}" width="{X1 - X0}" height="{Y1 - Y0}" rx="4" fill="none" stroke="{OURO2}" stroke-width="1.5"/>
<rect x="{X0 - 5}" y="{Y0 - 5}" width="{X1 - X0 + 10}" height="{Y1 - Y0 + 10}" rx="6" fill="none" stroke="{OURO2}" stroke-opacity=".35"/>
{canto(X0 - 5, Y0 - 5, 1, 1)}{canto(X1 + 5, Y0 - 5, -1, 1)}{canto(X0 - 5, Y1 + 5, 1, -1)}{canto(X1 + 5, Y1 + 5, -1, -1)}
{"".join(legenda)}
</svg>
'''


# ============================================================== MENSAGEM
def mensagem():
    W, H = 520, 84
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Enviar mensagem no LinkedIn">
<title>Mensagem: LinkedIn</title>
<defs>{DEFS_OURO}
<clipPath id="bt"><rect x="6" y="6" width="{W - 12}" height="{H - 12}" rx="12"/></clipPath>
<style>
.aura {{ animation: aura 2s ease-in-out infinite alternate; }}
.varre {{ animation: varre 3.2s ease-in-out infinite; }}
.selo {{ transform-box: fill-box; transform-origin: center; animation: ginga 1.8s ease-in-out infinite alternate; }}
@keyframes aura {{ from {{ stroke-opacity: .25; }} to {{ stroke-opacity: .9; }} }}
@keyframes varre {{ 0% {{ transform: translateX(-140px); }} 55%, 100% {{ transform: translateX({W + 40}px); }} }}
@keyframes ginga {{ from {{ transform: rotate(-6deg); }} to {{ transform: rotate(6deg); }} }}
text {{ font-variant-numeric: lining-nums; }}
{REDUZ}
</style></defs>
<rect class="aura" x="2" y="2" width="{W - 4}" height="{H - 4}" rx="15" fill="none" stroke="{OURO}" stroke-width="3"/>
<rect x="6" y="6" width="{W - 12}" height="{H - 12}" rx="12" fill="#12100c" stroke="{OURO2}"/>
<g clip-path="url(#bt)"><rect class="varre" x="0" y="0" width="90" height="{H}" fill="url(#brilhoMove)" opacity=".45"/></g>
<g class="selo"><rect x="28" y="22" width="40" height="40" rx="8" fill="#0a66c2"/>
<text x="48" y="51" text-anchor="middle" font-size="24" font-weight="800" fill="#fff" {SANS}>in</text></g>
<text x="88" y="38" fill="{OURO}" font-size="17" font-weight="700" letter-spacing="3" {SERIF}>DEIXAR MENSAGEM</text>
<text x="88" y="60" fill="{AREIA}" font-size="13" {SANS}>linkedin.com/in/richard-carlo-missi  →</text>
</svg>
'''


def main():
    pasta = sys.argv[1] if len(sys.argv) > 1 else "assets"
    os.makedirs(pasta, exist_ok=True)
    d = resumir(buscar_dados(), datetime.now(BRT))
    salvar(pasta, "capa.svg", capa(d))
    salvar(pasta, "diario.svg", diario(d))
    salvar(pasta, "ficha.svg", ficha(d))
    for k, c in enumerate(CHEFES, 1):
        salvar(pasta, f"chefe{k}.svg", chefe(k, c, d))
    salvar(pasta, "runas.svg", runas())
    salvar(pasta, "mapa.svg", mapa(d))
    salvar(pasta, "mensagem.svg", mensagem())
    print(f"ok: {d['contribuicoes']} contribuições, {d['repos']} repositórios, "
          f"linguagens {[(n, round(p * 100)) for n, p in d['linguas']]}, último sítio {d['ultimo_repo']} ({ha_dias(d['dias'])})")


if __name__ == "__main__":
    main()
