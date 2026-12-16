"""Gera a planilha com as abas do Frame no formato pronto para o retrieve do Smart View.

uso: python gerar_abas_retrieve.py <frame_dir> --saida Abas_SmartView.xlsx [--ate mm/aaaa]

Cada aba é uma grade livre (free-form) limpa:
  - linha 1: membros fixos (POV); linha 2: ano; linha 3: mês; linhas extras de cabeçalho quando a aba tem;
  - linhas = as mesmas da aba de mesmo nome do Frame, na mesma ordem, uma coluna por dimensão (nome do membro),
    sem a coluna de fórmula (ESQUERDA) e sem colunas de descrição;
  - colunas de mês: do primeiro mês que a aba tem hoje até --ate (padrão: dezembro do ano corrente), já criadas,
    para não ser preciso inserir coluna todo mês. Mês ainda não carregado no Essbase volta vazio (#Missing).
Inclui a aba "Chaves" (linha da grade -> linha do Frame e rótulos originais) para conferência e integração.
"""
import sys, os, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from frame_lib import *
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment

# abas do cubo de Transferência (PlnView/_Transf_) também podem ser atualizadas pelo Smart View
TRANSF = [
    ('Poupança - Liquidez', 'PlnView / _Transf_', 'EssbaseCluster-1', ['B', 'C'], ['v_original_poup', 'Realizado', 'Saldo Médio'], [], 'full', 4),
    ('LCA - Liquidez',      'PlnView / _Transf_', 'EssbaseCluster-1', ['B', 'C'], ['v_original_lca', 'Realizado', 'Saldo Médio'], [], 'full', 4),
    ('TRANSFER COOPS',      'PlnView / _Transf_', 'EssbaseCluster-1', ['B', 'C'], ['v_original_poup', 'Realizado'], ['Saldo Médio'], 'full', 5),
]
ap = argparse.ArgumentParser(); ap.add_argument('frame_dir'); ap.add_argument('--saida', required=True); ap.add_argument('--ate')
ap.add_argument('--desde', action='append', default=[], help='ABA=mm/aaaa: primeiro mês da grade dessa aba')
ap.add_argument('--extra', action='append', default=[], help='ABA=mm/aaaa=NOME: aba extra de teste começando nesse mês')
ap.add_argument('--so', action='append', default=[], help='gera só estas abas')
a = ap.parse_args(); B = a.frame_dir
DESDE = {k: parse_ym(v) for k, v in (x.split('=', 1) for x in a.desde)}
EXTRA = [(x.split('=')[0], parse_ym(x.split('=')[1]), x.split('=')[2]) for x in a.extra]
ult = ultimo_mes(B); last = max(v for v in ult.values() if v)
fim = parse_ym(a.ate) if a.ate else ym(last // 12, 12)

wb = Workbook(); ws0 = wb.active; ws0.title = 'LEIA-ME'
wk = wb.create_sheet('Chaves')
for j, t in enumerate(['Aba', 'Linha na grade', 'Linha no Frame', 'Rótulo 1', 'Rótulo 2', 'Rótulo 3']):
    wk.cell(row=1, column=1 + j, value=t).font = Font(bold=True)
kr = 2; resumo = []
LISTA = []
for spec in CONSULTA + TRANSF:
    if a.so and spec[0] not in a.so: continue
    LISTA.append((spec[0], spec, DESDE.get(spec[0])))
    for aba, ini_x, nome_x in EXTRA:
        if aba == spec[0]: LISTA.append((nome_x, spec, ini_x))
for titulo, (name, cubo, server, keys, pov, extra, estilo, first), ini_forcado in LISTA:
    H, yrow = source_headers(B, name)
    ini = ini_forcado or min(H.values()); meses = list(range(ini, fim + 1))
    hc = load_rows(B, name, f'A1:FZ{yrow + 1}')
    nomes = {}
    for k, m0 in H.items(): nomes.setdefault(m0 % 12, hc[yrow + 1][k])
    rows = load_rows(B, name, 'A1:F40000')
    ws = wb.create_sheet(titulo); nk = len(keys); d0 = nk + 1; hdr = 3 + len(extra)
    for i, m in enumerate(pov): ws.cell(row=1, column=d0 + i, value=m)
    for j, m in enumerate(meses):
        ws.cell(row=2, column=d0 + j, value=str(m // 12))
        # no cubo de Transferência os meses validados são os nomes completos (Setembro, Outubro...)
        nm = month_name('full', m % 12) if cubo.startswith('PlnView') else nomes.get(m % 12, month_name(estilo, m % 12))
        ws.cell(row=3, column=d0 + j, value=nm)
        for e, em in enumerate(extra): ws.cell(row=4 + e, column=d0 + j, value=em)
    r_out = hdr + 1; n = 0
    for r in sorted(rows):
        if r < first: continue
        vals = [rows[r].get(k) for k in keys]
        if any(v is None or not isinstance(v, str) or not v.strip() for v in vals): continue
        for i, v in enumerate(vals): ws.cell(row=r_out, column=1 + i, value=v).number_format = '@'
        if titulo == name:
            for j, v in enumerate([name, r_out, r] + vals): wk.cell(row=kr, column=1 + j, value=v)
            kr += 1
        r_out += 1; n += 1
    for rr in range(1, hdr + 1):
        for cc in range(1, d0 + max(len(pov), len(meses))): ws.cell(row=rr, column=cc).number_format = '@'
    for i in range(nk): ws.column_dimensions[L(1 + i)].width = 34 if i == 0 else 28
    ws.freeze_panes = ws.cell(row=hdr + 1, column=d0)
    resumo.append((titulo, cubo, server, f'{ym2str(meses[0])} a {ym2str(meses[-1])}', len(meses), n, hdr + n,
                   L(d0), L(d0 + len(meses) - 1)))

b = Font(bold=True); h1 = Font(bold=True, size=13); fill = PatternFill('solid', fgColor='DDEBF7')
txt = [
    ('Abas do Frame no formato do Smart View (teste de retrieve)', h1),
    ('Objetivo: testar se cada aba atualiza só com "Atualizar". Depois do teste, eu integro esse formato ao Frame.', None),
    ('Não altere, não ordene e não apague linhas ou colunas. Não use Atualizar Tudo: atualize aba por aba.', None),
    ('', None),
    ('1) OPÇÕES (uma vez): faixa Smart View > Opções', b),
    ('   Opções de Dados > Supressão: desmarque TUDO, em linhas e colunas (Sem Dados/Ausente, Zero, Sem Acesso, Inválido, Sublinhados, Membros Repetidos).', None),
    ('   Opções de Membro > Exibição do Nome do Membro: "Somente Nome do Membro".  Recuo (Indentação): "Nenhum".', None),
    ('   Formatação: desmarque "Usar Estilos de Célula do Excel" se a grade ficar colorida demais (opcional). OK, e se houver, "Salvar como Opções Padrão".', None),
    ('2) CÁLCULO: Fórmulas > Opções de Cálculo > Manual (evita travar). Volte para Automático no fim.', b),
    ('3) EM CADA ABA: clique na aba > Painel do Smart View > Conexões Compartilhadas > Oracle Essbase > servidor > aplicação > cubo (tabela abaixo)', b),
    ('   > botão direito no cubo > Conectar > faixa Smart View > Atualizar.', None),
    ('   Sem "Conectar"? use "Análise Ad hoc"; se perguntar se usa o conteúdo da planilha: Sim; se oferecer limpar: Não.', None),
    ('4) CONFIRA em cada aba e anote na coluna "Resultado do teste" (ok / erro + texto do erro):', b),
    ('   - a última linha preenchida é a "Última linha"; as colunas de mês continuam começando e terminando nas mesmas colunas;', None),
    ('   - meses ainda não carregados podem vir vazios/#Missing: é normal;', None),
    ('   - as abas do PlnView/_Transf_ só funcionam quando a base Transfer está liberada (fora do fechamento do mês).', None),
    ('5) Salve e me envie (zip). Se uma aba travar ou der erro, pule para a próxima e me mande a print.', b),
    ('', None),
]
r = 1
for t, f in txt:
    c = ws0.cell(row=r, column=1, value=t)
    if f: c.font = f
    r += 1
cab = ['Aba', 'Aplicação / Cubo', 'Servidor', 'Meses', 'Nº meses', 'Linhas', 'Última linha', '1ª col. mês', 'Última col. mês', 'Resultado do teste']
# tamanho da grade (células de dado) ajuda a achar o limite do servidor
for j, t in enumerate(cab):
    c = ws0.cell(row=r, column=1 + j, value=t); c.font = b; c.fill = fill
for row in resumo:
    r += 1
    for j, v in enumerate(row): ws0.cell(row=r, column=1 + j, value=v)
r += 2
ws0.cell(row=r, column=1, value='Precificação não está aqui: no Frame ela não tem conexão do Smart View. Continua vindo do relatório Precificação - Extrato '
         '(ou me diga de qual cubo ela vem).')
for col, w in zip('ABCDEFGHIJ', [30, 20, 18, 18, 9, 9, 12, 11, 13, 40]): ws0.column_dimensions[col].width = w
wb.save(a.saida)
print('gravado', a.saida)
for x in resumo: print(f'  {x[0]:30} {x[3]:16} {x[4]:3} meses  {x[5]:6} linhas  colunas {x[7]}..{x[8]}')
