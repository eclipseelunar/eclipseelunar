"""Gera os SVGs animados do perfil (tema inspirado em Elden Ring) com dados ao vivo do GitHub.

Uso: GITHUB_TOKEN=... python scripts/gerar.py assets

Roda todo dia pelo GitHub Actions (.github/workflows/perfil.yml): consulta a API GraphQL,
agrega contribuições, commits, repositórios e linguagens e redesenha as imagens. Sem token,
o script para com erro e as imagens anteriores continuam no ar.

As pinturas de fundo (capa, mapa, névoa e chão) ficam em arte/ e são feitas pelo scripts/pintar.py;
aqui elas são embutidas nos SVGs, com as animações e os dados do dia por cima.
Tudo é fan art original: nenhuma imagem, logo ou fonte do jogo é usada.
"""
import base64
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
ARTE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "arte")

SERIF = "font-family=\"'Palatino Linotype', Palatino, 'Book Antiqua', 'URW Palladio L', P052, Georgia, serif\""
OURO, OURO_CLARO, OURO2, BRONZE = "#e3c378", "#fff3cc", "#a8842c", "#5e4a1e"
TEXTO, AREIA, APAGADO = "#ece3cc", "#b9ad8f", "#8a7f66"
REDUZ = "@media (prefers-reduced-motion: reduce) { * { animation: none !important; } }"
DEFS = f"""<linearGradient id="ouro" x1="0" x2="0" y1="0" y2="1">
<stop offset="0" stop-color="{OURO_CLARO}"/><stop offset=".5" stop-color="{OURO}"/><stop offset="1" stop-color="#b08b3c"/></linearGradient>
<linearGradient id="brilhoMove" x1="0" x2="1">
<stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".6"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
<linearGradient id="fio" x1="0" x2="1"><stop offset="0" stop-color="{OURO2}" stop-opacity="0"/>
<stop offset=".5" stop-color="{OURO2}" stop-opacity=".85"/><stop offset="1" stop-color="{OURO2}" stop-opacity="0"/></linearGradient>
<filter id="aura" x="-20%" y="-80%" width="140%" height="260%"><feGaussianBlur stdDeviation="5"/></filter>"""

# chefe, repositório, descrição, tecnologias
CHEFES = [
    ("O Tesoureiro Duplicado", "accounts-payable-sql",
     "conciliação bancária, aging e pagamento duplicado em SQL, com 9 consultas testadas",
     "SQL · SQLite · window functions · Python"),
    ("O Devorador da Moeda", "brazil-inflation-analysis",
     "inflação contra a meta, juro real e repasse do dólar com dados do Banco Central",
     "Python · pandas · matplotlib · API do BCB"),
    ("O Senhor do Diploma", "brazil-labor-market",
     "quanto o diploma rende em cada estado e o desemprego desde 2012 (PNAD Contínua)",
     "Python · pandas · matplotlib · API do IBGE"),
    ("O Cartógrafo das Três Fontes", "geo-raster-pipeline",
     "IBGE, NASA e AWS numa só grade de coordenadas, com reprojeção em NumPy",
     "Python · NumPy · Pillow · pytest"),
    ("O Guardião da Fortaleza", "server-authoritative-backend",
     "schema versionado, migração sem perda, contador idempotente e rate limiting",
     "Luau · Rojo · StyLua · selene"),
    ("O Ferreiro das Cenas", "procedural-render-pipeline",
     "um roteiro em JSON vira cena 3D por código, com cache por hash e fala alinhada",
     "Python · Blender API · Whisper · ffmpeg"),
]
EQUIPAMENTO = [("Armamento · mão direita", "Python · pandas"), ("Armamento · mão esquerda", "SQL · NoSQL"),
               ("Catalisador", "Power BI · Excel"), ("Talismãs", "Git · Docker"), ("Cinzas de guerra", "Scrum · Kanban")]
MESES = ["JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ"]


def romano(n):
    out = ""
    for v, s in [(10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]:
        while n >= v:
            out, n = out + s, n - v
    return out


def embutir(nome):
    with open(os.path.join(ARTE, nome), "rb") as f:
        dados = base64.b64encode(f.read()).decode()
    return f"data:image/{'png' if nome.endswith('.png') else 'jpeg'};base64,{dados}"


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
    return {
        "contribuicoes": cal["totalContributions"],
        "repos": u["repositories"]["totalCount"],
        "commits": sum(v["commits"] for v in por_repo.values()),
        "por_repo": por_repo,
        "linguas": top,
        "ultimo_repo": ultimo["name"] if ultimo else "—",
        "dias": (agora.date() - por_repo[ultimo["name"]]["pushed"].date()).days if ultimo else 0,
        "agora": agora,
        "calendario": [s for s in calendario if s],
    }


def ha_dias(n):
    return "hoje" if n == 0 else ("ontem" if n == 1 else f"há {n} dias")


def salvar(pasta, nome, txt):
    with open(os.path.join(pasta, nome), "w", encoding="utf-8", newline="\n") as f:
        f.write(txt)


def bezier(p0, p1, p2, p3, t):
    a, b, c, d = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t ** 3
    return (a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1])


# ===================================================================== CAPA
def capa():
    W, H = 854, 380
    rnd = random.Random(5)
    GX, GY = 296, 270                       # chama da graça
    ALVO = (592, 156)                       # base da copa

    raios, css_r = [], []
    for i, (c1, c2, larg) in enumerate([((350, 196), (460, 146), 1.3), ((372, 226), (488, 178), .9),
                                         ((338, 176), (440, 120), .8), ((395, 238), (520, 196), .7)]):
        fim = (ALVO[0] - 8 + i * 6, ALVO[1] - 4 + i * 5)
        d = f"M{GX} {GY} C{c1[0]} {c1[1]} {c2[0]} {c2[1]} {fim[0]} {fim[1]}"
        raios.append(f'<path d="{d}" fill="none" stroke="url(#guia)" stroke-width="{larg * .6:.1f}" opacity=".35"/>'
                     f'<path class="guia" d="{d}" fill="none" stroke="url(#guia)" stroke-width="{larg:.1f}" stroke-linecap="round" '
                     f'stroke-dasharray="46 420" style="animation-delay:{-i * 1.15:.2f}s"/>')
    folhas = []
    for i in range(28):
        x = rnd.uniform(340, 848)
        y = 118 - 70 * (1 - ((x - 596) / 280) ** 2) ** .5 + rnd.uniform(5, 70)
        folhas.append(f'<ellipse class="folha f{i % 3}" cx="{x:.0f}" cy="{y:.0f}" rx="1.1" ry=".55" fill="{OURO_CLARO}" '
                      f'style="animation-duration:{rnd.uniform(9, 16):.1f}s; animation-delay:{-rnd.uniform(0, 16):.1f}s"/>')
    brasas = "".join(
        f'<circle class="brasa b{i % 3}" cx="{GX + rnd.uniform(-7, 7):.1f}" cy="{GY + 14}" r="{rnd.choice([.6, .8, 1.1])}" fill="#ffd98a" '
        f'style="animation-duration:{rnd.uniform(2.6, 4.4):.1f}s; animation-delay:{-rnd.uniform(0, 4):.1f}s"/>' for i in range(14))
    poeira = "".join(
        f'<circle class="poeira" cx="{rnd.uniform(380, 820):.0f}" cy="{rnd.uniform(140, 260):.0f}" r="{rnd.choice([.5, .7, .9])}" fill="{OURO_CLARO}" '
        f'style="animation-duration:{rnd.uniform(3, 6):.1f}s; animation-delay:{-rnd.uniform(0, 6):.1f}s"/>' for _ in range(26))
    estrelas = "".join(
        f'<circle class="estrela" cx="{rnd.uniform(10, 300):.0f}" cy="{rnd.uniform(8, 140):.0f}" r=".7" fill="#fff" '
        f'style="animation-delay:{-rnd.uniform(0, 5):.1f}s"/>' for _ in range(12))
    nome = "RICHARD CARLO MISSI"
    texto_nome = f'x="427" y="349" text-anchor="middle" font-size="30" letter-spacing="7" {SERIF}'
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Richard Carlo Missi, Maculado dos Dados: Análise de Dados, Engenharia de Dados e BI. Pintura: um guerreiro de capa, ao lado de uma chama dourada, olha uma árvore dourada gigante sobre uma cidade.">
<title>Richard Carlo Missi · Maculado dos Dados</title>
<defs>{DEFS}
<linearGradient id="guia" gradientUnits="userSpaceOnUse" x1="{GX}" y1="{GY}" x2="{ALVO[0]}" y2="{ALVO[1]}">
<stop offset="0" stop-color="{OURO_CLARO}" stop-opacity=".2"/><stop offset=".25" stop-color="{OURO_CLARO}" stop-opacity=".95"/>
<stop offset=".8" stop-color="{OURO}" stop-opacity=".6"/><stop offset="1" stop-color="{OURO}" stop-opacity="0"/></linearGradient>
<radialGradient id="respira"><stop offset="0" stop-color="#ffe3a0" stop-opacity=".32"/><stop offset="1" stop-color="#ffe3a0" stop-opacity="0"/></radialGradient>
<radialGradient id="chamaLuz"><stop offset="0" stop-color="#ffe7a6" stop-opacity=".9"/><stop offset="1" stop-color="#ffb84d" stop-opacity="0"/></radialGradient>
<clipPath id="cNome"><text {texto_nome}>{nome}</text></clipPath>
<style>
.guia {{ animation: guia 4.6s linear infinite; }}
.folha {{ animation: f0 12s linear infinite; }}
.f1 {{ animation-name: f1; }} .f2 {{ animation-name: f2; }}
.brasa {{ animation: b0 3.4s ease-out infinite; }}
.b1 {{ animation-name: b1; }} .b2 {{ animation-name: b2; }}
.poeira {{ animation: brilha 4s ease-in-out infinite alternate; }}
.estrela {{ animation: brilha 3s ease-in-out infinite alternate; }}
.respira {{ animation: respira 6s ease-in-out infinite alternate; mix-blend-mode: screen; }}
.chama {{ animation: tremula .35s ease-in-out infinite alternate; }}
.varre {{ animation: varre 6s ease-in-out infinite; }}
@keyframes guia {{ from {{ stroke-dashoffset: 46; }} to {{ stroke-dashoffset: -420; }} }}
@keyframes f0 {{ 0% {{ transform: translate(0, 0) rotate(0deg); opacity: 0; }} 10% {{ opacity: .9; }} 50% {{ transform: translate(-9px, 60px) rotate(140deg); }} 100% {{ transform: translate(4px, 125px) rotate(300deg); opacity: 0; }} }}
@keyframes f1 {{ 0% {{ transform: translate(0, 0); opacity: 0; }} 12% {{ opacity: .8; }} 50% {{ transform: translate(10px, 45px); }} 100% {{ transform: translate(-6px, 100px); opacity: 0; }} }}
@keyframes f2 {{ 0% {{ transform: translate(0, 0); opacity: 0; }} 15% {{ opacity: .85; }} 100% {{ transform: translate(-22px, 150px); opacity: 0; }} }}
@keyframes b0 {{ 0% {{ transform: translate(0, 0); opacity: 0; }} 20% {{ opacity: 1; }} 100% {{ transform: translate(-6px, -46px); opacity: 0; }} }}
@keyframes b1 {{ 0% {{ transform: translate(0, 0); opacity: 0; }} 20% {{ opacity: 1; }} 100% {{ transform: translate(8px, -38px); opacity: 0; }} }}
@keyframes b2 {{ 0% {{ transform: translate(0, 0); opacity: 0; }} 25% {{ opacity: 1; }} 100% {{ transform: translate(2px, -58px); opacity: 0; }} }}
@keyframes brilha {{ from {{ opacity: .1; }} to {{ opacity: .9; }} }}
@keyframes respira {{ from {{ opacity: .35; }} to {{ opacity: 1; }} }}
@keyframes tremula {{ from {{ opacity: .75; }} to {{ opacity: 1; }} }}
@keyframes varre {{ 0% {{ transform: translateX(-260px); }} 55%, 100% {{ transform: translateX(760px); }} }}
{REDUZ}
</style></defs>
<image href="{embutir('capa.jpg')}" width="{W}" height="{H}"/>
{estrelas}
<ellipse class="respira" cx="596" cy="104" rx="300" ry="110" fill="url(#respira)"/>
{"".join(raios)}
{poeira}
{"".join(folhas)}
<circle class="chama" cx="{GX}" cy="{GY + 8}" r="16" fill="url(#chamaLuz)"/>
{brasas}
<line x1="172" x2="276" y1="309" y2="309" stroke="url(#fio)" stroke-width="1.2"/><line x1="578" x2="682" y1="309" y2="309" stroke="url(#fio)" stroke-width="1.2"/>
<rect x="279" y="306" width="5" height="5" transform="rotate(45 281.5 308.5)" fill="{OURO}"/>
<rect x="570" y="306" width="5" height="5" transform="rotate(45 572.5 308.5)" fill="{OURO}"/>
<text x="427" y="313" text-anchor="middle" font-size="11" letter-spacing="6" fill="#dcc890" {SERIF}>MACULADO DOS DADOS</text>
<text {texto_nome} fill="{OURO}" opacity=".55" filter="url(#aura)">{nome}</text>
<text {texto_nome} fill="url(#ouro)">{nome}</text>
<g clip-path="url(#cNome)"><rect class="varre" x="0" y="320" width="120" height="36" fill="url(#brilhoMove)"/></g>
<text x="427" y="370" text-anchor="middle" font-size="13" font-style="italic" fill="#d6ccb0" {SERIF}>Análise de Dados · Engenharia de Dados · Business Intelligence</text>
</svg>
'''


# =================================================================== STATUS
def status(d):
    W, H = 854, 318
    esq = [("Nível", "VIII", "semestre 8 de 12"),
           ("Runas", str(d["contribuicoes"]), "contribuições no último ano"),
           ("Repositórios", str(d["repos"]), "públicos"),
           ("Commits", str(d["commits"]), "nos projetos"),
           ("Último sítio de graça", ha_dias(d["dias"]), d["ultimo_repo"]),
           ("Origem", "UNIFESP", "Ciência da Computação + BCT")]
    linhas, alvos = [], []
    y0, passo = 132, 27
    for i, (rot, val, nota) in enumerate(esq):
        y = y0 + i * passo
        alvos.append((36, y))
        linhas.append(f'<text x="48" y="{y}" fill="{AREIA}" font-size="14" {SERIF}>{rot}'
                      f'<tspan fill="{APAGADO}" font-size="11" font-style="italic" dx="8">{escape(nota)}</tspan></text>'
                      f'<text x="404" y="{y}" text-anchor="end" fill="{TEXTO}" font-size="15" {SERIF}>{escape(val)}</text>'
                      f'<line x1="40" x2="404" y1="{y + 9}" y2="{y + 9}" stroke="url(#fio)" stroke-opacity=".5"/>')
    eq_y0 = 108
    for i, (slot, item) in enumerate(EQUIPAMENTO):
        y = eq_y0 + i * passo
        alvos.append((458, y))
        linhas.append(f'<text x="470" y="{y}" fill="{APAGADO}" font-size="12" font-style="italic" {SERIF}>{slot}</text>'
                      f'<text x="818" y="{y}" text-anchor="end" fill="{TEXTO}" font-size="14.5" {SERIF}>{item}</text>'
                      f'<line x1="462" x2="818" y1="{y + 9}" y2="{y + 9}" stroke="url(#fio)" stroke-opacity=".5"/>')
    afin, x = [], 470.0
    for i, (nome, p) in enumerate(d["linguas"]):
        w = 348 * p
        afin.append(f'<rect x="{x:.1f}" y="262" width="{max(w - 2, 1):.1f}" height="3" fill="{["#e3c378", "#8f9a86", "#c98b3a", "#d9cfb6", "#6b6150"][i % 5]}"/>'
                    f'<text x="{x:.1f}" y="282" fill="{AREIA}" font-size="11.5" {SERIF}>{escape(nome)} {p * 100:.0f}%</text>')
        x += w
    n = len(alvos)
    frames = []
    for i, (ax, ay) in enumerate(alvos):
        a, b = i / n * 100, (i + .85) / n * 100
        frames.append(f"{a:.2f}%, {b:.2f}% {{ transform: translate({ax}px, {ay - 6}px); }}")
    css_cursor = ("@keyframes selecao { " + " ".join(frames) +
                  f" 100% {{ transform: translate({alvos[0][0]}px, {alvos[0][1] - 6}px); }} }}")
    atualizado = d["agora"].strftime("%d/%m/%Y")
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Status do Maculado: nível VIII (semestre 8 de 12), {d['contribuicoes']} contribuições no último ano, {d['repos']} repositórios, {d['commits']} commits. Equipamento: Python, pandas, SQL, Power BI, Excel, Git, Docker, Scrum e Kanban.">
<title>Status do Maculado</title>
<defs>{DEFS}
<radialGradient id="fundo" cx=".3" cy=".1" r="1"><stop offset="0" stop-color="#1c1812"/><stop offset=".6" stop-color="#0d0c0a"/><stop offset="1" stop-color="#080706"/></radialGradient>
<linearGradient id="sel" x1="0" x2="1"><stop offset="0" stop-color="{OURO}" stop-opacity="0"/><stop offset=".15" stop-color="{OURO}" stop-opacity=".16"/>
<stop offset=".7" stop-color="{OURO}" stop-opacity=".08"/><stop offset="1" stop-color="{OURO}" stop-opacity="0"/></linearGradient>
<style>
.cursor {{ animation: selecao {n * 2.2:.1f}s steps(1, end) infinite; }}
.pulsa {{ animation: pulsa 1.6s ease-in-out infinite alternate; }}
{css_cursor}
@keyframes pulsa {{ from {{ opacity: .45; }} to {{ opacity: 1; }} }}
{REDUZ}
</style></defs>
<rect width="{W}" height="{H}" rx="6" fill="url(#fundo)"/>
<text x="40" y="40" fill="#d9c48a" font-size="13" letter-spacing="5" {SERIF}>STATUS</text>
<line x1="40" x2="818" y1="52" y2="52" stroke="url(#fio)"/>
<text x="818" y="40" text-anchor="end" fill="{APAGADO}" font-size="11" font-style="italic" {SERIF}>atualizado em {atualizado}</text>
<g class="cursor" transform="translate({alvos[0][0]} {alvos[0][1] - 6})"><rect x="-4" y="-14" width="372" height="24" fill="url(#sel)"/>
<rect class="pulsa" x="-1" y="-5.5" width="6" height="6" transform="rotate(45 2 -2.5)" fill="{OURO}"/></g>
<text x="40" y="84" fill="{TEXTO}" font-size="25" {SERIF}>Richard Carlo Missi</text>
<text x="40" y="104" fill="{OURO}" font-size="13.5" font-style="italic" {SERIF}>Analista de Dados &amp; BI</text>
<text x="470" y="80" fill="#d9c48a" font-size="11" letter-spacing="4" {SERIF}>EQUIPAMENTO</text>
<text x="470" y="248" fill="#d9c48a" font-size="11" letter-spacing="4" {SERIF}>AFINIDADE</text>
<text x="818" y="248" text-anchor="end" fill="{APAGADO}" font-size="11" font-style="italic" {SERIF}>linguagens nos repositórios</text>
{"".join(linhas)}
{"".join(afin)}
<text x="427" y="306" text-anchor="middle" fill="{AREIA}" font-size="12.5" {SERIF}>próxima jornada  <tspan fill="{OURO}">◆</tspan>  <tspan fill="{TEXTO}">estágio em Dados</tspan></text>
</svg>
'''


# ================================================================== CHEFES
def chefe(k, c, d):
    titulo, repo, desc, techs = c
    num = romano(k)
    info = d["por_repo"].get(repo)
    vivo = (f"{info['commits']} commit{'s' if info['commits'] != 1 else ''} · último sítio de graça {info['pushed'].strftime('%d/%m/%Y')}"
            if info else "repositório não encontrado")
    W, H = 854, 124
    t = f'x="427" y="72" text-anchor="middle" font-size="31" {SERIF}'
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Grande inimigo abatido {num}: {titulo}, o projeto {repo}. {escape(desc)}. {vivo}">
<title>Grande inimigo abatido: {titulo}</title>
<defs>{DEFS}
<linearGradient id="faixaV" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#000" stop-opacity="0"/>
<stop offset=".2" stop-color="#050404" stop-opacity=".9"/><stop offset=".8" stop-color="#050404" stop-opacity=".9"/><stop offset="1" stop-color="#000" stop-opacity="0"/></linearGradient>
<linearGradient id="faixaH" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".14" stop-color="#fff"/>
<stop offset=".86" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
<mask id="laterais"><rect width="{W}" height="{H}" fill="url(#faixaH)"/></mask>
<radialGradient id="calor" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="#6b4b14" stop-opacity=".45"/><stop offset="1" stop-color="#6b4b14" stop-opacity="0"/></radialGradient>
<clipPath id="cT"><text {t} letter-spacing="2">{escape(titulo.upper())}</text></clipPath>
<style>
.aura {{ animation: aura 3.2s ease-in-out infinite alternate; }}
.varre {{ animation: varre 7s {-k * 1.1:.1f}s ease-in-out infinite; }}
@keyframes aura {{ from {{ opacity: .25; }} to {{ opacity: .75; }} }}
@keyframes varre {{ 0% {{ transform: translateX(-200px); }} 50%, 100% {{ transform: translateX(900px); }} }}
{REDUZ}
</style></defs>
<g mask="url(#laterais)"><rect width="{W}" height="{H}" fill="url(#faixaV)"/><ellipse cx="427" cy="64" rx="330" ry="46" fill="url(#calor)"/></g>
<text x="427" y="32" text-anchor="middle" font-size="10.5" letter-spacing="6" fill="#cdb77a" {SERIF}>GRANDE INIMIGO ABATIDO · {num}</text>
<text class="aura" {t} letter-spacing="2" fill="{OURO}" filter="url(#aura)">{escape(titulo.upper())}</text>
<text {t} letter-spacing="2" fill="url(#ouro)">{escape(titulo.upper())}</text>
<g clip-path="url(#cT)"><rect class="varre" x="0" y="40" width="90" height="40" fill="url(#brilhoMove)"/></g>
<text x="427" y="94" text-anchor="middle" font-size="13.5" font-style="italic" fill="#d6ccb0" {SERIF}>{escape(desc)}</text>
<text x="427" y="113" text-anchor="middle" font-size="11.5" fill="{APAGADO}" {SERIF}><tspan fill="{AREIA}">{repo}</tspan>  ·  {escape(techs)}  ·  {vivo}</text>
</svg>
'''


# ==================================================================== MAPA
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


def chama(x, y, e=1.0):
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
            pontos.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="1.1" fill="#d8ccaa" fill-opacity=".28"/>')
            continue
        k = math.sqrt(c / maximo)
        furos.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{40 + 20 * k:.0f}" fill="url(#furo)"/>')
        luzes.append(f'<circle class="pulsa" cx="{x:.1f}" cy="{y:.1f}" r="{13 + 8 * k:.1f}" fill="url(#luzDia)" '
                     f'style="animation-delay:{-(wi * .37 + wd * .21) % 3:.2f}s"/>'
                     f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{2.2 + 2.2 * k:.1f}" fill="url(#ouro)" stroke="#3e300c" stroke-width=".6"/>')
    gracas = sorted(ativos, key=lambda t: (t[1], t[0]), reverse=True)[:3]
    fogos = "".join(f'<g class="chama" style="animation-delay:{-i * .13:.2f}s">{chama(*xy(wi, wd - .18))}</g>'
                    for i, (_, _, wi, wd) in enumerate(gracas))
    trilha, comp = "", 0
    cron = sorted(ativos)
    if len(cron) >= 2:
        pts = [xy(wi, wd) for _, _, wi, wd in cron]
        caminho = suave(pts)
        comp = sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)) * 1.15 + 20
        trilha = (f'<path d="{caminho}" fill="none" stroke="{OURO}" stroke-opacity=".85" stroke-width="1.5" stroke-dasharray="1 5" stroke-linecap="round"/>'
                  f'<path class="luz" d="{caminho}" fill="none" stroke="{OURO_CLARO}" stroke-width="2.6" stroke-linecap="round" '
                  f'stroke-dasharray="16 {comp + 60:.0f}"/>')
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
    rotulos = "".join(f'<text x="{min(xy(wi, 0)[0] - 2, X1 - 34):.1f}" y="74" fill="#e6dcc0" font-size="10.5" letter-spacing="2" {SERIF}>{MESES[m - 1]}</text>'
                      for wi, m in inicios)

    def canto(x, y, sx, sy):
        return (f'<path d="M{x} {y + sy * 20} V{y} H{x + sx * 20}" stroke="{OURO}" stroke-width="2" fill="none"/>'
                f'<rect x="{x - 3.5}" y="{y - 3.5}" width="7" height="7" transform="rotate(45 {x} {y})" fill="{OURO}"/>')

    itens = [("p", "dia coberto pela névoa"), ("o", "dia com código: a névoa some"),
             ("g", "sítio de graça: dias mais fortes"), ("t", "trilha: a ordem da jornada")]
    larg = [20 + len(t) * 6.1 for _, t in itens]
    x = (W - sum(larg) - 22 * (len(itens) - 1)) / 2
    legenda = []
    for (tipo, txt), w in zip(itens, larg):
        ic = {"p": f'<circle cx="{x + 6:.1f}" cy="292" r="1.6" fill="{AREIA}" fill-opacity=".6"/>',
              "o": f'<circle cx="{x + 6:.1f}" cy="292" r="4" fill="url(#ouro)"/>',
              "g": chama(x + 6, 298, .62),
              "t": f'<line x1="{x}" x2="{x + 14:.1f}" y1="292" y2="292" stroke="{OURO}" stroke-width="1.5" stroke-dasharray="1 4" stroke-linecap="round"/>'}[tipo]
        legenda.append(f'{ic}<text x="{x + 20:.1f}" y="296" fill="{AREIA}" font-size="11" {SERIF}>{txt}</text>')
        x += w + 22
    if cron:
        n = len(ativos)
        status_txt = (f"{n} dia{'s' if n != 1 else ''} explorado{'s' if n != 1 else ''} no último ano · "
                      f"último sítio de graça {cron[-1][0].strftime('%d/%m')}")
    else:
        status_txt = "nenhum dia explorado ainda · a jornada vai começar"
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Mapa do último ano coberto de névoa: {len(ativos)} de {len(dias)} dias com contribuições revelam o terreno">
<title>Mapa das Terras Intermédias</title>
<defs>{DEFS}
<radialGradient id="furo"><stop offset="0" stop-color="#000"/><stop offset=".45" stop-color="#000" stop-opacity=".95"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>
<radialGradient id="luzDia"><stop offset="0" stop-color="{OURO}" stop-opacity=".55"/><stop offset="1" stop-color="{OURO}" stop-opacity="0"/></radialGradient>
<clipPath id="area"><rect x="{X0}" y="{Y0}" width="{X1 - X0}" height="{Y1 - Y0}" rx="3"/></clipPath>
<image id="nevoa" href="{embutir('nevoa.png')}" x="{X0 - 100}" y="{Y0 - 23}" width="1000" height="260" preserveAspectRatio="none"/>
<mask id="revela" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}"><rect x="{X0}" y="{Y0}" width="{X1 - X0}" height="{Y1 - Y0}" fill="#fff"/>{"".join(furos)}</mask>
<style>
.deriva {{ animation: deriva 46s ease-in-out infinite alternate; }}
.deriva2 {{ animation: deriva 31s ease-in-out infinite alternate-reverse; }}
.pulsa {{ animation: pulsa 3s ease-in-out infinite alternate; }}
.chama {{ transform-box: fill-box; transform-origin: bottom; animation: fogo .45s ease-in-out infinite alternate; }}
.luz {{ animation: viaja 7s linear infinite; }}
.anel {{ transform-box: fill-box; transform-origin: center; animation: anel 2.8s ease-out infinite; }}
@keyframes deriva {{ from {{ transform: translateX(-70px); }} to {{ transform: translateX(70px); }} }}
@keyframes pulsa {{ from {{ opacity: .45; }} to {{ opacity: 1; }} }}
@keyframes fogo {{ from {{ transform: scale(1, 1); }} to {{ transform: scale(.86, 1.12); }} }}
@keyframes anel {{ 0% {{ transform: scale(.2); opacity: 1; }} 100% {{ transform: scale(1.6); opacity: 0; }} }}
@keyframes viaja {{ from {{ stroke-dashoffset: 16; }} to {{ stroke-dashoffset: -{comp:.0f}; }} }}
{REDUZ}
</style></defs>
<rect width="{W}" height="{H}" rx="6" fill="#0b0a08"/>
<text x="{X0}" y="36" fill="#d9c48a" font-size="13" letter-spacing="5" {SERIF}>MAPA DAS TERRAS INTERMÉDIAS</text>
<text x="{X1}" y="36" text-anchor="end" fill="{AREIA}" font-size="12" font-style="italic" {SERIF}>{status_txt}</text>
<g clip-path="url(#area)">
<image href="{embutir('mapa.jpg')}" x="{X0}" y="{Y0}" width="{X1 - X0}" height="{Y1 - Y0}" preserveAspectRatio="none"/>
<g mask="url(#revela)">
<g class="deriva"><use href="#nevoa"/></g>
<g class="deriva2" opacity=".5"><use href="#nevoa" transform="matrix(-1 0 0 1 {2 * X0 + 798} 0)"/></g>
</g>
{"".join(pontos)}
{trilha}
{"".join(luzes)}
{fogos}
{anel}
{rotulos}
</g>
<rect x="{X0}" y="{Y0}" width="{X1 - X0}" height="{Y1 - Y0}" rx="3" fill="none" stroke="{OURO2}" stroke-width="1.5"/>
<rect x="{X0 - 5}" y="{Y0 - 5}" width="{X1 - X0 + 10}" height="{Y1 - Y0 + 10}" rx="5" fill="none" stroke="{OURO2}" stroke-opacity=".35"/>
{canto(X0 - 5, Y0 - 5, 1, 1)}{canto(X1 + 5, Y0 - 5, -1, 1)}{canto(X0 - 5, Y1 + 5, 1, -1)}{canto(X1 + 5, Y1 + 5, -1, -1)}
{"".join(legenda)}
</svg>
'''


# ================================================================ MENSAGEM
def mensagem():
    W, H = 560, 110
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Mensagem no chão: oportunidade adiante. Clique para falar comigo no LinkedIn.">
<title>Mensagem: oportunidade adiante</title>
<defs>
<filter id="brasa" x="-20%" y="-60%" width="140%" height="220%"><feGaussianBlur stdDeviation="3.2"/></filter>
<linearGradient id="laranja" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#ffd9a0"/><stop offset="1" stop-color="#f29a3a"/></linearGradient>
<style>
.aura {{ animation: aura 2.4s ease-in-out infinite alternate; }}
@keyframes aura {{ from {{ opacity: .35; }} to {{ opacity: .9; }} }}
{REDUZ}
</style></defs>
<image href="{embutir('chao.jpg')}" width="{W}" height="{H}"/>
<g transform="translate(280 60) skewX(-14) scale(1 .8)">
<text class="aura" x="0" y="0" text-anchor="middle" font-size="32" font-style="italic" fill="#ff9a3c" filter="url(#brasa)" {SERIF}>Oportunidade adiante</text>
<text x="0" y="0" text-anchor="middle" font-size="32" font-style="italic" fill="url(#laranja)" {SERIF}>Oportunidade adiante</text>
</g>
<text x="280" y="90" text-anchor="middle" font-size="12" fill="#cbb89a" {SERIF}>ler a mensagem  ·  linkedin.com/in/richard-carlo-missi</text>
</svg>
'''


def main():
    pasta = sys.argv[1] if len(sys.argv) > 1 else "assets"
    os.makedirs(pasta, exist_ok=True)
    d = resumir(buscar_dados(), datetime.now(BRT))
    salvar(pasta, "capa.svg", capa())
    salvar(pasta, "status.svg", status(d))
    for k, c in enumerate(CHEFES, 1):
        salvar(pasta, f"chefe{k}.svg", chefe(k, c, d))
    salvar(pasta, "mapa.svg", mapa(d))
    salvar(pasta, "mensagem.svg", mensagem())
    print(f"ok: {d['contribuicoes']} contribuições, {d['repos']} repositórios, {d['commits']} commits, "
          f"linguagens {[(n, round(p * 100)) for n, p in d['linguas']]}, último sítio {d['ultimo_repo']} ({ha_dias(d['dias'])})")


if __name__ == "__main__":
    main()
