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
| `validar.py` | Confere fórmulas, recalcula (LibreOffice) e checa os gráficos |
| `empacotar.py` | Gera o .xlsm e um .7z menor que 10 MB |
