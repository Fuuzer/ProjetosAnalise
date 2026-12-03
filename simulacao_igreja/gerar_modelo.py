"""
Simulação de receitas mensais de uma igreja (~300 membros).

Gera simulacao_receitas_igreja.xlsx com:
  - Premissas (todas editáveis, em azul)
  - Renda (distribuição de pessoas com renda por faixa salarial)
  - Receita (3 cenários lado a lado, fórmulas vivas)
  - Sensibilidade (% dizimistas x nível de renda)
  - Monte Carlo (faixa provável P10-P90, valores estáticos gerados aqui)
  - Notas (método, fontes, limitações)

Uso: python3 gerar_modelo.py
"""
from pathlib import Path

import numpy as np
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

SAIDA = Path(__file__).with_name("simulacao_receitas_igreja.xlsx")

# ---------------------------------------------------------------------------
# Premissas (fonte única: usadas no Excel e no Monte Carlo)
# ---------------------------------------------------------------------------
SM = 1621  # Decreto 12.797/2025
DOMINGOS, SEXTAS, SEMANAS_ANO = 4, 4, 52
PCT_SOLTEIROS_HOMENS = 0.50
DIZIMO = 0.10

# tipo, domicílios, adultos/dom, crianças/dom
COMPOSICAO = [
    ("Casais com filhos pequenos", 55, 2, 2),
    ("Casais sem filhos (recém-casados / filhos já adultos)", 10, 2, 0),
    ("Mães/pais solo com filhos", 10, 1, 2),
    ("Solteiros (jovens adultos, viúvos)", 30, 1, 0),
]
META_MEMBROS = 300

FAIXAS = [  # nome, de (SM), até (SM), fator líquido (INSS + IR 2026 c/ isenção até R$ 5 mil)
    ("F1 Até 1 SM", 0.5, 1, 0.95),
    ("F2 1 a 2 SM", 1, 2, 0.92),
    ("F3 2 a 3 SM", 2, 3, 0.91),
    ("F4 3 a 5 SM", 3, 5, 0.87),
    ("F5 5 a 10 SM", 5, 10, 0.77),
    ("F6 Acima de 10 SM", 10, 16, 0.74),
]

# perfil, origem (índice em COMPOSICAO), % com renda, distribuição por faixa F1..F6
PERFIS = [
    ("Homens casados", (0, 1), 0.95, [0.12, 0.40, 0.23, 0.15, 0.07, 0.03]),
    ("Mulheres casadas com filhos", (0,), 0.50, [0.40, 0.35, 0.13, 0.08, 0.03, 0.01]),
    ("Mulheres casadas sem filhos", (1,), 0.80, [0.20, 0.35, 0.20, 0.15, 0.07, 0.03]),
    ("Mães/pais solo", (2,), 0.85, [0.35, 0.40, 0.13, 0.08, 0.03, 0.01]),
    ("Solteiros", (3,), 0.70, [0.30, 0.40, 0.15, 0.10, 0.04, 0.01]),
]

# premissa, conservador, base, otimista, formato, racional
CENARIOS = [
    ("% domicílios dizimistas fiéis (10% do líquido)", 0.35, 0.45, 0.55, "pct",
     "Datafolha 2022: 42% dos evangélicos dizem contribuir sempre. Membros ativos tendem a ficar acima disso."),
    ("% domicílios dizimistas irregulares", 0.25, 0.25, 0.25, "pct",
     "Dão em alguns meses ou sobre parte da renda."),
    ("% da renda líquida dada pelos irregulares", 0.03, 0.04, 0.05, "pct",
     "Equivale a dizimar 3 a 5 meses por ano."),
    ("Frequência média no domingo (% dos domicílios)", 0.65, 0.75, 0.85, "pct",
     "Nem todo membro vai a todo culto (viagem, doença de criança, escala)."),
    ("% dos domicílios presentes que ofertam", 0.50, 0.60, 0.70, "pct",
     "Oferta é por família (um envelope/PIX por casa)."),
    ("Oferta média por domicílio ofertante (R$/domingo)", 15, 20, 30, "brl",
     "Ticket típico de PIX/envelope em igreja de bairro."),
    ("% dos homens presentes na sexta", 0.30, 0.40, 0.50, "pct",
     "Culto em dia útil, à noite: adesão menor que domingo."),
    ("Oferta média por homem (R$/sexta)", 10, 15, 25, "brl",
     "Oferta individual, menor que a familiar de domingo."),
    ("Multiplicador do nível de renda", 0.85, 1.00, 1.15, "num",
     "Ajusta a renda à realidade local (periferia < 1; bairro de classe média > 1)."),
]

# ---------------------------------------------------------------------------
# Estilos
# ---------------------------------------------------------------------------
AZUL = Font(color="0000CC")
NEGRITO = Font(bold=True)
TITULO = Font(bold=True, size=14)
CAB = PatternFill("solid", fgColor="DDEBF7")
INPUT = PatternFill("solid", fgColor="FFF2CC")
TOTAL = PatternFill("solid", fgColor="E2EFDA")
FINO = Side(style="thin", color="999999")
BORDA = Border(top=FINO, bottom=FINO, left=FINO, right=FINO)
FMT_BRL = 'R$ #,##0;-R$ #,##0'
FMT_PCT = '0%'
FMT_PCT1 = '0.0%'
FMT_NUM = '#,##0'
FMT_NUM1 = '#,##0.0'
FMT_DEC = '0.00'


def cab(ws, row, valores, col=2):
    for i, v in enumerate(valores):
        c = ws.cell(row=row, column=col + i, value=v)
        c.font = NEGRITO
        c.fill = CAB
        c.border = BORDA
        c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")


def inp(cell, valor, fmt=None):
    cell.value = valor
    cell.font = AZUL
    cell.fill = INPUT
    cell.border = BORDA
    if fmt:
        cell.number_format = fmt


def frm(cell, formula, fmt=None, bold=False):
    cell.value = formula
    cell.border = BORDA
    if fmt:
        cell.number_format = fmt
    if bold:
        cell.font = NEGRITO


def larguras(ws, mapa):
    for col, w in mapa.items():
        ws.column_dimensions[col].width = w


# ---------------------------------------------------------------------------
# Monte Carlo
# ---------------------------------------------------------------------------
def tri(rng, a, b, c, n):
    lo, hi = min(a, c), max(a, c)
    if lo == hi:
        return np.full(n, b, dtype=float)
    return rng.triangular(lo, b, hi, n)


def lognormal_media(rng, media, size, sigma=0.6):
    mu = np.log(media) - sigma**2 / 2
    return rng.lognormal(mu, sigma, size)


def monte_carlo(n=20000, seed=42):
    rng = np.random.default_rng(seed)
    p = {i: tri(rng, c[1], c[2], c[3], n) for i, c in enumerate(CENARIOS)}
    p_fiel, p_irr, taxa_irr, freq_dom, pct_oferta, ticket_dom, freq_sex, ticket_sex, mult = (
        p[i] for i in range(9))

    # Monta adultos: (domicílio, perfil)
    adultos_dom, adultos_perfil = [], []
    dom_id = 0
    for t, (_, ndom, _, _) in enumerate(COMPOSICAO):
        for _ in range(ndom):
            for pi, (_, origem, _, _) in enumerate(PERFIS):
                if t in origem:
                    adultos_dom.append(dom_id)
                    adultos_perfil.append(pi)
            dom_id += 1
    n_dom = dom_id
    adultos_dom = np.array(adultos_dom)
    adultos_perfil = np.array(adultos_perfil)
    n_ad = len(adultos_dom)

    pct_renda = np.array([pf[2] for pf in PERFIS])[adultos_perfil]
    dist = np.array([pf[3] for pf in PERFIS])
    de = np.array([f[1] for f in FAIXAS])
    ate = np.array([f[2] for f in FAIXAS])
    fator = np.array([f[3] for f in FAIXAS])

    tem_renda = rng.random((n, n_ad)) < pct_renda
    cum = np.cumsum(dist, axis=1)[adultos_perfil]  # (n_ad, 6)
    u = rng.random((n, n_ad))
    faixa = (u[:, :, None] > cum[None, :, :]).sum(axis=2).clip(0, 5)
    sm_val = rng.uniform(de[faixa], ate[faixa])
    liquido = sm_val * SM * fator[faixa] * mult[:, None] * tem_renda

    liq_dom = np.zeros((n, n_dom))
    for j in range(n_ad):
        liq_dom[:, adultos_dom[j]] += liquido[:, j]

    u2 = rng.random((n, n_dom))
    fiel = u2 < p_fiel[:, None]
    irr = (~fiel) & (u2 < (p_fiel + p_irr)[:, None])
    dizimo_dom = liq_dom * (fiel * DIZIMO + irr * taxa_irr[:, None])
    dizimo = dizimo_dom.sum(axis=1)

    top10 = np.sort(dizimo_dom, axis=1)[:, -10:].sum(axis=1)
    conc_top10 = np.divide(top10, dizimo, out=np.zeros_like(top10), where=dizimo > 0)

    ofertas_dom = np.zeros(n)
    for _ in range(DOMINGOS):
        oferta = (rng.random((n, n_dom)) < (freq_dom * pct_oferta)[:, None])
        valor = lognormal_media(rng, 1.0, (n, n_dom)) * ticket_dom[:, None]
        ofertas_dom += (oferta * valor).sum(axis=1)

    n_homens = sum(c[1] for c in COMPOSICAO[:2]) + round(COMPOSICAO[3][1] * PCT_SOLTEIROS_HOMENS)
    ofertas_sex = np.zeros(n)
    for _ in range(SEXTAS):
        vai = rng.random((n, n_homens)) < freq_sex[:, None]
        valor = lognormal_media(rng, 1.0, (n, n_homens)) * ticket_sex[:, None]
        ofertas_sex += (vai * valor).sum(axis=1)

    total = dizimo + ofertas_dom + ofertas_sex
    return {
        "Dízimos": dizimo,
        "Ofertas de domingo": ofertas_dom,
        "Ofertas de sexta (homens)": ofertas_sex,
        "Receita total do mês": total,
        "_conc_top10": conc_top10,
    }


# ---------------------------------------------------------------------------
# Planilha
# ---------------------------------------------------------------------------
def montar():
    wb = Workbook()

    # ---------------- Premissas ----------------
    ws = wb.active
    ws.title = "Premissas"
    ws["A1"] = "Simulação de receitas da igreja: premissas"
    ws["A1"].font = TITULO
    ws["A2"] = "Células amarelas com fonte azul são editáveis. Todo o resto é fórmula."

    ws["B3"] = "Gerais"; ws["B3"].font = NEGRITO
    gerais = [
        ("Salário mínimo 2026 (R$)", SM, FMT_BRL, "Decreto 12.797/2025"),
        ("Domingos no mês", DOMINGOS, FMT_NUM, "Média real = 52/12 = 4,33. Use 5 para meses com 5 domingos."),
        ("Sextas no mês", SEXTAS, FMT_NUM, "Idem."),
        ("Cultos de cada tipo por ano", SEMANAS_ANO, FMT_NUM, "Para a visão anual."),
        ("% dos solteiros que são homens", PCT_SOLTEIROS_HOMENS, FMT_PCT, "Para contar quem oferta na sexta."),
        ("Dízimo dos fiéis (% da renda líquida)", DIZIMO, FMT_PCT, "Muitos dizimam sobre o líquido; troque o fator líquido para 1 se for sobre o bruto."),
    ]
    for i, (rot, val, fmt, nota) in enumerate(gerais):
        r = 4 + i
        ws.cell(row=r, column=2, value=rot)
        inp(ws.cell(row=r, column=3), val, fmt)
        ws.cell(row=r, column=4, value=nota)
    # C4 SM, C5 domingos, C6 sextas, C7 ano, C8 %homens solteiros, C9 dízimo

    ws["B11"] = "Composição da membresia"; ws["B11"].font = NEGRITO
    cab(ws, 12, ["Tipo de domicílio", "Domicílios", "Adultos por domicílio",
                 "Crianças por domicílio", "Adultos", "Crianças", "Pessoas"])
    for i, (tipo, nd, ad, cr) in enumerate(COMPOSICAO):
        r = 13 + i
        ws.cell(row=r, column=2, value=tipo).border = BORDA
        inp(ws.cell(row=r, column=3), nd, FMT_NUM)
        inp(ws.cell(row=r, column=4), ad, FMT_NUM)
        inp(ws.cell(row=r, column=5), cr, FMT_NUM1)
        frm(ws.cell(row=r, column=6), f"=C{r}*D{r}", FMT_NUM)
        frm(ws.cell(row=r, column=7), f"=C{r}*E{r}", FMT_NUM)
        frm(ws.cell(row=r, column=8), f"=F{r}+G{r}", FMT_NUM)
    ws.cell(row=17, column=2, value="Total").font = NEGRITO
    for col in "CFGH":
        c = ws[f"{col}17"]
        frm(c, f"=SUM({col}13:{col}16)", FMT_NUM, bold=True)
        c.fill = TOTAL
    ws["B18"] = "Meta de membros informada"
    inp(ws["C18"], META_MEMBROS, FMT_NUM)
    ws["D18"] = "Diferença (deve ser 0)"
    frm(ws["E18"], "=H17-C18", FMT_NUM)
    ws["B19"] = "% de crianças na membresia"
    frm(ws["C19"], "=G17/H17", FMT_PCT)

    ws["B21"] = "Perfis de renda (adultos que trabalham)"; ws["B21"].font = NEGRITO
    cab(ws, 22, ["Perfil", "Pessoas", "% com renda", "Pessoas com renda"]
        + [f[0] for f in FAIXAS] + ["Soma (deve ser 100%)"])
    for i, (nome, origem, pr, dist) in enumerate(PERFIS):
        r = 23 + i
        ws.cell(row=r, column=2, value=nome).border = BORDA
        frm(ws.cell(row=r, column=3), "=" + "+".join(f"C{13 + o}" for o in origem), FMT_NUM)
        inp(ws.cell(row=r, column=4), pr, FMT_PCT)
        frm(ws.cell(row=r, column=5), f"=C{r}*D{r}", FMT_NUM1)
        for j, v in enumerate(dist):
            inp(ws.cell(row=r, column=6 + j), v, FMT_PCT)
        frm(ws.cell(row=r, column=12), f"=SUM(F{r}:K{r})", FMT_PCT)
    ws.cell(row=28, column=2, value="Total").font = NEGRITO
    for col in "CE":
        frm(ws[f"{col}28"], f"=SUM({col}23:{col}27)", FMT_NUM1, bold=True)
        ws[f"{col}28"].fill = TOTAL
    frm(ws["D28"], "=E28/C28", FMT_PCT, bold=True)
    ws["D28"].fill = TOTAL
    # homens casados = C23

    ws["B30"] = "Faixas de renda"; ws["B30"].font = NEGRITO
    cab(ws, 31, ["Faixa", "De (SM)", "Até (SM)", "Ponto médio (SM)",
                 "Renda bruta média (R$)", "Fator líquido (INSS+IR)", "Renda líquida média (R$)"])
    for i, (nome, de, ate, fat) in enumerate(FAIXAS):
        r = 32 + i
        ws.cell(row=r, column=2, value=nome).border = BORDA
        inp(ws.cell(row=r, column=3), de, FMT_DEC)
        inp(ws.cell(row=r, column=4), ate, FMT_DEC)
        frm(ws.cell(row=r, column=5), f"=(C{r}+D{r})/2", FMT_DEC)
        frm(ws.cell(row=r, column=6), f"=E{r}*$C$4", FMT_BRL)
        inp(ws.cell(row=r, column=7), fat, FMT_PCT)
        frm(ws.cell(row=r, column=8), f"=F{r}*G{r}", FMT_BRL)
    # faixas nas linhas 32..37

    ws["B39"] = "Comportamento de contribuição (cenários)"; ws["B39"].font = NEGRITO
    cab(ws, 40, ["Premissa", "Conservador", "Base", "Otimista", "Racional"])
    fmts = {"pct": FMT_PCT, "brl": FMT_BRL, "num": FMT_DEC}
    for i, (rot, c1, c2, c3, f, rac) in enumerate(CENARIOS):
        r = 41 + i
        ws.cell(row=r, column=2, value=rot).border = BORDA
        for j, v in enumerate((c1, c2, c3)):
            inp(ws.cell(row=r, column=3 + j), v, fmts[f])
        ws.cell(row=r, column=6, value=rac)
    # linhas 41..49: 41 fiéis, 42 irregulares, 43 taxa irr, 44 freq dom, 45 % ofertam,
    # 46 ticket dom, 47 freq sexta, 48 ticket sexta, 49 multiplicador renda

    larguras(ws, {"A": 2, "B": 48, "C": 14, "D": 14, "E": 14, "F": 14, "G": 14,
                  "H": 14, "I": 14, "J": 14, "K": 14, "L": 14})
    ws.column_dimensions["F"].width = 16
    ws.row_dimensions[22].height = 45
    ws.row_dimensions[31].height = 45
    ws.freeze_panes = "C4"

    # ---------------- Renda ----------------
    wr = wb.create_sheet("Renda")
    wr["A1"] = "Distribuição de quem tem renda, por faixa salarial"
    wr["A1"].font = TITULO
    cab(wr, 3, ["Perfil"] + [f[0] for f in FAIXAS] + ["Total", "Renda bruta média do perfil (R$)"])
    letras_prem = "FGHIJK"
    for i in range(len(PERFIS)):
        r = 4 + i
        pr = 23 + i
        wr.cell(row=r, column=2, value=f"=Premissas!B{pr}").border = BORDA
        for j in range(6):
            frm(wr.cell(row=r, column=3 + j), f"=Premissas!$E{pr}*Premissas!{letras_prem[j]}{pr}", FMT_NUM1)
        frm(wr.cell(row=r, column=9), f"=SUM(C{r}:H{r})", FMT_NUM1, bold=True)
        frm(wr.cell(row=r, column=10), f"=SUMPRODUCT(C{r}:H{r},$C$12:$H$12)/I{r}", FMT_BRL)
    wr.cell(row=9, column=2, value="Total de pessoas com renda").font = NEGRITO
    for j in range(7):
        col = get_column_letter(3 + j)
        frm(wr[f"{col}9"], f"=SUM({col}4:{col}8)", FMT_NUM1, bold=True)
        wr[f"{col}9"].fill = TOTAL
    frm(wr["J9"], "=SUMPRODUCT(C9:H9,C12:H12)/I9", FMT_BRL, bold=True)
    wr["J9"].fill = TOTAL
    wr["B10"] = "% das pessoas com renda"
    for j in range(7):
        col = get_column_letter(3 + j)
        frm(wr[f"{col}10"], f"={col}9/$I$9", FMT_PCT)

    linhas = [
        (12, "Renda bruta média da faixa (R$)", lambda k, col: f"=Premissas!F{32 + k}", FMT_BRL, None),
        (13, "Massa de renda bruta (R$/mês)", lambda k, col: f"={col}9*{col}12", FMT_BRL, "=SUM(C13:H13)"),
        (14, "Renda líquida média da faixa (R$)", lambda k, col: f"=Premissas!H{32 + k}", FMT_BRL, None),
        (15, "Massa de renda líquida (R$/mês)", lambda k, col: f"={col}9*{col}14", FMT_BRL, "=SUM(C15:H15)"),
        (16, "% da massa líquida", lambda k, col: f"={col}15/$I$15", FMT_PCT, "=SUM(C16:H16)"),
    ]
    for r, rot, f, fmt, tot in linhas:
        wr.cell(row=r, column=2, value=rot).border = BORDA
        for k in range(6):
            col = get_column_letter(3 + k)
            frm(wr[f"{col}{r}"], f(k, col), fmt)
        if tot:
            frm(wr[f"I{r}"], tot, fmt, bold=True)
            wr[f"I{r}"].fill = TOTAL

    wr["B18"] = "Indicadores"; wr["B18"].font = NEGRITO
    ind = [
        ("Renda bruta média por pessoa com renda (R$)", "=I13/I9", FMT_BRL),
        ("Renda bruta média por domicílio (R$)", "=I13/Premissas!C17", FMT_BRL),
        ("Renda líquida média por domicílio (R$)", "=I15/Premissas!C17", FMT_BRL),
        ("% dos adultos com renda", "=I9/Premissas!F17", FMT_PCT),
        ("% da massa líquida vinda de quem ganha acima de 5 SM", "=G16+H16", FMT_PCT),
        ("% das pessoas com renda que ganham acima de 5 SM", "=G10+H10", FMT_PCT),
    ]
    for i, (rot, f, fmt) in enumerate(ind):
        r = 19 + i
        wr.cell(row=r, column=2, value=rot).border = BORDA
        frm(wr.cell(row=r, column=3), f, fmt, bold=True)
    larguras(wr, {"A": 2, "B": 48, **{get_column_letter(c): 15 for c in range(3, 11)}})
    wr.column_dimensions["J"].width = 20
    wr.row_dimensions[3].height = 45

    # ---------------- Receita ----------------
    wc = wb.create_sheet("Receita")
    wc["A1"] = "Receita mensal estimada por cenário"
    wc["A1"].font = TITULO
    wc["A2"] = "Mês-padrão com 4 domingos e 4 sextas. Linha 'Mês médio' usa o ano real (52 semanas)."
    cab(wc, 3, ["Linha", "Conservador", "Base", "Otimista", "Como é calculado"])
    P = "Premissas!"
    linhas = [
        (4, "Multiplicador do nível de renda", "={p}{c}49", FMT_DEC, "Premissa de cenário"),
        (5, "Massa de renda líquida dos membros (R$/mês)", "=Renda!$I$15*{c}4", FMT_BRL, "Renda!I15 x multiplicador"),
        (6, "Dízimo dos fiéis", "={c}5*{p}{c}41*{p}$C$9", FMT_BRL, "Massa líquida x % fiéis x 10%"),
        (7, "Dízimo dos irregulares", "={c}5*{p}{c}42*{p}{c}43", FMT_BRL, "Massa líquida x % irregulares x taxa"),
        (8, "DÍZIMOS NO MÊS", "={c}6+{c}7", FMT_BRL, "", True),
        (9, "Domicílios presentes por domingo", "={p}$C$17*{p}{c}44", FMT_NUM1, "Domicílios x frequência"),
        (10, "Ofertas por domingo (R$)", "={c}9*{p}{c}45*{p}{c}46", FMT_BRL, "Presentes x % que oferta x ticket"),
        (11, "OFERTAS DE DOMINGO NO MÊS", "={c}10*{p}$C$5", FMT_BRL, "x domingos no mês", True),
        (12, "Homens na membresia", "={p}$C$23+{p}$C$16*{p}$C$8", FMT_NUM, "Casados + solteiros homens"),
        (13, "Ofertas por sexta (R$)", "={c}12*{p}{c}47*{p}{c}48", FMT_BRL, "Homens x frequência x ticket"),
        (14, "OFERTAS DE SEXTA NO MÊS", "={c}13*{p}$C$6", FMT_BRL, "x sextas no mês", True),
        (15, "RECEITA TOTAL DO MÊS", "={c}8+{c}11+{c}14", FMT_BRL, "Mês com 4 domingos + 4 sextas", True),
        (17, "Receita anual", "={c}8*12+({c}10+{c}13)*{p}$C$7", FMT_BRL, "Dízimo x 12 + ofertas x 52 semanas"),
        (18, "Mês médio (anual / 12)", "={c}17/12", FMT_BRL, "Referência para orçamento"),
        (19, "Mês com 5 domingos e 5 sextas", "={c}15+{c}10+{c}13", FMT_BRL, "4 a 5 meses por ano"),
        (21, "Receita por membro (R$/mês)", "={c}15/{p}$H$17", FMT_BRL, "Inclui crianças no denominador"),
        (22, "Receita por domicílio (R$/mês)", "={c}15/{p}$C$17", FMT_BRL, ""),
        (23, "Dízimos / receita total", "={c}8/{c}15", FMT_PCT, "Dependência do dízimo"),
        (24, "Dízimo efetivo / renda líquida", "={c}8/{c}5", FMT_PCT1, "Quanto da renda vira dízimo na média"),
        (25, "Receita total / renda líquida", "={c}15/{c}5", FMT_PCT1, "Taxa de contribuição total"),
    ]
    for item in linhas:
        r, rot, f, fmt, como = item[:5]
        destaque = len(item) > 5
        wc.cell(row=r, column=2, value=rot).border = BORDA
        if destaque:
            wc.cell(row=r, column=2).font = NEGRITO
        for j, c in enumerate("CDE"):
            cel = wc.cell(row=r, column=3 + j)
            frm(cel, f.replace("{p}", P).replace("{c}", c), fmt, bold=destaque)
            if destaque:
                cel.fill = TOTAL
        wc.cell(row=r, column=6, value=como)
    wc["B20"] = "Indicadores"; wc["B20"].font = NEGRITO
    larguras(wc, {"A": 2, "B": 46, "C": 16, "D": 16, "E": 16, "F": 42})

    # ---------------- Sensibilidade ----------------
    wsn = wb.create_sheet("Sensibilidade")
    wsn["A1"] = "Receita total do mês (cenário Base) x % de dizimistas fiéis x nível de renda"
    wsn["A1"].font = TITULO
    wsn["A2"] = "Demais premissas no cenário Base. Mostra o que mais move o resultado."
    wsn["B4"] = "% fiéis \\ multiplicador de renda"
    wsn["B4"].font = NEGRITO
    mults = [0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3]
    fieis = [0.25, 0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65]
    for j, m in enumerate(mults):
        c = wsn.cell(row=4, column=3 + j, value=m)
        c.font = NEGRITO; c.fill = CAB; c.number_format = FMT_DEC; c.border = BORDA
    for i, pf in enumerate(fieis):
        r = 5 + i
        c = wsn.cell(row=r, column=2, value=pf)
        c.font = NEGRITO; c.fill = CAB; c.number_format = FMT_PCT; c.border = BORDA
        for j in range(len(mults)):
            col = get_column_letter(3 + j)
            frm(wsn[f"{col}{r}"],
                f"=Renda!$I$15*{col}$4*($B{r}*Premissas!$C$9+Premissas!$D$42*Premissas!$D$43)"
                f"+Receita!$D$11+Receita!$D$14", FMT_BRL)
    wsn["B15"] = "Leitura: cada 10 p.p. a mais de dizimistas fiéis (~R$ 4,2 mil) vale mais que dobrar o ticket das ofertas de domingo (~R$ 3,8 mil)."
    larguras(wsn, {"A": 2, "B": 34, **{get_column_letter(c): 14 for c in range(3, 10)}})

    # ---------------- Monte Carlo ----------------
    mc = monte_carlo()
    wm = wb.create_sheet("Monte Carlo")
    wm["A1"] = "Faixa provável da receita mensal (Monte Carlo, 20.000 meses simulados)"
    wm["A1"].font = TITULO
    wm["A2"] = ("Valores estáticos gerados por gerar_modelo.py. Sorteia renda de cada adulto, quem dizima, "
                "quem vai ao culto e quanto oferta; premissas variam entre Conservador e Otimista.")
    cab(wm, 4, ["Linha", "P10 (mês fraco)", "P25", "P50 (mediana)", "Média", "P75", "P90 (mês forte)"])
    for i, (k, v) in enumerate((k, v) for k, v in mc.items() if not k.startswith("_")):
        r = 5 + i
        wm.cell(row=r, column=2, value=k).border = BORDA
        vals = [np.percentile(v, 10), np.percentile(v, 25), np.percentile(v, 50),
                v.mean(), np.percentile(v, 75), np.percentile(v, 90)]
        for j, x in enumerate(vals):
            frm(wm.cell(row=r, column=3 + j), round(float(x), 0), FMT_BRL, bold=(k.startswith("Receita")))
    wm["B10"] = "% do dízimo vindo dos 10 domicílios que mais dizimam (mediana)"
    frm(wm["C10"], round(float(np.median(mc["_conc_top10"])), 3), FMT_PCT, bold=True)
    larguras(wm, {"A": 2, "B": 52, **{get_column_letter(c): 16 for c in range(3, 9)}})
    wm.row_dimensions[4].height = 30

    # ---------------- Notas ----------------
    wn = wb.create_sheet("Notas")
    wn["A1"] = "Método, fontes e limitações"
    wn["A1"].font = TITULO
    notas = [
        "MÉTODO",
        "1. Membresia por domicílio (unidade que dizima e oferta), não por pessoa.",
        "2. Adultos com renda por perfil, distribuídos em 6 faixas de salário mínimo.",
        "3. Renda bruta -> líquida por faixa (INSS + IR 2026, com isenção até R$ 5 mil).",
        "4. Dízimo = massa líquida x (% fiéis x 10% + % irregulares x taxa efetiva).",
        "5. Ofertas = pessoas presentes x % que oferta x ticket x nº de cultos.",
        "6. Três cenários determinísticos + Monte Carlo para a faixa provável.",
        "",
        "FONTES",
        "Salário mínimo 2026 R$ 1.621: Decreto 12.797/2025.",
        "Renda média habitual do trabalho 2025: R$ 3.560 (IBGE, PNAD Contínua).",
        "Contribuição: Datafolha 2022, 42% dos evangélicos dizem contribuir sempre.",
        "Mulheres com crianças pequenas têm nível de ocupação bem menor (IBGE, Estatísticas de Gênero).",
        "",
        "LIMITAÇÕES E O QUE CALIBRAR PRIMEIRO",
        "a) % de dizimistas fiéis: é a premissa que mais move o resultado. Use o histórico real da tesouraria.",
        "b) Nível de renda local: troque o multiplicador conforme bairro/cidade.",
        "c) Base do dízimo: se a igreja orienta sobre o bruto, ponha fator líquido = 100%.",
        "d) Não inclui 13º (dezembro e novembro sobem), campanhas, missões, eventos, aluguel de espaço.",
        "e) Não inclui adolescentes com renda nem aposentados (ajuste os perfis se houver).",
        "f) Igrejas pequenas têm receita concentrada: poucos domicílios de renda alta pesam muito.",
    ]
    for i, t in enumerate(notas):
        c = wn.cell(row=3 + i, column=1, value=t)
        if t.isupper():
            c.font = NEGRITO
    wn.column_dimensions["A"].width = 110

    return wb, mc


def main():
    wb, mc = montar()
    wb.save(SAIDA)
    print(f"Salvo: {SAIDA}")
    for k, v in mc.items():
        if k.startswith("_"):
            print(f"{k}: mediana {np.median(v):.1%}")
        else:
            p10, p50, p90 = np.percentile(v, [10, 50, 90])
            print(f"{k:28s} P10 {p10:>10,.0f}  P50 {p50:>10,.0f}  P90 {p90:>10,.0f}  média {v.mean():>10,.0f}")


if __name__ == "__main__":
    main()
