<div align="center">

<img src="../../.github/assets/logo.png" width="96" height="96" alt="Logotipo da ferramenta de tradução de jogos Ren'Py">

# Ferramenta de tradução de jogos Ren'Py

**Ambiente completo de tradução com IA para localizar visual novels para o chinês**
<br>
<sub>Da importação com extração automática e da tradução refinada com perfis de personagens até o reaproveitamento entre versões, a correção automática de erros de compilação e a geração do pacote em um clique</sub>

<br>

[![Versão mais recente](https://img.shields.io/github/v/release/yschdxm/renpy-translator?style=flat-square&color=2563eb&label=Vers%C3%A3o%20mais%20recente)](https://github.com/yschdxm/renpy-translator/releases)
[![Total de downloads](https://img.shields.io/github/downloads/yschdxm/renpy-translator/total?style=flat-square&color=334155&label=Total%20de%20downloads)](https://github.com/yschdxm/renpy-translator/releases)
[![Plataformas compatíveis](https://img.shields.io/badge/Plataformas%20compat%C3%ADveis-Windows%20%7C%20macOS%20%7C%20Linux-334155?style=flat-square)](https://github.com/yschdxm/renpy-translator/releases)
[![Motor Ren'Py](https://img.shields.io/badge/Ren'Py-7.x%20%7C%208.x-334155?style=flat-square)](https://www.renpy.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-334155?style=flat-square)](../../LICENSE)
[![Afdian](https://img.shields.io/badge/Afdian-Apoie%20o%20desenvolvimento-784bd1?style=flat-square&logo=afdian&logoColor=white)](https://ifdian.net/a/yschdxm)
[![Patreon](https://img.shields.io/badge/Patreon-FF424D?style=flat-square&logo=patreon&logoColor=white)](https://www.patreon.com/c/yschdxm)

<br>

[Problemas que a ferramenta resolve](#por-que-ela-é-necessária) · [Recursos principais](#visão-geral-dos-recursos-principais) · [Fluxo de localização para o chinês](#localize-para-o-chinês-em-cinco-etapas) · [Download rápido](#início-rápido) · [Guia completo de uso](guide.md) · [Desenvolvimento e arquitetura](#desenvolvimento-e-arquitetura-técnica) · [Apoie o desenvolvimento](#-apoie-o-desenvolvimento)

<br>

[简体中文](../../README.md) · [English](../en/README.md) · [繁體中文](../zh-Hant/README.md) · [日本語](../ja/README.md) · [한국어](../ko/README.md) · [Español](../es/README.md) · [Français](../fr/README.md) · [Deutsch](../de/README.md) · [Italiano](../it/README.md) · [Português](../pt/README.md) · [Nederlands](../nl/README.md)

[Svenska](../sv/README.md) · [Dansk](../da/README.md) · [Norsk](../no/README.md) · [Suomi](../fi/README.md) · [Polski](../pl/README.md) · [Čeština](../cs/README.md) · [Română](../ro/README.md) · [Magyar](../hu/README.md) · [Türkçe](../tr/README.md) · [Ελληνικά](../el/README.md)

[Русский](../ru/README.md) · [Українська](../uk/README.md) · [Български](../bg/README.md) · [Српски](../sr/README.md) · [العربية](../ar/README.md) · [فارسی](../fa/README.md) · [עברית](../he/README.md) · [اردو](../ur/README.md) · [हिन्दी](../hi/README.md) · [বাংলা](../bn/README.md)

[मराठी](../mr/README.md) · [தமிழ்](../ta/README.md) · [తెలుగు](../te/README.md) · [Tiếng Việt](../vi/README.md) · [Bahasa Indonesia](../id/README.md) · [Bahasa Melayu](../ms/README.md) · [Filipino](../fil/README.md) · [ไทย](../th/README.md) · [ខ្មែរ](../km/README.md) · [မြန်မာ](../my/README.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/hero-showcase-dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/hero-showcase.webp">
  <img src="../../.github/assets/hero-showcase.webp" alt="Animação de apresentação da ferramenta de tradução de jogos Ren'Py" width="100%">
</picture>

</div>

**Importação**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

**Exportação**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Experimental)

Extraia todo o ZIP do Android e instale o APK seguindo o README.txt. Na primeira execução, selecione a pasta ou todos os arquivos .rtdata de uma vez. O guia de instalação e as instruções do aplicativo para selecionar as partes usam o idioma de destino do projeto. O seletor de arquivos do sistema usa o idioma do dispositivo.

- **ZIP com estrutura original**　Se a exportação for concluída, o arquivo de mesmo nome será substituído.
- **Por plataforma**　Cada lote mantém os pacotes por plataforma.

<br>

## Por que ela é necessária

Ao localizar uma visual novel do Ren'Py para o chinês pelo método tradicional, muitas vezes 80% do esforço é gasto com **erros de extração, traduções automáticas que quebram a imersão, retrabalho após atualizações e travamentos na exportação**. A ferramenta redesenha todo o fluxo de localização em torno desses problemas concretos.

| Os pesadelos da localização tradicional de Ren'Py para o chinês | Como a ferramenta de tradução de jogos Ren'Py resolve esses problemas |
| :--- | :--- |
| **O inferno da extração e da configuração do ambiente**<br>Pacotes `.rpa`, arquivos `.rpyc` sem código-fonte e versões incompatíveis do SDK de Ren'Py 7.x e 8.x | **Crie um projeto em um clique selecionando a pasta ou arrastando um zip**. A ferramenta detecta a versão do motor, prioriza o download do SDK correspondente e faz a extração e a descompilação automaticamente, com tudo pronto para uso. |
| **Tradução automática inconsistente que quebra a imersão**<br>Nomes traduzidos de forma arbitrária, termos próprios que mudam ao longo da história e personagens que falam todos do mesmo jeito | **Tradução refinada com IA e contexto**. Uma única chamada traduz os nomes e traça perfis com a personalidade e os vícios de linguagem dos personagens. O glossário é alimentado automaticamente e incluído de forma precisa em cada lote, economizando tokens. |
| **Trechos sem tradução e falhas do motor na exportação**<br>Botões ficam sem tradução quando o código não os envolve em `_()`, sinais de `%` sem escape causam erros e fontes em inglês fixadas no código exibem quadrados. | **Varredura de textos incorporados e geração de pacote com correção automática de compilação**. Faz a varredura local do código-fonte, oferece revisão opcional com IA, aplica escape automaticamente a sinais de `%` soltos e substitui as fontes dos textos traduzidos. Na exportação, usa o SDK para validar e tentar corrigir erros de compilação. |
| **Uma atualização do jogo põe toda a localização a perder**<br>Quando o autor lança uma nova versão, é difícil migrar e alinhar dezenas de milhares de traduções anteriores. | **Atualize a versão no mesmo local em um clique**. Reutiliza as traduções quando há correspondência exata do original, preenche preliminarmente as frases com pequenas alterações por correspondência aproximada e gera uma tabela para revisão. Se a atualização falhar ou for cancelada, a versão anterior será restaurada automaticamente. |
| **Traduzir milhares de falas em lote dá trabalho, e fechar a janela interrompe a tarefa**<br>Fechar a interface interrompe a execução, ninguém fica de prontidão para aproveitar a API com desconto de madrugada e é difícil delegar a tarefa a um assistente de IA. | **Três interfaces com serviço persistente, tarefas agendadas e conexão direta por MCP**. Bandeja, janela e WebUI contam com serviço independente em segundo plano. É possível agendar lotes que passam da meia-noite e conectar Claude Code ou Cursor para operar diretamente. |

---

## Visão geral dos recursos principais

Ao criar um projeto, você pode escolher entre 41 destinos de tradução, incluindo chinês simplificado e tradicional. Cada projeto tem um único destino fixo. É possível criar várias traduções do mesmo jogo a partir do backup do original. A interface pode seguir o idioma do sistema ou ser alterada manualmente. Os prompts carregam as regras correspondentes ao idioma da interface e ao destino do projeto. Na primeira utilização, você pode conferir e manter os modelos personalizados antigos.

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/bento-features-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/bento-features.png">
    <img src="../../.github/assets/bento-features.png" alt="Os cinco recursos principais" width="100%">
  </picture>
</div>

<br>

### Mapa de ramificações do enredo e mapa de relações entre personagens (experimentais)

Além do fluxo principal de tradução e exportação, há duas visualizações auxiliares para visual novels de grande porte.

- **Mapa de ramificações do enredo**. Analisa estaticamente os scripts do jogo (opções de menu, saltos, chamadas e reconstrução estática de saltos dinâmicos) e usa IA para resumir cada cena. Os cartões das cenas exibem miniaturas e cores de progresso (`verde=completa` / `amarelo=parcial` / `cinza=sem tradução`). É possível ir direto aos finais, expandir automaticamente os caminhos encontrados na busca, filtrar por arquivo e fazer atualizações incrementais.
- **Mapa de relações entre personagens**. A IA lê as falas e infere facções e relações. Você pode filtrar por facção, mostrar ou ocultar conexões baseadas em aparições conjuntas e adicionar, excluir ou alterar relações manualmente. Um novo cálculo pela IA preserva as relações manuais. Os cartões exibem retratos extraídos das ilustrações dos personagens e a lista de relações.
- **Renderização pelo motor (experimental)**. Por padrão, miniaturas e ilustrações de personagens são compostas com Pillow. A opção executa código do jogo quando ativada. Use-a somente com jogos confiáveis. A ferramenta passa a reproduzir e renderizar com o próprio motor Ren'Py do jogo em um ambiente isolado, com suporte a animações ATL reais, ilustrações em camadas com layeredimage e CGs.

> [!WARNING]
> **Sobre os recursos experimentais**. O mapa do enredo combina análise estática do script e resumos de IA, e a IA infere o mapa de relações a partir das falas. **Os recursos ainda não passaram por validação completa e podem divergir da história ou das relações reais do jogo**. Servem para consulta e não afetam o fluxo de tradução e exportação.
> A renderização pelo motor é um recurso particularmente experimental. Em jogos cuja inicialização é muito personalizada, a renderização pode falhar ou ficar incompleta. Falhas geram um erro explícito, sem retorno silencioso ao modo anterior. Você pode desativar a opção a qualquer momento para voltar à composição com Pillow.

<details>
<summary><b>📋 Expanda a lista completa de recursos (gerenciamento de projetos, revisão de tradução, modelos de IA e diagnóstico de tarefas)</b></summary>

<br>

- **Gerenciamento de projetos**
  - Na seção Projetos da página inicial, você pode abrir vários projetos ao mesmo tempo e trabalhar em cada um em uma aba independente.
  - Por padrão, os projetos usam o modelo global. Você pode escolher outra configuração em “Modo de tradução” no projeto. Se a excluir, escolha outra antes de enviar novas solicitações.
  - Arraste a aba do projeto para a barra de abas de outra janela para movê-la para lá. A janela secundária fecha automaticamente quando você move ou fecha a última aba. Também pode arrastar uma aba para fora da janela para abrir outra. Os rascunhos locais são salvos automaticamente. Selecione Salvar para aplicar as alterações ao projeto.
  - Antes de atualizar, renomear ou excluir um projeto, salve as alterações e feche a aba dele.
  - Crie um projeto em um clique a partir da pasta do jogo ou de um zip. A ferramenta extrai automaticamente arquivos `.rpa` e descompila `.rpyc`. Apenas jogos que vêm somente com rpyc precisam do `unrpyc`.
  - Detecta automaticamente os motores Ren'Py 8.x e 7.x e seleciona o SDK exato. Se estiver ausente, faz o download. Quando a versão exata não está disponível, usa outra da mesma versão principal e informa no log.
  - Detecta automaticamente traduções para o idioma de destino que já acompanham o jogo e mostra opções para evitar importá-las novamente junto com os modelos do SDK.
  - Exporte e importe projetos completos e reutilize traduções entre projetos com o mesmo idioma de destino por correspondência do texto original. Os conflitos são comparados entrada por entrada.
- **Tradução de nomes e análise de personagens**
  - Extrai automaticamente as definições dos personagens, incluindo `DynamicCharacter` e marcadores de nomes que o jogador pode alterar.
  - Quando o nome padrão usado ao deixar o campo vazio é detectado, só ele é traduzido. Os nomes digitados pelo jogador são preservados.
  - Uma única chamada de IA traduz os nomes e analisa a personalidade, o estilo de fala e as sugestões de tradução. Falas longas demais são divididas automaticamente e o tamanho dos lotes é calculado conforme a janela de contexto do modelo.
- **Tradução refinada e revisão de strings e diálogos**
  - Busca, filtros de status (todos, sem tradução, traduzidos ou com falha), paginação, ordenação e filtro por personagem.
  - Refine traduções em um editor multilinha, confira o escopo filtrado na prévia e faça substituições em lote. Limpe traduções de várias linhas selecionadas ou de uma única linha em um clique para voltar ao estado sem tradução.
  - Traduza uma entrada, os itens marcados, a página atual, todos os itens sem tradução, o filtro atual ou personagens específicos, entre outros escopos. Confirme antes de começar e interrompa a qualquer momento.
  - Alterne em um clique entre três modos de tradução (detalhado com todos os recursos, leve com termos, nomes e sugestões, e exclusivamente em lote) e ajuste cinco opções de contexto.
  - Escreva um guia de estilo ou gere um com IA a partir de uma amostra de falas. Adicione, edite e exclua termos do glossário pela interface, confira a origem do texto e filtre por forma de inclusão.
  - Na extração de textos incorporados, você pode rastrear os textos fixos enviados à interface para exibição e revisá-los no contexto do código-fonte. Após a confirmação, eles são adicionados à tabela de tradução.
- **Exportação do jogo**
  - Preencha traduções de diálogos e strings em um clique, escreva blocos de substituição de nomes `translate python` e inclua fontes para a tradução, entre elas `font_replacement_map`, e um seletor de idioma.
  - Trata automaticamente as particularidades da formatação `%` do Ren'Py. Aplica escape a sinais de `%` soltos e preserva `strftime` e `%(name)s`.
  - Remove automaticamente os arquivos `.rpy` gerados pela descompilação para que o pacote exportado execute o bytecode nativo do jogo. Em projetos antigos sem backup, informa expressamente que o pacote usa bytecode recompilado pelo SDK.
- **Configuração de modelos de IA**
  - Compatível com interfaces OpenAI e protocolos como Anthropic Messages (DeepSeek, GPT, Claude, OpenRouter, OpenCode Go e outros). Alterne configurações a qualquer momento, com efeito imediato e sem interromper a tarefa atual. Inclui o recurso Testar conexão.
  - Controle de raciocínio com três estados (seguir o padrão, ativar ou desativar), compatível com parâmetros thinking de mesmo formato em DeepSeek V4, GLM e Doubao, entre outros. Se a temperatura ficar em branco, o parâmetro não é enviado.
  - Adiciona automaticamente para OpenCode Go (`opencode.ai`) o cabeçalho de sessão estável `x-opencode-session`.
  - Mude o tema na barra de abas. Em Preferências, você encontra as opções Sobre e Verificar atualizações. A verificação no GitHub Releases pode ser manual ou automática e silenciosa ao iniciar o aplicativo.
- **Sistema de tarefas e diagnóstico**
  - O aplicativo salva o estado das tarefas longas em segundo plano, exibe logs SSE em tempo real e indica as tarefas em execução com um selo. Ao recarregar ou reiniciar, reconecta e reproduz os eventos automaticamente.
  - Abra a Central de tarefas na barra lateral do Início. No projeto, abra a Central de tarefas pela barra superior. A barra lateral do projeto não tem essa opção. Voltar ao Início ou fechar a aba de um projeto não cancela as tarefas em segundo plano.
  - O registro abaixo da barra de progresso mostra etapas, lotes e resultados com os respectivos horários. O aplicativo rejeita novas tarefas e edições comuns que entrem em conflito com uma tarefa em andamento. Enquanto o modelo traduz, você pode salvar traduções manualmente. Ações destrutivas, como apagar em lote as traduções envolvidas, ficam bloqueadas. Tente novamente quando a tarefa atual terminar.
  - Você pode agendar 15 tipos de tarefa. A busca automática de textos incorporados usa apenas regras locais, sem chamar o modelo nem pedir confirmação. A verificação se limita ao backup do jogo original já vinculado ao projeto de destino.
  - Tarefas interativas podem ser suspensas para aguardar confirmação, como na detecção de tradução existente ou na revisão de texto incorporado. Ao recarregar a página, o diálogo reabre automaticamente.
  - A tradução pode parar ao final do lote atual ou ser interrompida imediatamente. A nova tentativa completa apenas itens pendentes cujo escopo possa ser confirmado na tarefa original.
  - Se o fluxo de resposta for interrompido durante a tradução em lote de diálogos ou textos da interface, o aplicativo tenta novamente. Cada solicitação tem até 3 tentativas no total e pode gerar cobranças repetidas. A tarefa para se o tempo de espera pela primeira resposta ou pelos dados seguintes se esgotar.
  - As estatísticas de uso mostram tendências por modelo, tipo de token e projeto, admitem preços por faixa de horário e recálculo de custos históricos. Os detalhes podem ser consultados no log de requisições. Os logs do aplicativo podem ser filtrados por palavra-chave, nível e módulo e são mantidos por 30 dias por padrão.
  - **Início → Configurações → Estatísticas de uso → Cotas e orçamentos · Somente acesso local** O alerta de orçamento apenas avisa. O orçamento rígido bloqueia solicitações se faltar saldo, preço unitário ou confirmação do teto de cobrança.

</details>

---

## Localize para o chinês em cinco etapas

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/workflow-pipeline-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/workflow-pipeline.png">
    <img src="../../.github/assets/workflow-pipeline.png" alt="Fluxo de localização para o chinês totalmente automatizado em cinco etapas" width="100%">
  </picture>
</div>

<br>

> [!TIP]
> Para um tour detalhado pela interface, ajustes de parâmetros, revisão de textos incorporados e configuração do cliente MCP, consulte o [**Guia de uso**](guide.md) completo e ilustrado.

---

## Início rápido

### 1. Download e instalação

Acesse a [**página Releases**](https://github.com/yschdxm/renpy-translator/releases) para baixar o instalador ou a versão portátil para seu sistema.

| Plataforma | Formato recomendado | Descrição |
| :--- | :--- | :--- |
| **Windows** | `*-setup-*-windows.exe` / `*-portable.zip` | O instalador dispensa privilégios de administrador e já inclui o ambiente de descompilação. A versão portátil está pronta para usar depois de extraída. |
| **macOS** | `*.dmg` | Pacote nativo `.app` (consulte a arquitetura no pacote publicado) |
| **Linux** | `.deb` / `.rpm` / `.AppImage` / `.tar.gz` | Disponível para `x86_64` e `ARM64` |

### 2. Primeiros passos em três etapas

Em Início, você pode gerenciar projetos, configurar modelos e consultar o uso e os logs do aplicativo.

1. **Inicie o aplicativo**. Ele fica na bandeja do sistema. Clique com o botão direito para escolher `Abrir interface` (abrir janela da área de trabalho), `Abrir no navegador` (abrir no navegador) ou `Encerrar serviço` (encerrar o serviço). O endereço padrão da WebUI é `http://localhost:7861`. **Preferências → Serviço de rede local** · Desativado por padrão. Após ativar, acesse por HTTPS.
   Por padrão, o serviço local tenta primeiro a porta 7861 e o serviço de LAN, a 7862. Se a porta preferencial estiver em uso ou reservada pelo sistema, o serviço seleciona automaticamente uma porta livre e exibe o endereço preferencial e o endereço em uso. As configurações permanecem inalteradas. Na próxima inicialização, o serviço tentará novamente a porta preferencial primeiro.
   Consulte o endereço HTTPS atual nas configurações do serviço de LAN. O MCP usa a porta em que o serviço local está escutando. Se o endereço mudar, copie a nova URL do MCP com um clique nas configurações e atualize-a nos clientes externos.
2. **Configure o modelo de IA**. Em Configuração do modelo, adicione um provedor ou uma interface personalizada compatível com OpenAI (DeepSeek, Claude, GPT, OpenRouter, OpenCode Go e outros), confira a janela de contexto e o comprimento máximo da saída, clique em Testar conexão e, em seguida, salve e ative.
3. **Importe o jogo e comece a traduzir**. Em Gerenciamento de projetos, selecione a pasta do jogo, arraste um arquivo `.zip` ou use um backup do original e selecione o idioma de destino. Na criação do projeto, o SDK do Ren'Py correspondente é baixado quando necessário. Você também pode baixá-lo antes em Configuração de caminhos.

<details>
<summary><b>📁 Migração da pasta de dados e dependências para descompilar jogos que só contêm rpyc</b></summary>

<br>

#### Pasta de dados
- **Versão portátil**. Se não houver um caminho personalizado e a pasta aceitar gravação, os dados ficam por padrão ao lado do executável. Antes de atualizar, confira o caminho efetivo, encerre o serviço e salve um backup completo à parte.
- **Versão instalada**. O assistente do Windows usa `%LOCALAPPDATA%\renpy-translator` por padrão. O caminho pode ser alterado no assistente ou em Configuração de caminhos → Pasta de dados no aplicativo. Antes de migrar pelo aplicativo, guarde o backup fora das pastas de dados antiga e nova e da pasta de instalação. Ao executar novamente o instalador, ele detecta a versão existente e permite **atualizar no mesmo caminho**, mantendo a pasta de dados, ou fazer uma nova instalação. Você pode escolher o idioma do instalador. Na primeira vez, o padrão é o idioma de exibição do Windows ou, se indisponível, o inglês. As atualizações sugerem a última escolha e a desinstalação usa o idioma da instalação. No Windows, a desinstalação preserva os dados por padrão. No modo interativo, você pode confirmar a exclusão dos dados do aplicativo na pasta indicada, incluindo projetos e backups locais. A desinstalação silenciosa sempre preserva os dados.

#### Dependências de descompilação (apenas para jogos com rpyc e sem código-fonte)
- O instalador do Windows e o ZIP portátil incluem `unrpyc` e `python-embed`. Eles são usados apenas quando há arquivos `.rpyc` sem o código-fonte correspondente.
- Em desenvolvimento ou em versões portáteis antigas do Windows sem os componentes, baixe o código-fonte de [unrpyc v2.0.4](https://github.com/CensoredUsername/unrpyc/releases/tag/v2.0.4), extraia e renomeie a pasta para `tools/unrpyc/`. No ambiente empacotado, extraia também [python-3.12-embed-amd64.zip](https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip) em `tools/python-embed/`. Se esses componentes estiverem ausentes e o jogo só tiver rpyc, o aplicativo explica como instalá-los durante a criação do projeto.

</details>

---

## Desenvolvimento e arquitetura técnica

Antes de contribuir, leia o [guia de desenvolvimento](../../CONTRIBUTING.md). Ele cobre a inicialização isolada, a função das pastas, o [frontend e a interface](../../contributing/ui.md), a [matriz de testes](../../contributing/testing.md) e os [commits e lançamentos](../../contributing/delivery.md).

**Tecnologias**. Backend com `FastAPI + SSE + SQLite (Python 3.12)`, frontend com `Vue 3 + TypeScript + Naive UI + Pinia` e três interfaces (bandeja do sistema, janela da área de trabalho e WebUI no navegador) com `pywebview + pystray`.

<details>
<summary><b>🛠️ Execução a partir do código-fonte e testes</b></summary>

<br>

```bash
git clone https://github.com/yschdxm/renpy-translator.git
cd renpy-translator
uv sync
cd web && npm ci && npm run build && cd ..
uv run python run.py
```

**Modos de execução** (a WebUI usa `http://localhost:7861` por padrão, com opção de alteração pela variável de ambiente `PORT`. Após modificar o frontend, entre em `web/` e execute `npm run build` novamente).

```bash
uv run python run.py              # Modo de bandeja (padrão, abre a interface automaticamente e inclui console de logs em desenvolvimento)
uv run python run.py --mode gui   # Somente janela da área de trabalho (fechar a janela encerra a interface e mantém o serviço em segundo plano)
uv run python run.py --mode web   # Abrir apenas o navegador
uv run python run.py --mode server # Serviço em primeiro plano (para depuração)
uv run python run.py --mode stop  # Parar o serviço em segundo plano
```

**Executar testes**

```bash
uv run --locked python -m pytest -q
npm --prefix web run test:coverage
npm --prefix web run build
uv run --locked python scripts/smoke.py --layout
```

</details>

<details>
<summary><b>📦 Empacotamento multiplataforma e lançamento por CI</b></summary>

<br>

O PyInstaller não oferece compilação cruzada. O GitHub Actions (`.github/workflows/build.yml`) gera automaticamente os pacotes da matriz de plataformas ao enviar uma tag `v*` ou disparar o fluxo manualmente.

```text
renpy-translator-setup-<ver>-windows.exe          Instalador do Windows (Inno Setup)
renpy-translator-<ver>-windows-portable.zip       Windows sem instalador
renpy-translator-<ver>-macos.dmg                  macOS (pacote .app, com arquitetura indicada no pacote publicado)
renpy-translator-<ver>-linux-amd64.deb            Debian / Ubuntu (x86_64)
renpy-translator-<ver>-linux-arm64.deb            Debian / Ubuntu (ARM64)
renpy-translator-<ver>-linux-amd64.rpm            Fedora / RHEL / openSUSE (x86_64)
renpy-translator-<ver>-linux-arm64.rpm            Fedora / RHEL / openSUSE (ARM64)
renpy-translator-<ver>-linux-x86_64.AppImage      Linux universal sem instalação (x86_64)
renpy-translator-<ver>-linux-aarch64.AppImage     Linux universal sem instalação (ARM64)
renpy-translator-<ver>-linux-amd64.tar.gz         Linux portátil (x86_64)
renpy-translator-<ver>-linux-arm64.tar.gz         Linux portátil (ARM64)
```

> O número de versão vem automaticamente da tag (por exemplo, enviar `v0.3.0` gera `0.3.0`). Builds de teste disparados manualmente usam `dev` como marcador.

**Build local (Windows)**

Em um espaço de build limpo, prepare `staging/tools/unrpyc` e `staging/tools/python-embed`. Não empacote a partir de uma pasta portátil com projetos, configurações ou logs de usuários. Gere primeiro o instalador e depois inclua os componentes de análise no ZIP portátil. Consulte o [fluxo de build](../../.github/workflows/build.yml) para preparar todas as dependências e seguir as etapas multiplataforma.

```powershell
npm --prefix web run build
uv run --locked python installer/make_icon.py
uv run --locked python -m PyInstaller renpy-translator.spec
ISCC.exe installer\renpy-translator.iss
Copy-Item -LiteralPath staging\tools -Destination dist\renpy-translator\tools -Recurse -ErrorAction Stop
Compress-Archive -Path dist\renpy-translator -DestinationPath dist\renpy-translator-dev-windows-portable.zip
uv run --locked python scripts/smoke.py --portable-zip dist/renpy-translator-dev-windows-portable.zip --layout
```

**Dependências da janela da área de trabalho no Linux**. `python3-gi gir1.2-webkit2-4.1 gir1.2-appindicator3-0.1` (os pacotes `.deb` e `.rpm` declaram essas dependências para instalação automática. Sem elas, é possível usar o serviço em primeiro plano e o navegador).

</details>

<details>
<summary><b>🏗️ Design central, árvore de diretórios e esquema das tabelas do banco de dados</b></summary>

<br>

#### Design central
- **Separação entre frontend e backend** · FastAPI REST + SSE. Cada janela usa uma conexão SSE para exibir o progresso e as respostas do modelo em tempo real. Ao reconectar, os eventos salvos são recuperados sem reenviar solicitações ao modelo.
- **Serviço persistente na bandeja**. Serviço, janela da área de trabalho e navegador funcionam em processos independentes. As tarefas continuam em segundo plano mesmo com todas as interfaces fechadas.
- **Persistência de tarefas**. Tarefas e fluxos de eventos são gravados em `data/app.db` e reproduzidos automaticamente na reconexão após recarregar. Tarefas incompatíveis não podem ser executadas ao mesmo tempo. Os estados de cancelamento são normalizados para que `cancelled` não seja marcado incorretamente como `failed`.
- **Isolamento em SQLite**. Cada projeto tem seu próprio `project.db`. O modo WAL e um bloqueio reentrante por instância serializam leituras e gravações concorrentes. As traduções são gravadas uma a uma.
- **Diagnóstico de erros**. A interface exibe erros, o log do aplicativo registra o contexto com dados sensíveis ocultados e é possível exportar um pacote de diagnóstico sob demanda.
- **Resolução da pasta raiz de dados**. Prioridade de `rt_home`: `RT_HOME` → ponteiro da plataforma → ponteiro ao lado do programa → pasta portátil gravável ou pasta de dados da plataforma.

#### Estrutura do projeto

```text
renpy-translator/
├── run.py                     # Ponto de entrada unificado (tray/gui/web/server/stop)
├── renpy-translator.spec      # Configuração de empacotamento do PyInstaller (inclui comentários sobre a lista de carregamento sob demanda)
├── installer/                 # Script Inno, spec de RPM, desktop e geração de ícones
├── .github/workflows/         # Build multiplataforma em CI (os testes de fumaça incluem a verificação health/deep das dependências de carregamento sob demanda)
├── tests/                     # Testes pytest (correção na exportação, repetição de lotes e pré-verificação de migração)
├── server/                    # Backend FastAPI
│   ├── app.py / state.py / appdb.py / deps.py / errors.py / version.py
│   ├── jobs/                  # Histórico, progresso, confirmações, cancelamento e exclusão mútua
│   ├── mcp_service/           # Camada de integração MCP (Streamable HTTP @ /mcp e conjuntos de ferramentas selecionado e completo)
│   └── api/                   # Rotas REST (session/projects/texts/names/embedded/export/configs/graph/scheduled/mcp/jobs/logs/system)
├── web/                       # Frontend Vue 3 + Vite + TS + Naive UI
│   └── src/{api,stores,pages,components,composables}/
├── src/                       # Núcleo de lógica pura, independente da interface
│   ├── db/                    # Banco de dados de projetos (tabelas básicas e repositórios de conteúdo, personagens, termos, textos incorporados, atualizações, mapas e outros)
│   ├── database.py            # Fachada do pacote db (from db import ProjectDatabase)
│   ├── translator.py          # Fachada de tradução com IA (lotes, entradas individuais, nomes e análises)
│   ├── llm_client.py          # Cliente compatível com OpenAI (novas tentativas e classificação de erros)
│   ├── prompts.py / prompt_data.py   # Modelos de prompt e dados estáticos de referência
│   ├── token_budget.py        # Cálculo unificado de orçamento de tokens (lotes, contexto e limite de saída)
│   ├── translation_service.py # Orquestração de tradução (lotes, contexto e gravação no banco)
│   ├── renpy_parser.py / rpa_extractor.py / rpyc_decompiler.py / tl_parser.py
│   ├── flow_parser.py         # Análise estática do fluxo narrativo (ramificações, cenas e reconstrução de saltos dinâmicos, experimental)
│   ├── scene_builder.py / scene_composer.py   # Construção do mapa do enredo e composição de miniaturas de cenas com Pillow
│   ├── render_sandbox.py      # Ambiente isolado de renderização pelo motor Ren'Py (altamente experimental)
│   ├── ai_screener.py         # Revisão de textos incorporados por IA
│   ├── source_tree.py         # Cache da árvore de código-fonte (reutilização de E/S entre triagem e avaliação detalhada)
│   ├── embedded_strings.py    # Extração e marcação de textos incorporados
│   ├── rt_home.py             # Resolução da pasta raiz de dados
│   ├── proc_registry.py       # Registro de subprocessos (encerra toda a árvore de processos na saída para evitar processos órfãos)
│   ├── services/              # Camada de serviços (criação de projetos, atualização, exportação, nomes, textos incorporados, mapa do enredo e de relações, com orquestração comum em game_pipeline)
│   └── project_manager.py / config_manager.py / logger.py / sdk_manager.py
└── data/  projects/  config/  fonts/  logs/  exports/  tools/  backups/   # Dados de usuário (fora do controle de versão)
```

#### Esquema das tabelas do banco de dados

| Tabela | Descrição |
| :--- | :--- |
| `project_meta` | Metadados do projeto (pares de chave e valor) |
| `dialogues` | Traduções de diálogos (inclui o label a que pertencem) |
| `ui_texts` | Traduções de strings da interface |
| `characters` | Informações dos personagens (nomes, perfis e quantidade de falas, com `id` como chave primária) |
| `glossary` | Glossário |
| `embedded_candidates` | Candidatos a texto incorporado (decisões da IA persistidas) |
| `story_nodes` / `story_edges` | Nós de cena e conexões de salto do mapa do enredo (experimental) |
| `story_scenes` / `story_scene_edges` | Cartões de cena, candidatos a miniaturas e suas associações (experimental) |
| `char_relations` / `char_avatars` | Relações e retratos dos personagens (experimental) |
| `data/app.db: jobs / job_events / settings` | Tarefas, fluxos de eventos e configurações globais |
| `data/app.db: scheduled_tasks / api_log_entries / api_usage_daily` | Tarefas agendadas, registros de chamadas a LLM e uso diário |

</details>

---

## Agradecimentos, licenças e declaração de conformidade

O projeto é publicado sob a **licença MIT** (veja [LICENSE](../../LICENSE)). Agradecemos especialmente aos seguintes projetos de código aberto.

- **[Ren'Py](https://github.com/renpy/renpy)** ([site oficial](https://www.renpy.org/)). A ferramenta usa o SDK para gerar modelos de tradução e o motor para executar os jogos exportados. O projeto usa principalmente a licença MIT e inclui componentes LGPL. Os direitos pertencem a Tom Rothamel e aos colaboradores. A ferramenta não distribui o SDK e orienta o download pelo site oficial.
- **[unrpyc](https://github.com/CensoredUsername/unrpyc)**. Descompilador de `.rpyc` (licença MIT, Copyright © 2012-2024 Yuri K. Schlesner, CensoredUsername, Jackmcbarn). O pacote inclui o texto integral da licença em `tools/unrpyc/LICENSE`.
- **Python Embeddable Package** (licença PSF, `tools/python-embed/LICENSE.txt`). Acompanha apenas os pacotes do Windows e serve aos subprocessos de descompilação no ambiente empacotado.

> [!CAUTION]
> **Antes de usar, confira as condições a seguir**
> 1. A ferramenta destina-se exclusivamente a **estudo, pesquisa e uso pessoal**. Traduza apenas jogos sobre os quais você tenha direitos legais ou autorização expressa do autor original. Não use a ferramenta para distribuição que viole direitos autorais nem para fins comerciais.
> 2. Recomenda-se fazer backup dos arquivos originais do jogo antes de traduzir ou atualizar a versão.
> 3. Ao usar a ferramenta, você declara que leu e aceitou o aviso legal completo abaixo e assume as responsabilidades legais e de uso correspondentes.

<details>
<summary><b>📜 Expanda o aviso legal completo (9 cláusulas legais integrais)</b></summary>

<br>

#### 1. Finalidade da ferramenta
Esta ferramenta (Ferramenta de tradução de jogos Ren'Py) destina-se exclusivamente a **estudo, pesquisa e uso pessoal**. Ela foi criada para ajudar na tradução de jogos **sobre os quais o usuário possui direitos legais** ou **para os quais obteve autorização expressa do autor original**.

#### 2. Responsabilidades do usuário
Quem usa a ferramenta deve cumprir as seguintes obrigações.
- **Observar as leis e normas locais**. Garanta que o uso esteja de acordo com a legislação e a regulamentação do seu país ou região.
- **Respeitar a propriedade intelectual**. Traduza apenas jogos sobre os quais você tenha direitos legais ou autorização.
- **Obter autorização legal**. Antes de traduzir qualquer jogo, confirme que recebeu autorização expressa do autor original ou do titular dos direitos autorais.
- **Assumir a responsabilidade pelo uso**. O usuário assume total responsabilidade pelas consequências do uso da ferramenta.

#### 3. Conformidade legal
Países e regiões podem estabelecer regras diferentes para as seguintes matérias.
- **Direitos autorais**. O direito de tradução faz parte dos direitos autorais e a tradução não autorizada pode constituir infração.
- **Regulamentação de conteúdo**. Cada país tem regras próprias para a distribuição de conteúdo digital.
- **Direitos autorais digitais**. Leis como a DMCA estabelecem regras específicas para conteúdo digital.
- **Controle de exportação**. Certos conteúdos podem estar sujeitos a restrições de exportação.

**O usuário tem a responsabilidade de conhecer e cumprir a legislação e as normas da sua região.**

#### 4. Isenção de responsabilidade do desenvolvedor
O desenvolvedor desta ferramenta
- **Não produz, armazena nem divulga** conteúdo de jogos.
- **Não incentiva nem apoia nenhuma forma de violação de direitos.**
- **Não assume responsabilidade legal pela forma como os usuários empregam a ferramenta.**
- **Não responde por prejuízos diretos ou indiretos decorrentes do uso da ferramenta.**
- **Reserva-se o direito de modificar, atualizar ou descontinuar a ferramenta a qualquer momento.**

#### 5. Aviso de direitos autorais
- Os direitos autorais do motor Ren'Py pertencem a [Tom Rothamel](https://www.renpy.org/).
- A ferramenta apenas auxilia na tradução e não detém direitos autorais sobre jogos.
- Os direitos autorais dos jogos traduzidos pertencem aos autores originais.
- Os usuários devem respeitar a propriedade intelectual e o trabalho dos autores originais.

#### 6. Usos proibidos
É expressamente proibido usar a ferramenta para as seguintes atividades.
- Traduzir sem autorização obras protegidas por direitos autorais
- Distribuir traduções não autorizadas
- Violar direitos de propriedade intelectual alheios
- Divulgar conteúdo ilegal
- Praticar qualquer ato ilegal

#### 7. Limitação de responsabilidade
**A ferramenta é fornecida no estado em que se encontra, sem garantias expressas ou implícitas. Em nenhuma circunstância o desenvolvedor será responsável por qualquer um dos seguintes casos.**
- Danos diretos, indiretos, incidentais, especiais, punitivos ou consequenciais
- Consequências de violações das leis locais
- Reclamações decorrentes de violações de direitos autorais

#### 8. Consentimento pelo uso
Ao usar a ferramenta, você declara o seguinte.
- Leu, compreendeu e aceitou todas as cláusulas deste aviso legal.
- Confirma que sua região permite o uso da ferramenta.
- Compromete-se a cumprir todas as leis e normas aplicáveis.

#### 9. Lei aplicável
A interpretação e a aplicação deste aviso regem-se pelas leis da jurisdição do desenvolvedor. Qualquer disputa deve ser resolvida por negociação amigável.

*Lembrete final. Respeite o trabalho dos desenvolvedores e apoie os jogos legítimos. Cumpra as leis locais e respeite a propriedade intelectual. A ferramenta destina-se a estudo e pesquisa. Não a use para fins comerciais.*

</details>

---

## 💝 Apoie o desenvolvimento

A ferramenta é gratuita e de código aberto. O uso de modelos de terceiros pode gerar custos. Se ela poupou bastante tempo na localização de jogos para o chinês, deixe uma **Star** ou pague um café ao autor por uma das opções abaixo. Cada apoio ajuda a viabilizar novos recursos e correções.

<div align="center">

<a href="https://whale-star.whale-star.workers.dev/">
  <img src="https://whale-star.whale-star.workers.dev/?repo=yschdxm/renpy-translator" alt="Deixe uma Star!" width="660">
</a>

<sub>🐳 A imagem de apoio vem de <a href="https://github.com/yschdxm/whale-star"><strong>whale-star</strong></a>, o serviço de imagens para README de Whale Star que muda de nível automaticamente conforme o número de estrelas no GitHub. Coloque uma no seu repositório também!</sub>

<br><br>

<a href="https://ifdian.net/a/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/sponsors.svg" alt="♥ Afdian"></a>
<br>
<a href="https://www.patreon.com/c/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/patreon.svg" alt="Patreon"></a>

<br>

<a href="https://ifdian.net/a/yschdxm"><img width="200" src="https://pic1.afdiancdn.com/static/img/welcome/button-sponsorme.png" alt="Apoie-me no Afdian"></a>
<a href="https://www.patreon.com/c/yschdxm"><img width="200" src="https://img.shields.io/badge/Patreon-FF424D?style=for-the-badge&logo=patreon&logoColor=white" alt="Patreon"></a>

<br>

| Alipay | WeChat Pay |
| :---: | :---: |
| <img src="../../.github/assets/alipay.png" alt="Código de pagamento do Alipay" height="320"> | <img src="../../.github/assets/wechat-pay.png" alt="Código de pagamento do WeChat Pay" height="320"> |

</div>
