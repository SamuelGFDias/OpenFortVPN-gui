# Feature Specification: Inicialização em Segundo Plano

**Feature Branch**: `002-background-startup`

**Created**: 2026-09-07

**Status**: Draft

**Input**: User description: "Adicionar uma opção de inicialização em segundo plano ao openfortivpn-gui. Hoje, `VpnApp.do_activate()` em `ui/application.py` sempre cria e exibe a janela principal (Gtk.ApplicationWindow) ao ativar a aplicação, independentemente de como ela foi iniciada. O app já tem um ícone de bandeja (AppIndicator3) implementado em `ui/tray_indicator.py`, com um item de menu 'Mostrar' já cabeado ao callback `on_show=self.show_win` — a janela já pode ser reaberta a partir do tray a qualquer momento. Motivação: o usuário configurou o openfortivpn-gui para iniciar automaticamente junto do login gráfico do KDE (autostart), mas hoje isso sempre abre a janela da interface na tela, mesmo sem nenhuma VPN conectada e sem o usuário ter pedido para ver a janela naquele momento. O usuário quer que, nesse cenário de autostart, o app suba apenas em segundo plano (só o ícone de bandeja ativo, nenhuma janela visível, nenhuma VPN conectada automaticamente), deixando a abertura da janela a cargo de uma ação explícita do usuário (clicar no tray). Requisito funcional central: uma nova flag de linha de comando que, quando presente, faz a aplicação iniciar sem exibir a janela principal — apenas o tray fica ativo, com o estado real da VPN refletido no ícone. Sem a flag, o comportamento atual é preservado sem nenhuma mudança. Fora de escopo: não criar/alterar arquivo `.desktop` de autostart; não persistir a preferência entre execuções — o comportamento é determinado exclusivamente pela flag passada em cada invocação."

## Clarifications

### Session 2026-09-07

- Q: Qual deve ser o nome exato da nova flag de linha de comando que ativa a inicialização em segundo plano? → A: `--minimized`, alinhado à convenção de flags booleanas já usada pela CLI programática do projeto (`--json` em `cli/dispatch.py`, do tipo "presença ativa/ausência desativa", sem valor associado). Descartada a alternativa `--background`, por ser mais ambígua (poderia sugerir um modo daemon/serviço sem interface gráfica nenhuma, nem tray), quando o comportamento desejado é especificamente "abrir normalmente como app gráfico, mas começar minimizado para a bandeja" — semântica já familiar em outras aplicações desktop com ícone de bandeja.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Iniciar automaticamente com o login sem interromper a tela (Priority: P1)

Um usuário configurou o openfortivpn-gui para iniciar automaticamente junto do login gráfico (autostart do ambiente de desktop). Ele quer que o aplicativo fique disponível (ícone na bandeja, pronto para conectar quando necessário) sem abrir uma janela na tela logo após o login — nenhuma VPN precisa estar conectada nesse momento, e o usuário não pediu para ver a interface.

**Why this priority**: É o cenário que motiva toda a feature. Sem ele, o autostart continua incomodando o usuário com uma janela indesejada a cada login, que é exatamente o problema relatado. É also o único cenário necessário para a feature entregar valor completo por si só.

**Independent Test**: Pode ser testado sozinho executando `openfortivpn-gui --minimized` a partir de um terminal (simulando o autostart) e confirmando que nenhuma janela principal aparece na tela, mas o ícone de bandeja fica visível e funcional.

**Acceptance Scenarios**:

1. **Given** nenhuma instância do openfortivpn-gui em execução, **When** o aplicativo é iniciado com `openfortivpn-gui --minimized`, **Then** nenhuma janela principal é exibida na tela, mas o ícone de bandeja aparece e fica ativo.
2. **Given** o aplicativo iniciado com `--minimized` e nenhuma VPN conectada, **When** o usuário observa o ícone de bandeja, **Then** o ícone reflete o estado real "desconectado" — nenhuma VPN é conectada automaticamente só por causa da flag.
3. **Given** o aplicativo iniciado com `--minimized`, **When** o usuário clica na opção "Mostrar" do menu de bandeja, **Then** a janela principal aparece normalmente, com o mesmo conteúdo e comportamento que teria se o aplicativo tivesse sido aberto sem a flag.

---

### User Story 2 - Preservar o comportamento atual para inícios normais (Priority: P2)

Um usuário abre o openfortivpn-gui pelo menu de aplicativos do desktop ou digitando o comando no terminal sem nenhuma flag adicional, como já faz hoje. Ele espera continuar vendo a janela principal aparecer imediatamente, sem qualquer mudança de comportamento introduzida por esta feature.

**Why this priority**: Não é o objetivo principal da feature, mas é uma condição de não-regressão indispensável — a feature só é aceitável se o uso já existente do aplicativo continuar idêntico. Prioridade P2 porque depende logicamente de a flag da User Story 1 existir para ter algo a não regredir, mas seu critério de sucesso é simples de verificar em paralelo.

**Independent Test**: Pode ser testado sozinho executando `openfortivpn-gui` sem argumentos (ou por atalho do menu de aplicativos) e confirmando que a janela principal aparece exatamente como acontecia antes desta feature.

**Acceptance Scenarios**:

1. **Given** nenhuma instância do openfortivpn-gui em execução, **When** o aplicativo é iniciado sem nenhuma flag (`openfortivpn-gui`), **Then** a janela principal é exibida na tela imediatamente, como no comportamento atual.
2. **Given** o aplicativo iniciado sem a flag `--minimized`, **When** o usuário observa a aplicação, **Then** todo o comportamento (janela, tray, estado da VPN) é idêntico ao existente antes desta feature — nenhuma diferença perceptível.

---

### Edge Cases

- O que acontece se `openfortivpn-gui --minimized` for executado quando já existe uma instância do aplicativo em execução (janela aberta ou já minimizada)? Deve seguir o comportamento de singleton já existente da aplicação (reativar a instância existente) — a flag não se aplica a uma instância já ativa, só à inicialização.
- O que acontece se `--minimized` for combinado com os subcomandos de CLI já existentes (`status`, `connect`, `disconnect`)? Esses subcomandos já não abrem a interface gráfica hoje; `--minimized` é irrelevante nesse contexto e não deve gerar erro nem alterar o comportamento desses subcomandos.
- O que acontece se o usuário iniciar com `--minimized` e a VPN já estiver conectada por fora (ex.: reattach a uma sessão iniciada anteriormente)? O tray deve refletir "conectado" corretamente, com o mesmo mecanismo de reattach já usado quando a janela está visível — a flag não interfere na detecção de estado.
- O que acontece se o ambiente não suportar ícone de bandeja (AppIndicator3 indisponível)? Está fora do escopo desta feature alterar esse comportamento; é uma limitação pré-existente do aplicativo, não introduzida por `--minimized`.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O sistema MUST oferecer uma flag de linha de comando (`--minimized`) que, quando presente na invocação do executável `openfortivpn-gui`, inicia a aplicação sem exibir a janela principal.
- **FR-002**: Quando iniciado com `--minimized`, o sistema MUST manter o ícone de bandeja ativo e funcional, com todas as ações já existentes no menu de bandeja (mostrar janela, conectar/desconectar, selecionar perfil, criar/editar perfil, trocar tema, sair) disponíveis normalmente.
- **FR-003**: Quando iniciado com `--minimized`, o sistema MUST refletir no ícone de bandeja o estado real da conexão VPN (desconectado / conectando / conectado), incluindo casos de reattach a uma sessão já ativa, de forma idêntica ao que ocorre quando a janela está visível.
- **FR-004**: Quando iniciado com `--minimized`, o sistema MUST NOT conectar automaticamente a nenhuma VPN — a ausência da janela não implica nenhuma ação de conexão além da detecção passiva do estado real do sistema.
- **FR-005**: O sistema MUST permitir que o usuário abra a janela principal a qualquer momento após um início com `--minimized`, através da ação já existente "Mostrar" no menu de bandeja, com o mesmo conteúdo e comportamento que a janela teria se o aplicativo tivesse sido iniciado sem a flag.
- **FR-006**: Quando a flag `--minimized` NÃO é passada, o sistema MUST preservar exatamente o comportamento atual (a janela principal é exibida imediatamente ao iniciar) — nenhuma regressão perceptível para o uso já existente (menu de aplicativos, terminal sem flags).
- **FR-007**: A flag `--minimized` MUST determinar o comportamento de inicialização exclusivamente pela sua presença ou ausência em cada invocação — o sistema MUST NOT persistir essa preferência em disco nem aplicá-la a invocações futuras que não a incluam.
- **FR-008**: Quando `--minimized` é combinada com uma invocação já reconhecida como um dos subcomandos de CLI existentes (`status`, `connect`, `disconnect`), o sistema MUST manter o comportamento desses subcomandos inalterado (nenhuma interface gráfica é aberta em nenhum dos dois casos) — não é um cenário de conflito real, apenas uma flag sem efeito perceptível nesse contexto.

### Key Entities

- **Modo de inicialização**: um de dois valores possíveis a cada invocação — "normal" (janela exibida, comportamento atual) ou "minimizado" (apenas tray ativo) — determinado exclusivamente pela presença da flag `--minimized` na linha de comando, sem estado persistido.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Um usuário consegue configurar o autostart do ambiente de desktop para iniciar o openfortivpn-gui sem nenhuma janela aparecendo na tela em 100% das vezes em que a flag de inicialização em segundo plano é usada.
- **SC-002**: A partir de um início em segundo plano, um usuário consegue abrir a janela principal em uma única ação (clique no menu de bandeja), sem precisar reiniciar o aplicativo.
- **SC-003**: 100% dos inícios do aplicativo sem a nova flag continuam exibindo a janela principal imediatamente, sem nenhuma diferença perceptível de comportamento em relação a antes desta feature.
- **SC-004**: O estado da VPN mostrado no ícone de bandeja durante um início em segundo plano corresponde ao estado real do sistema em 100% das consultas, incluindo o caso de reattach a uma conexão já ativa.

## Assumptions

- O nome da flag é `--minimized` (ver seção Clarifications) — escolhido por alinhamento com a convenção de flags booleanas já existente no projeto e por ser a semântica mais reconhecível para "iniciar minimizado para a bandeja" entre aplicações desktop com ícone de bandeja.
- Não há requisito de criar, alterar ou documentar um arquivo `.desktop` de autostart — a configuração do autostart no ambiente de desktop do usuário (ex.: KDE) é responsabilidade do próprio usuário, fora do escopo desta feature.
- Não há requisito de lembrar ou persistir a preferência de modo de inicialização entre execuções — o comportamento é determinado exclusivamente pela flag passada em cada invocação, nunca por configuração salva.
- O mecanismo de singleton via D-Bus já existente (mesmo `application_id`) continua sendo a única forma de "reativar" uma instância já em execução; `--minimized` não introduz um segundo modo de singleton nem altera esse mecanismo.
- Esta feature não afeta os subcomandos de CLI já existentes (`status`, `connect`, `disconnect`), que já não abrem nenhuma interface gráfica hoje.
