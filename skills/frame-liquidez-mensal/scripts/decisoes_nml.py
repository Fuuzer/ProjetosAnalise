"""Decisões A1 a A4 da auditoria de nov/26 (idempotente).

uso: python decisoes_nml.py <frame_dir>

A1  PROC_sim_capt!B18/C18: saídas líquidas do LCR = MÁXIMO(Saídas - Entradas; 25% x Saídas), como no SAS
    (entradas abatem no máximo 75% das saídas). Antes: MÁXIMO(Saídas - Entradas; 75% x Entradas).
    D18 (auxiliar) passa a mostrar o limite das entradas: 75% x Saídas.
    Detalhamento NML!G7/K7 recebem o mesmo limite.
A2  Dash Diagnóstico!D9 = NML oficial do SAS (DB_sim_capt, coluna NML), a mesma fonte de E9:J9 e das linhas
    da Central e do Sistema. Se a coop não estiver no comparativo, usa o Detalhamento.
    Detalhamento NML!G8 mostra o oficial e H8 a diferença; Dash D12 avisa quando os dois diferem.
A3  Fontes Corporativas!U5 = NML oficial (Dash D9), não o simulado. Entradas do Simulador (C10:C12) limpas.
A4  Fontes Corporativas!N3 = mês do CDI informado em M3; O3 avisa quando não é o mês da data-base (K3).
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xl, xmledit

D = sys.argv[1]; sm = xl.sheetmap(D); log = []
AVISO = xmledit.Sheet(sm['Dash Diagnóstico']).get_style('C5')  # estilo do aviso de cálculo manual (higienizar.py)


def get(sh, a):
    xl._ss = None
    return (xl.load(D, sh, f'{a}:{a}').get(a) or (None, None, None))


def formula(sheet, cell, f, style=None):
    atual = (get(sheet, cell)[0] or '').lstrip('=')
    if atual == f: return
    s = xmledit.Sheet(sm[sheet]); s.set_formula(cell, f, style=style if style is not None else s.get_style(cell)); s.save()
    log.append(f'{sheet}!{cell} = {f[:90]}')


def texto(sheet, cell, t, style=None):
    if get(sheet, cell)[1] == t: return
    s = xmledit.Sheet(sm[sheet]); st = s.get_style(cell); s.set_inline(cell, t)
    if style is not None or st is not None: s.cell(cell).set('s', str(style if style is not None else st))
    s.save(); log.append(f'{sheet}!{cell} = "{t}"')


def limpa(sheet, cell):
    f, v, _ = get(sheet, cell)
    if f is None and v in (None, ''): return
    s = xmledit.Sheet(sm[sheet]); st = s.get_style(cell); s.clear(cell)
    if st is not None: s.cell(cell).set('s', str(st))
    s.save(); log.append(f'{sheet}!{cell} limpo (era {v})')


# A1
formula('PROC_sim_capt', 'B18', 'MAX(SUM(E28:E42)-SUM(E44:E50),0.25*SUM(E28:E42))')
formula('PROC_sim_capt', 'C18', 'MAX(SUM(H28:H42)-SUM(H44:H50),0.25*SUM(H28:H42))')
formula('PROC_sim_capt', 'D18', '0.75*SUM(H28:H42)')
formula('Detalhamento NML', 'G7', 'MAX(G11-G28,0.25*G11)+G37')
formula('Detalhamento NML', 'K7', 'MAX(K11-K28,0.25*K11)+K37')
# A2
OFICIAL = "VLOOKUP('Dash Diagnóstico'!$B$4,DB_sim_capt!$Y:$AA,3,0)"
texto('Detalhamento NML', 'C8', 'NML oficial (SAS)')
formula('Detalhamento NML', 'G8', f'IFERROR({OFICIAL},"")', style=xmledit.Sheet(sm['Detalhamento NML']).get_style('G7'))
formula('Detalhamento NML', 'H8',
        'IF(ISNUMBER(G8),IF(ABS(G7-G8)>0.0005,"Diferença de "&FIXED((G7-G8)*100,1)&" p.p. no oficial: piso/teto do NML ou base do LCR diferente",""),"Coop fora do comparativo do SAS")')
formula('Dash Diagnóstico', 'D9', "IFERROR(VLOOKUP($B$4,DB_sim_capt!$Y:$AG,3,0),'Detalhamento NML'!G7)")
formula('Dash Diagnóstico', 'D12',
        "IF(ABS('Detalhamento NML'!G7-D9)>0.0005,\"NML oficial (SAS). Detalhamento sem piso/teto: \"&FIXED('Detalhamento NML'!G7*100,1)&\"%\",\"\")")
# A3
formula('Fontes Corporativas', 'U5', "'Dash Diagnóstico'!D9")
for c in ('C10', 'C11', 'C12'): limpa('Simulador de Captação', c)
# A4
texto('Fontes Corporativas', 'N2', 'Mês do CDI (mm/aa)')
if get('Fontes Corporativas', 'N3')[1] in (None, ''): texto('Fontes Corporativas', 'N3', 'não informado')
formula('Fontes Corporativas', 'O3',
        'IF(TRIM(N3)=K3,"","ATENÇÃO: informe em M3 o CDI de "&K3&" e em N3 o mês ("&K3&")")', style=AVISO)

print('\n'.join(log) if log else 'nada a mudar (já aplicado)')
