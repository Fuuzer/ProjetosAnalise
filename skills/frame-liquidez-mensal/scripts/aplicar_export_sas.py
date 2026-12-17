"""Cola o Export_Tabelas (tratado) no Frame, nas mesmas posições da macro Atualiza Frame.

uso: python aplicar_export_sas.py <frame_dir> <Export_tratado.xlsx>

DB_sim_capt: A3 EXPORT_DET_SAIDAS (8 col), J3 EXPORT_NML_ATIVO_TOTAL (5), X3 EXPORT_COMPARATIVO_DEPOSITOS (10).
DB_sim_IRRBB: A1 EXPORT_IRRBB (6), J1 EXPORT_CURVA (5), Q1 EXPORT_CAPITAL (6), X1 EXPORT_FLUXO_SAIDAS_DV (5).
Datas viram número de série com o estilo da coluna; sobras do mês anterior são apagadas (fórmulas ficam).
"""
import sys, os, re, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xl
from xmledit import Sheet, load_sst_index, N
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter as gl, column_index_from_string as ci
B, EXP = sys.argv[1], sys.argv[2]
sm = xl.sheetmap(B)
sst = load_sst_index(B + '/xl/sharedStrings.xml')
wb = load_workbook(EXP, data_only=True)
EPOCH = datetime.datetime(1899, 12, 30)
def tab(name, ncols):
    out = []
    for r in wb[name].iter_rows(values_only=True):
        r = list(r[:ncols]) + [None] * (ncols - len(r[:ncols]))
        if any(v is not None for v in r): out.append(r)
    return out
def bloco(sh, rows, r0, c0, ncols, rmax):
    base = ci(c0)
    # estilo de referência por coluna (linha de dados logo abaixo do cabeçalho)
    ref = {j: sh.get_style(f'{gl(base+j)}{r0+1}') for j in range(ncols)}
    for i, row in enumerate(rows):
        for j in range(ncols):
            a = f'{gl(base+j)}{r0+i}'; v = row[j]
            st = sh.get_style(a) or (ref[j] if i > 0 else None)
            if isinstance(v, datetime.datetime): v = (v - EPOCH).days + (v - EPOCH).seconds / 86400
            if v is None:
                if sh.cell(a, create=False) is not None: sh.clear(a)
            else: sh.set_value(a, v, sst=sst, style=st)
    last = r0 + len(rows) - 1
    for rr, rowel in sh.rows.items():
        if last < rr <= rmax:
            for cel in list(rowel.findall(N + 'c')):
                col = re.sub(r'\d', '', cel.get('r'))
                if base <= ci(col) < base + ncols and cel.find(N + 'f') is None:
                    sh.clear(cel.get('r'))
    return len(rows) - 1
s = Sheet(sm['DB_sim_capt'])
res = {}
res['DET'] = bloco(s, tab('EXPORT_DET_SAIDAS', 8), 3, 'A', 8, 20002)
res['NML'] = bloco(s, tab('EXPORT_NML_ATIVO_TOTAL', 5), 3, 'J', 5, 20002)
res['COMP'] = bloco(s, tab('EXPORT_COMPARATIVO_DEPOSITOS', 10), 3, 'X', 10, 20002)
s.save()
s = Sheet(sm['DB_sim_IRRBB'])
res['IRRBB'] = bloco(s, tab('EXPORT_IRRBB', 6), 1, 'A', 6, 20000)
res['CURVA'] = bloco(s, tab('EXPORT_CURVA', 5), 1, 'J', 5, 20000)
res['CAPITAL'] = bloco(s, tab('EXPORT_CAPITAL', 6), 1, 'Q', 6, 20000)
res['FLUXO'] = bloco(s, tab('EXPORT_FLUXO_SAIDAS_DV', 5), 1, 'X', 5, 20000)
s.save()
print(res)
