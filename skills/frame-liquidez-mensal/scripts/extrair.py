"""Descompacta o Frame (.xlsm, ou .7z/.zip contendo o .xlsm) numa pasta de trabalho.

uso: python extrair.py <Frame.xlsm|Frame.7z|Frame.zip> <pasta_destino>
"""
import sys, os, zipfile, shutil, tempfile
src, dst = sys.argv[1], sys.argv[2]
if os.path.exists(dst): shutil.rmtree(dst)
os.makedirs(dst)
tmp = tempfile.mkdtemp()
x = src
if src.lower().endswith('.7z'):
    import py7zr
    with py7zr.SevenZipFile(src) as a: a.extractall(tmp)
elif src.lower().endswith('.zip'):
    zipfile.ZipFile(src).extractall(tmp)
if x is src and not src.lower().endswith(('.xlsm', '.xlsx')):
    cands = [os.path.join(r, f) for r, _, fs in os.walk(tmp) for f in fs if f.lower().endswith(('.xlsm', '.xlsx'))]
    if len(cands) != 1: sys.exit(f'esperava 1 planilha dentro do arquivo, achei {cands}')
    x = cands[0]
if src.lower().endswith('.xlsb'):
    sys.exit('Frame em .xlsb não pode ser editado: abra no Excel e salve como .xlsm (Pasta de Trabalho Habilitada para Macro).')
zipfile.ZipFile(x).extractall(dst)
print('Frame descompactado em', dst, '| origem', os.path.basename(x))
