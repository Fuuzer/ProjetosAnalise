"""Preenche, no Frame em formato retrieve (abas de dados + abas K_ de chaves), as abas que vêm de
relatório CSV (Preço de Transferência Poupança/LCA, Precificação) para os meses informados.

uso: python preencher_relatorio.py <frame_dir> --aba "LCA - Liquidez" --tipo lca --csv arq.csv [...] --meses 10/2026 11/2026
     tipo: poup | lca | prec

Para cada linha da aba, a cooperativa e a descrição vêm da aba K_ (mesma linha). Regras:
 - entidade com nome mudado casa pelo código de 4 dígitos;
 - linha ausente no relatório = 0 quando a entidade e a descrição aparecem naquele mês (o relatório omite zeros);
 - Cooperativa Total = soma das cooperativas só nas descrições em que isso fecha no mês de controle.
Antes de gravar, compara com o que já existe no Frame (meses de controle) e mostra o resultado.
"""
import sys, os, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from frame_lib import *

KEYS = {  # aba: (aba K_, coluna entidade, coluna descrição, 1a linha)
    'Poupança - Liquidez': ('K_Poupança', 'B', 'D', 4),
    'LCA - Liquidez': ('K_LCA', 'B', 'C', 4),
    'TRANSFER COOPS': ('K_TRANSFER', 'B', 'C', 5),
    'Precificação': (None, 'B', 'C', 10),          # sem aba K_: chaves na própria aba
}
ap = argparse.ArgumentParser(); ap.add_argument('frame_dir'); ap.add_argument('--aba', required=True)
ap.add_argument('--tipo', required=True, choices=['poup', 'lca', 'prec']); ap.add_argument('--csv', nargs='+', required=True)
ap.add_argument('--meses', nargs='+', required=True)
a = ap.parse_args(); B = a.frame_dir; aba = a.aba
meses = [parse_ym(m) for m in a.meses]
d = le_precificacao(a.csv) if a.tipo == 'prec' else le_transfer(a.csv)
kname, ecol, dcol, first = KEYS[aba]
kname = kname or aba
ents_m = collections.defaultdict(set); descs_m = collections.defaultdict(set)
for (e, ds, m) in d: ents_m[m].add(e); descs_m[m].add(ds)
by4 = index_por_codigo({k[0] for k in d})
H, yrow = source_headers(B, aba); inv = {v: k for k, v in H.items()}
# mês novo logo após o último: cria a coluna copiando o cabeçalho da última
for m in sorted(meses):
    if m not in inv and m == max(H.values()) + 1:
        lc = max(H, key=lambda k: H[k]); nc = L(CI(lc) + 1)
        hc = load_rows(B, aba, f'A1:{lc}{yrow + 3}')
        nomes = {}
        for k, mm in H.items(): nomes.setdefault(mm % 12, hc[yrow + 1][k])
        sh0 = Sheet(xl.sheetmap(B)[aba])
        sh0.set_value(f'{nc}{yrow}', str(m // 12) if isinstance(hc[yrow][lc], str) else m // 12, style=sh0.get_style(f'{lc}{yrow}'))
        sh0.set_value(f'{nc}{yrow + 1}', nomes.get(m % 12) or month_name('short', m % 12), style=sh0.get_style(f'{lc}{yrow + 1}'))
        for rr in (yrow + 2, yrow + 3):
            if isinstance(hc.get(rr, {}).get(lc), str): sh0.set_value(f'{nc}{rr}', hc[rr][lc], style=sh0.get_style(f'{lc}{rr}'))
        sh0.save(); H[nc] = m; inv[m] = nc
        print(f'coluna {nc} criada para {ym2str(m)}')
K = load_rows(B, kname, 'A1:F40000')
D = load_rows(B, aba, f'A1:{max(H, key=CI)}40000')
valores = {}; coop_sum = collections.defaultdict(float); ct = []
for r in sorted(K):
    if r < first: continue
    b, ds = K[r].get(ecol), K[r].get(dcol)
    if b is None or ds is None: continue
    if b == 'Cooperativa Total' and b not in {k[0] for k in d}: ct.append((r, ds)); continue
    e = resolve_entidade(b, {k[0] for k in d}, by4)
    if e is None: continue
    for m in meses:
        if (e, ds, m) in d: v = d[(e, ds, m)]
        elif e in ents_m[m] and ds in descs_m[m]: v = 0.0
        else: continue
        valores[(r, m)] = v
        if is_coop(b): coop_sum[(ds, m)] += v
# Cooperativa Total: para cada linha, acha a regra (soma das coops da mesma descrição, ou Própria + Terceiros)
# no mês mais recente ANTERIOR aos meses informados em que o total tem valor; só grava nos meses em que a
# descrição veio no relatório (senão um relatório incompleto zeraria o total).
TERC = {'Crédito EQ Fonte Própria': 'Crédito EQ Fonte Terceiros', 'Crédito Não EQ Fonte Própria': 'Crédito Não EQ Fonte Terceiros'}
hist = sorted((m for m in inv if m < min(meses)), reverse=True)[:6]
sa = collections.defaultdict(float)
for r in K:
    if r >= first and is_coop(K[r].get(ecol)):
        for m in hist: sa[(K[r].get(dcol), m)] += cellnum(D.get(r, {}).get(inv[m]))
for r, ds in ct:
    regras = [[ds]] + ([[ds, TERC[ds]]] if ds in TERC else [])
    regra = None
    for m in hist:
        v = cellnum(D.get(r, {}).get(inv[m]))
        if not v: continue
        regra = next((g for g in regras if abs(v - sum(sa[(x, m)] for x in g)) <= max(0.5, 1e-6 * abs(v))), None)
        break
    if regra is None: print(f'  Cooperativa Total "{ds}": sem regra que feche no histórico, mantida como está'); continue
    for m in meses:
        if ds in descs_m[m]: valores[(r, m)] = sum(coop_sum[(x, m)] for x in regra)
# validação dos meses que já existem
for m in meses:
    if m not in inv: print(f'{ym2str(m)}: mês não existe na aba (colunas vão até {ym2str(max(H.values()))})'); continue
    tem = [(r, v) for (r, mm), v in valores.items() if mm == m]
    atual = [cellnum(D.get(r, {}).get(inv[m])) for r, _ in tem]
    if any(atual):
        eq = sum(1 for (r, v), x in zip(tem, atual) if abs(v - x) <= max(0.005, 1e-7 * abs(v)))
        print(f'{ym2str(m)} (controle): {eq} de {len(tem)} iguais ao Frame ({100 * eq / max(1, len(tem)):.1f}%)')
    else:
        print(f'{ym2str(m)} (novo): {len(tem)} células a gravar')
sh = Sheet(xl.sheetmap(B)[aba])
for (r, m), v in valores.items():
    if m in inv: sh.set_value(f'{inv[m]}{r}', v, style=sh.get_style(f'{inv[m]}{r}'))
sh.save()
print(f'{aba}: gravadas {sum(1 for (r, m) in valores if m in inv)} células ({", ".join(ym2str(m) for m in meses)})')
