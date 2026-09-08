/*
 * Widget de Plasma para VPN — botão único de power em 4 estados
 * (desconectado/conectando/conectado/erro), comunicando-se com a aplicação principal
 * exclusivamente via `openfortivpn-gui status/connect/disconnect --json` como processo externo
 * (FR-003, FR-018). Nenhum arquivo interno da aplicação principal é lido; nenhum D-Bus é usado.
 *
 * Ver specs/003-kde-plasma-widget/{spec.md,plan.md,research.md,data-model.md,
 * contracts/plasmoid-cli-contract.md} para o contrato completo desta decisão.
 *
 * Não existe um 5º estado "desconectando" — a spec define exatamente 4 estados visuais (FR-002);
 * tanto conectar quanto desconectar usam o estado "connecting" (visualmente "ocupado") enquanto a
 * invocação da CLI está em andamento.
 */
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2

import org.kde.plasma.plasmoid
import org.kde.kirigami as Kirigami

PlasmoidItem {
    id: root

    // Ver research.md §3 para a justificativa de cada valor.
    readonly property int statusPollIntervalMs: 4000
    readonly property int statusTimeoutMs: 5000
    readonly property int connectTimeoutMs: 25000
    readonly property int disconnectTimeoutMs: 10000

    // "disconnected" | "connecting" | "connected" | "error" — ver data-model.md § Estado do botão
    property string widgetState: "disconnected"
    property string errorDetail: ""

    // Último valor conhecido, só para exibição/tooltip — NUNCA usado para decidir uma conexão
    // sem antes revalidar com uma nova consulta a `status --json` (FR-010, FR-011).
    property string lastKnownProfile: ""
    property var lastKnownProfiles: []

    Plasmoid.icon: "network-vpn"
    toolTipMainText: i18n("VPN — openfortivpn-gui")
    toolTipSubText: root._tooltipText()

    preferredRepresentation: compactRepresentation

    compactRepresentation: PowerButtonVisual {
        state: root.widgetState
        onClicked: root.handleClicked()
    }

    fullRepresentation: ColumnLayout {
        implicitWidth: Kirigami.Units.gridUnit * 10
        implicitHeight: Kirigami.Units.gridUnit * 8
        spacing: Kirigami.Units.smallSpacing

        Item { Layout.fillHeight: true }

        PowerButtonVisual {
            Layout.preferredWidth: 64
            Layout.preferredHeight: 64
            Layout.alignment: Qt.AlignHCenter
            state: root.widgetState
            onClicked: root.handleClicked()
        }

        QQC2.Label {
            Layout.fillWidth: true
            Layout.alignment: Qt.AlignHCenter
            visible: root.widgetState === "error"
            text: root.errorDetail
            color: Kirigami.Theme.negativeTextColor
            wrapMode: Text.WordWrap
            horizontalAlignment: Text.AlignHCenter
        }

        Item { Layout.fillHeight: true }
    }

    // Poll periódico de leitura (FR-004): mantém o widget refletindo mudanças feitas por fora
    // (tray, janela principal) sem exigir nenhuma ação do usuário.
    Timer {
        id: pollTimer
        interval: root.statusPollIntervalMs
        running: true
        repeat: true
        triggeredOnStart: true
        onTriggered: {
            // Suspenso durante "connecting" — a própria invocação em andamento (resolução de
            // perfil ou connect/disconnect) já vai trazer o StatusPayload atualizado ao concluir;
            // evita dois processos openfortivpn-gui concorrentes sem necessidade (research.md §3).
            if (root.widgetState === "connecting") {
                return;
            }
            if (!statusCli.busy) {
                statusCli.exec("openfortivpn-gui status --json", root.statusTimeoutMs);
            }
        }
    }

    // Poll periódico — só leitura, nunca dispara ação.
    CliRunner {
        id: statusCli
        onFinished: (cmd, exitCode, stdout, stderr) => root._applyStatusPayload(stdout)
        onTimedOut: (cmd) => root._enterError(i18n("Falha ao consultar o status"))
    }

    // Consulta de status disparada por um clique, para resolver o perfil efetivo "agora" (modo
    // padrão atual) e/ou revalidar a lista de perfis (modo fixo), sem cache (FR-010, FR-011).
    CliRunner {
        id: resolveCli
        onFinished: (cmd, exitCode, stdout, stderr) => root._handleResolveResult(stdout)
        onTimedOut: (cmd) => root._enterError(i18n("Falha ao consultar o status"))
    }

    // Invocação final de connect/disconnect.
    CliRunner {
        id: actionCli
        onFinished: (cmd, exitCode, stdout, stderr) => root._handleActionResult(cmd, stdout)
        onTimedOut: (cmd) => root._handleActionTimeout(cmd)
    }

    function _tooltipText() {
        switch (root.widgetState) {
        case "connected":
            return root.lastKnownProfile
                ? i18n("Conectado — %1", root.lastKnownProfile)
                : i18n("Conectado");
        case "connecting":
            return i18n("Conectando…");
        case "error":
            return root.errorDetail || i18n("Falha desconhecida");
        default:
            return i18n("Desconectado");
        }
    }

    function _parseJson(stdout) {
        try {
            return JSON.parse(stdout);
        } catch (e) {
            return null;
        }
    }

    // Aplica um StatusPayload/ErrorPayload de uma consulta de leitura (poll periódico).
    function _applyStatusPayload(stdout) {
        const payload = root._parseJson(stdout);
        if (payload === null || payload.error !== undefined) {
            root._enterError(i18n("Falha ao consultar o status"));
            return;
        }
        root.lastKnownProfile = payload.selected_profile || "";
        root.lastKnownProfiles = payload.profiles || [];

        if (payload.state === "connected") {
            root.widgetState = "connected";
            root.errorDetail = "";
        } else if (payload.state === "connecting") {
            root.widgetState = "connecting";
        } else {
            root.widgetState = "disconnected";
            root.errorDetail = "";
        }
    }

    function _enterError(detail) {
        root.widgetState = "error";
        root.errorDetail = detail;
    }

    // FR-005, FR-006, FR-007, FR-016.
    function handleClicked() {
        if (root.widgetState === "connecting") {
            return; // clique ignorado enquanto uma tentativa está em andamento
        }
        if (root.widgetState === "connected") {
            root._startDisconnect();
            return;
        }
        // "disconnected" ou "error" -> nova tentativa de conectar
        root._resolveProfileAndConnect();
    }

    function _resolveProfileAndConnect() {
        if (resolveCli.busy || actionCli.busy) {
            return;
        }
        root.widgetState = "connecting";
        resolveCli.exec("openfortivpn-gui status --json", root.statusTimeoutMs);
    }

    // Resolução de perfil (FR-008 a FR-014; data-model.md § "Resolução do perfil efetivo").
    function _handleResolveResult(stdout) {
        const payload = root._parseJson(stdout);
        if (payload === null || payload.error !== undefined) {
            root._enterError(i18n("Falha ao consultar o status"));
            return;
        }

        root.lastKnownProfile = payload.selected_profile || "";
        root.lastKnownProfiles = payload.profiles || [];

        const useDefault = Plasmoid.configuration.UseDefaultProfile;
        const targetProfile = useDefault
            ? (payload.selected_profile || "")
            : (Plasmoid.configuration.FixedProfile || "");

        if (!targetProfile) {
            root._enterError(i18n("Nenhum perfil configurado"));
            return;
        }
        if (payload.profiles.indexOf(targetProfile) === -1) {
            const detail = payload.profiles.length === 0
                ? i18n("Nenhum perfil configurado")
                : i18n("Perfil não encontrado");
            root._enterError(detail);
            return;
        }

        root._startConnect(targetProfile);
    }

    function _startConnect(profile) {
        if (actionCli.busy) {
            return;
        }
        root.widgetState = "connecting";
        actionCli.exec(
            "openfortivpn-gui connect '" + profile.replace(/'/g, "'\\''") + "' --json --timeout 20",
            root.connectTimeoutMs
        );
    }

    function _startDisconnect() {
        if (actionCli.busy) {
            return;
        }
        root.widgetState = "connecting";
        actionCli.exec("openfortivpn-gui disconnect --json", root.disconnectTimeoutMs);
    }

    // FR-013 (perfil inválido nunca chega aqui — connect só é chamado após validação em
    // _handleResolveResult), tratamento de ErrorPayload de connect/disconnect
    // (contracts/plasmoid-cli-contract.md) e da condição de corrida already_connected/
    // not_connected (reconsulta em vez de exibir erro).
    function _handleActionResult(cmd, stdout) {
        const payload = root._parseJson(stdout);
        if (payload === null) {
            root._enterError(root._genericFailureDetail(cmd));
            return;
        }

        if (payload.error !== undefined) {
            const code = payload.error.code;
            if (code === "already_connected" || code === "not_connected") {
                // Condição de corrida com tray/janela — o estado real já mudou por outra via;
                // reconsulta em vez de mostrar um erro espúrio.
                if (!statusCli.busy) {
                    statusCli.exec("openfortivpn-gui status --json", root.statusTimeoutMs);
                }
                return;
            }
            root._enterError(root._errorDetailForCode(code));
            return;
        }

        root.lastKnownProfile = payload.selected_profile || "";
        root.lastKnownProfiles = payload.profiles || [];
        root.widgetState = (payload.state === "connected") ? "connected" : "disconnected";
        root.errorDetail = "";
    }

    function _handleActionTimeout(cmd) {
        if (cmd.indexOf("disconnect") !== -1) {
            root._enterError(i18n("Falha ao desconectar"));
        } else {
            root._enterError(i18n("Tempo esgotado ao conectar"));
        }
    }

    function _errorDetailForCode(code) {
        switch (code) {
        case "profile_not_found":
            return i18n("Perfil não encontrado");
        case "connect_timeout":
            return i18n("Tempo esgotado ao conectar");
        case "sudo_denied":
            return i18n("Permissão negada (sudo)");
        default:
            return i18n("Falha ao conectar");
        }
    }

    function _genericFailureDetail(cmd) {
        return cmd.indexOf("disconnect") !== -1
            ? i18n("Falha ao desconectar")
            : i18n("Falha ao conectar");
    }
}
