"""Trata o Export_Tabelas do SAS antes de colar no Frame.

uso: python tratar_export_sas.py <Export_Tabelas_1.xlsx> <saida_tratada.xlsx>

- EXPORT_DET_SAIDAS: linhas de Depósitos com ORDEM 0 e ordem ORDEM, DESCRICAO, ENTIDADE (igual ao SAS).
- EXPORT_COMPARATIVO_DEPOSITOS: se PERC_LIMITES_NO_NML (col J) vier vazio, recalcula pelo detalhamento:
  VALOR de Limite de Saque de Cartao + Limites de Credito e Cheque Especial / SALDO de Saldo total de
  depósitos (SISTEMA = soma das coops do comparativo). Conferido em out/26: 100% igual ao SAS.
O IRRBB já vem tratado pelo SAS (NII Padronizada, EVE Interna, 0718/0810 Interna nos dois, só AG + 4 dígitos).
"""
import sys, re
from collections import defaultdict
from openpyxl import load_workbook
src, dst = sys.argv[1], sys.argv[2]
wb = load_workbook(src)
LIM = ('Limite de Saque de Cartao', 'Limites de Credito e Cheque Especial')
DEP = 'Saldo total de depósitos'
log = []
# 1) DET: ORDEM 0 para Depósitos e ordenação ORDEM, DESCRICAO, ENTIDADE (igual ao SAS)
ws = wb['EXPORT_DET_SAIDAS']
rows = [list(r) for r in ws.iter_rows(min_row=2, values_only=True)]
nfix = 0
for r in rows:
    if r[2] == 'Depósitos' and r[7] != 0: r[7] = 0; nfix += 1
rows.sort(key=lambda r: (r[7], (r[3] or '').encode('utf-8'), r[1]))
for i, r in enumerate(rows, 2):
    for j, v in enumerate(r, 1): ws.cell(i, j).value = v
log.append(f'DET: ORDEM corrigida em {nfix} linhas de Depósitos')
vl = defaultdict(float); sd = defaultdict(float)
for r in rows:
    if r[3] in LIM: vl[r[1]] += r[6] or 0
    if r[3] == DEP: sd[r[1]] += r[4] or 0
# 2) COMPARATIVO col J
ws = wb['EXPORT_COMPARATIVO_DEPOSITOS']
coops = [ws.cell(i, 2).value for i in range(2, ws.max_row + 1) if ws.cell(i, 2).value not in (None, 'SISTEMA')]
nj = 0
for i in range(2, ws.max_row + 1):
    k = ws.cell(i, 2).value
    if k is None: continue
    if k == 'SISTEMA':
        den = sum(sd[c] for c in coops); v = sum(vl[c] for c in coops) / den if den else None
    else:
        v = vl[k] / sd[k] if sd.get(k) else None
    if ws.cell(i, 10).value is None and v is not None:
        ws.cell(i, 10).value = v; ws.cell(i, 10).number_format = '0.00%'; nj += 1
log.append(f'COMPARATIVO: PERC_LIMITES_NO_NML preenchido em {nj} linhas')
wb.save(dst)
print('\n'.join(log))
