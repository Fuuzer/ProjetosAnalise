"""Biblioteca comum da atualização mensal do Frame de Liquidez.

Tudo trabalha sobre o Frame DESCOMPACTADO (pasta com xl/, _rels/ ...), lido e gravado
direto no XML para preservar VBA, gráficos e metadados do Smart View.
Meses são inteiros "ym" = ano*12 + (mês-1).
"""
import os, re, sys, csv, datetime, unicodedata, collections, calendar
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xl
from xmledit import Sheet
from openpyxl.utils import column_index_from_string as CI, get_column_letter as L
from openpyxl.formula.translate import Translator

# ---------------------------------------------------------------- meses
MES = {'jan': 1, 'fev': 2, 'mar': 3, 'abr': 4, 'mai': 5, 'jun': 6, 'jul': 7, 'ago': 8,
       'set': 9, 'out': 10, 'nov': 11, 'dez': 12}
FULL = ['Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho', 'Julho', 'Agosto',
        'Setembro', 'Outubro', 'Novembro', 'Dezembro']
SHORT = ['Jan', 'Fev', 'Mar', 'Abr', 'Mai', 'Jun', 'Jul', 'Ago', 'Set.', 'Out', 'Nov', 'Dez']


def norm(s):
    return unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().strip().lower()[:3]


def ym(ano, mes): return int(ano) * 12 + int(mes) - 1
def ym2str(v): return f"{v % 12 + 1:02d}/{str(v // 12)[2:]}"
def parse_ym(s):
    """'10/2026', '2026-10', '10/26' -> ym"""
    m = re.match(r'^(\d{1,2})/(\d{2,4})$', s) or None
    if m:
        a = int(m.group(2)); a = a + 2000 if a < 100 else a
        return ym(a, m.group(1))
    m = re.match(r'^(\d{4})-(\d{1,2})$', s)
    if m: return ym(m.group(1), m.group(2))
    raise ValueError(f'mês inválido: {s} (use mm/aaaa)')


def serial2ym(v):
    d = datetime.datetime(1899, 12, 30) + datetime.timedelta(days=float(v))
    return ym(d.year, d.month)


def num(s):
    """número de CSV pt-BR ('1.234,56', "'-1", '#Missing') -> float"""
    if s is None: return 0.0
    if isinstance(s, (int, float)): return float(s)
    s = str(s).strip().lstrip("'")
    if s in ('', '#Missing', '#NumericZero', '-', '#N/A'): return 0.0
    try: return float(s.replace('.', '').replace(',', '.'))
    except ValueError: return 0.0


def cellnum(v):
    try: return float(v)
    except (TypeError, ValueError): return 0.0


# ---------------------------------------------------------------- estrutura do Frame
PANEL = 'Aux painel liquidez'
HEADER_ROWS = [5, 19, 26, 39, 42, 48, 59, 246, 254, 264, 270, 290, 299, 309, 326, 344]

# Abas vindas do Smart View (planilha Consulta). keys = colunas do Frame que identificam a linha
# (uma por dimensão, nome do membro). pov = membros fixos na linha 1. extra = linhas de cabeçalho
# abaixo do mês. estilo = como o cubo escreve o mês.
CONSULTA = [
    # aba,                         cubo,                  servidor,           keys,            pov,                                                                    extra,                 estilo,  1a linha
    ('Balanço_25-26',               'DCont_25',            'EssbaseCluster-1', ['B', 'C', 'E'], ['Planning_Carga', 'Produto', 'Saldo Medio', 'Realizado'],          [],                    'short', 4),
    ('DSP_25-26',                   'DCont_25',            'EssbaseCluster-1', ['B', 'C', 'E'], ['Planning_Carga', 'Produto', 'Metrica_Gerencial', 'Realizado'],    [],                    'short', 4),
    ('DSP COOPS',                   'DCont_25',            'EssbaseCluster-1', ['B', 'C', 'E'], ['Planning_Carga', 'Produto', 'Realizado'],                         ['Metrica_Gerencial'], 'short', 5),
    ('Recursos Corporativos_26',    'DCont_25',            'EssbaseCluster-1', ['B', 'C'],      ['Planning_Carga', 'Total Ctb', 'Metrica_Gerencial', 'Realizado', 'Carteira'], [],             'short', 4),
    ('Recursos Corporativos 2_2026', 'DCont_25',           'EssbaseCluster-1', ['B', 'C', 'D'], ['Planning_Carga', 'Metrica_Gerencial', 'Realizado', 'Carteira'],   [],                    'short', 4),
    ('IL - Liquidez',               'AcompDia / Estatist', 'EssbaseCluster-2', ['B', 'C'],      ['Metricas', 'Ñ.A. Prazo', 'Ñ.A. Prod.'],                            [],                    'short', 4),
    ('Taxa média LCA_novo',         'AcompDia / Estatist', 'EssbaseCluster-2', ['B', 'C'],      ['Ñ.A. Prazo', 'SF', 'LCA Banco'],                                    [],                    'fulldot', 4),
]
CONSULTA_NOMES = [c[0] for c in CONSULTA]

# Abas vindas dos relatórios (CSV exportado do Oracle Analytics).
# aba: (relatório, 1a linha, coluna da entidade, coluna da descrição/produto)
RELATORIO = {
    'Poupança - Liquidez': ('poup', 4, 'B', 'D'),
    'TRANSFER COOPS':      ('poup', 5, 'B', 'C'),
    'LCA - Liquidez':      ('lca', 4, 'B', 'C'),
    'Precificação':        ('prec', 10, 'B', 'C'),
}
TODAS_ORIGENS = CONSULTA_NOMES + list(RELATORIO)


def month_name(estilo, mes0):
    if estilo == 'short': return SHORT[mes0]
    if estilo == 'fulldot': return FULL[mes0] + '.'
    return FULL[mes0]


def source_headers(base, sheet):
    """{coluna: ym} das colunas de mês da aba (linha de ano seguida da linha de mês) e a linha do ano."""
    xl._ss = None
    c = xl.load(base, sheet, 'A1:FZ10')
    grid = collections.defaultdict(dict)
    for a, (f, v, t) in c.items():
        m = re.match(r'([A-Z]+)(\d+)', a); grid[int(m.group(2))][m.group(1)] = v
    for y in range(1, 10):
        yrs = {k: v for k, v in grid[y].items() if v is not None and re.fullmatch(r'20\d\d(\.0)?', str(v).strip())}
        if len(yrs) >= 3:
            out = {}
            for k, v in yrs.items():
                mm = grid[y + 1].get(k)
                if mm is not None and norm(mm) in MES:
                    out[k] = ym(int(float(v)), MES[norm(mm)])
            if len(out) >= 3: return out, y
    return {}, None


def load_rows(base, sheet, rng):
    xl._ss = None
    c = xl.load(base, sheet, rng)
    rows = collections.defaultdict(dict)
    for a, (f, v, t) in c.items():
        m = re.match(r'([A-Z]+)(\d+)', a); rows[int(m.group(2))][m.group(1)] = v
    return rows


def ultimo_mes(base):
    """último mês das abas de origem (todas devem estar no mesmo mês)."""
    meses = {}
    for s in TODAS_ORIGENS:
        H, _ = source_headers(base, s)
        meses[s] = max(H.values()) if H else None
    return meses


def is_coop(nome):
    nome = str(nome)
    return bool(re.match(r'^\d{4} - ', nome)) and nome[1:4] != '000'


# ---------------------------------------------------------------- leitura dos relatórios CSV
def _csv(path):
    return list(csv.reader(open(path, encoding='utf-8-sig'), delimiter=';'))


def _col(header, *nomes):
    h = [x.strip().lower() for x in header]
    for n in nomes:
        for i, x in enumerate(h):
            if x.startswith(n.lower()): return i
    return None


def le_transfer(paths):
    """Preço de Transferência - Poupança ou LCA. -> {(entidade, descrição, ym): valor}"""
    d = {}
    for p in paths:
        rows = _csv(p); h = rows[0]
        ia, it, idsc = _col(h, 'ano'), _col(h, 'tempo'), _col(h, 'descri')
        iv = len(h) - 1
        for r in rows[1:]:
            if len(r) <= iv or norm(r[it]) not in MES: continue
            d[(r[0], r[idsc], ym(r[ia], MES[norm(r[it])]))] = num(r[iv])
    return d


def le_precificacao(paths):
    """Precificação - Extrato, conta Remuneração Líquida. -> {(entidade, produto, ym): valor}"""
    d = {}
    for p in paths:
        rows = _csv(p); h = rows[0]
        ia, it, ie, idsc = _col(h, 'ano'), _col(h, 'tempo'), _col(h, 'entidade'), _col(h, 'descri')
        iv = len(h) - 1
        for r in rows[1:]:
            if len(r) <= iv or r[idsc] != 'Remuneração Líquida' or norm(r[it]) not in MES: continue
            d.setdefault((r[ie], r[0], ym(r[ia], MES[norm(r[it])])), num(r[iv]))
    return d


def resolve_entidade(nome, ents, by4):
    """casa a entidade do Frame com a do relatório; se o nome mudou, casa pelo código de 4 dígitos."""
    if nome in ents: return nome
    c = by4.get(str(nome)[:4])
    return next(iter(c)) if c and len(c) == 1 else None


def index_por_codigo(ents):
    by4 = collections.defaultdict(set)
    for e in ents:
        if re.match(r'^\d{4} - ', e): by4[e[:4]].add(e)
    return by4


# ---------------------------------------------------------------- painel: rolagem
REF = re.compile(r"(?:'((?:[^']|'')+)'|([A-Za-zÀ-ú_][\wÀ-ú\.]*))!(\$?)([A-Z]{1,3})(?::(\$?)([A-Z]{1,3}))?(?![\d(])")


class Rolador:
    """Reescreve as fórmulas do painel para mostrar K meses à frente (cada coluna passa a mostrar
    o mês que estava K colunas à direita) guiado pelo cabeçalho de mês das abas de origem."""

    def __init__(self, base):
        self.base = base; self.sm = xl.sheetmap(base); self.srcH = {}

    def SH(self, s):
        if s not in self.srcH: self.srcH[s] = source_headers(self.base, s)[0]
        return self.srcH[s]

    def month_tokens(self, f):
        out = []
        for m in REF.finditer(f):
            s = (m.group(1) or m.group(2)).replace("''", "'")
            if s == PANEL or s not in self.sm: continue
            if m.group(6) and m.group(6) != m.group(4): continue
            if m.group(4) in self.SH(s): out.append((m, s))
        return out

    def remap(self, f, alvo):
        toks = self.month_tokens(f); res = []; pos = 0
        for m, s in toks:
            inv = {v: k for k, v in self.SH(s).items()}; c = inv.get(alvo)
            if c is None: return None
            d1 = m.group(3); d2 = m.group(5) if m.group(5) is not None else d1
            q = f"'{s.replace(chr(39), chr(39) * 2)}'" if m.group(1) else s
            res.append(f[pos:m.start()]); res.append(f"{q}!{d1}{c}:{d2}{c}"); pos = m.end()
        res.append(f[pos:]); return ''.join(res)

    def move(self, fs, origem, destino, alvo):
        f1 = self.remap(fs, alvo)
        if f1 is None: return None
        tr = Translator(f1, origin=origem).translate_formula(destino)
        ext = lambda x: [m for m in REF.finditer(x) if (m.group(1) or m.group(2)).replace("''", "'") != PANEL]
        a, b = ext(f1), ext(tr)
        if len(a) != len(b): return None
        out = []; pos = 0
        for ma, mb in zip(a, b):
            out.append(tr[pos:mb.start()]); out.append(ma.group(0)); pos = mb.end()
        out.append(tr[pos:]); return ''.join(out)

    def rolar(self, K, log):
        xl._ss = None
        P = xl.load(self.base, PANEL)
        form = collections.defaultdict(dict)
        for a, (f, v, t) in P.items():
            m = re.match(r'([A-Z]+)(\d+)', a); form[int(m.group(2))][m.group(1)] = (f, v)
        hdr = {}
        for h in HEADER_ROWS:
            hdr[h] = {k: serial2ym(v) for k, (f, v) in form[h].items()
                      if f is None and v is not None and re.fullmatch(r'\d+(\.0+)?', str(v)) and 30000 < float(v) < 60000}
        ps = Sheet(self.sm[PANEL]); changed = 0; errors = []
        for r in sorted(form):
            if r < 5: continue
            h = max(x for x in HEADER_ROWS if x <= r); H = hdr[h]
            if r == h:
                for k in H:
                    d = datetime.datetime(1899, 12, 30) + datetime.timedelta(days=float(form[r][k][1]))
                    y, mo = divmod(d.month - 1 + K, 12)
                    nd = datetime.datetime(d.year + y, mo + 1, min(d.day, calendar.monthrange(d.year + y, mo + 1)[1]))
                    ps.set_value(f'{k}{r}', (nd - datetime.datetime(1899, 12, 30)).days, style=ps.get_style(f'{k}{r}'))
                continue
            row = form[r]; inv = {v: k for k, v in H.items()}
            for k, m0 in H.items():
                f = row.get(k, (None,))[0]; alvo = m0 + K; ksrc = inv.get(alvo)
                if ksrc is not None:
                    fs = row.get(ksrc, (None,))[0]
                    if fs is None:
                        if f and self.month_tokens(f): ps.clear(f'{k}{r}'); changed += 1
                        continue
                    if not self.month_tokens(fs):
                        if f and self.month_tokens(f):
                            ps.set_formula(f'{k}{r}', Translator(fs, origin=f'{ksrc}{r}').translate_formula(f'{k}{r}'),
                                           style=ps.get_style(f'{k}{r}')); changed += 1
                        continue
                    nf = self.move(fs, f'{ksrc}{r}', f'{k}{r}', alvo)
                else:
                    if not f or not self.month_tokens(f): continue
                    nf = self.remap(f, alvo)
                    if nf is None:
                        cands = [k2 for k2 in H if row.get(k2, (None,))[0] and self.month_tokens(row[k2][0])
                                 and self.remap(row[k2][0], alvo)]
                        if cands:
                            k2 = max(cands, key=lambda x: H[x])
                            nf = self.move(row[k2][0], f'{k2}{r}', f'{k}{r}', alvo)
                if nf is None: errors.append((r, k, ym2str(alvo))); continue
                if nf != f: ps.set_formula(f'{k}{r}', nf, style=ps.get_style(f'{k}{r}')); changed += 1
        # AM271:AM289 = crescimento dez x dez do ano anterior: mantém os mesmos meses
        for r in range(271, 290):
            f = form[r].get('AM', (None,))[0]
            if f:
                nf = re.sub(r'(?<![A-Z$!])([A-Z]{1,3})(%d)' % r, lambda m: L(CI(m.group(1)) - K) + m.group(2), f)
                ps.set_formula(f'AM{r}', nf, style=ps.get_style(f'AM{r}'))
        ps.save()
        log.append(f'Painel: {changed} fórmulas reescritas, {len(errors)} erros')
        for e in errors[:20]: log.append(f'   ERRO linha {e[0]} col {e[1]} mês {e[2]}: sem origem para o mês')
        return errors

    def checar(self):
        """refs de mês que não batem com o mês do cabeçalho do painel -> lista de problemas"""
        form = collections.defaultdict(dict)
        xl._ss = None
        for a, (f, v, t) in xl.load(self.base, PANEL).items():
            m = re.match(r'([A-Z]+)(\d+)', a); form[int(m.group(2))][m.group(1)] = (f, v)
        hdr = {h: {k: serial2ym(v) for k, (f, v) in form[h].items() if f is None and v is not None
                   and re.fullmatch(r'\d+(\.0+)?', str(v)) and 30000 < float(v) < 60000} for h in HEADER_ROWS}
        ok = 0; bad = []
        for r in form:
            if r < 5 or r in HEADER_ROWS: continue
            H = hdr[max(x for x in HEADER_ROWS if x <= r)]
            for k, m0 in H.items():
                f = form[r].get(k, (None,))[0]
                if not f: continue
                for m in REF.finditer(f):
                    s = (m.group(1) or m.group(2)).replace("''", "'")
                    if s == PANEL or s not in self.sm: continue
                    if m.group(4) in self.SH(s):
                        if self.SH(s)[m.group(4)] != m0: bad.append((r, k, m.group(0)))
                        else: ok += 1
                    elif self.SH(s) and not m.group(3):
                        bad.append((r, k, m.group(0)))
        return ok, bad


def corrige_grafico_il(base, log):
    import glob
    for p in glob.glob(base + '/xl/charts/chart*.xml'):
        s = open(p, encoding='utf8').read()
        if "$B$48:$BP$48" in s:
            open(p, 'w', encoding='utf8').write(s.replace("$B$48:$BP$48", "$B$48:$BQ$48"))
            log.append(f'{os.path.basename(p)}: eixo do gráfico de IL corrigido (B48:BP48 -> B48:BQ48)')
