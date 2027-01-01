# Ferramenta de tradução para Ren'Py · Guia de uso

[README](README.md) · [Releases](https://github.com/yschdxm/renpy-translator/releases) · [简体中文 / Languages](../使用说明.md)

**Importação**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

O ZIP pode conter pastas, outro ZIP do jogo ou um APK com seus arquivos RPA. Também é possível selecionar arquivos RPA separados junto com o pacote principal. Se forem detectados vários jogos ou plataformas, extraia o ZIP externo e escolha uma única edição.

Pacote original da mesma versão para a plataforma de destino (opcional) · ZIP / APK / XAPK / APKS

**Exportação**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Experimental)

Use a ferramenta de tradução para Ren'Py para importar uma pasta de jogo ou um arquivo ZIP em um projeto local, revisar as traduções e exportar uma cópia do jogo para teste.

Importe apenas jogos confiáveis e que você tem autorização para processar. As solicitações ao modelo podem incluir texto original, traduções e contexto, além de gerar custos. Comece testando a tradução de um trecho curto.

**Primeiro uso**　Em «Preferências», escolha o idioma do aplicativo e, em «Configuração do modelo», teste a conexão. O ícone «?» ao lado do título da página abre o capítulo correspondente. As capturas de tela mostram apenas a posição dos controles; os textos dos botões seguem a interface atual.

Configuração do modelo → Novo projeto → Nomes e personagens → Strings da interface → Diálogos → Configuração de fontes → Exportar jogo

**Outros idiomas · Languages**

[English](../en/guide.md) · [繁體中文](../zh-Hant/guide.md) · [日本語](../ja/guide.md) · [한국어](../ko/guide.md) · [Español](../es/guide.md) · [Français](../fr/guide.md) · [Deutsch](../de/guide.md) · [Italiano](../it/guide.md) · [Português](../pt/guide.md) · [Nederlands](../nl/guide.md)

[Svenska](../sv/guide.md) · [Dansk](../da/guide.md) · [Norsk](../no/guide.md) · [Suomi](../fi/guide.md) · [Polski](../pl/guide.md) · [Čeština](../cs/guide.md) · [Română](../ro/guide.md) · [Magyar](../hu/guide.md) · [Türkçe](../tr/guide.md) · [Ελληνικά](../el/guide.md)

[Русский](../ru/guide.md) · [Українська](../uk/guide.md) · [Български](../bg/guide.md) · [Српски](../sr/guide.md) · [العربية](../ar/guide.md) · [فارسی](../fa/guide.md) · [עברית](../he/guide.md) · [اردو](../ur/guide.md) · [हिन्दी](../hi/guide.md) · [বাংলা](../bn/guide.md)

[मराठी](../mr/guide.md) · [தமிழ்](../ta/guide.md) · [తెలుగు](../te/guide.md) · [Tiếng Việt](../vi/guide.md) · [Bahasa Indonesia](../id/guide.md) · [Bahasa Melayu](../ms/guide.md) · [Filipino](../fil/guide.md) · [ไทย](../th/guide.md) · [ខ្មែរ](../km/guide.md) · [မြန်မာ](../my/guide.md)

## 1. Configuração do modelo

Início → Configurações → Modelos

![Configuração do modelo](../screenshots/07-settings.png)

Escolha um provedor ou uma interface compatível personalizada, informe a chave e o ID do modelo e confira a janela de contexto e o comprimento máximo da saída. Teste a conexão, salve e ative a configuração.

Clique em «Obter lista de modelos» para consultar online os modelos disponíveis na sua conta e mesclá-los na lista suspensa. Essa ação apenas lê o catálogo de modelos e não envia conteúdo para tradução. Em plataformas com muitos modelos, como SiliconFlow ou OpenRouter, você pode buscar a lista online e selecionar. Ao escolher «Interface personalizada compatível com OpenAI», é possível preencher manualmente o Base URL e o ID do modelo para manter compatibilidade com gateways especiais.

- **Janela de contexto**: capacidade total real oferecida pelo serviço do modelo (`1 K = 1,024 Tokens`, `1 M = 1,048,576 Tokens`); em modelos locais, informe o valor efetivamente carregado.
- **Comprimento máximo da saída**: número máximo de tokens de saída permitido por solicitação (incluindo o consumo de raciocínio contabilizado pelo provedor na cota), usado como limite de geração e restrição para divisão dinâmica de lotes.
- O conteúdo de raciocínio conta no comprimento máximo da saída, e todos os recursos de tradução e revisão seguem essa configuração.

Nas configurações avançadas, você pode ajustar a temperatura e o modo de raciocínio. O cache explícito vem desativado por padrão e só está disponível em determinadas combinações de endereço de serviço e modelo. A gravação ou o armazenamento em cache pode gerar cobranças.

Após trocar de provedor ou de modelo, confira novamente a capacidade e os preços unitários. A janela de contexto de modelos antigos é convertida de K para tokens. Versões antigas usavam `1000` para indicar ausência de limite de saída especificado; após a atualização, esse campo fica em branco e deve ser preenchido conforme a capacidade real. Nas configurações novas, é possível informar `1000` explicitamente.

A configuração ativa vale para todos os projetos. Veja o SDK e a pasta de dados no capítulo 2, a integração MCP no capítulo 16 e as estatísticas de uso no capítulo 19.

## 2. Configuração de caminhos

![Configuração de caminhos](../screenshots/11-paths.png)

### Ren'Py SDK

Ao criar, atualizar e exportar projetos, o aplicativo faz a correspondência exata do SDK pela versão do motor do jogo e baixa automaticamente a versão ausente. Se não conseguir obter a versão exata, recua para a mais recente da mesma versão principal e avisa no log da tarefa. O SDK fica instalado em `tools/` dentro da pasta de dados.

### Pasta de dados

Aqui ficam projetos, configurações, logs, arquivos exportados e demais dados. Antes de migrar, aguarde o término das tarefas, salve uma cópia completa à parte e escolha uma pasta vazia. Não encerre o serviço durante a migração. Alterar o local externo de backups do jogo original não move backups antigos.

Antes de atualizar o programa, exporte um pacote do projeto, encerre o serviço em segundo plano e copie toda a pasta de dados. Salve uma cópia separada dos backups externos do jogo. Para voltar à versão anterior, abra a cópia feita antes da atualização com o programa antigo e guarde separadamente as traduções feitas na versão nova.

> Antes de migrar, guarde um backup completo fora das pastas antiga e nova e reserve espaço extra para uma cópia integral. O aplicativo copia e verifica os arquivos e só limpa a cópia antiga idêntica após a troca bem-sucedida. Atualizar o programa em si não exige migração manual.

## 3. Gerenciamento de projetos

![Gerenciamento de projetos](../screenshots/01-projects.png)

Antes de reparar ou atualizar um projeto, salve as alterações e feche as abas desse projeto em todas as janelas.

Em Início, você pode gerenciar projetos, configurar modelos e consultar o uso e os logs do aplicativo. Na seção Projetos da página inicial, você pode abrir vários projetos ao mesmo tempo e trabalhar em cada um em uma aba independente.

Use `Ctrl+Shift+M` para abrir a aba ativa em uma janela separada e `Ctrl+Shift+Alt+M` para trazê-la de volta à janela principal. Se a nova janela não abrir, a aba original continuará aberta. A aba acompanha o ponteiro do mouse enquanto você a arrasta.

Por padrão, os projetos usam o modelo global. Você pode escolher outra configuração em “Modo de tradução” no projeto. Se a excluir, escolha outra antes de enviar novas solicitações.

Arraste a aba do projeto para a barra de abas de outra janela para movê-la para lá. A janela secundária fecha automaticamente quando você move ou fecha a última aba. Também pode arrastar uma aba para fora da janela para abrir outra. Os rascunhos locais são salvos automaticamente. Selecione Salvar para aplicar as alterações ao projeto. Na biblioteca de projetos, use Rascunho · Exportar para recuperar os rascunhos locais, inclusive os mantidos ao excluir um projeto. Pela rede local, os rascunhos ficam apenas na sessão atual do navegador.

O pacote do projeto preserva o trabalho de tradução; o backup do jogo original serve para reparos ou para criar outro projeto; o jogo exportado serve para testes. Os três não substituem uns aos outros.

### Novo projeto

![Novo projeto](../screenshots/08-new-project.png)

Ao criar um projeto, escolha um entre os 41 idiomas de destino. Por padrão, o destino acompanha o idioma da interface, mas também pode ser definido nas preferências. Para traduzir para outro idioma, crie outro projeto a partir do jogo original.

Selecione a pasta raiz do jogo original que contém a subpasta `game/`, um arquivo ZIP ou um backup do jogo original. Pacotes de projeto existentes podem ser importados na biblioteca de projetos. Durante a criação, o programa extrai `.rpa` conforme necessário, chama o `unrpyc` para arquivos `.rpyc` sem código-fonte, gera os modelos de tradução com o Ren'Py SDK e os importa no SQLite. O pacote de lançamento para Windows já inclui os componentes de descompilação.

Se uma tradução existente for detectada durante a criação ou atualização de um projeto em segundo plano, a janela de confirmação será exibida novamente.

Ao criar ou atualizar um projeto, o aplicativo reconhece nomes alternativos comuns dos 41 idiomas de destino. Por exemplo, `chinese` e `schinese` indicam chinês simplificado. Se “Traduções existentes encontradas” mostrar apenas uma tradução de destino claramente identificada, escolha **Importar traduções existentes**, **Excluir a tradução e traduzir novamente** ou **Cancelar**.

Se houver várias, confira a prévia, marque as desejadas e clique em **Importar traduções selecionadas**. Para variantes regionais ou identificadores desconhecidos, confirme que a tradução deve ser usada no idioma de destino atual. Se não houver correspondência clara, escolha **Pular importação**. Se faltarem os comentários com o texto original, o aplicativo recupera as traduções dos diálogos que correspondem aos modelos do jogo.

A exclusão só é oferecida se a pasta pertencer claramente à tradução de destino. Apenas essa tradução é removida da cópia do jogo e os modelos são gerados novamente. O jogo original, as traduções em outros idiomas e as traduções manuais do projeto ficam intactos. Nenhuma solicitação paga é enviada automaticamente.

Corrigir o idioma de origem detectado não altera o idioma de destino. Atualização de versão, reparo e importação de pacote mantêm o destino original do projeto. A importação entre projetos vale apenas para projetos com o mesmo idioma de destino; chinês simplificado e chinês tradicional não podem ser importados diretamente um no outro. Em projetos antigos com camada de tradução não reconhecida, faça backup primeiro e confira no painel de idiomas do projeto o idioma das traduções existentes. A confirmação não converte traduções existentes.

### Backups do jogo

«Backups do jogo» salva os arquivos originais do jogo antes do processamento. «Exportar pacote do projeto» salva o projeto de tradução; o backup do jogo original não é incluído no pacote exportado.
Você pode ativar ou desativar o backup separadamente na criação e na atualização. O backup usa ZIP sem compactação, ocupa aproximadamente o tamanho de um jogo, e o envio de ZIP exige espaço temporário para extração.
O local padrão é `backups/originals` dentro da pasta de dados e pode ser alterado para uma pasta externa. Mudar o local não move backups externos existentes.
Arquivos idênticos são armazenados uma única vez; se a criação ou atualização não concluir, o backup já gerado pode ser encontrado em «Não vinculados».

- Para projetos antigos, clique em «Adicionar backup ao projeto», selecione o projeto e forneça a pasta ou o ZIP do jogo original da mesma versão.
- «Reparar projeto» seleciona prioritariamente o backup vinculado, verifica o SHA-256 antes de usar, e também é possível usar «Criar projeto a partir de backup». A verificação e a extração do backup mostram o volume processado e o total.
- Excluir o projeto mantém o backup do jogo original. Por padrão, são mantidas as duas versões históricas mais recentes; versões mais antigas aparecem como «Histórico limpável». Antes de limpar, confira todos os projetos vinculados, marque e confirme a exclusão. Excluir o backup do jogo original não exclui as traduções.
- Se a verificação do backup falhar, forneça o jogo original novamente. Se a origem contiver links simbólicos ou junções de diretório, preserve os arquivos originais por conta própria e desative o backup dessa operação.

### Gerenciamento de projetos

Voltar ao Início ou fechar a aba de um projeto não cancela as tarefas em segundo plano. Antes de atualizar, renomear ou excluir um projeto, salve as alterações e feche a aba dele.

| Botão | Descrição |
|---|---|
| Abrir | Abre o projeto em uma aba própria ou muda para ela se já estiver aberta |
| Renomear | Altera o nome do projeto sem mudar o idioma de destino |
| Atualizar versão | Atualiza o projeto no mesmo local quando sair uma nova versão do jogo (veja o capítulo 12) |
| Reparar projeto | Atualiza um projeto antigo com o jogo original após upgrade do aplicativo, mantendo as traduções |
| Exportar | Exporta o pacote do projeto (para backup ou migração; pode ser importado em outro computador) |
| Excluir | Exclui os dados do projeto (não afeta o jogo original) |

## 4. Nomes e personagens

![Nomes e personagens](../screenshots/02-names.png)

A tradução de nomes e a análise de personagens usam os termos do projeto extraídos de diálogos e da interface. Apenas a referência integrada de strings da interface é ignorada.

Os nomes e as análises de personagens podem ser preenchidos aos poucos; não é necessário concluir todos antes de traduzir. Recomenda-se definir primeiro os nomes traduzidos dos personagens principais para reduzir inconsistências.

- **Processar personagens em lote**: marque os personagens desejados, clique em «Traduzir selecionados (quantidade)» no topo e escolha traduzir e analisar, apenas traduzir nomes ou apenas analisar. A caixa no cabeçalho alterna apenas a página atual; o menu ao lado permite «Selecionar todos os resultados filtrados». Personagens sem nome de exibição não podem ser marcados. A seleção é mantida ao trocar de página, mas é limpa ao alterar a busca ou o filtro. Clique em «Cancelar seleção» ou pressione `Esc` para voltar ao menu completo. Operações em lote apenas preenchem lacunas e preservam nomes preenchidos, a opção de manter nome original e perfis existentes.

- **Limpar traduções**: limpa todos os nomes traduzidos dos personagens selecionados, **incluindo traduções feitas por IA e traduções manuais**. A opção de manter nome original, as análises e as traduções de diálogos existentes permanecem inalteradas.
- **Limpar análise**: limpa apenas os perfis de análise dos personagens selecionados. Os nomes traduzidos e as traduções de diálogos existentes permanecem inalterados.

Selecione todos os membros de um grupo com o mesmo nome antes de limpar as traduções.

**Possível nota**　Filtre os nomes salvos para verificar explicações de variáveis. Novos nomes sinalizados não são salvos nem traduzidos novamente de forma automática.

**Verificação de traduções**　Em “Personagens e nomes”, “Strings da interface” e “Diálogo”, a verificação inclui apenas as entradas traduzidas. “Visão geral” mostra quantas entradas exigem atenção. Edite e salve a tradução ou ignore avisos e mensagens informativas. Não é possível ignorar erros. Se o original ou a tradução mudar, a verificação será refeita. Selecione as entradas e confirme “Retraduzir com IA” para gerar apenas um rascunho. Pode haver cobrança. Antes da exportação, o sistema repete a verificação de segurança.

### Manter nome original

Mantém os nomes traduzidos já preenchidos. Diálogos e strings vinculados acompanham o estado dessa opção. Projetos antigos podem confirmar vínculos em «Revisão de vínculos de nomes».

Diálogos e strings da interface recém-traduzidos são vinculados aos nomes claramente identificados. Ao editar o nome traduzido ou alternar a opção, os textos vinculados acompanham a mudança. Se você alterar manualmente um nome em uma frase para um apelido, aquele trecho pode manter a forma independente. Jogos já exportados precisam ser exportados novamente para refletir as alterações.

Nome traduzido igual ao original → Converter opção antiga de manter nome original

Após filtrar, marque apenas os personagens que deseja converter e exclua valores manuais idênticos que devem ser preservados. Ao confirmar, esses valores iguais ao original serão limpos, a opção de manter nome original será ativada e as traduções existentes do projeto inteiro serão vinculadas.

### Revisão de vínculos de nomes

Por padrão, o aplicativo exclui palavras comuns em minúsculas como `you` e `woman` antes de verificar se há personagens com o mesmo nome. Nas escritas sem distinção entre maiúsculas e minúsculas, considera as formas de tratamento e os limites das palavras do idioma.

Por padrão, uma designação genérica que aparece apenas na tradução não exige a revisão da linha. O aplicativo também examina o texto seguinte para identificar pronomes no início da frase. Se a designação for o nome de um personagem, marque-a como nome próprio.

Algumas descrições, profissões e indicações de mídia presentes apenas na tradução são agrupadas por personagem. Confira os exemplos e confirme o modo automático para revisar cada linha. Filtre as linhas pendentes por personagem. Uma tradução inequívoca pode gerar uma sugestão de vínculo para palavras comuns ou diferenças de maiúsculas no artigo. Confira antes de confirmar. Os nomes conhecidos encontrados apenas na tradução são destacados em laranja para revisão.

Ao buscar possíveis nomes novos, o aplicativo descarta palavras funcionais comuns, gritos escritos só em maiúsculas e rótulos genéricos. Em alemão e nas escritas sem distinção entre maiúsculas e minúsculas, não usa as maiúsculas como pista para identificar nomes. Em «Personagens e formas de tratamento», o aplicativo usa o idioma de origem para distinguir profissões de outras formas de tratamento e de rótulos genéricos. Pronomes e termos que designam grupos não contam como profissões.

Pela visão geral, você pode ir direto às entradas que precisam de decisão. Se vários personagens usarem o mesmo nome vindo de uma variável, defina em «Personagens e formas de tratamento» qual tradução será usada no texto, mantendo os personagens independentes.

1. Em **Vínculo direto**, selecione uma frase à esquerda e compare à direita o original, a tradução atual e o efeito do vínculo. Após confirmar uma entrada, o cursor avança automaticamente para a próxima.
2. Em **Precisa de decisão**, confira o motivo e o contexto. Se o nome realmente se referir a um personagem, clique em **Vincular manualmente**, escolha o personagem e informe o nome como aparece na frase. Só é necessário indicar qual ocorrência usar quando o mesmo trecho aparecer mais de uma vez. Salvar substitui todos os vínculos da frase. Para palavras comuns ou apelidos que não devem acompanhar o personagem, clique em **Ignorar esta frase**.
3. **Sugerido ignorar** reúne entradas que a IA classificou com alta confiança como palavras comuns, pronomes ou omissões. Marque-as e clique em **Ignorar selecionadas**. **Com conflito** reúne possíveis erros de tradução ou vínculos inválidos, que exigem revisão antes da decisão.
4. **Outras pistas** inclui textos que não correspondem a personagens conhecidos. Em **Processadas**, você pode revisar frases vinculadas e ignoradas; desvincular e ignorar restaura a tradução salva.

Em «Processadas», você pode selecionar itens entre páginas e clicar em «Desfazer selecionados» para desfazer os vínculos e restaurar as traduções salvas, sem alterar os nomes na tabela de personagens.

Em **Processadas**, filtre por **Ignoradas**, selecione uma frase e clique em **Desfazer ignorar**. Se o vínculo original ainda for válido e o texto não tiver mudado, ele será restaurado. Se não houver vínculo salvo (versão antiga), se o personagem estiver inválido ou se o texto tiver sido alterado, o texto atual é mantido e uma nova correspondência é feita.

A seleção feita no início das linhas é preservada entre páginas. A caixa do cabeçalho afeta apenas a página atual. «Selecionar todos os resultados filtrados», ao lado, abrange todas as páginas. Antes de iniciar a revisão com IA, confira a quantidade enviada, como os resultados existentes serão tratados e o orçamento de tokens nas opções avançadas. A revisão de nomes pode apenas gerar sugestões ou aplicar automaticamente os resultados que atendam aos critérios. Desfazer um lote preserva alterações feitas depois.

- Apenas gerar sugestões
- Equilibrado (recomendado) · Resultados de alta confiança são aplicados automaticamente; os demais ficam como sugestões ou aguardam confirmação manual.
- Aplicar automaticamente · Aplica o máximo possível dentro de restrições de segurança, mantendo um lote reversível.

Após uma falha ou interrupção, confira primeiro a tarefa original na central de tarefas. Se houver opção de tentar novamente, apenas as entradas pendentes do escopo original serão processadas. Se não for possível confirmar o escopo, volte à página original e selecione de novo. Solicitações já enviadas ainda podem gerar cobranças.

## 5. Strings da interface

![Strings da interface](../screenshots/03-strings.png)

Iniciar tradução → Traduzir todas as não traduzidas / Traduzir filtro atual / Traduzir esta página

- **Clique na tradução na tabela para abrir o editor multilinha**, com o original visível ao lado: `Enter` insere quebra de linha; clique em Salvar ou pressione `Ctrl/⌘+Enter` para salvar. Se falhar, o rascunho é mantido; cancelar descarta a edição atual.
- **Tradução e limpeza com seleção múltipla**: as caixas de seleção são mantidas entre páginas. A caixa no cabeçalho alterna apenas a página atual; ao lado, «Selecionar todos os resultados filtrados» cobre todas as páginas. Clique em «Traduzir selecionadas» e confirme para traduzir apenas as não traduzidas da seleção, preservando as existentes. Para retraduzir, confira o escopo, clique em «Limpar traduções selecionadas» e confirme.
- **Localizar e substituir nas traduções**: substitui literalmente, diferenciando maiúsculas de minúsculas, em todas as páginas do filtro atual. Confira antes na prévia a quantidade de entradas afetadas, o total de ocorrências e as primeiras 30 comparações antes/depois. O original não muda. Se as traduções mudarem após a prévia, será preciso gerar nova prévia. A substituição inclui variáveis e tags dentro da tradução; revise com atenção.
- Em cada linha, «Traduzir com IA» retraduz apenas aquela entrada; «Contexto» mostra a posição no código-fonte.

### Revisão de textos incorporados

Durante a criação do projeto, a tarefa mostra o progresso da busca por textos incorporados e da associação de nomes. A tarefa termina quando as duas etapas são concluídas localmente, sem chamar um modelo. Após atualizar a versão, o aplicativo faz em segundo plano uma varredura local por regras em busca de textos incorporados, sem chamar o modelo. Veja o progresso na visão geral ou abra **Revisão de textos incorporados** pela página de strings. Em projetos antigos ou editados manualmente, clique em **Nova varredura**.

Depois de fazer uma nova varredura em um projeto antigo, você pode revisar textos fixos que chegam à interface por meio de vários scripts, como o conteúdo dos SMS, as opções de resposta e os títulos de listas. Antes de aplicar a extração, verifique se o texto aparece na tela. Esses valores fixos são gravados apenas na tabela de tradução. Mantenha intactos os destinos dos saltos, os nomes dos recursos e os valores usados pela lógica do jogo. A varredura não inclui texto em imagens.

1. Selecione um texto à esquerda; à direita aparecem automaticamente o motivo da classificação, o contexto no código-fonte e o modo de aplicação. Você pode filtrar por texto, arquivo e tipo.
2. **Sugerido extrair** permite adicionar itens em várias páginas pelos resultados filtrados. **Precisa de decisão** aceita tratamento manual ou triagem opcional com IA. Textos usados apenas para recursos ou lógica e marcados para ignorar vão para **Sugerido ignorar**. **Com risco** pode misturar uso visual e lógico; confira o código-fonte. Ao marcar itens, você pode ignorá-los ou adicioná-los a «Pendentes» em várias páginas; itens de risco exibem aviso extra.
3. **Adicionar a pendentes** e **Ignorar** salvam automaticamente. Abra **Pendentes** para conferir a lista ou remover candidatos. Clicar em **Aplicar extração** processa todos os itens pendentes, independentemente do filtro atual. Quando a tarefa concluir, as novas entradas aparecerão na página de strings.
4. Em **Processados**, filtre por extraídos ou ignorados, marque os itens e clique em **Desfazer selecionados** (aceita seleção mista e entre páginas). Desfazer uma extração reconstrói a tabela de tradução mantendo strings e traduções existentes. O mesmo texto ainda pode surtir efeito em outros locais.

A correspondência pela tabela de tradução preserva os scripts originais. Marcadores de tradução no código-fonte e modelos dinâmicos são reescritos apenas na cópia exportada. A revisão com IA envia os candidatos e o código-fonte relevante e pede confirmação do escopo antes do uso.

## 6. Diálogos

![Diálogos](../screenshots/04-dialogue.png)

Em «Iniciar tradução», escolha esta página, os resultados filtrados, todas as não traduzidas ou personagens específicos. Após selecionar linhas, «Traduzir selecionadas» preenche apenas os itens não traduzidos da seleção. Clique na tradução para editar manualmente e salve com `Ctrl/⌘+Enter`.

Os nomes e as análises de personagens podem ser preenchidos aos poucos; não é necessário concluir todos antes de traduzir. Recomenda-se definir primeiro os nomes traduzidos dos personagens principais para reduzir inconsistências.

### Modos de tradução

- Profundo · Efeitos completos: traços de personagem + extração de termos + guia de estilo + contexto (prioridade à qualidade)
- Leve · Glossário + tabela de nomes + apenas sugestões de tradução
- Somente lote · Processa apenas o lote atual, sem injetar referências extras.

### Guia de estilo

Abra o guia de estilo em «Mais» para escrever instruções manualmente ou pedir à IA que gere um a partir de amostras das falas. Depois de salvar, ative a opção de guia de estilo em «Ajuste fino» para incluí-lo nas solicitações.

### Ajuste fino

- **Falas de referência**: de `0` a `200`. Em `0`, nenhuma fala de referência é anexada. Na tradução individual, usa até o limite antes e depois; em lote, usa apenas o contexto anterior à primeira fala do lote. Se faltar espaço, a quantidade é reduzida.
- **Frases por lote**: ajustada automaticamente conforme janela de contexto, limite de saída e tamanho real do texto.

- **Contexto**: exibe o rótulo de script (`label`) e as falas vizinhas para ajudar a avaliar o tom.

Ao escolher «Parar após concluir este lote», o aplicativo aguarda o retorno das solicitações já enviadas e salva as traduções válidas, sem iniciar novos lotes nem novas tentativas. «Abortar imediatamente» encerra as requisições em andamento, mas o provedor ainda pode cobrar pelo processamento já enviado.

Após uma falha ou interrupção, confira primeiro a tarefa original na central de tarefas. Se houver opção de tentar novamente, apenas as entradas pendentes do escopo original serão processadas. Se não for possível confirmar o escopo, volte à página original e selecione de novo. Solicitações já enviadas ainda podem gerar cobranças.

Se o fluxo de resposta for interrompido durante a tradução em lote de diálogos ou textos da interface, o aplicativo tenta novamente. Cada solicitação tem até 3 tentativas no total e pode gerar cobranças repetidas. A tarefa para se o tempo de espera pela primeira resposta ou pelos dados seguintes se esgotar.

## 7. Glossário

![Glossário](../screenshots/05-glossary.png)

Com o glossário ativado, os termos relevantes ficam disponíveis como referência para traduções futuras. Alterar termos não reescreve traduções existentes.

- **Adicionar**　Texto original (obrigatório) · Tradução · Origem do texto (Diálogo / Strings da interface / Não especificado)
- **Forma de inclusão**　AI / Manual / Importar / Revisão de nomes
- **Busca**: busca aproximada por original/tradução; os cabeçalhos «Original», «Tradução», «Forma de inclusão» e «Criado em» podem ser clicados para ordenar.
- **Edição inline**: clique na tradução de um termo incorreto para editá-la diretamente; a mudança vale para as próximas traduções.
- **Excluir**: exige confirmação dupla.

As caixas de seleção são mantidas entre páginas. A caixa no cabeçalho alterna apenas a página atual; ao lado, «Selecionar todos os resultados filtrados» cobre todas as páginas.

- **Limpar traduções selecionadas**　Limpa apenas as traduções selecionadas, preservando o texto original, a origem do texto e a forma de inclusão.
- **Excluir itens selecionados**: exclui permanentemente os itens marcados e suas traduções. Essa ação não pode ser desfeita.

## 8. Exportar / Importar

As páginas de diálogos, strings, nomes e glossário têm os botões **Exportar** e **Importar** na barra de ferramentas. Diálogos, strings e nomes têm também **Importar de outro projeto** (veja abaixo).

**Exportar**: marque o conteúdo (qualquer combinação das quatro categorias; a categoria da página atual vem marcada), o formato e as colunas. O arquivo é salvo em `exports/<projeto>/`, com opção de baixar ou abrir a pasta diretamente no diálogo:

- **Excel (.xlsx)**: uma planilha por categoria, cabeçalho em negrito e primeira linha congelada.
- **Word (.docx)**: uma tabela por seção/categoria.
- **Word para tradução (.docx)**: apenas o texto original, uma entrada por linha, sem conteúdo extra; envie ao tradutor e reimporte depois (veja abaixo).
- **Texto (.txt)**: texto simples dividido em seções, legível no Bloco de Notas do Windows.
- **JSON (.json)**: dados estruturados para processamento ou reimportação.

Nas páginas de diálogos e strings, também é possível marcar «Apenas resultados filtrados» para exportar conforme filtro, personagem ou busca atual.

**Importar**: após selecionar o arquivo, os dados são gravados e o aplicativo informa a quantidade atualizada (e a não correspondida):

- **JSON** (formato exportado pela ferramenta): correspondência pelo original, independentemente da ordem; múltiplas entradas com o mesmo original são todas atualizadas e termos ausentes no glossário são adicionados automaticamente.
- **Word para tradução**: após substituir cada linha original pela tradução, o arquivo é gravado de volta **por posição de linha**, correspondendo uma a uma às entradas do banco. **O tipo de conteúdo e o escopo escolhidos na importação devem ser exatamente iguais aos da exportação**; diferença no número de linhas gera erro. Linhas idênticas ao original são ignoradas como não traduzidas. ⚠️ Mesmo que a quantidade de linhas coincida, escolher tipo ou escopo errado causará desalinhamento das traduções; confirme antes de importar.

**Importar de outro projeto** (diálogos / strings / nomes): útil em séries ou remasterizações com muito texto repetido. O fluxo tem três etapas: escolher projeto de origem e tipo → visualizar grupos → confirmar importação:

- **Prontas para importar**: entradas ainda não traduzidas no projeto atual, marcadas por padrão.
- **Conflitos**: traduções diferentes entre os projetos — compare uma a uma (original / atual / origem) e escolha «Usar origem» ou «Manter atual», com botões em lote.
- **Correspondência suspeita**: originais parecidos, mas com diferenças além de variáveis/tags; exibe o índice de similaridade, **exige confirmação manual** e não vem marcada por padrão.
- Entradas com tradução idêntica são ignoradas automaticamente. Se o projeto mudar após a prévia, será preciso gerar nova prévia antes de confirmar.

## 9. Mapa de ramificações do enredo

![Mapa de ramificações do enredo](../screenshots/09-story-graph.png)

> ⚠️ **Recurso experimental sem validação completa; não há garantia de precisão**: o mapa combina análise estática de scripts com resumos de IA. Saltos dinâmicos em jogos complexos (event bags, navegação procedural etc.) só podem ser recuperados estaticamente, e **o resultado pode divergir do enredo real** (ramificações ausentes, cenas trocadas, finais incorretos). Use apenas como referência de consulta.

Analisa estaticamente os scripts e organiza o enredo por cenas: cada cena é um cartão (título resumido pela IA, miniatura, personagens presentes e cor de progresso — verde=completa / amarelo=parcial / cinza=não traduzida), com conexões representando saltos narrativos.

- **Construir mapa**: análise estática + resumos por cena com IA + composição de miniaturas (a primeira execução leva mais tempo). **Reconstruir** refaz tudo (com nova análise de IA); **Atualização incremental** adiciona apenas novidades sem reexecutar a IA.
- **Expansão gradual**: clique em `+` à direita do cartão para expandir ramificações. **Busca** por título, resumo ou label expande automaticamente o caminho mais curto. **Ir para final** posiciona o mapa e abre o caminho.
- **Filtro por arquivo** (apenas filtragem) e alternador de **Saltos pendentes** para exibir ou ocultar saltos dinâmicos indeterminados estaticamente.
- **Trocar miniatura**: cada cena tem vários quadros candidatos que podem ser escolhidos manualmente.

**Renderização pelo motor (experimental)**: botão no topo da página (compartilhado com o mapa de relações entre personagens).

> ⚠️ **A renderização pelo motor executa código do jogo**. Ative apenas para jogos confiáveis. Jogos com inicialização muito personalizada podem falhar ou renderizar de forma incompleta. Falhas geram **erro explícito** (sem recuo silencioso); desligar a opção volta para a composição com Pillow sem afetar o restante.

## 10. Mapa de relações entre personagens

![Mapa de relações entre personagens](../screenshots/10-relations.png)

> ⚠️ **Recurso experimental sem validação completa; não há garantia de precisão**: as relações são inferidas pela IA a partir das falas e **podem divergir do jogo real** (omissões, erros, viés de posicionamento). Use apenas como referência.

- **Gerar mapa de relações com IA**: lê as falas, infere relações e colore conforme a legenda. Permite filtrar por **facção** e ligar/desligar arestas de **aparição conjunta**.
- **Regenerar com IA** substitui o resultado automático anterior, mas **preserva relações adicionadas manualmente**.
- **Adicionar relação** complementa manualmente. Clique no avatar para abrir o cartão do personagem (retrato, contagem de falas, relações); o retrato pode ser trocado entre candidatos.
- O botão **Renderização pelo motor (experimental)** é compartilhado com o mapa do enredo; ative apenas para jogos confiáveis e desative se houver falha.

## 11. Exportar jogo

Quando o nome padrão usado ao deixar o campo vazio é detectado, só ele é traduzido. Os nomes digitados pelo jogador são preservados. Traduza o nome padrão e exporte novamente. Em jogos salvos antigos sem registro da escolha, um nome digitado igual ao padrão também pode aparecer traduzido.

- **ZIP com estrutura original**　Se a exportação for concluída, o arquivo de mesmo nome será substituído.
- **Por plataforma**　Selecione pelo menos uma plataforma (PC / macOS / Android). Cada lote mantém os pacotes por plataforma.
- **Verificações de exportação → Prévia da exportação**　O reparo automático pode alterar traduções e gerar cobranças pelo uso do modelo.

Na exportação para Android, os downloads contam para o progresso geral. O volume transferido aparece acima da barra. Se o tamanho total for desconhecido, só aparece o volume de dados baixados detectado, sem porcentagem. Durante a cópia, o empacotamento e a verificação dos recursos do APK, a quantidade de dados processados aparece acima da mesma barra. Durante a assinatura e a verificação da assinatura, aparece o tempo decorrido em segundos.

Extraia todo o ZIP do Android e instale o APK seguindo o README.txt. Na primeira execução, selecione a pasta ou todos os arquivos .rtdata de uma vez. O guia de instalação e as instruções do aplicativo para selecionar as partes usam o idioma de destino do projeto. O seletor de arquivos do sistema usa o idioma do dispositivo.

![Exportar jogo](../screenshots/06-export.png)

**Corrigir traduções conflitantes para o mesmo nome** · Marcado → Retraduzir com IA → Confirmar → Salvar

Gera apenas um rascunho. Pode haver cobrança.

Corrija individualmente variáveis ou tags danificadas; caso contrário, essas entradas manterão o original na exportação. Quando houver conflito com um termo ou nome de personagem homônimo, prevalece a tradução da entrada.

Verificação de traduções → Nomes / Strings / Diálogo → Revisar tradução → Salvar

Original: `%dHP` · Erro `HP` · Revisar tradução `%d HP`

### Modo de troca de idioma

- **Idioma de destino padrão**: inicia o jogo no idioma selecionado sem adicionar botões.
- **Botão flutuante**: exibe no canto superior esquerdo do menu principal e das configurações um botão arrastável entre original e destino, sem alterar a interface do jogo; a posição é lembrada.
- **Botão integrado**: adiciona o botão à tela de configurações do próprio jogo. **Quando não há local seguro para injeção no jogo, esta opção fica desabilitada.**
- **Quando o jogo já possui um menu próprio de troca de idioma, tanto o idioma de destino padrão quanto o botão flutuante ficam desabilitados**; confira se o menu original consegue alternar para a nova tradução.

Em projetos originados no macOS, você pode marcar **Incluir estrutura de aplicativo macOS** (marcada por padrão): o pacote extraído gera um `.app` executável com duplo clique. Desmarcada, contém apenas o projeto do jogo, como no PC.

### Iniciar exportação

1. Preenche traduções de diálogos e strings.
2. Escreve os blocos de substituição de nomes `translate python`.
3. Adiciona o mapeamento de fontes conforme «Configuração de fontes».
4. Adiciona o seletor de idioma conforme o modo escolhido.

A exportação verifica erros de compilação. A correção automática pode chamar o modelo, reescrever traduções ou ignorar textos incorporados problemáticos. Se ainda falhar, use o log da tarefa para conferir o script correspondente.

Os arquivos `.rpy` gerados pela descompilação são removidos automaticamente para que o pacote use o bytecode nativo do jogo; os arquivos de tradução são compilados pelo motor na primeira execução. Projetos criados em versões antigas do aplicativo não possuem esse backup; nesses casos, o pacote exportado inclui bytecode recompilado pelo SDK, e a página de exportação e o log da tarefa avisam sobre isso.

**ZIP com estrutura original**　O ZIP final fica em `exports/<projeto>/<projeto>-translated.zip`, pronto para extrair e executar; use «Abrir pasta de exportação» na página.

Confira antes a amostra do idioma de destino e os avisos de caracteres ausentes. A prévia verifica apenas parte dos caracteres; após exportar, teste no próprio jogo as quebras de linha, a escrita da direita para a esquerda, as ligaturas, os cortes em menus e o retorno ao idioma original.

## 12. Atualizar versão / Reparar projeto

### Atualizar versão

Salve as alterações e feche a aba do projeto. Volte ao Início e localize o projeto em Projetos.

Selecione a nova versão do jogo (pasta ou ZIP). Traduções, nomes, termos e guia de estilo existentes são preservados. Textos já traduzidos são herdados automaticamente pelo original; apenas novos ou alterados precisam ser traduzidos. Há backup automático antes da atualização e possibilidade de reversão.

Você pode atualizar com uma versão do mesmo jogo para outra plataforma. Confira o pacote do projeto antes de compartilhá-lo, pois ele guarda os textos removidos e suas traduções. A tradução só é restaurada automaticamente se o original voltar à mesma unidade de script e camada de idioma com uma única correspondência.

Gerenciamento de projetos → Relatório de atualização

### Atualização e reversão do aplicativo

Antes de atualizar o programa, exporte um pacote do projeto, encerre o serviço em segundo plano e copie toda a pasta de dados. Guarde uma cópia separada dos backups externos do jogo. Para reverter, abra a cópia feita antes da atualização com o programa antigo e guarde à parte as traduções feitas na versão nova.

Você pode escolher o idioma do instalador manualmente. Na primeira vez, o padrão segue o idioma de exibição do Windows ou inglês se indisponível. Atualizações mantêm a última escolha, e a desinstalação usa o idioma da instalação. No Windows, a desinstalação preserva os dados por padrão. No modo interativo, você pode confirmar a exclusão dos dados do aplicativo na pasta exibida (incluindo projetos e backups locais). A desinstalação silenciosa sempre preserva os dados.

**Windows · v0.1.0–v0.5.16**: o desinstalador do Windows exclui toda a pasta de instalação. Mantenha dados e backups fora dela.

Após a atualização, confira primeiro a pasta de dados real em «Configuração de caminhos», depois verifique traduções, quantidade de personagens e capacidade do modelo. Se personagens desaparecerem ou a identificação da camada de tradução diferir apenas em maiúsculas/minúsculas, preserve o banco original e a cópia atualizada e pause gravações em lote.

Ao abrir um projeto antigo pela primeira vez, confira o idioma de destino e a camada de gravação. Confirmar o idioma não converte traduções. Visualize a prévia das entradas afetadas antes de decidir migrar, arquivar ou restaurar.

### Reparar projeto

A estrutura do banco é migrada automaticamente ao abrir o projeto, sem exigir o jogo original. Atualizações comuns do aplicativo não exigem reparo. Projetos gerados antes da v0.5.12 ou sem versão registrada podem usar layout antigo de recursos, e a visão geral recomendará um teste. Se não encontrar o jogo original, você pode continuar traduzindo, exportar um pacote de backup e testar a exportação. O bytecode original e o layout dos pacotes ausentes em projetos antigos não podem ser reconstruídos a partir das traduções. Se o jogo exportado falhar, use prioritariamente o backup vinculado ou o jogo original da mesma versão para reparar.

Você também pode clicar em «Reparar projeto» em Gerenciamento de projetos ou nas ações da visão geral. Forneça **a pasta ou o ZIP do jogo original** (mesma versão permitida); não use um jogo exportado pela ferramenta. Traduções, nomes, termos e guia de estilo existentes são preservados. O reparo compartilha os mecanismos de backup, herança e reversão em caso de falha da atualização de versão.

## 13. Configuração de prompts

O idioma da interface determina qual conjunto de prompts é usado. A bancada permite visualizar modelos de outros idiomas, copiar para o rascunho, importar/exportar modelos individuais e ver o histórico por idioma. Antes de salvar, confira o idioma editado e o escopo do projeto. As regras do idioma de destino são compartilhadas entre os idiomas da interface. Trocar o idioma não traduz nem exclui modelos personalizados existentes.

`[[target_language]]` é preenchido com o idioma de destino do projeto, e `[[target_language_rules]]` com as regras específicas desse idioma. Na categoria «Regras de idioma», você pode buscar, editar, comparar ou restaurar as regras de qualquer idioma. Trocar o idioma da prévia offline afeta apenas os exemplos, não o projeto.

Ao usar pela primeira vez um modelo personalizado antigo sem as variáveis de destino, o aplicativo pausa e lista os itens ausentes. Você pode editar, usar uma cópia do modelo integrado apenas neste projeto, confirmar a manutenção ou cancelar. Ao manter, o texto antigo fica intacto e as variáveis ausentes não são adicionadas automaticamente. Após salvar a escolha, repita a ação. Mudanças no conteúdo ou na origem podem exigir nova confirmação.

Tarefas agendadas leem as regras do projeto vinculado. Se encontrarem um modelo não confirmado, não enviam requisição ao modelo. Confira o último status na central de tarefas, abra o projeto e execute a ação manualmente para validar o modelo.

- **Modelos de negócio**: edição direta. Recomenda-se colocar instruções fixas e formato de saída antes das referências e do texto original.
- **Modelos de protocolo**: exigem clicar em «Desbloquear edição avançada». Se faltar variável obrigatória ou marcador fixo, corrija antes de salvar.
- **Regras somente leitura**: incluem ferramentas de envio em lote, revisão fina, proteção de marcação de nomes e teste de conexão. Não podem ser sobrescritas por importação nem afetadas por restaurar padrão.

Clique em «Visualizar requisição» para ver mensagens e ferramentas com exemplos sintéticos. A prévia é local, não usa textos do jogo e não chama o modelo. A estimativa de entrada e do prefixo comum contínuo baseia-se em dois exemplos; hits reais de cache e custos devem ser conferidos nas estatísticas de uso e na fatura do provedor. Perguntas de acompanhamento omitem a resposta intermediária do modelo.

Antes de salvar, compare diferenças com o texto integrado, global ou do projeto. Exportar JSON inclui o rascunho atual; tenha cuidado com dados personalizados. A importação verifica ID e versão do modelo. Importar e restaurar histórico alteram apenas o campo de edição; clique em «Salvar» para aplicar. Cada modelo mantém localmente as últimas 10 versões personalizadas substituídas ou limpas (global e por projeto). Se outra janela alterar o modelo ou o projeto mudar, exporte o rascunho antes de atualizar.

- **Global (todos os projetos)**: vale para todos os projetos.
- **Este projeto**: vale apenas para o projeto atual e tem prioridade sobre o global (itens não sobrescritos seguem o global).

### Marcadores fixos

Alterar o protocolo pode afetar o parse e o cache. Preserve as variáveis obrigatórias e os marcadores fixos antes de salvar.

- `[[x]]` **injeção pura**: insere o valor de `x` exatamente como está. Se estiver vazio, fica vazio e o texto ao redor é enviado normalmente.
- `[[?x]]` indica parágrafo opcional. Se estiver vazio, todo o parágrafo e uma linha em branco são removidos.
- `#` linha de comentário: removida automaticamente antes do envio à IA.

Quebras de linha usam as quebras normais do modelo; tags não controlam layout. Clique nos botões de marcador abaixo para inserir no cursor. Remover um marcador impede a injeção daquele conteúdo; fique atento aos avisos de validação.

## 14. Logs do aplicativo

Início → Configurações → Logs do aplicativo

Em «Logs do aplicativo», busque registros dentro do período de retenção e filtre por nível e módulo. Clique em um evento na linha do tempo ou na lista para ver os detalhes. Ative «Seguir logs mais recentes» para atualizar automaticamente.

Os logs são salvos localmente por dia. A retenção padrão é de 30 dias e pode ser ajustada nas configurações de logs.

Reduzir o prazo exclui permanentemente os logs vencidos. Essa ação não pode ser desfeita.

Em «Configurações de logs», veja a pasta de logs, exporte um pacote de diagnóstico com dados sensíveis ocultados ou ative temporariamente os logs detalhados (desativados automaticamente ao reiniciar o serviço). Isso não afeta os registros de chamadas ao modelo.

As linhas do tempo de logs do aplicativo e de requisições aceitam zoom pela roda do mouse, arrasto e rolagem com `Shift`. Use as setas para selecionar eventos e clique em «Localizar» para voltar ao item selecionado.

## 15. Tarefas agendadas

Permite executar tarefas automaticamente em horários definidos — por exemplo, traduzir em lote durante a madrugada em faixas mais baratas. Crie em «Início → Fluxo → Tarefas agendadas», com os mesmos parâmetros da execução direta (escopo, modo de nomes, opções de exportação etc.), escolhendo o **projeto de destino**: quando o horário chegar, a execução monta os recursos de forma independente, sem depender do projeto aberto na interface.

Ao renomear um projeto, os agendamentos passam a usar o novo nome do projeto e ficam pausados. Você pode reativá-los depois de revisá-los. Ao excluir o projeto, os agendamentos perdem a validade. Um novo projeto com o mesmo nome não os herda.

- **Contagem regressiva**: atraso em minutos, horas ou dias; executa uma vez e é desativada automaticamente.
- **Horário específico**: executa uma vez no horário indicado ou **diariamente**.
- **Janela de horário**: executa automaticamente dentro de `HH:MM–HH:MM` (aceita cruzar a meia-noite, como `23:00–05:00`). **Ao final da janela, tarefas em andamento são canceladas automaticamente** (o lote atual é concluído). Pode ser única ou diária.

- Horários ou janelas perdidos **não são compensados** (se o computador estiver desligado ou o serviço parado, são ignorados).
- Tarefas disparadas aparecem na central de tarefas, onde você acompanha progresso, falhas e confirmações. Tarefas que exigem decisão manual (como a extração de textos incorporados) param em «Aguardando confirmação».
- Você pode agendar 15 tipos de tarefa. A busca automática de textos incorporados usa apenas regras locais, sem chamar o modelo nem pedir confirmação. A verificação se limita ao backup do jogo original já vinculado ao projeto de destino.
- Tipos suportados: tradução em lote de diálogos/UI, tradução de nomes e análise de personagens, separadamente ou em conjunto, exportação do jogo, extração de textos incorporados, reconstrução de origem de strings da interface, construção do mapa de enredo/relações, exportação do pacote do projeto e nova tentativa de itens com falha.

Tarefas agendadas leem as regras do projeto vinculado. Se encontrarem um modelo não confirmado, não enviam requisição ao modelo. Confira o último status na central de tarefas, abra o projeto e execute a ação manualmente para validar o modelo.

## 16. Integração com MCP

![Integração com MCP](../screenshots/12-mcp.png)

Ative em «Configurações → Integração com MCP». O endpoint segue o formato:

```
http://127.0.0.1:7861/mcp/
```

A variável de ambiente `PORT` define a porta preferencial do serviço local (padrão 7861). O MCP usa a porta em que o serviço local está escutando. Se o endereço mudar, copie a nova URL do MCP com um clique nas configurações e atualize-a nos clientes externos.

Em clientes MCP genéricos, escolha o transporte Streamable HTTP e informe a URL atual exibida nas configurações. Se um token estiver configurado, adicione o cabeçalho `Authorization: Bearer <token>`.

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

### Escopo de ferramentas

O modo padrão «Selecionado» expõe ferramentas de fluxo de alto nível. O modo «Completo» também libera ferramentas geradas a partir da API.

Após alternar o escopo, reconecte o cliente para atualizar a lista de ferramentas.

`open_project(name)` → `start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`failed / interrupted` → `retry_failed_texts(job_id)`

`list_texts` → `update_text(content_type, item_id, translated_text, expected_revision, source_version, expected_translation, tl_language)`

### Fluxo para tarefas longas

1. Chame uma ferramenta `start_*` → retorna `{job_id}`;
2. Chame `wait_job(job_id)` para aguardar (padrão de até 60 segundos; pode chamar novamente para continuar esperando);
3. Se retornar `waiting_input` (como confirmação de tradução existente ou revisão de textos incorporados), monte a resposta de acordo com `question.type`, chame `answer_job` e continue com `wait_job`;
4. `succeeded` → `result` → `path` / `download_url`.

### Operações perigosas e segurança

- Exclusão de projetos, importações com sobrescrita e ações similares exigem `confirm=true` explícito; sem isso, a ferramenta recusa e explica as consequências.
- O endpoint MCP escuta apenas localmente; o token opcional protege somente `/mcp` e **não bloqueia `/api`** (a WebUI e outros processos locais continuam acessando a API diretamente, no mesmo nível de confiança de quando o MCP está desligado).
- Com token configurado, requisições sem o Bearer correto retornam `401`. Requisições com cabeçalho `Origin` de navegador são sempre recusadas (para impedir que páginas maliciosas acessem o MCP local).

## 17. Fontes no aplicativo

O aplicativo não inclui fontes. Adicione fontes que cubram os caracteres do idioma de destino e permitam distribuição.

- A lista exibe todas as fontes do aplicativo: nome, formato, tamanho e local. A prévia de cada fonte do sistema usa texto de exemplo no idioma atual da interface do aplicativo.
- **Adicionar fontes**: selecione arquivos `.ttf`, `.otf` ou `.ttc` no computador (aceita seleção múltipla). As fontes são salvas na pasta `fonts` dentro da pasta de dados.
- **Excluir**: fontes na pasta de dados podem ser excluídas. Se algum projeto usar a fonte como substituta, esses projetos serão listados para confirmação antes da exclusão. Fontes na pasta do programa não podem ser excluídas.
- Para fontes que o navegador não consegue exibir diretamente, incluindo `.ttc`, é tentada uma prévia em imagem pelo mecanismo. Não há garantia de todos os glifos. Essas fontes ainda podem ser usadas na substituição ao exportar.

A exportação exige pelo menos uma fonte disponível no aplicativo; sem fontes, é interrompida com aviso.

## 18. Configuração de fontes

A configuração de fontes do projeto e as prévias de exportação com um arquivo de fonte mostram juntas o idioma de destino e o da interface, apenas uma vez se forem iguais. Se o idioma original do jogo for conhecido e diferente dos dois, as configurações de fontes do projeto também mostrarão uma amostra nesse idioma. A prévia mostra apenas parte dos caracteres. Confira antes as amostras e os avisos de caracteres ausentes; após exportar, teste no próprio jogo as quebras de linha, a escrita da direita para a esquerda, as ligaturas, os cortes em menus e o retorno ao idioma original.

Aqui você define qual fonte substituirá cada fonte do jogo na exportação. A configuração fica salva no projeto e só entra em vigor após nova exportação.

- **Fonte de substituição padrão**: na exportação, cada fonte detectada será substituída por ela por padrão.
- **Fontes detectadas**: vêm de três origens — fontes integradas do motor, arquivos na pasta do jogo e fontes dentro de pacotes do jogo. Cada linha mostra a prévia original, a escolha de substituição e a prévia substituída.
- Para cada fonte, escolha uma das três opções:
  - **Seguir fonte padrão**: usa a fonte de substituição padrão selecionada acima.
  - **Não substituir**: mantém a fonte original (útil se ela já tiver os glifos necessários).
  - **Fonte específica**: usa outra fonte disponível no aplicativo.
- Mesmo quando o script referencia a fonte com grafia diferente do nome do arquivo (maiúsculas/minúsculas ou barra inicial), a exportação substitui corretamente.

Quando não houver arquivo para a prévia, a página informa diretamente. Para fontes que o navegador não consegue interpretar diretamente, incluindo `.ttc`, é tentada uma imagem do mecanismo, sem garantia de todos os glifos. A substituição não é afetada.

## 19. Estatísticas de uso

Início → Configurações → Estatísticas de uso

A atualização automática mantém a página, a ordenação e a posição de rolagem. O relatório mostra as tarifas ausentes identificadas e quantas solicitações cada uma afeta.

Selecione o período e filtre por projeto, provedor, modelo, tarefa ou status. Veja tendências por hora, dia, mês ou ano. Escolha colorir por modelo, tipo de token ou projeto e passe o mouse para inspecionar os valores. Clique em uma barra para detalhar aquele período.

A linha do tempo em «Log de requisições» abrange todos os registros mantidos que atendem ao filtro. Clique na linha do tempo ou na tabela para inspecionar requisição, resposta, uso e duração. Ative «Seguir mais recentes» para atualização automática; selecionar manualmente pausa esse modo.

Os registros de chamadas ao modelo ficam no banco local `app.db`. Os detalhes das cerca de 500 requisições mais recentes podem conter texto do jogo e traduções — compartilhe com cautela. Limpar os detalhes remove requisições e respostas de todos os projetos, mas mantém o resumo de uso.

A entrada é dividida em entrada normal, leitura de cache e gravação de cache. O que não puder ser atribuído aparece como entrada não detalhada; métricas não informadas aparecem como desconhecidas.

Em «Configurar preços», escolha a moeda e informe os quatro preços unitários por milhão de tokens: entrada normal, saída, leitura de cache e gravação de cache. Deixar em branco indica valor desconhecido; preencher zero indica que aquela categoria específica é gratuita (não significa que o serviço inteiro seja gratuito). Moedas diferentes são somadas separadamente.

Com o preço por faixa de horário ativado, escolha a hora local da requisição ou um deslocamento UTC fixo. Faixas podem cruzar a meia-noite, incluem o minuto inicial, excluem o minuto final e não podem se sobrepor. Horários fora das faixas usam o preço padrão. Registros históricos sem precisão de tempo suficiente para determinar a faixa preservam o custo original.

Por padrão, o preço se aplica apenas às requisições enviadas após salvar. Marcar «Sobrescrever custos históricos» e confirmar recalcula apenas os registros da configuração, endpoint e modelo atuais que possam ser precificados com precisão. Registros indetermináveis mantêm o valor original, e os dados originais de cobrança são preservados.

Após trocar de provedor ou endereço de API, configure os preços unitários novamente.

**Início → Configurações → Estatísticas de uso → Cotas e orçamentos · Somente acesso local**

- **Limite compartilhado de solicitações simultâneas · RPM · TPM** Todos os projetos compartilham os limites. RPM limita as solicitações por minuto e TPM os tokens por minuto. 0 desativa o respectivo limite.
- **Limite diário de gastos** O alerta de orçamento apenas avisa. O orçamento rígido bloqueia solicitações se faltar saldo, preço unitário ou confirmação do teto de cobrança. Defina o limite diário por moeda e deslocamento UTC. Antes de cada tentativa, inclusive repetições, o orçamento rígido reserva o custo máximo da entrada e da saída faturáveis. Também bloqueia solicitações se a moeda não estiver coberta ou o saldo for desconhecido.
- **Limite de entrada faturável por modelo (Token)** Informe o limite por solicitação confirmado com o provedor, incluindo mensagens, ferramentas e cache.
- **A verificar → Verificar custo** Use a fatura do provedor. Se não souber o custo, não informe 0. Não inclua chaves nem conteúdo das mensagens. Se o custo ultrapassar a reserva, verifique-o em “Liquidado” antes de enviar outras solicitações.

> Após atualizar da v0.5.16, os detalhes antigos mantidos continuam visíveis, mas não entram no resumo de uso. Para conferir custos históricos, consulte a fatura do provedor.

## 20. Preferências

Em Preferências, você encontra as opções Sobre e Verificar atualizações.

**Preferências → Serviço de rede local** · Desativado por padrão. Após ativar, acesse por HTTPS. Ative apenas em redes confiáveis. Quem acessar poderá editar projetos, iniciar tarefas e usar os modelos pagos configurados.

Por padrão, o serviço local tenta primeiro a porta 7861 e o serviço de LAN, a 7862. Se a porta preferencial estiver em uso ou reservada pelo sistema, o serviço seleciona automaticamente uma porta livre e exibe o endereço preferencial e o endereço em uso. As configurações permanecem inalteradas. Na próxima inicialização, o serviço tentará novamente a porta preferencial primeiro. Consulte o endereço HTTPS atual nas configurações do serviço de LAN.

Se o endereço anterior deixar de funcionar após a troca de rede, confirme o endereço IPv4 local sugerido e clique em “Aplicar ajustes”. Deixe o campo de senha em branco para manter a senha atual.

- Permitir acesso pela LAN → LAN IPv4 → Porta (7862) → Senha de acesso (Pelo menos 12 caracteres) → Aplicar ajustes
- `https://192.168.1.10:7862` · Usuário `rt` · Antes de entrar, confira a impressão digital SHA-256 do certificado autoassinado.
- Gerenciado por variáveis de ambiente · `RT_LAN_ENABLED=1` · `RT_LAN_HOST=192.168.1.10` · `RT_LAN_PORT=7862` · `RT_LAN_PASSWORD` (Pelo menos 12 caracteres)
- **Selecionar arquivo** · ZIP / APK / XAPK / APKS / OBB / RPA
  - `localhost` + Caminho → Leitura direta sem envio. Selecione o pacote principal e as partes em conjunto.
  - LAN → HTTPS

O idioma do aplicativo segue o do sistema por padrão. Nas preferências, você pode trocar o idioma usado na interface, nos prompts completos e nas novas descrições de análise. O idioma de destino padrão para novos projetos acompanha o do aplicativo, mas pode ser alterado nas preferências ou na criação do projeto. Projetos existentes mantêm seu destino fixo. Trocar o idioma da interface não reescreve traduções do jogo, análises históricas nem tarefas em andamento. A próxima tarefa agendada usará o idioma atual do aplicativo.

As preferências são salvas automaticamente. Se falhar, clique em «Tentar salvar novamente». Migrar a pasta de dados continua exigindo confirmação separada.

Se você atualizou de uma versão antiga em um sistema que não está em chinês, confira primeiro o idioma do aplicativo. Modelos personalizados antigos em chinês simplificado continuam disponíveis em chinês simplificado; para continuar usando, volte para chinês simplificado ou copie-os para um rascunho no idioma atual em «Configuração de prompts», revise e salve.

Após atualizar, você pode escolher «Manter configuração original» ou «Abrir assistente de configuração». Manter a configuração original não ativa o backup automático do jogo original.

Os dias de retenção de logs são configurados em «Logs do aplicativo → Configurações de logs».

## 21. Idiomas do projeto

Ao abrir um projeto antigo pela primeira vez, confira o idioma de destino e a camada de gravação. Confirmar o idioma não converte traduções. Visualize a prévia das entradas afetadas antes de decidir migrar, arquivar ou restaurar.

Corrigir o idioma de origem detectado não altera o idioma de destino. Atualização de versão, reparo e importação de pacote mantêm o destino original do projeto. A importação entre projetos vale apenas para projetos com o mesmo idioma de destino; chinês simplificado e chinês tradicional não podem ser importados diretamente um no outro. Em projetos antigos com camada de tradução não reconhecida, faça backup primeiro e confira no painel de idiomas do projeto o idioma das traduções existentes. A confirmação não converte traduções existentes.

### Modo de idioma de origem

Detecção automática → Especificar manualmente / Desconhecido (conservador)

A nova detecção atualiza apenas o resultado offline e as evidências; idiomas bloqueados manualmente e substituições manuais são preservados. Sempre há prévia de impacto antes de alterar modo ou idioma.

Ajustes de uma única linha têm prioridade sobre substituições manuais de arquivo/cena, que por sua vez prevalecem sobre a configuração do projeto ou detecção automática local.

### Camada de gravação ativa

A camada ativa diferencia maiúsculas de minúsculas. Camadas antigas somente leitura podem ser revisadas e migradas; camadas inativas podem ter arquivamento e restauração simulados.

- A migração preenche apenas entradas não traduzidas na camada ativa, sem sobrescrever traduções ou vínculos manuais existentes; entradas exclusivas da camada de origem e arquivos fora da camada de destino permanecem somente leitura.
- O arquivamento remove da tabela principal apenas linhas antigas confirmadas de camadas inativas e salva um snapshot completo para restauração; a camada ativa não é alterada e novas varreduras comuns não executam arquivamento.
- A restauração recompõe fielmente pelo snapshot do lote os IDs, modelos, traduções, confirmações manuais e referências originais, sem sobrescrever dados adicionados depois.

## 22. Visão geral do projeto

Abra a Central de tarefas na barra lateral do Início. Mude o tema na barra de abas e, em Preferências, consulte a versão e verifique se há atualizações.

Verificações antes da tradução → Revisão de vínculos de nomes / Revisão de textos incorporados

Confira primeiro nomes, termos e estilo, depois traduza interface e diálogos em lote. Antes de exportar, revise fontes, variáveis e tags. Após extrair o pacote final, teste menus, jogos salvos e ramificações no jogo real.

### Central de tarefas

No projeto, abra a Central de tarefas pela barra superior. A barra lateral do projeto não tem essa opção. Voltar ao Início ou fechar a aba de um projeto não cancela as tarefas em segundo plano.

As tarefas antigas cujo projeto de origem pode ser confirmado aparecem nesse projeto apenas para leitura. Se não for possível identificar o projeto de origem, consulte os registros na Central de tarefas do Início.

Nas etapas mensuráveis, a quantidade processada e o total aparecem acima da barra de progresso geral, por exemplo, `12/30` ou `80/200 MiB`.

O registro abaixo da barra de progresso mostra etapas, lotes e resultados com os respectivos horários. O aplicativo rejeita novas tarefas e edições comuns que entrem em conflito com uma tarefa em andamento. Enquanto o modelo traduz, você pode salvar traduções manualmente. Ações destrutivas, como apagar em lote as traduções envolvidas, ficam bloqueadas. Tente novamente quando a tarefa atual terminar.

Mesmo fechando o navegador, as tarefas continuam enquanto o serviço em segundo plano estiver ativo. Reabra a interface para acompanhar o progresso. Encerrar o serviço interrompe as tarefas.

Após uma falha ou interrupção, confira primeiro a tarefa original na central de tarefas. Se houver opção de tentar novamente, apenas as entradas pendentes do escopo original serão processadas. Se não for possível confirmar o escopo, volte à página original e selecione de novo. Solicitações já enviadas ainda podem gerar cobranças.

### Estatísticas de uso

Os registros de chamadas ao modelo ficam no banco local `app.db`. Os detalhes das cerca de 500 requisições mais recentes podem conter texto do jogo e traduções — compartilhe com cautela. Limpar os detalhes remove requisições e respostas de todos os projetos, mas mantém o resumo de uso.

### Perguntas frequentes

- **A lista de projetos está vazia após a atualização.** Confira primeiro a pasta de dados e os discos externos em «Configuração de caminhos». Preserve as pastas antiga e nova, localize onde os projetos antigos estão e só então migre. Não sobrescreva os dados originais com uma pasta vazia.
- **Existem traduções, mas o jogo exportado mostra o texto original.** Em «Idiomas do projeto», compare a camada ativa com o identificador de idioma nos scripts (atenção a maiúsculas e minúsculas) e verifique entradas não localizadas e avisos de variáveis/tags. Faça backup e visualize a prévia das entradas afetadas antes de repetir qualquer tradução paga.
- **Uma tarefa antiga não tem botão de tentar novamente.** Quando o escopo da tarefa original está ausente, o conteúdo do projeto mudou ou não há mais itens pendentes, confira primeiro os resultados já salvos e depois volte à página original para selecionar apenas os itens que ainda precisam ser traduzidos.
