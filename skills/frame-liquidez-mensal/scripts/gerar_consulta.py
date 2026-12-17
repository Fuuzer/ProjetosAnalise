"""Gera a planilha de Consulta do Smart View para o(s) mês(es) novo(s).

uso: python gerar_consulta.py <frame_dir> --ate mm/aaaa [--controle 2] --saida Consulta.xlsx

Cada aba é uma grade livre (free-form) com as MESMAS linhas, na mesma ordem, da aba de mesmo nome
do Frame (sem a coluna de fórmula e sem as colunas de descrição), e uma coluna por mês:
os meses de controle (já existentes no Frame, para validação) e os meses novos.
Grava ao lado um <saida>.map.json com o mapeamento linha da consulta -> linha do Frame.
"""
import sys, os, json, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from frame_lib import *
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

ap = argparse.ArgumentParser()
ap.add_argument('frame_dir'); ap.add_argument('--ate', required=True); ap.add_argument('--controle', type=int, default=2)
ap.add_argument('--saida', required=True)
a = ap.parse_args()
alvo = parse_ym(a.ate)
ult = ultimo_mes(a.frame_dir)
last = max(v for k, v in ult.items() if k in CONSULTA_NOMES and v)
meses = list(range(last - a.controle + 1, alvo + 1))
print('Frame vai até', ym2str(last), '| consulta com', [ym2str(m) for m in meses])

wb = Workbook(); ws0 = wb.active; ws0.title = 'LEIA-ME'
mapping = {}; resumo = []
for name, cubo, server, keys, pov, extra, estilo, first in CONSULTA:
    rows = load_rows(a.frame_dir, name, f'A1:F40000')
    kidx = keys
    ws = wb.create_sheet(name); nk = len(keys); d0 = nk + 1; hdr_rows = 3 + len(extra)
    for i, m in enumerate(pov): ws.cell(row=1, column=d0 + i, value=m)
    for j, m in enumerate(meses):
        ws.cell(row=2, column=d0 + j, value=str(m // 12))
        ws.cell(row=3, column=d0 + j, value=month_name(estilo, m % 12))
        for e, em in enumerate(extra): ws.cell(row=4 + e, column=d0 + j, value=em)
    r_out = hdr_rows + 1; fr = []
    for r in sorted(rows):
        if r < first: continue
        vals = [rows[r].get(k) for k in kidx]
        if any(v is None or not isinstance(v, str) or not v.strip() for v in vals): continue
        for i, v in enumerate(vals):
            ws.cell(row=r_out, column=1 + i, value=v).number_format = '@'
        fr.append(r); r_out += 1
    for rr in range(1, hdr_rows + 1):
        for cc in range(1, d0 + max(len(pov), len(meses))): ws.cell(row=rr, column=cc).number_format = '@'
    for i in range(nk): ws.column_dimensions[L(1 + i)].width = 34 if i == 0 else 28
    mapping[name] = {'frame_rows': fr, 'data_col': d0, 'first_row': hdr_rows + 1, 'meses': meses}
    resumo.append((name, cubo, server, len(fr), hdr_rows + len(fr)))

b = Font(bold=True); fill = PatternFill('solid', fgColor='DDEBF7')
txt = [
    (f'Consulta Smart View: {", ".join(ym2str(m) for m in meses)}  (os {a.controle} primeiros meses são controle)', Font(bold=True, size=13)),
    ('Cada aba tem as MESMAS linhas, na mesma ordem, da aba de mesmo nome do Frame. Não altere, não ordene, não apague linhas.', None),
    ('', None),
    ('ANTES (uma vez): Smart View > Opções > Opções de Dados > Supressão: desmarque TUDO (linhas e colunas).', b),
    ('                 Opções de Membro > Exibição do Nome do Membro: "Somente Nome do Membro". OK.', None),
    ('EM CADA ABA: clique na aba > Painel do Smart View > Conexões Compartilhadas > Oracle Essbase > servidor > aplicação > cubo', b),
    ('             > botão direito no cubo > Conectar > faixa Smart View > Atualizar (não use Atualizar Tudo).', None),
    ('             Sem "Conectar"? use "Análise Ad hoc"; se perguntar se usa o conteúdo da planilha: Sim; se oferecer limpar: Não.', None),
    ('AO FINAL: confira a "Última linha esperada" de cada aba, salve e envie.', b),
    ('', None),
]
r = 1
for t, f in txt:
    c = ws0.cell(row=r, column=1, value=t)
    if f: c.font = f
    r += 1
for j, t in enumerate(['Aba', 'Aplicação / Cubo', 'Servidor', 'Linhas', 'Última linha esperada']):
    c = ws0.cell(row=r, column=1 + j, value=t); c.font = b; c.fill = fill
for row in resumo:
    r += 1
    for j, v in enumerate(row): ws0.cell(row=r, column=1 + j, value=v)
for col, w in zip('ABCDE', [30, 22, 18, 10, 20]): ws0.column_dimensions[col].width = w
wb.save(a.saida)
json.dump(mapping, open(a.saida + '.map.json', 'w'), ensure_ascii=False)
print('gravado', a.saida, '+ .map.json')
for x in resumo: print(f'  {x[0]:30} {x[3]:6} linhas')
