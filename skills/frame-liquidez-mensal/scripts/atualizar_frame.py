"""Atualiza o Frame de Liquidez até o mês informado.

uso: python atualizar_frame.py <frame_dir> --ate mm/aaaa
        [--consulta Consulta.xlsx]  (o .map.json gerado junto precisa estar ao lado)
        [--poup  Preco_Transf_Poupanca.csv ...] [--lca Preco_Transf_LCA.csv ...]
        [--prec  Precificacao_Extrato.csv ...]
        [--sem-revisar]  (não sobrescreve os meses de controle com o valor atual da fonte)
        [--relatorio relatorio.md]

Edita <frame_dir> NO LUGAR (trabalhe numa cópia). Passos:
  1. valida os meses de controle (já existentes no Frame) contra as fontes;
  2. revisa os meses de controle com o valor atual da fonte (a menos de --sem-revisar);
  3. acrescenta as colunas dos meses novos em cada aba de origem (cabeçalho + dados);
  4. rola o painel e os gráficos K meses (K = meses novos);
  5. confere se toda fórmula do painel aponta para a coluna do mês certo.
"""
import sys, os, json, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from frame_lib import *
from openpyxl import load_workbook

ap = argparse.ArgumentParser()
ap.add_argument('frame_dir'); ap.add_argument('--ate', required=True)
ap.add_argument('--consulta'); ap.add_argument('--poup', nargs='*', default=[]); ap.add_argument('--lca', nargs='*', default=[])
ap.add_argument('--prec', nargs='*', default=[]); ap.add_argument('--sem-revisar', action='store_true')
ap.add_argument('--relatorio', default='relatorio_atualizacao.md')
a = ap.parse_args()
B = a.frame_dir; alvo = parse_ym(a.ate); sm = xl.sheetmap(B)
log = []; P = lambda *x: (print(*x), log.append(' '.join(str(i) for i in x)))

ult = ultimo_mes(B)
last = max(v for v in ult.values() if v)
desal = {k: ym2str(v) for k, v in ult.items() if v != last}
if desal: P('ATENÇÃO: abas fora do mês', ym2str(last), desal)
K = alvo - last
if K < 1: sys.exit(f'O Frame já vai até {ym2str(last)}; nada a fazer para {ym2str(alvo)}.')
NOVOS = [last + i for i in range(1, K + 1)]
P(f'# Atualização do Frame: {ym2str(last)} -> {ym2str(alvo)}  (K = {K})\n')

# ---------------------------------------------------------------- fontes
fontes = {}
if a.consulta:
    M = json.load(open(a.consulta + '.map.json'))
    wb = load_workbook(a.consulta, read_only=True, data_only=True)
    for name in CONSULTA_NOMES:
        if name not in M or name not in wb.sheetnames: continue
        m = M[name]; data = list(wb[name].iter_rows(values_only=True)); d0 = m['data_col'] - 1; r0 = m['first_row'] - 1
        vals = {}
        for i, fr in enumerate(m['frame_rows']):
            row = data[r0 + i] if r0 + i < len(data) else ()
            for j, mm in enumerate(m['meses']):
                v = row[d0 + j] if d0 + j < len(row) else None
                if v is not None: vals[(fr, mm)] = cellnum(v)
        fontes[name] = vals
        if len(data) - r0 != len(m['frame_rows']):
            P(f'ATENÇÃO {name}: a consulta tem {len(data) - r0} linhas, o esperado era {len(m["frame_rows"])} '
              '(supressão de linhas ligada?). Os dados dessa aba NÃO são confiáveis.')
REL = {'poup': le_transfer(a.poup) if a.poup else {}, 'lca': le_transfer(a.lca) if a.lca else {},
       'prec': le_precificacao(a.prec) if a.prec else {}}
for k, d in REL.items():
    if d: P(f'Relatório {k}: {len(d)} valores, meses {sorted({ym2str(x[2]) for x in d})}')


def tol(x): return max(0.005, 1e-7 * abs(x))


def valores_relatorio(name, meses_alvo):
    """{(linha, ym): valor} para as abas de relatório, com as regras de casamento."""
    rel, first, ecol, dcol = RELATORIO[name]
    d = REL[rel]
    if not d: return {}, {}
    ents = {k[0] for k in d}; descs = {k[1] for k in d}; by4 = index_por_codigo(ents)
    meses_fonte = {k[2] for k in d}
    # o relatório omite linhas zeradas: só completa com zero quando a entidade e a descrição
    # aparecem naquele MESMO mês (relatórios de meses diferentes podem ter filtros diferentes)
    ents_m = collections.defaultdict(set); descs_m = collections.defaultdict(set)
    for (e_, ds_, m_) in d: ents_m[m_].add(e_); descs_m[m_].add(ds_)
    rows = load_rows(B, name, f'A{first}:{ecol if ecol > dcol else dcol}40000')
    out = {}; info = collections.Counter(); coop_sum = collections.defaultdict(float); ct_rows = []
    for r in sorted(rows):
        b = rows[r].get(ecol); ds = rows[r].get(dcol)
        if b is None or ds not in descs: continue
        if b == 'Cooperativa Total' and b not in ents: ct_rows.append((r, ds)); continue
        e = resolve_entidade(b, ents, by4)
        if e is None: info['entidade ausente no relatório'] += 1; continue
        if e != b: info['casadas pelo código'] += 1
        for mm in meses_alvo:
            if mm not in meses_fonte: continue
            if (e, ds, mm) in d: v = d[(e, ds, mm)]
            elif e in ents_m[mm] and ds in descs_m[mm]: v = 0.0
            else: continue
            out[(r, mm)] = v
            if is_coop(b): coop_sum[(ds, mm)] += v
    # Cooperativa Total = soma das cooperativas, só nas linhas em que isso fecha no último mês do Frame
    H, _ = source_headers(B, name); col_last = {v: k for k, v in H.items()}[last]
    rr = load_rows(B, name, f'A{first}:{col_last}40000')
    soma_last = collections.defaultdict(float); ct_last = {}
    for r, x in rr.items():
        if x.get(ecol) == 'Cooperativa Total': ct_last[x.get(dcol)] = cellnum(x.get(col_last))
        elif is_coop(x.get(ecol)): soma_last[x.get(dcol)] += cellnum(x.get(col_last))
    for r, ds in ct_rows:
        if ds in ct_last and abs(ct_last[ds] - soma_last[ds]) <= tol(ct_last[ds]):
            for mm in meses_alvo:
                if mm in meses_fonte: out[(r, mm)] = coop_sum[(ds, mm)]
            info['Cooperativa Total = soma'] += 1
        else: info['Cooperativa Total sem fonte'] += 1
    return out, info


# ---------------------------------------------------------------- 1+2) validação e revisão dos meses de controle
P('\n## 1. Validação dos meses de controle (fonte x Frame)\n')
P('| Aba | Meses | Iguais | Diferentes | % iguais | Onde estão as diferenças |'); P('|---|---|---|---|---|---|')
revisar = not a.sem_revisar
for name in TODAS_ORIGENS:
    H, yrow = source_headers(B, name); inv = {v: k for k, v in H.items()}
    if name in fontes:
        vals = fontes[name]
    elif name in RELATORIO:
        vals, info = valores_relatorio(name, sorted(H.values()))
    else:
        vals = {}
    ctrl = sorted({mm for (_, mm) in vals if mm in inv})
    if not ctrl: P(f'| {name} | – | – | – | sem mês de controle na fonte |'); continue
    rows = load_rows(B, name, f'A1:{max(list((inv[m] for m in ctrl)) + ["F"], key=CI)}40000')
    eq = ne = 0; difs = []
    for (r, mm), v in vals.items():
        if mm not in inv: continue
        fv = cellnum(rows.get(r, {}).get(inv[mm]))
        if abs(fv - v) <= tol(v): eq += 1
        else: ne += 1; difs.append((r, inv[mm], v))
    pct = 100 * eq / max(1, eq + ne)
    dcol = RELATORIO[name][3] if name in RELATORIO else dict((c[0], c[3][1]) for c in CONSULTA)[name]
    por_desc = collections.Counter(str(rows.get(r, {}).get(dcol)) for r, _, _ in difs)
    top = ', '.join(f'{k} ({v})' for k, v in por_desc.most_common(3))
    P(f'| {name} | {", ".join(ym2str(m) for m in ctrl)} | {eq} | {ne} | {pct:.1f}% {"⚠️ VERIFICAR" if pct < 95 else ""} | {top} |')
    if revisar and difs:
        sh = Sheet(sm[name])
        for r, col, v in difs: sh.set_value(f'{col}{r}', v, style=sh.get_style(f'{col}{r}'))
        sh.save()
P(f'\n{"Meses de controle revisados com o valor atual da fonte." if revisar else "Meses de controle NÃO revisados (--sem-revisar)."}')

# ---------------------------------------------------------------- 3) colunas novas
P('\n## 2. Meses novos acrescentados\n')
P('| Aba | Colunas | Células com dado | Observação |'); P('|---|---|---|---|')
for name in TODAS_ORIGENS:
    H, yrow = source_headers(B, name)
    lastcol = max(H, key=lambda k: H[k])
    if H[lastcol] != last: P(f'| {name} | – | – | ERRO: aba termina em {ym2str(H[lastcol])} |'); continue
    hc = load_rows(B, name, f'A1:{lastcol}{yrow + 4}')
    mname = {}
    for k, m0 in H.items(): mname.setdefault(m0 % 12, hc[yrow + 1][k])
    ref = str(hc[yrow + 1][lastcol]).strip()
    estilo = 'short' if len(ref) <= 4 else ('fulldot' if ref.endswith('.') else 'full')
    yname = hc[yrow][lastcol]
    extra = [r for r in (yrow + 2, yrow + 3) if isinstance(hc.get(r, {}).get(lastcol), str)]
    newcols = [L(CI(lastcol) + i) for i in range(1, K + 1)]
    sh = Sheet(sm[name])
    for nc, mm in zip(newcols, NOVOS):
        sh.set_value(f'{nc}{yrow}', str(mm // 12) if isinstance(yname, str) else mm // 12, style=sh.get_style(f'{lastcol}{yrow}'))
        sh.set_value(f'{nc}{yrow + 1}', mname.get(mm % 12, month_name(estilo, mm % 12)), style=sh.get_style(f'{lastcol}{yrow + 1}'))
        for r in extra: sh.set_value(f'{nc}{r}', hc[r][lastcol], style=sh.get_style(f'{lastcol}{r}'))
    if name in fontes:
        vals = fontes[name]; obs = 'Consulta Smart View'
    elif name in RELATORIO:
        vals, info = valores_relatorio(name, NOVOS); obs = '; '.join(f'{k}: {v}' for k, v in info.items()) or 'relatório'
    else:
        vals = {}; obs = ''
    n = 0
    for (r, mm), v in vals.items():
        if mm in NOVOS:
            sh.set_value(f'{newcols[NOVOS.index(mm)]}{r}', v, style=sh.get_style(f'{lastcol}{r}')); n += 1
    sh.save()
    falta = [ym2str(mm) for mm in NOVOS if not any(k[1] == mm for k in vals)]
    if falta: obs = (obs + '; ' if obs else '') + f'⚠️ SEM DADOS para {", ".join(falta)}'
    P(f'| {name} | {", ".join(newcols)} | {n} | {obs} |')

# ---------------------------------------------------------------- 4+5) painel
P('\n## 3. Painel e gráficos\n')
rol = Rolador(B)
erros = rol.rolar(K, log)
corrige_grafico_il(B, log)
rol2 = Rolador(B)
ok, bad = rol2.checar()
P(f'Referências de mês no painel: {ok} corretas, {len(bad)} erradas')
for b in bad[:15]: P('   ', b)
open(a.relatorio, 'w', encoding='utf8').write('\n'.join(log) + '\n')
print('\nrelatório gravado em', a.relatorio)
