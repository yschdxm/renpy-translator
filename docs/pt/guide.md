# Tradutor para Ren'Py · Guia do usuário

[README](README.md) · [Baixar](https://github.com/yschdxm/renpy-translator/releases) · [简体中文 / Languages](../使用说明.md)

Use a ferramenta de tradução para Ren'Py para importar uma pasta de jogo ou um arquivo ZIP em um projeto local, revisar as traduções e exportar uma cópia do jogo para teste.

> Importe apenas jogos em que você confia e que tem autorização para processar. As solicitações ao modelo podem incluir texto original, traduções e contexto, além de gerar cobranças. Comece testando a tradução de um trecho curto.

Configuração do modelo → Gerenciamento de projetos → Nomes e personagens → Textos da interface → Diálogos → Configuração de fontes → Exportação do jogo

## 1. Configuração do modelo

![Configuração do modelo](../screenshots/07-settings.png)

Escolha um provedor ou configure um endpoint compatível personalizado. Informe a chave e o ID do modelo e confira a janela de contexto e o comprimento máximo da saída. Teste a conexão, salve a configuração e ative-a.

A configuração ativa vale para todos os projetos. Obter a lista de modelos apenas consulta o catálogo. Preencha os limites reais do serviço. O raciocínio pode consumir parte da cota de saída. Se o comprimento máximo da saída ficar em branco após uma atualização, preencha-o novamente.

Nas configurações avançadas, você pode ajustar a temperatura e o modo de raciocínio. O cache explícito vem desativado e só está disponível em algumas combinações de endpoint e modelo. Pode haver cobrança pela gravação ou pelo armazenamento em cache.

`1 K = 1,024 Tokens` · `1 M = 1,048,576 Tokens`

## 2. Configuração de caminhos

![Configuração de caminhos](../screenshots/11-paths.png)

O aplicativo procura o SDK correspondente à versão do motor e tenta baixá-lo se estiver ausente. Se for usada uma versão alternativa, consulte o log da tarefa. Antes de migrar, espere as tarefas terminarem e selecione uma pasta vazia. Mantenha o aplicativo aberto durante a migração.

`tools/` · `projects/` · `config/` · `data/` · `fonts/` · `backups/` · `exports/`

Antes de atualizar o programa, exporte um pacote do projeto, encerre o serviço em segundo plano e copie toda a pasta de dados. Guarde uma cópia de segurança separada dos arquivos do jogo. Para voltar à versão anterior, abra a cópia feita antes da atualização com a versão antiga e guarde separadamente as traduções feitas na versão nova.

> Guarde um backup completo fora das duas pastas e reserve espaço para uma cópia integral. O aplicativo copia e verifica os arquivos antes da troca e só depois remove os originais idênticos. Uma atualização por si só não exige mover os dados.

## 3. Gerenciamento de projetos

![Gerenciamento de projetos](../screenshots/01-projects.png)

Ao criar um projeto, escolha um dos 41 idiomas de destino. Por padrão, o idioma de destino acompanha o da interface. Você também pode defini-lo nas preferências. Para traduzir para outro idioma, crie um projeto a partir do jogo original.

Selecione a pasta do jogo original que contém a subpasta game. Você também pode enviar um ZIP ou criar um projeto a partir de um backup. Se o código-fonte estiver ausente, talvez seja necessário usar o unrpyc. Se houver uma tradução para o idioma de destino, você pode mantê-la, removê-la apenas da cópia de trabalho ou cancelar.

![Gerenciamento de projetos](../screenshots/08-new-project.png)

`.rpa` → `.rpyc` / `.rpy` → Ren'Py SDK → `game/tl/` → SQLite

O pacote do projeto preserva o trabalho de tradução. A cópia de segurança do jogo original serve para reparos ou para criar outro projeto. O jogo exportado serve para testes. Os três têm funções diferentes e não podem substituir uns aos outros.

### Backups do jogo

Excluir o projeto mantém o backup do jogo original. É possível adicionar um backup da mesma versão a projetos antigos. Alterar a pasta externa de backups mantém os backups anteriores em seu local atual. Confira os projetos vinculados antes de fazer uma limpeza.

`backups/originals/` · SHA-256

## 4. Nomes e personagens

![Nomes e personagens](../screenshots/02-names.png)

Defina primeiro os nomes traduzidos dos personagens principais. Operações em lote só preenchem campos vazios. A opção de manter o nome original afeta os textos já vinculados. Limpar os nomes traduzidos remove os nomes inseridos manualmente para os personagens selecionados. Limpar a análise remove apenas os perfis.

### Revisão dos vínculos de nomes

Compare o original e a tradução para confirmar, vincular manualmente ou ignorar a entrada. É possível desfazer ações em entradas já processadas. A caixa no cabeçalho da lista seleciona os resultados filtrados de todas as páginas. Confira a quantidade antes de enviar.

Confirme primeiro o que será enviado para revisão e como os resultados existentes serão tratados. Na revisão de nomes de personagens, você pode apenas gerar sugestões ou aplicar automaticamente os resultados que atendam aos critérios. Ao desfazer um lote, as alterações posteriores são preservadas.

> Importe apenas jogos em que você confia e que tem autorização para processar. As solicitações ao modelo podem incluir texto original, traduções e contexto, além de gerar cobranças. Comece testando a tradução de um trecho curto.

## 5. Textos da interface

![Textos da interface](../screenshots/03-strings.png)

Pesquise no texto original ou traduzido. A caixa no cabeçalho seleciona a página atual e o menu permite selecionar todos os resultados filtrados. Traduzir a seleção só preenche campos vazios. Clique em uma tradução para editar e pressione Ctrl/⌘+Enter para salvar. Confira as variáveis e as tags na prévia antes de substituir em lote.

### Textos incorporados

A varredura local não aciona o modelo. Confira o código-fonte para evitar confundir chaves da lógica interna com textos exibidos. A revisão com IA envia o código pertinente. Aplicar a extração processa todas as entradas pendentes, independentemente do filtro atual.

Após uma falha ou interrupção, confira primeiro a tarefa original na central de tarefas. Se houver opção de tentar novamente, apenas as entradas pendentes da seleção original serão processadas. Se a seleção não puder ser confirmada, volte à página original e selecione as entradas de novo. As solicitações já enviadas ainda podem ser cobradas.

## 6. Diálogos

![Diálogos](../screenshots/04-dialogue.png)

Filtre por personagem e use o menu Mais para escrever ou gerar um guia de estilo. O modo detalhado usa todas as referências. O modo leve mantém os termos, os nomes e as sugestões de tradução. O modo exclusivamente em lote dispensa o material de referência.

### Ajuste fino e interrupção

A quantidade de entradas de referência pode ser definida no intervalo de 0–200. Cada lote usa apenas o contexto anterior à primeira entrada e seu tamanho é ajustado automaticamente. Ao escolher parar após o lote atual, o aplicativo aguarda as respostas das requisições já enviadas e salva as traduções válidas.

Após uma falha ou interrupção, confira primeiro a tarefa original na central de tarefas. Se houver opção de tentar novamente, apenas as entradas pendentes da seleção original serão processadas. Se a seleção não puder ser confirmada, volte à página original e selecione as entradas de novo. As solicitações já enviadas ainda podem ser cobradas.

## 7. Glossário

![Glossário](../screenshots/05-glossary.png)

Adicione o texto original, a tradução e o tipo. Filtre pela origem e clique na tradução para revisá-la. Ao selecionar termos em várias páginas, limpar remove apenas as traduções e excluir remove definitivamente os termos selecionados.

Com o glossário ativado, os termos relevantes podem servir de referência para traduções futuras. Alterar termos não reescreve as traduções existentes.

## 8. Exportação e importação de traduções

É possível exportar para Excel, Word, TXT ou JSON. Na reimportação de JSON, as entradas são identificadas pelo texto original. Insira as traduções linha a linha no documento do Word preparado para tradução e preserve o tipo, o escopo, a quantidade de linhas e a ordem. A importação entre projetos exige o mesmo idioma de destino. Confira antes a prévia dos conflitos.

`exports/<project>/` · `.xlsx` · `.docx` · `.txt` · `.json`

O pacote do projeto preserva o trabalho de tradução. A cópia de segurança do jogo original serve para reparos ou para criar outro projeto. O jogo exportado serve para testes. Os três têm funções diferentes e não podem substituir uns aos outros.

## 9. Mapa de ramificações do enredo

![Mapa de ramificações do enredo](../screenshots/09-story-graph.png)

Depois de gerar o mapa, você pode expandir ramificações, buscar cenas ou ir direto aos finais. Gerar novamente pode acionar o modelo outra vez. Alguns saltos dinâmicos podem ficar de fora. Os resumos de IA servem como referência. A renderização experimental pelo motor executa o código do jogo. Ative-a apenas para jogos confiáveis.

## 10. Mapa de relações entre personagens

![Mapa de relações entre personagens](../screenshots/10-relations.png)

Filtre por facção ou veja quais personagens aparecem juntos. A IA pode inferir relações incorretas, e você pode adicioná-las manualmente. Ao gerar novamente, as relações adicionadas à mão são preservadas. O controle de renderização pelo motor é compartilhado com o mapa do enredo.

## 11. Exportação do jogo

![Exportação do jogo](../screenshots/06-export.png)

Adicione fontes primeiro e confira as entradas sem tradução e os avisos de exportação. Conforme o que o jogo suporta, escolha o idioma padrão, um controle flutuante ou um botão integrado. Se o jogo já tiver um menu de idiomas, use-o para testar após a exportação.

Corrija as variáveis ou tags danificadas em cada entrada afetada. Caso contrário, essas entradas manterão o texto original na exportação. Se houver conflito com um termo ou nome de personagem correspondente, prevalecerá a tradução da entrada.

A exportação verifica se há erros de compilação. O reparo automático pode acionar o modelo, reescrever traduções ou pular textos incorporados que apresentem problemas. Se a exportação ainda falhar, consulte o registro da tarefa para localizar e verificar o script correspondente.

`exports/<project>/<project>-translated.zip`

Confira primeiro os nomes dos personagens, a terminologia e o estilo. Em seguida, traduza a interface e os diálogos em lotes. Verifique fontes, variáveis e tags antes de exportar. Extraia o jogo exportado e teste os menus, os jogos salvos e as ramificações da história no próprio jogo.

## 12. Atualização de versão e reparo do projeto

Quando houver uma nova versão do jogo, selecione Atualizar versão, forneça o jogo original na nova versão e confira o relatório. As atualizações normais do aplicativo migram automaticamente o banco de dados do projeto. Se um projeto antigo apresentar problemas na exportação, repare-o com o jogo original da mesma versão ou com o backup vinculado. Evite usar um pacote exportado já traduzido.

### Atualização e retorno à versão anterior

Antes de atualizar o programa, exporte um pacote do projeto, encerre o serviço em segundo plano e copie toda a pasta de dados. Guarde uma cópia de segurança separada dos arquivos do jogo. Para voltar à versão anterior, abra a cópia feita antes da atualização com a versão antiga e guarde separadamente as traduções feitas na versão nova.

> Você pode escolher o idioma do instalador. Na primeira vez, o padrão é o idioma de exibição do Windows ou, se indisponível, o inglês. As atualizações sugerem a última escolha e a desinstalação usa o idioma da instalação. No Windows, a desinstalação preserva os dados por padrão. No modo interativo, você pode confirmar a exclusão dos dados do aplicativo na pasta indicada, incluindo projetos e backups locais. A desinstalação silenciosa sempre preserva os dados.

**Windows · v0.1.0–v0.5.16**　No Windows, a desinstalação apaga toda a pasta de instalação. Guarde os dados e as cópias de segurança fora dela.

Ao abrir um projeto antigo pela primeira vez, confira o idioma de destino e a camada em que as alterações serão gravadas. Confirmar o idioma não converte as traduções. Confira a prévia das entradas afetadas antes de decidir se vai migrá-las, arquivá-las ou restaurá-las.

## 13. Configuração de prompts

Os modelos de prompt do projeto têm prioridade sobre os globais. O idioma da interface determina qual conjunto de modelos é usado. As personalizações antigas em chinês simplificado continuam disponíveis nesse idioma. Se faltar a variável de destino, confira o modelo antes de confirmar que deseja mantê-lo ou trocar pelo modelo integrado. A prévia offline usa exemplos sintéticos.

`[[target_language]]` · `[[target_language_rules]]`

`[[text]]` · `[[?x]]` · `submit_translations`

## 14. Logs do aplicativo

Filtre por palavra-chave, nível ou módulo. Nas configurações de logs, você pode exportar um pacote de diagnóstico com dados sensíveis ocultados ou ativar temporariamente os logs detalhados. O prazo padrão de retenção é de 30 dias. Reduzi-lo exclui definitivamente os logs vencidos. Os logs de requisições ao modelo são gerenciados separadamente.

`logs/` · `app.log`

### Log de requisições

Os detalhes das cerca de 500 requisições mais recentes podem incluir textos originais e traduções. Limpar os detalhes exclui as requisições e respostas de todos os projetos e preserva os totais de uso.

## 15. Tarefas agendadas

Selecione o projeto e o escopo e defina uma contagem regressiva, um horário ou um intervalo. O intervalo pode passar da meia-noite e, ao terminar, cancela as tarefas em andamento. Os horários perdidos enquanto o serviço estiver parado não são recuperados. Se um modelo de prompt exigir confirmação, confira-o manualmente antes de iniciar.

`23:00–05:00`

Ao fechar o navegador, as tarefas continuam enquanto o serviço em segundo plano estiver em execução. Reabra a interface para acompanhar o andamento. Encerrar o serviço interrompe as tarefas.

Após uma falha ou interrupção, confira primeiro a tarefa original na central de tarefas. Se houver opção de tentar novamente, apenas as entradas pendentes da seleção original serão processadas. Se a seleção não puder ser confirmada, volte à página original e selecione as entradas de novo. As solicitações já enviadas ainda podem ser cobradas.

## 16. Integração com MCP

![Integração com MCP](../screenshots/12-mcp.png)

Após ativar, copie o endpoint efetivo e selecione Streamable HTTP no cliente. Reconecte após alternar entre o conjunto selecionado de ferramentas e o conjunto completo. O token protege apenas o endpoint MCP e deixa a API web local fora dessa proteção. Permita operações apenas de clientes confiáveis.

`http://127.0.0.1:7861/mcp/` · `Authorization: Bearer <token>` · `/api`

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

`start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`succeeded` → `result` → `path` / `download_url`

## 17. Fontes no aplicativo

Adicione fontes que tenham os caracteres do idioma de destino e permitam a distribuição. É possível selecionar vários arquivos de uma vez. Se não houver fontes disponíveis, a exportação será interrompida. Antes de excluir uma fonte, confira quais projetos a utilizam.

`fonts/` · `.ttf` · `.otf` · `.ttc`

## 18. Configuração de fontes

Defina a fonte de substituição padrão do projeto atual. Você também pode manter cada fonte original ou indicar outra. Após alterar, exporte novamente e confira no jogo se faltam caracteres e se as ligações de letras, as quebras de linha e a composição da direita para a esquerda estão corretas.

Confira primeiro os nomes dos personagens, a terminologia e o estilo. Em seguida, traduza a interface e os diálogos em lotes. Verifique fontes, variáveis e tags antes de exportar. Extraia o jogo exportado e teste os menus, os jogos salvos e as ramificações da história no próprio jogo.

## 19. Estatísticas de uso

Filtre por período, projeto, provedor e modelo. Clique em uma requisição para ver os detalhes. Configure os preços por milhão de tokens. Um campo em branco indica preço desconhecido e zero indica gratuidade. É possível definir preços por faixa de horário. Recalcular custos históricos exige confirmação separada.

### Log de requisições

Os detalhes das cerca de 500 requisições mais recentes podem incluir textos originais e traduções. Limpar os detalhes exclui as requisições e respostas de todos os projetos e preserva os totais de uso.

`data/app.db`

> Após a atualização da v0.5.16, os detalhes de solicitações antigas que foram mantidos ficam visíveis, mas não entram no total de uso. Confira as cobranças nas faturas do provedor.

## 20. Preferências

O idioma do aplicativo segue o do sistema por padrão e também afeta os prompts e as novas análises. Alterar o idioma da interface preserva as traduções existentes. As preferências são salvas automaticamente. Se houver falha, tente novamente. A migração da pasta de dados exige confirmação separada.

Ao criar um projeto, escolha um dos 41 idiomas de destino. Por padrão, o idioma de destino acompanha o da interface. Você também pode defini-lo nas preferências. Para traduzir para outro idioma, crie um projeto a partir do jogo original.

## 21. Idiomas do projeto

O idioma de origem pode ser detectado automaticamente ou definido manualmente. Correções de uma linha têm prioridade sobre as configurações de arquivo e cena. A camada de tradução de destino diferencia maiúsculas de minúsculas. A migração só preenche lacunas e preserva os vínculos manuais. Depois de arquivar camadas inativas, você pode visualizar a restauração por lote.

Ao abrir um projeto antigo pela primeira vez, confira o idioma de destino e a camada em que as alterações serão gravadas. Confirmar o idioma não converte as traduções. Confira a prévia das entradas afetadas antes de decidir se vai migrá-las, arquivá-las ou restaurá-las.

`game/tl/chinese/` · `game/tl/tchinese/`

## 22. Visão geral do projeto

Veja o progresso da tradução e as sugestões de próximos passos. Nas verificações antes da tradução, acesse a vinculação de nomes ou a revisão dos textos incorporados. Você pode reabrir o tutorial a qualquer momento no menu Ajuda.

Confira primeiro os nomes dos personagens, a terminologia e o estilo. Em seguida, traduza a interface e os diálogos em lotes. Verifique fontes, variáveis e tags antes de exportar. Extraia o jogo exportado e teste os menus, os jogos salvos e as ramificações da história no próprio jogo.

### Central de tarefas

Atualize a página para consultar as tarefas novamente. Quando for necessária uma confirmação, abra a tarefa correspondente e confira o problema antes de continuar.

Ao fechar o navegador, as tarefas continuam enquanto o serviço em segundo plano estiver em execução. Reabra a interface para acompanhar o andamento. Encerrar o serviço interrompe as tarefas.

Após uma falha ou interrupção, confira primeiro a tarefa original na central de tarefas. Se houver opção de tentar novamente, apenas as entradas pendentes da seleção original serão processadas. Se a seleção não puder ser confirmada, volte à página original e selecione as entradas de novo. As solicitações já enviadas ainda podem ser cobradas.
