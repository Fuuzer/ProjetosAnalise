"""Monta o .xlsm final e um .7z que cabe em e-mail/chat (< 10 MB).

uso: python empacotar.py <frame_dir> <saida_sem_extensao>   -> <saida>.xlsm e <saida>.7z

O .xlsm é o Frame completo. O .7z leva uma versão reduzida SEM PERDA de fórmulas: números na forma
mais curta, sem os valores calculados (o Excel recalcula ao abrir, fullCalcOnLoad), estilos não usados
removidos e a imagem da capa otimizada.
"""
import sys, os, re, io, shutil, zipfile, lzma, tempfile
dirp, out = sys.argv[1], sys.argv[2]
def pack(src, dst, method=zipfile.ZIP_DEFLATED):
    files = sorted((os.path.relpath(os.path.join(r, f), src) for r, _, fs in os.walk(src) for f in fs),
                   key=lambda x: (x != '[Content_Types].xml', not x.startswith('_rels'), x))
    with zipfile.ZipFile(dst, 'w', method, compresslevel=9 if method == zipfile.ZIP_DEFLATED else None) as z:
        for f in files:
            if not f.startswith('[trash]'): z.write(os.path.join(src, f), f)
# cálculo automático + recálculo completo ao abrir (a versão leve vai sem valores calculados;
# sem isso, um arquivo salvo em Manual abre com o Dash vazio/desatualizado até salvar)
_wb = os.path.join(dirp, 'xl', 'workbook.xml'); _x = open(_wb, encoding='utf8').read()
_x, _n = re.subn(r'<calcPr([^>]*?)/>', lambda m: '<calcPr' + re.sub(r'\s(calcMode|fullCalcOnLoad)="[^"]*"', '', m.group(1)) + ' fullCalcOnLoad="1"/>', _x, count=1)
assert _n == 1, 'calcPr não encontrado'; open(_wb, 'w', encoding='utf8').write(_x)
pack(dirp, out + '.xlsm')
# versão leve
tmp = tempfile.mkdtemp(); lite = os.path.join(tmp, 'lite'); shutil.copytree(dirp, lite)
def short(m):
    s = m.group(2)
    try:
        f = float(s); r = repr(f)
        if r.endswith('.0'): r = r[:-2]
        if float(r) == f and len(r) < len(s): return m.group(1) + b'<v>' + r.encode() + b'</v>'
    except Exception: pass
    return m.group(0)
num = re.compile(rb'(<c r="[A-Z]+\d+"(?: s="\d+")?>(?:<f[^>]*/>|<f[^>]*>[^<]*</f>)?)<v>([-0-9.Ee+]+)</v>')
cache = re.compile(rb'(<c r="[A-Z]+\d+")((?: s="\d+")?)(?: t="(?:str|e|b|n)")?>(<f[^>]*/>|<f[^>]*>[^<]*</f>)<v>[^<]*</v></c>')
wsd = os.path.join(lite, 'xl', 'worksheets')
for f in os.listdir(wsd):
    if not f.endswith('.xml'): continue
    p = os.path.join(wsd, f); x = open(p, 'rb').read()
    x = num.sub(short, x)
    x = cache.sub(lambda m: m.group(1) + m.group(2) + b'>' + m.group(3) + b'</c>', x)
    open(p, 'wb').write(x)
# estilos não usados
p = os.path.join(lite, 'xl', 'styles.xml'); x = open(p, encoding='utf8').read()
csx = re.search(r'(<cellStyleXfs[^>]*>)(.*?)(</cellStyleXfs>)', x, re.S)
cx = re.search(r'(<cellXfs[^>]*>)(.*?)(</cellXfs>)', x, re.S)
cst = re.search(r'(<cellStyles[^>]*>)(.*?)(</cellStyles>)', x, re.S)
if csx and cx and cst:
    xfs = re.findall(r'<xf [^>]*?/>|<xf [^>]*?>.*?</xf>', csx.group(2), re.S)
    styles = re.findall(r'<cellStyle [^>]*/>', cst.group(2))
    used = {int(v) for v in re.findall(r'xfId="(\d+)"', cx.group(2))}
    ks = [s for s in styles if 'builtinId=' in s or int(re.search(r'xfId="(\d+)"', s).group(1)) in used]
    keep = sorted(used | {int(re.search(r'xfId="(\d+)"', s).group(1)) for s in ks} | {0})
    rm = {o: n for n, o in enumerate(keep)}
    ks2 = [re.sub(r'xfId="(\d+)"', lambda m: f'xfId="{rm[int(m.group(1))]}"', s) for s in ks]
    x = (x[:csx.start()] + re.sub(r'count="\d+"', f'count="{len(keep)}"', csx.group(1), count=1) + ''.join(xfs[i] for i in keep) + csx.group(3)
         + x[csx.end():cx.start()] + cx.group(1) + re.sub(r'xfId="(\d+)"', lambda m: f'xfId="{rm[int(m.group(1))]}"', cx.group(2)) + cx.group(3)
         + x[cx.end():cst.start()] + re.sub(r'count="\d+"', f'count="{len(ks2)}"', cst.group(1), count=1) + ''.join(ks2) + cst.group(3) + x[cst.end():])
    open(p, 'w', encoding='utf8').write(x)
try:
    from PIL import Image
    ip = os.path.join(lite, 'xl', 'media', 'image1.png')
    if os.path.exists(ip):
        im = Image.open(ip).convert('RGB').quantize(colors=256)
        b = io.BytesIO(); im.save(b, 'PNG', optimize=True); open(ip, 'wb').write(b.getvalue())
except Exception as e: print('imagem não otimizada:', e)
nome = os.path.basename(out) + '.xlsm'
stored = os.path.join(tmp, nome); pack(lite, stored, zipfile.ZIP_STORED)
import py7zr
filters = [{'id': lzma.FILTER_LZMA2, 'preset': 9, 'dict_size': 192 * 2 ** 20, 'lc': 4, 'lp': 0, 'pb': 0}]
if os.path.exists(out + '.7z'): os.remove(out + '.7z')
with py7zr.SevenZipFile(out + '.7z', 'w', filters=filters) as a: a.write(stored, nome)
shutil.rmtree(tmp)
mb = os.path.getsize(out + '.7z') / 2 ** 20
print(f'{out}.xlsm ({os.path.getsize(out + ".xlsm") / 1e6:.1f} MB) e {out}.7z ({mb:.2f} MiB)' + ('  ⚠️ acima de 10 MB' if mb * 2**20 > 10e6 else ''))
