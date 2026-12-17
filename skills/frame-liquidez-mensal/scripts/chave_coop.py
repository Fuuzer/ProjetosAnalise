"""Busca da cooperativa por código quando o nome mudou (idempotente).

uso: python chave_coop.py <frame_dir>

O painel (Aux painel liquidez) e o RACIONAL RECOMENDAÇÕES procuram a cooperativa pelo nome completo
("0911 - SICREDI UNIÃO MS/TO E OESTE DA BA"). Algumas abas de origem trazem o nome antigo
("0911 - SICREDI UNIÃO MS/TO"), e aí a busca volta zero ou #N/D sem aviso.

Correção: em 'Aux painel liquidez'!D2:M3 ficam chaves por aba de origem:
    =SE(CONT.SE(<coluna de nomes>;$B$2)>0;$B$2;$B$3&" - *")
Usa o nome exato quando ele existe (nada muda para as demais coops) e, se não existir, procura pelo
código com curinga. As SOMASES passam a usar essa chave; os PROCX ganham modo curinga (,,2).
Também protege 5 células do Dash (D24, F24, I24, I25, L19) contra #DIV/0! em coop sem dado no mês.
"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xl, xmledit
D = sys.argv[1]; sm = xl.sheetmap(D)
FONTES = [  # (coluna da chave, aba, coluna de nomes)
    ('D', 'K_DSP_25-26', '$B:$B'), ('E', 'K_IL', '$B:$B'), ('F', 'K_LCA', '$B:$B'), ('G', 'K_Poupança', '$B:$B'),
    ('H', 'Precificação', '$B:$B'), ('I', 'Recursos Corporativos_25', '$B:$B'), ('J', 'Recursos Corporativos 2_2025', '$B:$B'),
    ('K', 'Limites DI Intra', 'B:B'), ('L', 'Taxa média LCA', '$C:$C'), ('M', 'K_TaxaLCA', '$B:$B')]

def protege_dash():
    """Dash D24/F24/I24/I25/L19 dividem por saldos do mês; coop sem dado no mês mostrava #DIV/0!."""
    xl._ss = None
    d = xl.load(D, 'Dash Diagnóstico', 'D19:L25'); sh = xmledit.Sheet(sm['Dash Diagnóstico']); n = 0
    alt = {'D24': '""', 'F24': '""', 'I24': '"Novo IL: sem dado no mês"', 'I25': '"Novo IL: sem dado no mês"', 'L19': '""'}
    for a, txt in alt.items():
        f = (d.get(a) or (None,))[0]
        if not f or f.upper().startswith('=IFERROR('): continue
        sh.set_formula(a, f'IFERROR({f[1:]},{txt})', style=sh.get_style(a)); n += 1
    if n: sh.save()
    print('Dash protegido contra #DIV/0!:', n, 'células')

p = sm['Aux painel liquidez']; x = open(p, encoding='utf8').read()
if 'Chaves de busca' in x and '$D$3' in x:
    print('chaves já aplicadas'); protege_dash(); sys.exit(0)
tot = {}
for col, aba, rng in FONTES[:7]:
    pat = re.compile(r"('?" + re.escape(aba) + r"'?!" + re.escape(rng) + r",)(?:'Aux painel liquidez'!)?\$B\$2(?![\d])")
    x, n = pat.subn(lambda m: m.group(1) + f"'Aux painel liquidez'!${col}$3", x); tot[aba] = n
pat = re.compile(r"_xlfn\.XLOOKUP\(\$B\$2,('Taxa média LCA'!\$C:\$C,'Taxa média LCA'!\$?[A-Z]+:\$?[A-Z]+)\)")
x, tot['Taxa média LCA'] = pat.subn(lambda m: f"_xlfn.XLOOKUP($L$3,{m.group(1)},,2)", x)
pat = re.compile(r"_xlfn\.XLOOKUP\(\$B\$2,('K_TaxaLCA'!\$B:\$B,'Taxa média LCA_novo'!\$?[A-Z]+:\$?[A-Z]+)\)")
x, tot['K_TaxaLCA'] = pat.subn(lambda m: f"_xlfn.XLOOKUP($M$3,{m.group(1)},,2)", x)
open(p, 'w', encoding='utf8').write(x)
q = sm['RACIONAL RECOMENDAÇÕES']; y = open(q, encoding='utf8').read()
pat = re.compile(r"_xlfn\.XLOOKUP\('Aux painel liquidez'!\$B\$2,('Limites DI Intra'!B:B,'Limites DI Intra'![A-Z]+:[A-Z]+)\)")
y, tot['Limites DI Intra'] = pat.subn(lambda m: f"_xlfn.XLOOKUP('Aux painel liquidez'!$K$3,{m.group(1)},,2)", y)
open(q, 'w', encoding='utf8').write(y)
sh = xmledit.Sheet(p)
sh.set_inline('D1', 'Chaves de busca da coop por aba de origem (nome atual; se não existir, código + curinga). Ver chave_coop.py')
for col, aba, rng in FONTES:
    sh.set_inline(f'{col}2', aba)
    sh.set_formula(f'{col}3', f"IF(COUNTIF('{aba}'!{rng},$B$2)>0,$B$2,$B$3&\" - *\")", value='')
sh.save()
print('substituições:', tot)
protege_dash()
