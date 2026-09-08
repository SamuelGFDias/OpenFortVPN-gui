# Feature Specification: Widget de Plasma para VPN

**Feature Branch**: `003-kde-plasma-widget`

**Created**: 2026-09-07

**Status**: Draft

**Input**: User description: "Criar um widget nativo do KDE Plasma (plasmoid, em QML) para o openfortivpn-gui, fixável no painel ou na área de trabalho. Escopo do widget: um único botão de power minimalista (ligar/desligar), sem lista de perfis, sem histórico, sem seletor de tema — nenhuma outra funcionalidade da janela principal ou do tray é replicada no widget. O botão reflete visualmente o estado atual da conexão VPN (desconectado / conectando / conectado), obtido consultando `openfortivpn-gui status --json`. Ao ser clicado: se desconectado, dispara `openfortivpn-gui connect <perfil>`; se conectado, dispara `openfortivpn-gui disconnect`. O widget roda como processo externo à aplicação GTK principal, comunicando-se com ela exclusivamente através dessa CLI. O widget tem seu próprio painel de configurações, onde o usuário escolhe QUAL perfil de VPN aquele botão deve conectar: (a) um perfil específico fixo, ou (b) 'usar o perfil padrão atual' (resolvido a cada clique via `status --json`, sem cache do nome). A opção (b) é o comportamento default do widget ao ser adicionado pela primeira vez. Fora de escopo: qualquer funcionalidade além do botão de ligar/desligar, serviço D-Bus dedicado, alteração do app GTK/tray existente, e empacotamento/distribuição do plasmoid."

## Clarifications

### Session 2026-09-07

- Q: Como o widget deve indicar visualmente uma falha de conexão ou uma condição de erro (perfil fixo inexistente, nenhum perfil disponível, CLI que falha ou não responde)? → A: um quarto estado visual distinto de "erro", claramente diferenciado dos três estados normais (desconectado / conectando / conectado) — por exemplo, uma cor de destaque (vermelho/laranja) e/ou um ícone de alerta sobreposto ao ícone de power. O estado de erro é transitório: ele persiste até a próxima consulta bem-sucedida de estado (`status --json`) ou até uma nova tentativa de clique, e não trava o widget — o usuário sempre pode tentar clicar novamente a partir do estado de erro (novo clique é tratado como se o widget estivesse "desconectado", disparando uma nova tentativa de `connect`). Passar o mouse sobre o botão em estado de erro mostra uma dica de texto (tooltip) com a causa resumida em PT-BR (ex.: "Perfil não encontrado", "Nenhum perfil configurado", "Falha ao consultar o status"). Justificativa: mantém o widget minimalista (nenhum texto permanente, nenhum diálogo modal) e ao mesmo tempo dá ao usuário um sinal inequívoco de que algo não funcionou, sem exigir que ele abra a janela principal só para descobrir por quê.

## User Scenarios & Testing *(mandatory)*

<!--
  IMPORTANT: User stories should be PRIORITIZED as user journeys ordered by importance.
  Each user story/journey must be INDEPENDENTLY TESTABLE - meaning if you implement just ONE of them,
  you should still have a viable MVP (Minimum Viable Product) that delivers value.
-->

### User Story 1 - Ligar e desligar a VPN padrão com um clique (Priority: P1)

Um usuário fixa o widget no painel do Plasma (ou na área de trabalho) e, sem abrir nenhuma configuração adicional, clica no botão para conectar à VPN que já está marcada como "atual/padrão" na aplicação principal (o mesmo perfil que aparece selecionado no ícone de bandeja e na janela). Mais tarde, com a VPN conectada, ele clica de novo no mesmo botão para desconectar.

**Why this priority**: É o cenário que justifica a existência do widget — conectar/desconectar sem precisar abrir a janela principal nem navegar pelo menu de bandeja. Funciona no modo padrão (sem nenhuma configuração manual do usuário), então entrega valor completo assim que o widget é adicionado.

**Independent Test**: Pode ser testado sozinho adicionando o widget ao painel (sem tocar em suas configurações), clicando para conectar e observando que a mesma sessão VPN aparece "conectada" tanto no tray quanto na janela principal; clicando novamente para desconectar e observando o encerramento em todos os lugares.

**Acceptance Scenarios**:

1. **Given** o widget recém-adicionado, sem configuração manual, e a aplicação principal com um perfil marcado como padrão e nenhuma VPN conectada, **When** o usuário clica no botão do widget, **Then** o widget dispara a conexão para o perfil padrão atual e passa a exibir o estado "conectando".
2. **Given** a conexão disparada pelo widget é concluída com sucesso, **When** o usuário observa o botão, **Then** ele exibe o estado "conectado", e o mesmo estado "conectado" aparece no ícone de bandeja e na janela principal, se abertos.
3. **Given** o widget no estado "conectado", **When** o usuário clica no botão novamente, **Then** o widget dispara a desconexão e, ao concluir, retorna ao estado "desconectado" — refletido também no tray e na janela.
4. **Given** a VPN é conectada ou desconectada por fora do widget (pelo tray ou pela janela principal), **When** o usuário observa o widget pouco tempo depois, **Then** o botão do widget reflete o novo estado real, sem exigir nenhuma ação do usuário no widget.

---

### User Story 2 - Fixar o widget a um perfil específico (Priority: P2)

Um usuário que mantém vários perfis de VPN quer um botão dedicado a um perfil específico (por exemplo, sempre o perfil "trabalho"), independentemente de qual perfil esteja marcado como padrão na aplicação principal em determinado momento. Ele abre o painel de configurações do widget, escolhe esse perfil pelo nome entre os perfis existentes, e a partir daí o botão sempre atua sobre ele.

**Why this priority**: Não é necessário para o valor básico do widget (a User Story 1 já cobre o caso mais comum), mas é o diferencial que permite múltiplos widgets no mesmo painel, cada um dedicado a um perfil diferente — um cenário real para quem usa mais de uma VPN.

**Independent Test**: Pode ser testado sozinho abrindo as configurações do widget, selecionando um perfil específico, e então trocando o perfil padrão da aplicação principal pelo tray ou pela janela — o widget configurado com perfil fixo deve continuar atuando sobre o perfil escolhido nas suas configurações, não sobre o novo padrão.

**Acceptance Scenarios**:

1. **Given** o painel de configurações do widget aberto e ao menos um perfil de VPN existente no sistema, **When** o usuário seleciona um perfil específico pelo nome e salva, **Then** o widget passa a usar esse perfil fixo em todos os cliques futuros de conectar.
2. **Given** um widget configurado com um perfil fixo diferente do perfil padrão atual da aplicação, **When** o perfil padrão é trocado pelo tray ou pela janela principal, **Then** o widget continua disparando conexões para o perfil fixo configurado, sem qualquer mudança de comportamento.
3. **Given** um widget configurado com perfil fixo, **When** o usuário reabre o painel de configurações do widget, **Then** a opção "perfil específico" aparece selecionada com o mesmo perfil escolhido anteriormente.

---

### User Story 3 - Reconfigurar o widget de volta para o perfil padrão compartilhado (Priority: P3)

Um usuário que havia fixado o widget a um perfil específico decide voltar ao comportamento de "sempre seguir o perfil padrão atual" (o mesmo compartilhado entre tray e janela), sem precisar remover e readicionar o widget.

**Why this priority**: É uma reversão da User Story 2, útil para completude, mas de menor prioridade porque a maioria dos usuários que configura um perfil fixo tende a mantê-lo — o valor da feature já está entregue pelas duas primeiras histórias.

**Independent Test**: Pode ser testado sozinho abrindo as configurações de um widget já fixado a um perfil específico, alternando de volta para "usar o perfil padrão atual", salvando, e confirmando que o widget passa a seguir o perfil marcado como padrão na aplicação principal a partir desse momento.

**Acceptance Scenarios**:

1. **Given** um widget configurado com um perfil fixo, **When** o usuário abre as configurações, seleciona "usar o perfil padrão atual" e salva, **Then** o widget passa a resolver o perfil a cada clique de conectar, consultando qual é o perfil padrão atual naquele momento, e não usa mais o nome fixo anterior.

---

### Edge Cases

- **Nenhum perfil de VPN existe ainda no sistema**: o botão MUST NOT tentar conectar. Ele exibe o estado de erro (ver seção Clarifications) com uma dica indicando que não há perfil configurado, tanto no modo "perfil padrão atual" (quando `status --json` não relaciona nenhum `selected_profile`) quanto no modo "perfil fixo" ainda não configurado.
- **O perfil fixo configurado nas configurações do widget foi removido ou renomeado depois** (pela janela principal ou editando arquivos manualmente): ao tentar conectar, o widget detecta que o nome configurado não está mais entre os perfis existentes, não dispara `connect` com um nome inválido, e exibe o estado de erro com uma dica indicando perfil não encontrado. O widget não se reconfigura automaticamente para outro perfil — a correção é manual, reabrindo as configurações do widget.
- **Estado "conectando"**: enquanto uma conexão está em andamento (após um clique de conectar e antes da confirmação de sucesso ou falha), o botão exibe um estado visual distinto de "conectando", e um novo clique nesse estado é ignorado (não dispara uma segunda tentativa de conectar nem uma desconexão) — evita disparos concorrentes de `connect`/`disconnect` sobre a mesma sessão.
- **A CLI falha ao ser invocada ou não responde dentro de um tempo razoável**: o widget não trava aguardando indefinidamente; após um tempo limite, ele exibe o estado de erro com uma dica genérica de falha de comunicação, e volta a consultar o estado normalmente na próxima verificação periódica ou no próximo clique do usuário.
- **O widget é adicionado mais de uma vez ao painel/área de trabalho** (várias instâncias): cada instância mantém sua própria configuração de perfil (fixo ou padrão compartilhado) independentemente das demais; múltiplas instâncias no modo "perfil padrão atual" ao mesmo tempo refletem o mesmo perfil compartilhado e podem, em tese, disparar ações para o mesmo perfil se clicadas por acaso ao mesmo tempo — esse é o mesmo risco de concorrência já existente entre o tray e a janela principal hoje, não uma regressão introduzida por esta feature.
- **Uma tentativa de conectar falha** (ex.: credenciais inválidas, host inacessível): o widget exibe o estado de erro com uma dica resumida (quando a CLI fornecer motivo) e retorna a permitir uma nova tentativa de clique, sem exigir reconfiguração do widget.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O widget MUST se apresentar como um único botão de power, sem lista de perfis clicável, sem histórico de sessões e sem seletor de tema visíveis no próprio widget.
- **FR-002**: O widget MUST refletir visualmente, no botão, qual dos quatro estados se aplica no momento: desconectado, conectando, conectado, ou erro — cada um visualmente distinguível dos demais sem depender de texto permanente.
- **FR-003**: O widget MUST obter o estado atual da conexão consultando a interface de linha de comando já existente da aplicação (`status --json`), nunca lendo diretamente arquivos internos de estado da aplicação principal nem se comunicando por um serviço dedicado.
- **FR-004**: O widget MUST atualizar seu estado visual periodicamente e sem exigir ação do usuário, de forma que uma mudança de estado feita por fora do widget (pelo tray ou pela janela principal) apareça refletida no widget em tempo hábil.
- **FR-005**: Quando o widget está no estado desconectado e o usuário clica no botão, o sistema MUST disparar uma conexão (via CLI) para o perfil resolvido conforme o modo de configuração do widget (perfil fixo ou perfil padrão atual) e transicionar o botão para o estado conectando.
- **FR-006**: Quando o widget está no estado conectado e o usuário clica no botão, o sistema MUST disparar uma desconexão (via CLI), sem exigir que o usuário informe o nome do perfil.
- **FR-007**: Quando o widget está no estado conectando, um clique no botão MUST ser ignorado — nenhuma nova ação de conectar ou desconectar é disparada enquanto a tentativa em andamento não é resolvida.
- **FR-008**: O widget MUST oferecer um painel de configurações próprio (nos moldes usuais de um widget de Plasma) com exatamente duas opções mutuamente exclusivas de origem do perfil: (a) um perfil específico, escolhido pelo nome entre os perfis existentes no momento em que a configuração é aberta; (b) "usar o perfil padrão atual".
- **FR-009**: Ao ser adicionado pela primeira vez, antes de qualquer configuração manual do usuário, o widget MUST se comportar no modo "usar o perfil padrão atual" (opção b).
- **FR-010**: No modo "usar o perfil padrão atual", o widget MUST NOT armazenar em cache um nome de perfil entre usos — a cada clique de conectar, o sistema MUST consultar o estado atual (via CLI) para determinar qual é o perfil padrão vigente naquele momento antes de disparar a conexão.
- **FR-011**: No modo "usar o perfil padrão atual", se o perfil padrão da aplicação for trocado pelo tray ou pela janela principal, o widget MUST passar a usar o novo perfil padrão na próxima vez que for utilizado, sem exigir que o usuário reabra ou reconfigure o widget.
- **FR-012**: No modo "perfil específico", o widget MUST continuar disparando conexões para o perfil configurado mesmo que o perfil padrão da aplicação principal seja alterado por outra via — a seleção do widget é independente do perfil padrão compartilhado nesse modo.
- **FR-013**: Se, no momento de conectar, o perfil a ser usado (fixo ou resolvido como padrão atual) não existir mais entre os perfis conhecidos pela aplicação, o sistema MUST NOT disparar uma tentativa de conexão com um nome inválido, e MUST colocar o widget no estado de erro com uma indicação da causa.
- **FR-014**: Se não houver nenhum perfil de VPN disponível no sistema, o widget MUST permanecer no estado de erro (nunca tentar conectar) até que ao menos um perfil passe a existir.
- **FR-015**: Se uma invocação da CLI falhar ou não retornar dentro de um tempo limite razoável, o sistema MUST colocar o widget no estado de erro em vez de aguardar indefinidamente ou travar a interface do widget.
- **FR-016**: A partir do estado de erro, um novo clique no botão MUST ser tratado como uma nova tentativa a partir do estado desconectado (nova tentativa de conectar), permitindo que o usuário se recupere de uma falha transitória sem reconfigurar o widget.
- **FR-017**: O widget MUST exibir, ao passar o cursor sobre o botão (tooltip), uma descrição textual curta em PT-BR do estado atual, incluindo — no estado de erro — um resumo da causa quando essa informação estiver disponível a partir da CLI.
- **FR-018**: O widget MUST comunicar-se com a aplicação principal exclusivamente por meio da CLI programática já existente (`status`, `connect`, `disconnect`), sem introduzir um serviço D-Bus dedicado nem depender de qualquer alteração na aplicação GTK/tray existente.
- **FR-019**: A escolha de perfil específico no painel de configurações do widget MUST ser feita a partir da lista de perfis existentes no momento em que a configuração é aberta (obtida via CLI), não por digitação livre de um nome arbitrário.

### Key Entities

- **Estado do botão**: um de quatro valores possíveis exibidos pelo widget a qualquer momento — desconectado, conectando, conectado, ou erro — derivado da consulta ao estado real da aplicação principal (ou de uma falha em obtê-lo).
- **Modo de resolução de perfil do widget**: configuração própria de cada instância do widget, com dois valores possíveis — "perfil específico" (associado a um nome de perfil fixo, escolhido nas configurações) ou "perfil padrão atual" (nenhum nome fixo armazenado; resolvido a cada uso a partir do perfil padrão compartilhado da aplicação principal). É independente por instância do widget — várias instâncias podem ter modos e/ou perfis fixos diferentes entre si.
- **Perfil padrão compartilhado**: o mesmo perfil "atual/selecionado" já mantido pela aplicação principal e refletido tanto no ícone de bandeja quanto na janela — o widget apenas o lê via CLI, nunca o define ou altera.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Um usuário consegue conectar ou desconectar a VPN padrão a partir do widget recém-adicionado, sem abrir nenhuma configuração, em um único clique.
- **SC-002**: Uma mudança de estado da VPN feita por fora do widget (tray ou janela) aparece refletida no botão do widget dentro de poucos segundos, sem qualquer ação do usuário sobre o widget.
- **SC-003**: Um usuário consegue fixar o widget a um perfil específico e confirmar, sem ambiguidade, que trocas do perfil padrão feitas em outro lugar da aplicação não afetam esse widget, em 100% das verificações.
- **SC-004**: Em 100% das condições de erro cobertas (perfil inexistente, nenhum perfil disponível, falha ou ausência de resposta da CLI), o widget exibe um estado visual diferente dos três estados normais, nunca permanecendo indefinidamente num estado "conectando" nem tentando conectar com um perfil inválido.
- **SC-005**: Um usuário consegue se recuperar de um estado de erro transitório (ex.: falha pontual ao conectar) com um único clique adicional, sem precisar reabrir as configurações do widget.

## Assumptions

- O ambiente de desktop é KDE Plasma, com suporte padrão a plasmoids QML fixáveis em painel e área de trabalho — não há requisito de suportar outros ambientes de desktop.
- O executável `openfortivpn-gui` (incluindo seus subcomandos `status --json`, `connect <perfil>` e `disconnect`, entregues na feature de CLI programática) já está instalado e acessível no `PATH` do usuário que usa o widget; a instalação/descoberta do executável está fora do escopo desta especificação.
- `status --json` já expõe tanto o perfil padrão atual (`selected_profile`) quanto a lista completa de perfis existentes (`profiles`) — usados, respectivamente, para resolver o perfil no modo "padrão atual" e para popular a lista de escolha no painel de configurações do modo "perfil específico".
- O intervalo de atualização periódica do estado (polling) e o tempo limite considerado razoável para uma resposta da CLI antes de entrar em estado de erro são detalhes técnicos de implementação, a serem definidos na fase de planejamento — esta especificação só exige que ambos existam e sejam perceptíveis como "em tempo hábil"/"razoável" do ponto de vista do usuário.
- Empacotamento, distribuição e instalação do plasmoid (metainfo.json, estrutura de diretórios de um pacote Plasma, publicação) estão fora do escopo desta especificação de comportamento, conforme informado na descrição da feature.
- Múltiplas instâncias do widget no mesmo sistema são suportadas de forma independente entre si (cada uma com sua própria configuração), sem necessidade de sincronização especial entre instâncias além do que já é naturalmente compartilhado pela leitura do mesmo estado da aplicação principal via CLI.
