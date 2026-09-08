# Implementation Plan: Widget de Plasma para VPN

**Branch**: `003-kde-plasma-widget` | **Date**: 2026-09-07 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/003-kde-plasma-widget/spec.md`

## Summary

Plasmoid QML nativo (`plasma-widget/package/`), fixável no painel ou na área de trabalho do KDE
Plasma 6, com um único botão de power em 4 estados visuais (desconectado/conectando/conectado/
erro). Consulta `openfortivpn-gui status --json` periodicamente e dispara
`openfortivpn-gui connect <perfil> --json`/`disconnect --json` como processo externo via o
`DataSource` do engine `"executable"` (`org.kde.plasma.plasma5support`) — sem backend C++/Python
próprio, sem D-Bus, sem tocar a aplicação GTK existente. Um painel de configurações próprio do
plasmoid (KConfigXT) guarda, por instância, se o botão deve seguir "o perfil padrão atual"
(resolvido a cada clique, sem cache — default) ou um "perfil específico" fixo escolhido entre os
perfis existentes no momento em que a configuração é aberta.

## Technical Context

**Language/Version**: QML (Qt Quick, sem versão de import — idioma padrão dos módulos KF6/Qt6),
alvo Plasma 6 (`X-Plasma-API-Minimum-Version: "6.0"`). JSON (`metadata.json`) e KConfigXT XML
(`contents/config/main.xml`) para o empacotamento do plasmoid.

**Primary Dependencies**: `org.kde.plasma.plasmoid` (`PlasmoidItem`, raiz do applet),
`org.kde.plasma.plasma5support` (`DataSource` do engine `"executable"`, para invocar
`openfortivpn-gui` como processo externo), `org.kde.plasma.core` (`PlasmaCore.IconItem`/`Types`),
`org.kde.kirigami` (`Kirigami.FormLayout`, usado no painel de configurações). Todos já presentes
em qualquer instalação padrão de Plasma 6 — nenhuma dependência nova a instalar. Nenhum código
Python novo; o widget não importa nem reaproveita nenhum módulo de `cli/`, `controller/`,
`services/` ou `core/` do projeto — comunica-se com a aplicação principal exclusivamente invocando
o binário `openfortivpn-gui` já instalado, como qualquer outro consumidor externo da CLI (FR-018).

**Storage**: Nenhuma nova além da configuração nativa de instância de plasmoid, gerenciada pelo
próprio Plasma via KConfigXT (`contents/config/main.xml` → `UseDefaultProfile`, `FixedProfile`,
ver `data-model.md`). O widget nunca lê nem escreve nos arquivos de estado da aplicação principal
(`~/.config/openfortivpn-gui/*`).

**Testing**: Nenhum teste automatizado Python é criado para este componente (decisão explícita da
tarefa — QML de plasmoid não é testável por `pytest` sem um ambiente Plasma completo, e criar
testes fora desse escopo não agregaria confiança real). Verificação estática:
`python3 -m json.tool`/`xmllint --noout` para todo `metadata.json`/`main.xml`/`config.qml`
gerado; `qmllint` nos `.qml` se disponível no ambiente (indisponível neste ambiente de
desenvolvimento — ver `research.md` §5, registrado como limitação, não bloqueio). Validação
funcional real é manual, documentada em `quickstart.md`, a ser executada pelo usuário no seu
próprio KDE Plasma.

**Target Platform**: Linux desktop com KDE Plasma 6 (Wayland ou X11 — o `DataSource` "executable"
não depende de qual dos dois a sessão usa). Roda dentro do processo `plasmashell` do usuário, como
qualquer outro plasmoid.

**Project Type**: Componente desktop novo e independente (plasmoid QML) que consome, como
processo externo, a CLI programática já existente e estável do projeto principal (`cli/`, feature
001) — não é uma extensão da árvore de import Python do projeto, é um consumidor externo dela, no
mesmo espírito de qualquer script de terceiros que rode `openfortivpn-gui status --json`.

**Performance Goals**: Estado do widget refletido "em poucos segundos" após uma mudança externa
(SC-002) — resolvido com polling de 4s (ver `research.md` §3). Sem meta de throughput (uso
interativo pessoal, um clique por vez).

**Constraints**: Sem backend compilado (Princípio VI da constitution, aplicado por analogia — o
plasmoid é só QML/JSON/XML interpretados pelo `plasmashell`, sem etapa de build); MUST NOT
introduzir D-Bus dedicado nem alterar `ui/`/`controller/`/`services/`/`core/`/`cli/` da aplicação
GTK (fora de escopo explícito da spec); MUST NOT bloquear a thread única de QML do `plasmashell`
enquanto aguarda a CLI (toda invocação é assíncrona via `DataSource`, com watchdog de timeout —
`research.md` §3); toda mensagem visível ao usuário (tooltip) MUST ser PT-BR (Princípio IV).

**Scale/Scope**: Uso pessoal, múltiplas instâncias independentes do mesmo plasmoid suportadas
nativamente pelo próprio Plasma (cada instância com sua própria configuração KConfigXT) — sem
sincronização especial entre instâncias além do que já é naturalmente compartilhado por todas
lerem o mesmo `status --json` (Assumptions da spec).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

A constitution do projeto (`.specify/memory/constitution.md`) foi escrita tendo em mente a
aplicação Python/GTK; nenhum princípio menciona plasmoids/QML diretamente, mas todos são
avaliáveis por analogia, já que este componente é parte do mesmo projeto:

| Princípio | Avaliação |
|---|---|
| I. Camadas Desacopladas via Contratos ABC | **PASS (N/A direto)** — não se aplica literalmente (não há `VpnController` nem contratos ABC em QML), mas o espírito é respeitado: o widget não acopla a nenhuma classe interna Python, só ao contrato externo estável já publicado (`status-schema.json`/`cli-commands.md` da feature 001) — o mesmo desacoplamento por contrato, só que na fronteira de processo em vez de na fronteira de módulo Python. |
| II. Sudo Não-Interativo, Nunca Pede Senha | **PASS (N/A direto)** — o widget nunca invoca `sudo` diretamente; toda operação privilegiada continua exclusivamente dentro de `OpenfortivpnBackend` (`sudo -n`, já auditado pela feature 001), o widget só invoca `openfortivpn-gui connect/disconnect`, que já garante isso. |
| III. Perfis Administrados Somente-Leitura | **PASS (N/A direto)** — o widget nunca cria, edita nem escreve perfil algum; só lista (`profiles` de `status --json`) e referencia por nome. |
| IV. Interface em Português (PT-BR) | **PASS** — todo tooltip e texto do painel de configurações do widget é PT-BR (ver `contracts/plasmoid-cli-contract.md`); identificadores QML internos seguem inglês, como o resto do código-fonte. |
| V. Testes por Contrato, Não por Framework de UI | **PASS, com adaptação explícita** — não há `pytest` para este componente (não seria "testar contra contrato", seria simular um `plasmashell` inteiro, fora de proporção para um projeto pessoal); a verificação real é validade estática (JSON/XML) + inspeção manual de QML + roteiro de validação manual em `quickstart.md`, documentado como desvio consciente, não omissão silenciosa (regra de "Revisão de conformidade" da Governance). |
| VI. Sem Build Step | **PASS** — o plasmoid inteiro é QML/JSON/XML interpretados pelo `plasmashell`, sem CMake, sem `qmlcachegen`, sem etapa de compilação; instalação é só copiar o diretório do pacote (`kpackagetool6 --install`), documentado em `quickstart.md`. |

Nenhuma violação — tabela de Complexity Tracking não se aplica.

**Re-check pós-Phase 1 (design)**: `data-model.md` e `contracts/plasmoid-cli-contract.md`
confirmam que o widget só troca dados com a aplicação principal através de `status --json`/
`connect --json`/`disconnect --json` (nunca lendo `~/.config/openfortivpn-gui/*` nem introduzindo
D-Bus), e que todo texto voltado ao usuário (`errorDetail`/tooltip) é PT-BR — nenhuma violação
nova introduzida pelo design detalhado. O desvio já registrado do Princípio V (sem `pytest`) segue
válido e é o único desvio documentado desta feature.

## Project Structure

### Documentation (this feature)

```text
specs/003-kde-plasma-widget/
├── plan.md              # This file (/speckit-plan command output)
├── research.md          # Phase 0 output (/speckit-plan command)
├── data-model.md        # Phase 1 output (/speckit-plan command)
├── quickstart.md        # Phase 1 output (/speckit-plan command)
├── contracts/           # Phase 1 output (/speckit-plan command)
│   └── plasmoid-cli-contract.md
└── tasks.md             # Phase 2 output (/speckit-tasks command - NOT created by /speckit-plan)
```

### Source Code (repository root)

```text
plasma-widget/                          # NOVO — componente independente da aplicação GTK
└── package/                            # pacote do plasmoid (o que kpackagetool6 --install espera)
    ├── metadata.json                   # KPlugin.Id = local.openfortivpn.gui.widget
    └── contents/
        ├── ui/
        │   ├── main.qml                # PlasmoidItem raiz: estado, polling, DataSource executable
        │   ├── PowerButtonVisual.qml   # visual do botão nos 4 estados, reusado por compact/full
        │   └── configGeneral.qml       # painel de configurações: perfil fixo | padrão atual
        └── config/
            ├── main.xml                # KConfigXT: UseDefaultProfile (Bool), FixedProfile (String)
            └── config.qml              # declara a única página de configuração ("Geral")

# Inalterados por esta feature (fora do escopo, apenas consumidos como processo externo):
openfortivpn-gui                        # entrypoint — só invocado via `status`/`connect`/`disconnect`
cli/                                     # contrato já publicado, não modificado
controller/ services/ core/ ui/         # não tocados
```

**Structure Decision**: novo diretório `plasma-widget/` na raiz, irmão de `cli/`/`ui/`/`services/`
mas totalmente desacoplado deles em runtime — não há import Python cruzado em nenhuma direção. A
estrutura interna de `package/` segue a convenção padrão de pacote de plasmoid da KDE
(`KPackageStructure: "Plasma/Applet"`), confirmada contra pacotes reais já instalados no ambiente
de desenvolvimento (`/usr/share/plasma/plasmoids/org.kde.plasma.vault/`, usado como referência de
`metadata.json` e imports QML desta versão específica de Plasma — ver `research.md` §1-§2).

## Complexity Tracking

*Não aplicável — nenhuma violação de Constitution Check.*
