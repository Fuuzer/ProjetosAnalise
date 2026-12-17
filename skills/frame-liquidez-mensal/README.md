# frame-liquidez-mensal (em construção)

Scripts para a atualização mensal do Frame de Liquidez: geração da planilha de Consulta do Smart View,
leitura dos relatórios (Preço de Transferência Poupança/LCA e Precificação - Extrato), validação dos meses
de controle, inclusão dos meses novos, rolagem do painel/gráficos, validação e empacotamento.

Nenhum dado é versionado aqui: só código. As planilhas e relatórios (classificação Uso Interno) ficam fora do repositório.

| Script | Função |
|---|---|
| `extrair.py` | Descompacta o Frame (.xlsm/.7z) numa pasta de trabalho |
| `gerar_consulta.py` | Gera a Consulta do Smart View para os meses novos |
| `atualizar_frame.py` | Valida, revisa, acrescenta meses novos e rola o painel |
| `tratar_export_sas.py` | Confere e trata o Export_Tabelas do SAS (limites do comparativo, ORDEM) |
| `aplicar_export_sas.py` | Cola o Export tratado em DB_sim_capt e DB_sim_IRRBB |
| `validar.py` | Confere fórmulas, recalcula (LibreOffice) e checa os gráficos |
| `higienizar.py` | Antes de empacotar: força cálculo automático + recálculo ao abrir, remove nomes quebrados e vínculos externos e põe aviso de cálculo manual no Dash (C5) |
| `chave_coop.py` | Painel acha a cooperativa pelo código quando o nome mudou na aba de origem (chaves em Aux painel liquidez!D3:M3) e protege 5 células do Dash contra #DIV/0!. Idempotente. |
| `decisoes_nml.py` | Decisões de nov/26: Simulador com a regra do SAS (25% das saídas), NML oficial no Dash D9 com diferença no Detalhamento, Fontes U5 oficial, Simulador limpo e campo do mês do CDI com aviso. Idempotente. |
| `empacotar.py` | Gera o .xlsm e um .7z menor que 10 MB |
