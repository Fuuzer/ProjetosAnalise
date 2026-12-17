"""Higiene do Frame (rodar antes de empacotar). Idempotente.

uso: python higienizar.py <frame_dir>

1. Cálculo automático + recálculo completo ao abrir (calcPr sem calcMode="manual", com fullCalcOnLoad).
   Sem isso o Dash não muda ao trocar a cooperativa e só atualiza ao salvar.
2. Remove nomes definidos quebrados (#REF!, #N/A) ou que apontam para arquivos externos, e os vínculos externos
   (xl/externalLinks) quando nada mais os usa.
3. Dash Diagnóstico!C5: aviso em vermelho quando o Excel está em cálculo Manual (INFO("recalc")).
"""
import sys, os, re, html, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xl, xmledit
D = sys.argv[1]
p = os.path.join(D, 'xl/workbook.xml'); x = open(p, encoding='utf8').read()
x, n = re.subn(r'<calcPr([^>]*?)/>', lambda m: '<calcPr' + re.sub(r'\s(calcMode|fullCalcOnLoad)="[^"]*"', '', m.group(1)) + ' fullCalcOnLoad="1"/>', x, count=1)
assert n == 1
rem = []
def rm(m):
    v = html.unescape(m.group(2))
    if '#REF!' in v or v.strip() == '#N/A' or re.search(r'\[\d+\]', v):
        rem.append(m.group(1)); return ''
    return m.group(0)
x = re.sub(r'<definedName ([^>]*)>([^<]*)</definedName>', rm, x)
ext = False
if not re.search(r'\[\d+\]', re.sub(r'<externalReferences>.*?</externalReferences>', '', x)):
    # só remove os vínculos se nenhuma fórmula de aba usar [n]
    usa = any(re.search(rb'<f[^>]*>[^<]*\[\d+\]', open(os.path.join(D, 'xl/worksheets', f), 'rb').read())
              for f in os.listdir(os.path.join(D, 'xl/worksheets')) if f.endswith('.xml'))
    if not usa and '<externalReferences>' in x:
        x = re.sub(r'<externalReferences>.*?</externalReferences>', '', x); ext = True
open(p, 'w', encoding='utf8').write(x)
if ext:
    r = os.path.join(D, 'xl/_rels/workbook.xml.rels'); y = open(r, encoding='utf8').read()
    open(r, 'w', encoding='utf8').write(re.sub(r'<Relationship [^>]*externalLink[^>]*/>', '', y))
    c = os.path.join(D, '[Content_Types].xml'); z = open(c, encoding='utf8').read()
    open(c, 'w', encoding='utf8').write(re.sub(r'<Override [^>]*externalLinks/[^>]*/>', '', z))
    shutil.rmtree(os.path.join(D, 'xl/externalLinks'), ignore_errors=True)
# aviso de cálculo manual no Dash
dash = xl.sheetmap(D)['Dash Diagnóstico']; s = open(dash, encoding='utf8').read()
if 'INFO("recalc")' not in s:
    st = os.path.join(D, 'xl/styles.xml'); t = open(st, encoding='utf8').read()
    nf = int(re.search(r'<fonts count="(\d+)"', t).group(1))
    t = re.sub(r'<fonts count="\d+"', f'<fonts count="{nf+1}"', t, count=1)
    t = t.replace('</fonts>', '<font><b/><sz val="10"/><color rgb="FFC00000"/><name val="Calibri"/><family val="2"/><scheme val="minor"/></font></fonts>', 1)
    cx = re.search(r'<cellXfs count="(\d+)">(.*?)</cellXfs>', t, re.S); cnt = int(cx.group(1))
    t = t.replace(cx.group(0), f'<cellXfs count="{cnt+1}">' + cx.group(2) +
                  f'<xf numFmtId="0" fontId="{nf}" fillId="0" borderId="0" xfId="0" applyFont="1" applyAlignment="1"><alignment vertical="center"/></xf></cellXfs>', 1)
    open(st, 'w', encoding='utf8').write(t)
    sh = xmledit.Sheet(dash)
    sh.set_formula('C5', 'IF(INFO("recalc")="Manual","ATENÇÃO: Excel em cálculo MANUAL. Aperte F9 ou vá em Fórmulas > Opções de Cálculo > Automático","")', value='', style=cnt)
    sh.save(); aviso = 'incluído'
else: aviso = 'já existia'
print(f'calcPr ok | nomes removidos: {len(rem)} | vínculos externos removidos: {ext} | aviso C5: {aviso}')
