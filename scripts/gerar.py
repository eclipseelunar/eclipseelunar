"""Gera os SVGs animados do perfil (tema Império Romano gamificado) com dados ao vivo do GitHub.

Uso: GITHUB_TOKEN=... python scripts/gerar.py assets

Roda todo dia pelo GitHub Actions (.github/workflows/perfil.yml): consulta a API GraphQL,
agrega commits, repositórios e linguagens e redesenha as imagens. Sem token, o script para
com erro e as imagens anteriores continuam no ar.
"""
import json
import math
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from xml.sax.saxutils import escape

LOGIN = os.environ.get("GITHUB_REPOSITORY_OWNER", "eclipseelunar")
BRT = timezone(timedelta(hours=-3))

SERIF = "font-family=\"'Cinzel', 'Trajan Pro', Georgia, 'Times New Roman', serif\""
SANS = "font-family=\"system-ui, -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif\""
MONO = "font-family=\"ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace\""
OURO, OURO2, MARMORE, CARMIM, NOITE, AREIA = "#f5d36b", "#b8860b", "#efe6d2", "#9b1c1c", "#140b08", "#c9b98f"
PALETA_LING = ["#f5d36b", "#d9534f", "#c0761e", "#efe6d2"]
REDUZ = "@media (prefers-reduced-motion: reduce) { * { animation: none !important; } }"
DEFS_OURO = f"""<linearGradient id="ouro" x1="0" x2="0" y1="0" y2="1">
<stop offset="0" stop-color="#fff1b8"/><stop offset=".45" stop-color="{OURO}"/><stop offset="1" stop-color="{OURO2}"/></linearGradient>
<linearGradient id="brilhoMove" x1="0" x2="1">
<stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".55"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>"""

CAMPANHAS = [
    ("I", "A Conquista do Mapa", "geo-raster-pipeline",
     "IBGE + NASA + AWS numa só grade de coordenadas · reprojeção e interpolação com NumPy",
     "Python · NumPy · Pillow · pytest", "+ETL  +geodados  +testes"),
    ("II", "A Fortaleza dos Dados", "server-authoritative-backend",
     "schema versionado, migração sem perda, contador idempotente e rate limiting",
     "Luau · Rojo · StyLua · selene", "+consistência  +estatística  +segurança"),
    ("III", "A Forja Automática", "procedural-render-pipeline",
     "roteiro JSON vira cena 3D por código · cache por hash · fala alinhada palavra a palavra",
     "Python · Blender API · Whisper · ffmpeg", "+automação  +cache  +áudio"),
]
MEDALHAS = [("1M", "1 milhão", "de sorteios testados"), ("0", "0 avisos", "no lint"),
            ("III", "3 fontes", "públicas unidas"), ("-14", "-14 LUFS", "áudio no padrão"),
            ("V", "5 testes", "passando")]
EQUIPAMENTO = [("Gládio", "Python · pandas"), ("Escudo", "SQL · NoSQL"), ("Pilo", "Power BI · Excel"),
               ("Elmo", "Git · Docker"), ("Estandarte", "Scrum · Kanban")]


# ------------------------------------------------------------------ dados
CONSULTA = """query($login: String!) { user(login: $login) {
  contributionsCollection { contributionCalendar { totalContributions } }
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
        "Authorization": f"bearer {token}", "User-Agent": "perfil-legatus-datorum"})
    with urllib.request.urlopen(req, timeout=30) as r:
        resp = json.load(r)
    if "errors" in resp:
        sys.exit(f"erro da API: {resp['errors']}")
    return resp["data"]["user"]


def resumir(u, agora):
    repos = u["repositories"]["nodes"]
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
    }


def ha_dias(n):
    return "hoje" if n == 0 else ("ontem" if n == 1 else f"há {n} dias")


# ------------------------------------------------------------ utilidades SVG
def salvar(pasta, nome, txt):
    with open(os.path.join(pasta, nome), "w", encoding="utf-8", newline="\n") as f:
        f.write(txt)


def louro(cx, cy, r, lado, n=9, cor="url(#ouro)"):
    """Ramo de louro em arco (lado -1 = esquerda, 1 = direita)."""
    out = []
    for i in range(n):
        a = math.radians(200 - i * 17) if lado < 0 else math.radians(-20 + i * 17)
        x, y = cx + r * math.cos(a), cy + r * math.sin(a)
        rot = math.degrees(a) + (90 if lado < 0 else -90) + lado * 35
        out.append(f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{r * .11:.1f}" ry="{r * .26:.1f}" '
                   f'transform="rotate({rot:.0f} {x:.1f} {y:.1f})" fill="{cor}"/>')
    return "".join(out)


def tocha(x, y, atraso):
    return (f'<g transform="translate({x} {y}) scale(1.1)"><g class="chama" style="animation-delay:{atraso}s">'
            f'<path d="M0 0 C-14 -10 -10 -28 0 -46 C10 -28 14 -10 0 0Z" fill="#ff7a18"/>'
            f'<path d="M0 0 C-8 -8 -6 -20 0 -32 C6 -20 8 -8 0 0Z" fill="#ffd36b"/></g>'
            f'<path d="M-16 2 H16 L10 14 H-10Z" fill="#6b4a1f" stroke="{OURO2}"/>'
            f'<rect x="-3" y="14" width="6" height="40" fill="#5a3d18"/></g>')


def soldado(x, y, i):
    """Legionário em silhueta, com pernas que andam e passo que balança."""
    d = f"animation-delay:{-(i % 2) * .35:.2f}s"
    return (f'<g transform="translate({x} {y})"><g class="passo" style="{d}">'
            f'<line x1="9" y1="-46" x2="9" y2="0" stroke="#4a3018" stroke-width="2"/>'
            f'<path d="M9 -53 L11.5 -46 L6.5 -46Z" fill="#d7dde3"/>'
            f'<line class="pe1" style="{d}" x1="-2" y1="-14" x2="-3" y2="0" stroke="#2a1a10" stroke-width="3" stroke-linecap="round"/>'
            f'<line class="pe2" style="{d}" x1="2" y1="-14" x2="3" y2="0" stroke="#2a1a10" stroke-width="3" stroke-linecap="round"/>'
            f'<rect x="-5" y="-30" width="10" height="17" rx="2" fill="#6e1414"/>'
            f'<circle cx="0" cy="-35" r="5" fill="#2a1a10"/>'
            f'<path d="M-6 -35 A6 6 0 0 1 6 -35Z" fill="{OURO2}"/>'
            f'<path d="M-5 -40 Q0 -47 5 -40" stroke="{CARMIM}" stroke-width="3" fill="none"/>'
            f'<rect x="-12" y="-31" width="9" height="23" rx="2.5" fill="{CARMIM}" stroke="#d4a72c"/>'
            f'<circle cx="-7.5" cy="-19.5" r="1.7" fill="{OURO}"/></g></g>')


def aquilifero(x, y):
    """Porta-estandarte com a águia dourada e o vexilo vermelho tremulando."""
    return (f'<g transform="translate({x} {y})"><g class="passo">'
            f'<line x1="8" y1="-56" x2="8" y2="0" stroke="#4a3018" stroke-width="2.5"/>'
            f'<path d="M8 -62 C2 -68 -6 -66 -9 -60 C-3 -62 2 -61 8 -58 C14 -61 19 -62 25 -60 C22 -66 14 -68 8 -62Z" fill="url(#ouro)"/>'
            f'<circle cx="8" cy="-63" r="2.4" fill="url(#ouro)"/>'
            f'<g class="vexilo"><rect x="9" y="-53" width="20" height="15" fill="{CARMIM}" stroke="{OURO2}"/>'
            f'<text x="19" y="-43" text-anchor="middle" font-size="6.5" font-weight="700" fill="{OURO}" {SERIF}>SPQD</text></g>'
            f'<line class="pe1" x1="-2" y1="-14" x2="-3" y2="0" stroke="#2a1a10" stroke-width="3" stroke-linecap="round"/>'
            f'<line class="pe2" x1="2" y1="-14" x2="3" y2="0" stroke="#2a1a10" stroke-width="3" stroke-linecap="round"/>'
            f'<rect x="-5" y="-30" width="10" height="17" rx="2" fill="#6e1414"/>'
            f'<circle cx="0" cy="-35" r="5" fill="#2a1a10"/>'
            f'<path d="M-7 -36 C-7 -44 7 -44 7 -36 L4 -32 L-4 -32Z" fill="#7a5a2a"/></g></g>')


# ===================================================================== CAPA
def capa(d):
    W, H = 854, 384
    import random
    rnd = random.Random(3)
    estrelas = "".join(
        f'<circle class="est" cx="{rnd.uniform(10, W - 10):.0f}" cy="{rnd.uniform(8, 150):.0f}" '
        f'r="{rnd.choice([.6, .9, 1.2])}" fill="#fff" style="animation-delay:{rnd.uniform(0, 4):.1f}s"/>'
        for _ in range(70))
    nuvens = ""
    for k, (y, s, atraso) in enumerate([(60, 1.0, -8), (110, 1.3, -40), (40, .8, -62)]):
        nuvens += (f'<g class="nuvem" style="animation-delay:{atraso}s"><g transform="translate(0 {y}) scale({s})">'
                   f'<ellipse cx="0" cy="0" rx="60" ry="14" fill="#4a1d22" opacity=".45"/>'
                   f'<ellipse cx="-24" cy="-8" rx="30" ry="12" fill="#4a1d22" opacity=".4"/>'
                   f'<ellipse cx="22" cy="-10" rx="34" ry="13" fill="#4a1d22" opacity=".4"/></g></g>')
    colunas = []
    for i in range(8):
        x = 147 + i * 80
        canel = "".join(f'<line x1="{x + 6 + k * 5}" x2="{x + 6 + k * 5}" y1="118" y2="246" stroke="#cbbf9f"/>'
                        for k in range(4))
        colunas.append(f'<rect x="{x}" y="118" width="32" height="128" fill="#d9ceb4"/>{canel}'
                       f'<rect x="{x - 5}" y="110" width="42" height="9" fill="#e9dfc6"/>'
                       f'<rect x="{x - 5}" y="245" width="42" height="7" fill="#e9dfc6"/>')
    legiao = aquilifero(250, 372) + "".join(soldado(214 - i * 30, 372, i) for i in range(8))
    nome = "RICHARD CARLO MISSI"
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Richard Carlo Missi, Legatus Datorum: Análise de Dados, Engenharia de Dados e BI">
<title>Richard Carlo Missi · Legatus Datorum</title>
<defs>{DEFS_OURO}
<linearGradient id="ceu" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#0d0714"/><stop offset=".55" stop-color="#2a0f12"/><stop offset=".82" stop-color="#6a2410"/><stop offset="1" stop-color="#140b08"/></linearGradient>
<radialGradient id="sol" cx=".5" cy="1"><stop offset="0" stop-color="#ffb347" stop-opacity=".55"/><stop offset="1" stop-color="#ffb347" stop-opacity="0"/></radialGradient>
<linearGradient id="chao" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#8a3a12"/><stop offset=".25" stop-color="#3a160b"/><stop offset="1" stop-color="#140b08"/></linearGradient>
<linearGradient id="sombra" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".55"/></linearGradient>
<clipPath id="txt"><text x="427" y="300" text-anchor="middle" font-size="40" font-weight="700" letter-spacing="6" {SERIF}>{nome}</text></clipPath>
<clipPath id="moldura"><rect width="{W}" height="{H}" rx="14"/></clipPath>
<style>
.est {{ animation: pisca 3s ease-in-out infinite alternate; }}
.nuvem {{ animation: vento 80s linear infinite; }}
.chama {{ transform-box: fill-box; transform-origin: bottom; animation: fogo .35s ease-in-out infinite alternate; }}
.halo {{ animation: pulso 2.6s ease-in-out infinite alternate; }}
.varre {{ animation: varre 4.5s ease-in-out infinite; }}
.marcha {{ animation: marcha 24s linear infinite; }}
.passo {{ animation: passo .35s ease-in-out infinite alternate; }}
.pe1, .pe2 {{ transform-box: fill-box; transform-origin: top; animation: perna .35s ease-in-out infinite alternate; }}
.pe2 {{ animation-direction: alternate-reverse; }}
.vexilo {{ transform-box: fill-box; transform-origin: left; animation: tremula .6s ease-in-out infinite alternate; }}
@keyframes pisca {{ from {{ opacity: .15; }} to {{ opacity: .9; }} }}
@keyframes vento {{ from {{ transform: translateX(-160px); }} to {{ transform: translateX(1020px); }} }}
@keyframes fogo {{ from {{ transform: scale(1, 1); }} to {{ transform: scale(.88, 1.12); }} }}
@keyframes pulso {{ from {{ opacity: .3; }} to {{ opacity: .85; }} }}
@keyframes varre {{ 0% {{ transform: translateX(-500px); }} 60%, 100% {{ transform: translateX(900px); }} }}
@keyframes marcha {{ from {{ transform: translateX(-300px); }} to {{ transform: translateX(900px); }} }}
@keyframes passo {{ from {{ transform: translateY(0); }} to {{ transform: translateY(-2px); }} }}
@keyframes perna {{ from {{ transform: rotate(-18deg); }} to {{ transform: rotate(18deg); }} }}
@keyframes tremula {{ from {{ transform: skewY(0deg) scaleX(1); }} to {{ transform: skewY(8deg) scaleX(.9); }} }}
text {{ font-variant-numeric: lining-nums; }}
{REDUZ}
</style></defs>
<g clip-path="url(#moldura)">
<rect width="{W}" height="{H}" fill="url(#ceu)"/>
{estrelas}
<ellipse cx="427" cy="318" rx="430" ry="200" fill="url(#sol)"/>
{nuvens}
<g opacity=".92">
<path d="M120 106 L427 38 L734 106Z" fill="#e9dfc6"/><path d="M146 100 L427 48 L708 100Z" fill="#cdbf9e"/>
<rect x="120" y="100" width="614" height="12" fill="#efe6d2"/>
{"".join(colunas)}
<rect x="110" y="252" width="634" height="8" fill="#e9dfc6"/><rect x="100" y="260" width="654" height="8" fill="#d9ceb4"/>
<rect x="110" y="38" width="634" height="230" fill="url(#sombra)"/>
</g>
<g class="halo"><circle cx="427" cy="80" r="30" fill="{OURO}" opacity=".2"/></g>
<circle cx="427" cy="80" r="21" fill="#1a0e0a" stroke="{OURO2}"/>{louro(427, 80, 33, -1)}{louro(427, 80, 33, 1)}
<text x="427" y="86" text-anchor="middle" font-size="17" font-weight="700" fill="url(#ouro)" {SERIF}>VIII</text>
{tocha(52, 214, 0)}{tocha(802, 214, .17)}
<rect x="190" y="150" width="474" height="94" rx="6" fill="{NOITE}" fill-opacity=".72" stroke="{OURO2}" stroke-opacity=".6"/>
<text x="427" y="182" text-anchor="middle" font-size="13" letter-spacing="5" fill="{OURO}" {SERIF}>— LEGATVS DATORVM —</text>
<text x="427" y="212" text-anchor="middle" font-size="17" fill="{MARMORE}" {SANS}>Análise de Dados · Engenharia de Dados · BI</text>
<text x="427" y="234" text-anchor="middle" font-size="12" fill="{AREIA}" {SANS}>Ciência da Computação · UNIFESP · semestre VIII de XII</text>
<text x="427" y="300" text-anchor="middle" font-size="40" font-weight="700" letter-spacing="6" fill="url(#ouro)" stroke="#5a3d10" stroke-width=".6" {SERIF}>{nome}</text>
<g clip-path="url(#txt)"><rect class="varre" x="0" y="262" width="160" height="50" fill="url(#brilhoMove)"/></g>
<rect x="0" y="318" width="{W}" height="{H - 318}" fill="url(#chao)"/>
<line x1="0" x2="{W}" y1="318.5" y2="318.5" stroke="#ffb347" stroke-opacity=".5"/>
<g class="marcha">{legiao}</g>
</g>
<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="14" fill="none" stroke="{OURO2}" stroke-opacity=".5"/>
</svg>
'''


# ================================================================== DIÁRIO
def diario(d):
    CW, TOTAL = 8.43, 24.0
    linhas = [
        [("> ", OURO), ("legião ", "#e8a091"), ("UNIFESP · Ciência da Computação + BCT", MARMORE)],
        [("> ", OURO), ("classe ", "#e8a091"), ("Analista de Dados & BI · nível VIII", MARMORE)],
        [("> ", OURO), ("arsenal ", "#e8a091"), ("Python · SQL · Power BI · pandas · NumPy", MARMORE)],
        [("> ", OURO), ("glória ", "#e8a091"), (f"{d['contribuicoes']} contribuições no último ano · {d['repos']} repositórios", MARMORE)],
        [("> ", OURO), ("última marcha ", "#e8a091"), (f"{d['ultimo_repo']} · {ha_dias(d['dias'])}", MARMORE)],
        [("> ", OURO), ("próxima missão ", "#e8a091"), ("estágio em Dados", OURO)],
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
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="854" height="{H}" viewBox="0 0 854 {H}" {MONO} font-size="14" role="img" aria-label="Diário de campanha: legião UNIFESP, classe Analista de Dados e BI, {d['contribuicoes']} contribuições no último ano, próxima missão estágio em Dados">
<title>Diário de campanha</title>
<style>{chr(10).join(css)}
.cur {{ animation: pisca 1s steps(1) infinite; }}
@keyframes pisca {{ 50% {{ opacity: 0; }} }}
@media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; }} clipPath rect {{ width: 900px; }} }}</style>
<rect x="1" y="1" width="852" height="{H - 2}" rx="12" fill="#120a07" stroke="{OURO2}" stroke-opacity=".7"/>
<path d="M1 36 V13 Q1 1 13 1 H841 Q853 1 853 13 V36Z" fill="#22140d"/>
<line x1="1" x2="853" y1="36" y2="36" stroke="{OURO2}" stroke-opacity=".5"/>
<circle cx="22" cy="18" r="5" fill="{CARMIM}"/><circle cx="40" cy="18" r="5" fill="{OURO2}"/><circle cx="58" cy="18" r="5" fill="#6b8e23"/>
<text x="427" y="23" text-anchor="middle" fill="{AREIA}" font-size="12" letter-spacing="3" {SERIF}>DIÁRIO DE CAMPANHA</text>
{chr(10).join(corpo)}
</svg>
'''


# =================================================================== FICHA
ICONES = {
    "Gládio": '<path d="M0 -11 L3 4 L0 7 L-3 4Z" fill="#dfe6ee"/><rect x="-6" y="5" width="12" height="2.5" fill="{o}"/><rect x="-1.2" y="7" width="2.4" height="5" fill="#7a4f22"/>',
    "Escudo": '<rect x="-7" y="-10" width="14" height="20" rx="4" fill="#9b1c1c" stroke="{o}"/><circle r="2.6" fill="{o}"/>',
    "Pilo": '<line x1="-9" y1="9" x2="8" y2="-8" stroke="#a0703a" stroke-width="2"/><path d="M8 -8 L12 -12 L6 -10Z" fill="#dfe6ee"/>',
    "Elmo": '<path d="M-8 6 C-8 -8 8 -8 8 6 L4 6 L4 0 L-4 0 L-4 6Z" fill="{o}"/><path d="M-6 -6 C-2 -14 6 -14 9 -9" stroke="#9b1c1c" stroke-width="3" fill="none"/>',
    "Estandarte": '<line x1="0" y1="-11" x2="0" y2="11" stroke="#a0703a" stroke-width="2"/><rect x="0" y="-10" width="11" height="9" fill="#9b1c1c"/><circle cx="0" cy="-11" r="2" fill="{o}"/>',
}


def ficha(d):
    W, H = 854, 356
    xp = 8 / 12
    # linguagens: barra empilhada
    seg, leg, x = [], [], 548.0
    for i, (nome, p) in enumerate(d["linguas"]):
        w = 278 * p
        cor = PALETA_LING[i] if nome != "Outras" else "#6b5a4a"
        seg.append(f'<rect class="lang" style="animation-delay:{i * .25:.2f}s" x="{x:.1f}" y="200" width="{max(w, 1.5):.1f}" height="12" fill="{cor}"/>')
        x += w
        lx = 548 + (i % 3) * 96
        ly = 232 + (i // 3) * 18
        leg.append(f'<circle cx="{lx + 4}" cy="{ly - 4}" r="4" fill="{cor}"/>'
                   f'<text x="{lx + 12}" y="{ly}" fill="{AREIA}" font-size="11" {SANS}>{escape(nome)} {p * 100:.0f}%</text>')
    stats = [("Contribuições no último ano", str(d["contribuicoes"])),
             ("Repositórios públicos", str(d["repos"])),
             ("Última marcha", ha_dias(d["dias"]))]
    linhas_st = "".join(
        f'<text x="548" y="{108 + i * 24}" fill="{AREIA}" font-size="12.5" {SANS}>{rot}</text>'
        f'<text x="826" y="{108 + i * 24}" text-anchor="end" fill="{OURO}" font-size="14" font-weight="700" {SANS}>{val}</text>'
        f'<line x1="548" x2="826" y1="{115 + i * 24}" y2="{115 + i * 24}" stroke="#3a2818"/>'
        for i, (rot, val) in enumerate(stats))
    chips, css_chip = [], []
    for i, (nome, desc) in enumerate(EQUIPAMENTO):
        cx = 24 + i * 163
        ini, fim = i * 20, i * 20 + 16
        css_chip.append(f"@keyframes g{i} {{ 0%, {ini}% {{ opacity: 0; }} {ini + 3}%, {fim - 3}% {{ opacity: 1; }} {fim}%, 100% {{ opacity: 0; }} }}")
        ic = ICONES[nome].replace("{o}", OURO)
        chips.append(f'<rect x="{cx}" y="284" width="154" height="50" rx="7" fill="#1c120c" stroke="#4a3418"/>'
                     f'<rect x="{cx}" y="284" width="154" height="50" rx="7" fill="{OURO}" fill-opacity=".08" stroke="{OURO}" '
                     f'stroke-width="1.5" style="animation: g{i} 10s linear infinite"/>'
                     f'<g transform="translate({cx + 20} 309)">{ic}</g>'
                     f'<text x="{cx + 38}" y="304" fill="{OURO}" font-size="13" font-weight="700" {SERIF}>{nome}</text>'
                     f'<text x="{cx + 38}" y="322" fill="#d8ccb0" font-size="11" {SANS}>{desc}</text>')
    atualizado = d["agora"].strftime("%d/%m/%Y")
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Ficha do legionário: Analista de Dados e BI, nível VIII, {d['contribuicoes']} contribuições no último ano, {d['repos']} repositórios públicos">
<title>Ficha do legionário</title>
<defs>{DEFS_OURO}
<linearGradient id="fundo" x1="0" x2="1" y1="0" y2="1"><stop offset="0" stop-color="#1d120c"/><stop offset="1" stop-color="#2b1610"/></linearGradient>
<linearGradient id="xp" x1="0" x2="1"><stop offset="0" stop-color="#7a1414"/><stop offset="1" stop-color="#e0533a"/></linearGradient>
<clipPath id="cxp"><rect x="190" y="200" width="320" height="18" rx="9"/></clipPath>
<clipPath id="clang"><rect x="548" y="200" width="278" height="12" rx="6"/></clipPath>
<style>
.barra {{ transform-box: fill-box; transform-origin: left; animation: enche 9s cubic-bezier(.2,.7,.2,1) infinite; }}
.lang {{ transform-box: fill-box; transform-origin: left; animation: enche 9s ease-out infinite; }}
.boss {{ animation: gira 14s linear infinite; transform-box: fill-box; transform-origin: center; }}
.varre {{ animation: varre 3s ease-in-out infinite; }}
.vivo {{ animation: pulso 1.4s ease-in-out infinite alternate; }}
@keyframes enche {{ 0% {{ transform: scaleX(0); }} 22%, 88% {{ transform: scaleX(1); }} 100% {{ transform: scaleX(0); }} }}
@keyframes gira {{ to {{ transform: rotate(360deg); }} }}
@keyframes varre {{ 0% {{ transform: translateX(-120px); }} 60%, 100% {{ transform: translateX(400px); }} }}
@keyframes pulso {{ from {{ opacity: .25; }} to {{ opacity: 1; }} }}
{chr(10).join(css_chip)}
text {{ font-variant-numeric: lining-nums; }}
{REDUZ}
</style></defs>
<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="14" fill="url(#fundo)" stroke="{OURO2}" stroke-width="2"/>
<rect x="9" y="9" width="{W - 18}" height="{H - 18}" rx="10" fill="none" stroke="{OURO2}" stroke-opacity=".35"/>
<text x="28" y="44" fill="{OURO}" font-size="14" letter-spacing="4" {SERIF}>FICHA DO LEGIONÁRIO</text>
<text x="826" y="44" text-anchor="end" fill="#8a7a5a" font-size="11" {SANS}>atualizada em {atualizado}</text>
<line x1="28" x2="826" y1="56" y2="56" stroke="{OURO2}" stroke-opacity=".4"/>
<g transform="translate(96 166)">
<path d="M-58 -82 Q0 -98 58 -82 L58 82 Q0 98 -58 82Z" fill="{CARMIM}" stroke="url(#ouro)" stroke-width="4"/>
<path d="M-44 -66 Q0 -78 44 -66 L44 66 Q0 78 -44 66Z" fill="none" stroke="{OURO}" stroke-opacity=".5" stroke-width="1.5"/>
<g class="boss"><circle r="24" fill="url(#ouro)"/><path d="M0 -20 L5 -5 L20 0 L5 5 L0 20 L-5 5 L-20 0 L-5 -5Z" fill="#8a6414"/></g>
<text y="-40" text-anchor="middle" font-size="16" font-weight="700" fill="{OURO}" {SERIF}>R·C·M</text>
<text y="56" text-anchor="middle" font-size="12" font-weight="700" fill="{OURO}" letter-spacing="2" {SERIF}>SPQD</text>
</g>
<text x="190" y="96" fill="{MARMORE}" font-size="25" font-weight="700" {SERIF}>Richard Carlo Missi</text>
<text x="190" y="122" fill="{AREIA}" font-size="13" {SANS}>Classe: <tspan fill="{OURO}" font-weight="700">Analista de Dados &amp; BI</tspan></text>
<text x="190" y="144" fill="{AREIA}" font-size="13" {SANS}>Legião: <tspan fill="{MARMORE}">UNIFESP · Computação + BCT</tspan></text>
<text x="190" y="166" fill="{AREIA}" font-size="13" {SANS}>Idiomas: <tspan fill="{MARMORE}">Português · Inglês (B2)</tspan></text>
<text x="190" y="192" fill="{OURO}" font-size="12" font-weight="700" letter-spacing="2" {SANS}>NÍVEL VIII</text>
<text x="510" y="192" text-anchor="end" fill="{AREIA}" font-size="11" {SANS}>XP: semestre 8 de 12</text>
<rect x="190" y="200" width="320" height="18" rx="9" fill="#0f0906" stroke="#4a3418"/>
<g clip-path="url(#cxp)"><rect class="barra" x="190" y="200" width="{320 * xp:.0f}" height="18" fill="url(#xp)"/>
<rect class="varre" x="190" y="200" width="60" height="18" fill="url(#brilhoMove)"/></g>
<text x="350" y="213" text-anchor="middle" fill="#fff" font-size="11" font-weight="700" {SANS}>{xp * 100:.0f}%</text>
<text x="190" y="248" fill="{AREIA}" font-size="12" {SANS}>Campanhas vencidas: <tspan fill="{OURO}" font-weight="700">III</tspan>  ·  Próxima: <tspan fill="{MARMORE}">estágio em Dados</tspan></text>
<circle class="vivo" cx="552" cy="76" r="4" fill="#3fb950"/>
<text x="562" y="80" fill="{OURO}" font-size="12" letter-spacing="2" {SERIF}>BATALHA · AO VIVO</text>
{linhas_st}
<text x="548" y="190" fill="{AREIA}" font-size="12" {SANS}>Linguagens nos repositórios</text>
<rect x="548" y="200" width="278" height="12" rx="6" fill="#0f0906"/>
<g clip-path="url(#clang)">{"".join(seg)}</g>
{"".join(leg)}
<line x1="28" x2="826" y1="270" y2="270" stroke="{OURO2}" stroke-opacity=".3"/>
{"".join(chips)}
</svg>
'''


# =============================================================== CAMPANHAS
def campanha(k, c, d):
    num, titulo, repo, desc, techs, recompensa = c
    info = d["por_repo"].get(repo)
    vivo = (f"{info['commits']} commit{'s' if info['commits'] != 1 else ''} · última marcha {info['pushed'].strftime('%d/%m/%Y')}" if info else "repositório não encontrado")
    W, H = 854, 146
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Campanha {num}: {titulo} ({repo}), vencida. {vivo}">
<title>Campanha {num}: {titulo}</title>
<defs>
<linearGradient id="perg" x1="0" x2="1"><stop offset="0" stop-color="#e9dcbc"/><stop offset=".5" stop-color="#f3e9d0"/><stop offset="1" stop-color="#e2d2ad"/></linearGradient>
<style>
.selo {{ transform-box: fill-box; transform-origin: center; animation: bate 2.4s ease-in-out infinite alternate; }}
.vic {{ transform-box: fill-box; transform-origin: center; animation: carimba 7s {k * .9:.1f}s cubic-bezier(.3,1.6,.5,1) infinite; }}
.estrada {{ animation: anda 1.2s linear infinite; }}
@keyframes bate {{ from {{ transform: scale(1); }} to {{ transform: scale(1.06); }} }}
@keyframes carimba {{ 0% {{ opacity: 0; transform: scale(1.9) rotate(-14deg); }} 7% {{ opacity: 1; transform: scale(1); }}
  88% {{ opacity: 1; transform: scale(1); }} 96%, 100% {{ opacity: 0; transform: scale(1); }} }}
@keyframes anda {{ to {{ stroke-dashoffset: -24; }} }}
text {{ font-variant-numeric: lining-nums; }}
{REDUZ}
</style></defs>
<path d="M14 6 H840 Q848 6 848 14 V132 Q848 140 840 140 H14 Q6 140 6 132 V14 Q6 6 14 6Z" fill="url(#perg)" stroke="#8a6a3a" stroke-width="1.5"/>
<g class="selo"><circle cx="66" cy="66" r="38" fill="{CARMIM}"/><circle cx="66" cy="66" r="31" fill="none" stroke="#e8b4a0" stroke-opacity=".6" stroke-dasharray="3 3"/>
<text x="66" y="76" text-anchor="middle" font-size="28" font-weight="700" fill="#f6dccb" {SERIF}>{num}</text></g>
<text x="124" y="34" fill="#7a1414" font-size="11" font-weight="700" letter-spacing="3" {SANS}>CAMPANHA {num}</text>
<text x="124" y="60" fill="#2a1a0c" font-size="21" font-weight="700" {SERIF}>{titulo}</text>
<text x="124" y="82" fill="#4a3620" font-size="12.5" {SANS}>{escape(desc)}</text>
<text x="124" y="103" fill="#6b5233" font-size="12" {SANS}><tspan font-weight="700">{repo}</tspan>  ·  {techs}</text>
<text x="124" y="124" fill="#7a1414" font-size="11.5" font-weight="600" {SANS}>⚑ {vivo}</text>
<text x="826" y="34" text-anchor="end" fill="#7a5a20" font-size="11" {SANS}>Recompensa</text>
<text x="826" y="52" text-anchor="end" fill="#5a3d10" font-size="12" font-weight="700" {SANS}>{recompensa}</text>
<g class="vic"><rect x="712" y="72" width="114" height="34" rx="4" fill="none" stroke="#2f7a3a" stroke-width="2.5" transform="rotate(-6 769 89)"/>
<text x="769" y="95" text-anchor="middle" fill="#2f7a3a" font-size="17" font-weight="700" letter-spacing="2" transform="rotate(-6 769 89)" {SERIF}>VICTORIA</text></g>
<line class="estrada" x1="420" x2="836" y1="130" y2="130" stroke="#b8860b" stroke-width="2.5" stroke-dasharray="3 9" stroke-linecap="round" opacity=".7"/>
</svg>
'''


# ============================================================== CONQUISTAS
def conquistas():
    W, H = 854, 200
    med, clips = [], []
    for i, (sim, t1, t2) in enumerate(MEDALHAS):
        cx = 95 + i * 166
        dentes = "".join(f'<circle cx="{cx + 46 * math.cos(math.radians(a)):.1f}" cy="{86 + 46 * math.sin(math.radians(a)):.1f}" r="3" fill="{OURO2}"/>'
                         for a in range(0, 360, 15))
        clips.append(f'<clipPath id="m{i}"><circle cx="{cx}" cy="86" r="44"/></clipPath>')
        med.append(f'<g class="balanca" style="transform-origin:{cx}px 22px; animation-delay:{-i * .45:.2f}s">'
                   f'<path d="M{cx - 18} 22 L{cx - 6} 50 L{cx + 6} 50 L{cx + 18} 22Z" fill="{CARMIM}"/>'
                   f'{dentes}<circle cx="{cx}" cy="86" r="44" fill="url(#ouro)"/>'
                   f'<circle cx="{cx}" cy="86" r="35" fill="none" stroke="#8a6414" stroke-width="1.5"/>'
                   f'{louro(cx, 86, 30, -1, 6, "#a87a16")}{louro(cx, 86, 30, 1, 6, "#a87a16")}'
                   f'<text x="{cx}" y="{93 if len(sim) < 3 else 92}" text-anchor="middle" font-size="{20 if len(sim) < 3 else 17}" font-weight="700" fill="#5a3d10" {SERIF}>{sim}</text>'
                   f'<g clip-path="url(#m{i})"><rect class="varre" x="{cx - 90}" y="40" width="40" height="92" fill="url(#brilhoMove)" style="animation-delay:{i * .5:.1f}s"/></g></g>'
                   f'<text x="{cx}" y="160" text-anchor="middle" font-size="14" font-weight="700" fill="{OURO}" {SERIF}>{t1}</text>'
                   f'<text x="{cx}" y="178" text-anchor="middle" font-size="11.5" fill="{AREIA}" {SANS}>{t2}</text>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Condecorações: 1 milhão de sorteios testados, 0 avisos no lint, 3 fontes públicas unidas, áudio a -14 LUFS, 5 testes passando">
<title>Condecorações</title>
<defs>{DEFS_OURO}{"".join(clips)}
<style>
.balanca {{ transform-box: view-box; animation: balanca 2.6s ease-in-out infinite alternate; }}
.varre {{ animation: varre 3s ease-in-out infinite; }}
@keyframes balanca {{ from {{ transform: rotate(-5deg); }} to {{ transform: rotate(5deg); }} }}
@keyframes varre {{ 0% {{ transform: translateX(0); }} 50%, 100% {{ transform: translateX(180px); }} }}
text {{ font-variant-numeric: lining-nums; }}
{REDUZ}
</style></defs>
<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="14" fill="#1a100b" stroke="{OURO2}" stroke-opacity=".6"/>
<line x1="20" x2="834" y1="22" y2="22" stroke="{OURO2}" stroke-opacity=".5" stroke-width="2"/>
{"".join(med)}
</svg>
'''


# ============================================================== MENSAGEIRO
def mensageiro():
    W, H = 520, 84
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Enviar mensagem no LinkedIn">
<title>Mensageiro: LinkedIn</title>
<defs>{DEFS_OURO}
<clipPath id="bt"><rect x="6" y="6" width="{W - 12}" height="{H - 12}" rx="12"/></clipPath>
<style>
.aura {{ animation: aura 2s ease-in-out infinite alternate; }}
.varre {{ animation: varre 3.2s ease-in-out infinite; }}
.selo {{ transform-box: fill-box; transform-origin: center; animation: ginga 1.8s ease-in-out infinite alternate; }}
@keyframes aura {{ from {{ stroke-opacity: .25; }} to {{ stroke-opacity: .9; }} }}
@keyframes varre {{ 0% {{ transform: translateX(-140px); }} 55%, 100% {{ transform: translateX({W + 40}px); }} }}
@keyframes ginga {{ from {{ transform: rotate(-8deg); }} to {{ transform: rotate(8deg); }} }}
text {{ font-variant-numeric: lining-nums; }}
{REDUZ}
</style></defs>
<rect class="aura" x="2" y="2" width="{W - 4}" height="{H - 4}" rx="15" fill="none" stroke="{OURO}" stroke-width="3"/>
<rect x="6" y="6" width="{W - 12}" height="{H - 12}" rx="12" fill="#1a100b" stroke="{OURO2}"/>
<g clip-path="url(#bt)"><rect class="varre" x="0" y="0" width="90" height="{H}" fill="url(#brilhoMove)" opacity=".5"/></g>
<g class="selo"><rect x="28" y="22" width="40" height="40" rx="8" fill="#0a66c2"/>
<text x="48" y="51" text-anchor="middle" font-size="24" font-weight="800" fill="#fff" {SANS}>in</text></g>
<text x="88" y="38" fill="{OURO}" font-size="17" font-weight="700" letter-spacing="3" {SERIF}>ENVIAR MENSAGEM</text>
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
    for k, c in enumerate(CAMPANHAS, 1):
        salvar(pasta, f"campanha{k}.svg", campanha(k, c, d))
    salvar(pasta, "conquistas.svg", conquistas())
    salvar(pasta, "mensageiro.svg", mensageiro())
    print(f"ok: {d['contribuicoes']} contribuições, {d['repos']} repositórios, "
          f"linguagens {[(n, round(p * 100)) for n, p in d['linguas']]}, última marcha {d['ultimo_repo']} ({ha_dias(d['dias'])})")


if __name__ == "__main__":
    main()
