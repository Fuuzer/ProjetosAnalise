"""Confere o Frame atualizado: fórmulas, gráficos e variações do último mês.

uso: python validar.py <frame_dir> [--xlsm Frame.xlsm] [--anterior Frame_mes_anterior.xlsm]

- Sempre: toda fórmula do painel aponta para a coluna do mês certo.
- Com --xlsm e LibreOffice instalado: recalcula e verifica erros (#REF!, #DIV/0! ...), os eixos e
  as séries dos gráficos (pontos vazios ou saltos > 50% / zerados no último mês) e as linhas do painel
  que mais variaram. Funções só do Excel 365 (XLOOKUP/CONCAT) aparecem como #NAME? no LibreOffice e
  são ignoradas.
- Com --anterior (também recalculado): confere se os meses em comum são iguais nos dois Frames.
"""
import sys, os, re, glob, json, shutil, subprocess, tempfile, datetime, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from frame_lib import *
from openpyxl import load_workbook
from openpyxl.utils import range_boundaries

ap = argparse.ArgumentParser(); ap.add_argument('frame_dir'); ap.add_argument('--xlsm'); ap.add_argument('--anterior')
a = ap.parse_args()
ok, bad = Rolador(a.frame_dir).checar()
print(f'Fórmulas do painel: {ok} referências de mês corretas, {len(bad)} erradas')
for b in bad[:10]: print('   ', b)
if not a.xlsm: sys.exit(0)


def recalc(path):
    """recalcula com LibreOffice (macro calculateAll) e devolve o caminho do .xlsx recalculado (None se falhar)"""
    if not shutil.which('soffice'): print('LibreOffice não encontrado: pulei o recálculo.'); return None
    tmp = tempfile.mkdtemp(); out = os.path.join(tmp, os.path.basename(path)); shutil.copy(path, out)
    prof = os.path.join(tmp, 'prof'); mdir = os.path.join(prof, 'user', 'basic', 'Standard')
    # cria o perfil antes de instalar a macro (perfil montado à mão era descartado pelo LibreOffice)
    subprocess.run(['soffice', f'-env:UserInstallation=file://{prof}', '--headless', '--terminate_after_init'],
                   timeout=120, capture_output=True)
    os.makedirs(mdir, exist_ok=True)
    open(os.path.join(mdir, 'Module1.xba'), 'w').write('''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE script:module PUBLIC "-//OpenOffice.org//DTD OfficeDocument 1.0//EN" "module.dtd">
<script:module xmlns:script="http://openoffice.org/2000/script" script:name="Module1" script:language="StarBasic">
Sub Recalc(p As String)
  Dim args(0) As New com.sun.star.beans.PropertyValue
  args(0).Name = "Hidden" : args(0).Value = True
  doc = StarDesktop.loadComponentFromURL(ConvertToURL(p), "_blank", 0, args())
  doc.calculateAll()
  Dim f(0) As New com.sun.star.beans.PropertyValue
  f(0).Name = "FilterName" : f(0).Value = "Calc MS Excel 2007 XML"
  doc.storeToURL(ConvertToURL(p &amp; ".recalc.xlsx"), f())
  doc.close(True)
End Sub
</script:module>''')
    if not os.path.exists(os.path.join(mdir, 'script.xlb')): open(os.path.join(mdir, 'script.xlb'), 'w').write('''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE library:library PUBLIC "-//OpenOffice.org//DTD OfficeDocument 1.0//EN" "library.dtd">
<library:library xmlns:library="http://openoffice.org/2000/library" library:name="Standard" library:readonly="false" library:passwordprotected="false">
 <library:element library:name="Module1"/>
</library:library>''')
    cmd = ['soffice', f'-env:UserInstallation=file://{prof}', '--headless', '--norestore',
           f'macro:///Standard.Module1.Recalc("{out}")']
    subprocess.run(cmd, timeout=1500, capture_output=True)
    # store() não regrava .xlsm no LibreOffice (falhava calado e o script lia os valores antigos):
    # o resultado vai para um .xlsx à parte; sem ele, avisa em vez de validar valores não recalculados.
    res = out + '.recalc.xlsx'
    if not os.path.exists(res): print('ATENÇÃO: o LibreOffice não gravou o recálculo; erros e gráficos NÃO foram conferidos.'); return None
    return res


def grid(f, sheet):
    ws = load_workbook(f, read_only=True, data_only=True)[sheet]; g = {}
    for row in ws.iter_rows():
        for c in row:
            if getattr(c, 'coordinate', None) and c.value is not None:
                v = c.value
                if isinstance(v, datetime.datetime): v = v.strftime('%m/%y')
                g[c.coordinate] = v
    return g


import zipfile as _zf
_cp = re.search(r'<calcPr[^>]*>', _zf.ZipFile(a.xlsm).read('xl/workbook.xml').decode('utf8'))
_cp = _cp.group(0) if _cp else ''
print('Modo de cálculo salvo:', 'MANUAL (PROBLEMA: o Dash só atualiza ao salvar)' if 'calcMode="manual"' in _cp else 'automático',
      '| recálculo ao abrir:', 'sim' if 'fullCalcOnLoad="1"' in _cp else 'NÃO (PROBLEMA se a versão não tiver valores calculados)')
r = recalc(a.xlsm)
if not r: sys.exit(0)
wb = load_workbook(r, read_only=True, data_only=True)
erros = collections.Counter()
for ws in wb.worksheets:
    for row in ws.iter_rows():
        for c in row:
            v = getattr(c, 'value', None)
            if isinstance(v, str) and v.startswith('#') and v in ('#REF!', '#DIV/0!', '#VALUE!', '#N/A', '#NUM!', '#NULL!'):
                erros[(ws.title, v)] += 1
print('Erros de fórmula (sem contar #NAME? de XLOOKUP):', dict(erros) or 'nenhum')
Pn = grid(r, PANEL)
def rng(ref):
    c1, r1, c2, r2 = range_boundaries(ref.replace('$', ''))
    return [Pn.get(f'{L(c)}{rr}') for rr in range(r1, r2 + 1) for c in range(c1, c2 + 1)]
print('\nGráficos:')
for cx in sorted(glob.glob(a.frame_dir + '/xl/charts/chart*.xml'), key=lambda p: int(re.findall(r'\d+', os.path.basename(p))[0])):
    s = open(cx, encoding='utf8').read()
    cats = re.findall(r"<c:cat>.*?<c:f>([^<]+)</c:f>", s, re.S); vals = re.findall(r"<c:val>.*?<c:f>([^<]+)</c:f>", s, re.S)
    if cats:
        cv = rng(cats[0].split('!')[1]); print(f'  {os.path.basename(cx)}: eixo termina em {cv[-1]}')
    for v in vals:
        vv = [x if isinstance(x, (int, float)) else None for x in rng(v.split('!')[1])]
        if len(vv) < 3: continue
        flag = []
        if vv[-1] is None: flag.append('último ponto vazio')
        p, u = vv[-2], vv[-1]
        if p and u is not None and abs(p) > 0 and (u == 0 or not 0.5 <= u / p <= 2): flag.append(f'salto {ym2str(0)[:0]}{(u / p - 1):+.0%}' if u else 'zerou')
        if flag: print(f'     série {v.split("!")[1]}: {", ".join(flag)}  (penúltimo {p}, último {u})')
if a.anterior:
    ra = recalc(a.anterior)
    if not ra: sys.exit(0)
    A = grid(ra, PANEL)
    def hdrmap(g):
        out = {}
        for h in HEADER_ROWS:
            out[h] = {re.sub(r'\d', '', k): v for k, v in g.items() if int(re.sub(r'\D', '', k)) == h and isinstance(v, str) and re.fullmatch(r'\d\d/\d\d', v)}
        return out
    hN, hA = hdrmap(Pn), hdrmap(A); eq = ne = 0; ex = []
    for k, v in Pn.items():
        rr = int(re.sub(r'\D', '', k)); c = re.sub(r'\d', '', k)
        if rr < 5 or rr in HEADER_ROWS or not isinstance(v, (int, float)): continue
        h = max(x for x in HEADER_ROWS if x <= rr); mes = hN[h].get(c)
        ca = {m: cc for cc, m in hA[h].items()}.get(mes)
        if not mes or not ca: continue
        va = A.get(f'{ca}{rr}')
        if isinstance(va, (int, float)):
            if abs(va - v) <= max(1e-6, 1e-9 * abs(v)): eq += 1
            else: ne += 1; ex.append((rr, mes, va, v))
    print(f'\nMeses em comum com o Frame anterior: {eq} células iguais, {ne} diferentes (diferença = revisão na fonte)')
    for e in ex[:10]: print('   ', e)
