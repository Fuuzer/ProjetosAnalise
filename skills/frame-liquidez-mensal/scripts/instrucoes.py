"""Conteúdo das instruções do Frame de Liquidez (versão retrieve) e geração da aba/planilha.

uso: python instrucoes.py --frame <frame_dir> [--planilha Instrucoes.xlsx] --situacao "texto"...
"""
import sys, os, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

TITULO = 'INSTRUÇÕES – Frame de Liquidez (versão retrieve do Smart View)'

ABAS = [  # aba, aplicação/cubo, servidor
    ('Balanço_25-26', 'DCont_25 / DCont_25', 'EssbaseCluster-1'),
    ('DSP_25-26', 'DCont_25 / DCont_25', 'EssbaseCluster-1'),
    ('DSP COOPS', 'DCont_25 / DCont_25', 'EssbaseCluster-1'),
    ('Recursos Corporativos_26', 'DCont_25 / DCont_25', 'EssbaseCluster-1'),
    ('Recursos Corporativos 2_2026', 'DCont_25 / DCont_25', 'EssbaseCluster-1'),
    ('IL - Liquidez', 'AcompDia / Estatist', 'EssbaseCluster-2'),
    ('Taxa média LCA_novo', 'AcompDia / Estatist', 'EssbaseCluster-2'),
    ('Poupança - Liquidez', 'PlnView / _Transf_', 'EssbaseCluster-1 (depende da base Transfer)'),
    ('LCA - Liquidez', 'PlnView / _Transf_', 'EssbaseCluster-1 (depende da base Transfer)'),
    ('TRANSFER COOPS', 'PlnView / _Transf_', 'EssbaseCluster-1 (depende da base Transfer)'),
]

RELATORIOS = [  # relatório, abas, filtros
    ('Preço de Transferência - Poupança', 'Poupança - Liquidez e TRANSFER COOPS',
     'Ano 2026 | Mês: o mês novo + o anterior (conferência) | Entidade: Níveis Gen2, Gen3, Gen4 | Conta: Níveis Gen1 a Gen9 (todos) | '
     'Versão v_transfer_poup (conferida em out/26: 100% igual ao Frame) | Cenário Realizado | Métrica Saldo Médio | Exportar > Dados > CSV'),
    ('Preço de Transferência - LCA', 'LCA - Liquidez',
     'Igual ao de Poupança, com Versão v_original_lca'),
    ('Precificação - Extrato', 'Precificação',
     'Ano 2026 | Mês: o mês novo + o anterior (conferência) | Entidade: Remover a Cooperativa Total, pesquisar "SICREDI" e clicar em Adicionar | '
     'Produtos: deixar Total Produtos e Serviços e trocar "Membros" por "+ Descendentes" (TODOS os produtos; não escolher grupos) | '
     'Conta: SOMENTE Remuneração Líquida (Conta = Tudo deixa o arquivo 2,5x maior e demorado) | Empresa Total Empresas | Métrica Extrato | '
     'Versão Fechado | Exportar > Dados > CSV (referência: set+out/26 deu ~21 MB, 225 produtos)'),
]


def linhas(situacao):
    L = []
    T = lambda *x: L.append(list(x))
    T(TITULO); T('')
    T('0. SITUAÇÃO DESTE ARQUIVO')
    for s in situacao: T('   • ' + s)
    T('')
    T('1. COMO ATUALIZAR (TODO MÊS)')
    T('   1) Faça uma cópia do arquivo antes de começar.')
    T('   2) Faixa Smart View > Opções > Opções de Dados > Supressão: desmarque TUDO (linhas e colunas).')
    T('   3) Opções de Membro: Exibição do Nome do Membro = "Somente Nome do Membro"; Recuo = "Nenhum". OK (se houver, "Salvar como Opções Padrão").')
    T('   4) Fórmulas > Opções de Cálculo > Manual (evita travar durante o retrieve).')
    T('   5) Em CADA aba da tabela 2: clique na aba > Painel do Smart View > Conexões Compartilhadas > Oracle Essbase > servidor > aplicação > cubo')
    T('      > botão direito no cubo > Conectar > faixa Smart View > Atualizar. Faça aba por aba (não use Atualizar Tudo).')
    T('   6) Se uma aba der erro, anote o texto do erro e siga para a próxima. Abas do Transfer: veja a seção 4.')
    T('   7) Fórmulas > Opções de Cálculo > Automático. Espere recalcular. NUNCA salve o arquivo em Manual: ele passa a abrir')
    T('      em Manual para todo mundo e o Dash só atualiza ao salvar. O Dash mostra um aviso vermelho em C5 quando o Excel está em Manual.')
    T('   8) Fontes Corporativas: digite em M3 o CDI do mês da data-base e em N3 o mês (ex.: 11/26). O3 fica vermelho enquanto N3 não for o mês da data-base.')
    T('   9) Confira (seção 6), salve como .xlsm e envie ao Claude para avançar o painel para o mês novo (seção 5).')
    T('')
    T('1A. SE OS NÚMEROS NÃO MUDAM AO TROCAR A COOPERATIVA')
    T('   Causa: o Excel está em cálculo Manual (o modo vale para o Excel inteiro e vem do primeiro arquivo aberto na sessão).')
    T('   Correção: Fórmulas > Opções de Cálculo > Automático (ou F9 para recalcular uma vez). Depois salve, para o arquivo abrir em Automático.')
    T('   Trocar a cooperativa recalcula cerca de 13 mil fórmulas (SOMASES no painel): é normal levar alguns segundos.')
    T('')
    T('1B. COOPERATIVA QUE MUDOU DE NOME')
    T('   O painel procura a cooperativa pelo nome completo. Quando uma aba de origem ainda traz o nome antigo (ex.: "0911 - SICREDI UNIÃO MS/TO"),')
    T('   a busca voltava zero ou #N/D sem aviso. Desde a v5, \'Aux painel liquidez\'!D3:M3 guardam uma chave por aba de origem:')
    T('   usa o nome exato quando ele existe e, se não existir, o código + curinga ("0911 - *"). Não apague essas células (linhas 1 a 3, colunas D a M).')
    T('   Se aparecer outra aba de origem buscada pelo nome, o Claude reaplica o ajuste com o script chave_coop.py.')
    T('')
    T('1C. NML NO DASH (desde a v6)')
    T('   Dash D9 mostra o NML oficial do SAS (mesma fonte de E9:J9, da Central e do Sistema). A aba Detalhamento NML abre o cálculo')
    T('   (saídas, entradas, estresse) sem piso/teto; G8 mostra o oficial e H8 a diferença. Dash D12 avisa quando os dois diferem.')
    T('   O Simulador usa a regra do SAS: saídas líquidas = MÁXIMO(Saídas - Entradas; 25% x Saídas). Limpe C10:C12 do Simulador antes de enviar o arquivo.')
    T('')
    T('2. ABAS DE DADOS E CUBOS')
    T('Aba', 'Aplicação / Cubo', 'Servidor')
    for a in ABAS: T(*a)
    T('Precificação', 'não tem conexão do Smart View', 'vem do relatório Precificação - Extrato (seção 4)')
    T('')
    T('3. O QUE NÃO FAZER (senão o painel quebra)')
    T('   • Não inserir, excluir ou mover colunas ou linhas nas abas de dados da tabela 2.')
    T('   • Não colar outra estrutura por cima dessas abas, não ordenar e não filtrar.')
    T('   • Não renomear as abas.')
    T('   • Não mexer nas abas ocultas K_... : elas guardam o código da cooperativa e da conta de cada linha, e o painel procura a cooperativa e a conta nelas.')
    T('   • Não ligar supressão de linhas (Sem Dados/Zero etc.): se uma linha sumir, as linhas deixam de corresponder às abas K_.')
    T('')
    T('4. ABAS DO TRANSFER (Poupança - Liquidez, LCA - Liquidez, TRANSFER COOPS)')
    T('   Erro: "Essbase Error (1023040) ... Error(1054011) Loading database Transfer is not currently permitted".')
    T('   O que é: o cubo PlnView/_Transf_ busca os dados em outra base Essbase, "Transfer" (servidor dtb1essbase001p), e essa base está impedida de carregar')
    T('   por configuração do administrador. NÃO é falta de permissão sua (essa daria "user does not have access").')
    T('   O que fazer: abrir chamado para a equipe que administra o Essbase / Planning (Hyperion/EPM), com o texto:')
    T('      "Ao consultar o cubo PlnView/_Transf_ pelo Smart View recebo o erro Essbase 1023040 / 1054011: Loading database Transfer is not currently permitted')
    T('       (servidor dtb1essbase001p, usuário partitionuser). Peço a liberação do carregamento da base Transfer, ou a confirmação de que ela foi')
    T('       descontinuada e qual é a fonte substituta."')
    T('   Enquanto não liberar: extraia os relatórios abaixo e envie ao Claude (CSV zipado). Ele preenche essas abas e a Precificação.')
    T('Relatório', 'Abas que alimenta', 'Filtros')
    for r in RELATORIOS: T(*r)
    T('   Conferência antes de enviar: aparecem os meses pedidos, várias cooperativas (ex.: "0902 - SICREDI PANTANAL MS"), linhas como "Captação Poupança",')
    T('   "AG - Superavit", "NC - Receita EQ Própria" (Poupança) e "Remuneração LCA" (Precificação). Arquivo de ~100 KB costuma ser filtro errado.')
    T('   Centrais (1000, 2000, 7000, 8000, 9000): o relatório de Poupança não traz centrais; o Claude calcula pela soma das cooperativas de cada central')
    T('   (regra conferida em set e out/26: 100% igual). Crédito EQ/Não EQ Fonte Terceiros das centrais fica somado na linha "Fonte Própria", como no cubo.')
    T('')
    T('5. AVANÇAR O PAINEL PARA O MÊS NOVO')
    T('   O retrieve traz os dados de todos os meses até dezembro, mas o painel e os gráficos mostram até o último mês fechado (data-base).')
    T('   Para avançar: envie ao Claude o Frame depois do retrieve (.xlsm zipado) + os CSVs da seção 4 do mês novo.')
    T('   O Claude confere o mês anterior (controle), preenche o que faltar, avança painel e gráficos e devolve o Frame.')
    T('   Virada do ano: as colunas vão até dez/2026. Em jan/2027 é preciso acrescentar 2027 (e confirmar se o cubo continua DCont_25).')
    T('')
    T('6. CONFERÊNCIAS RÁPIDAS DEPOIS DE ATUALIZAR')
    T('   • Texto tachado (traço sobre as palavras): os arquivos enviados não têm tachado. Se aparecer depois do retrieve, selecione a aba (Ctrl+T),')
    T('     Ctrl+1 > Fonte > desmarque Tachado. Se voltar a cada retrieve, veja em Smart View > Opções > Estilos de Célula se algum estilo usa fonte tachada e desmarque.')
    T('   • Dash Diagnóstico H2 e Fontes Corporativas K3 mostram a data-base esperada (ex.: 10/26).')
    T('   • Os gráficos do painel vão até a data-base.')
    T('   • Fontes Corporativas O3 sem aviso (CDI do mês informado em M3 e N3) e Simulador de Captação C10:C12 vazios.')
    T('   • Escolha uma cooperativa com dados (não uma "INC"/incorporada): o painel não deve mostrar erros de referência, de valor ou de busca.')
    T('   • Em cada aba de dados, a última linha preenchida continua a mesma (ex.: Balanço_25-26 até a linha 28106).')
    T('   • Linha 330 do painel pode mostrar erro de divisão por zero em cooperativas sem saldo de Recursos Corporativos em 2025 (coop nova ou sem dado).')
    T('')
    T('7. BLOCO SAS (Simulador de Captação, NML, IRRBB, curva, capital e fluxo de DV)')
    T('   Abas que recebem: DB_sim_capt (A3 detalhamento, J3 NML/ativo, X3 comparativo) e DB_sim_IRRBB (A1 IRRBB, J1 curva, Q1 capital, X1 fluxo DV).')
    T('   1) No SAS EG, sessão nova: rode 0.Carrega_Libnames e depois o Export (Simulador_NML) com %let DtPos = último dia do mês (ex.: \'31dez2026\'d).')
    T('   2) Confira no log: [1/7] a [7/7] criadas, "Arquivo XLSX aberto corretamente" e "O arquivo Excel foi criado corretamente".')
    T('   3) Envie ao Claude o Export_Tabelas_1.xlsx (/fsdata/gfc/Framework de liquidez/). Ele confere as regras abaixo, trata e cola no Frame.')
    T('   Regras do IRRBB (o SAS já aplica): só carteiras AG + código de 4 dígitos (agências e centrais; sem Banco, Conglomerado, CONF, CONG e Stress);')
    T('   NII pela metodologia Padronizada e EVE pela Interna; AG0718 e AG0810 usam a Interna nos dois; resultado = BRL + USD; 104 carteiras por mês.')
    T('   Conferências do Claude: datas (detalhamento/NML/comparativo/IRRBB/curva no mês; capital 1 mês defasado), coops faltando, limites (coluna J')
    T('   do comparativo) preenchidos, linhas de Depósitos com ORDEM 0, carteiras novas ou que sumiram no IRRBB.')
    T('   Atenção ao colar o código SAS: os textos \'Depósitos\' e \'Saldo total de depósitos\' perdem o acento se o código passar pelo Excel;')
    T('   a versão ajustada usa LIKE \'Dep%sitos\', que funciona com ou sem acento.')
    return L


def para_aba(L):
    rows = {}
    for i, l in enumerate(L, start=1):
        rows[i] = {chr(65 + j): v for j, v in enumerate(l) if v not in (None, '')}
    return rows


def planilha(L, path):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    wb = Workbook(); ws = wb.active; ws.title = 'INSTRUÇÕES'
    hdr = {'Aba', 'Relatório'}
    for i, l in enumerate(L, start=1):
        for j, v in enumerate(l):
            c = ws.cell(row=i, column=1 + j, value=v)
            if j == 0 and (i == 1 or (len(v) > 2 and v[0].isdigit() and v[1] == '.')): c.font = Font(bold=True, size=13 if i == 1 else 11)
            if l[0] in hdr: c.font = Font(bold=True); c.fill = PatternFill('solid', fgColor='DDEBF7')
            if j == 2: c.alignment = Alignment(wrap_text=True, vertical='top')
    for col, w in zip('ABC', [34, 34, 120]): ws.column_dimensions[col].width = w
    wb.save(path)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--frame'); ap.add_argument('--planilha'); ap.add_argument('--situacao', action='append', default=[])
    a = ap.parse_args(); L = linhas(a.situacao)
    if a.planilha: planilha(L, a.planilha); print('gravado', a.planilha)
    if a.frame:
        from adaptar_ao_retrieve import add_sheet, sheet_xml
        xml = sheet_xml(para_aba(L), {'A': 34, 'B': 34, 'C': 120})
        import xl
        sm = xl.sheetmap(a.frame)
        if 'INSTRUÇÕES' in sm: open(sm['INSTRUÇÕES'], 'w', encoding='utf8').write(xml); print('aba INSTRUÇÕES substituída'); sys.exit()
        add_sheet(a.frame, 'INSTRUÇÕES', xml)
        print('aba INSTRUÇÕES criada em', a.frame)
