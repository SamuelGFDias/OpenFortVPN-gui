/*
 * Invoca `openfortivpn-gui` (status/connect/disconnect) como processo externo, via o DataSource
 * do engine "executable" do Plasma5Support — a forma idiomática de um plasmoid QML puro rodar
 * comandos de shell e ler stdout/stderr/exit code de forma assíncrona, sem travar a thread única
 * do plasmashell e sem nenhum backend C++/Python próprio.
 *
 * Ver specs/003-kde-plasma-widget/research.md §1 e §3 (decisão de arquitetura e timeouts) e
 * specs/003-kde-plasma-widget/contracts/plasmoid-cli-contract.md (comandos e mapeamento de
 * saída). Este componente não conhece nada sobre VPN/perfis — é só um executor de comando
 * genérico com watchdog de timeout; a lógica específica de openfortivpn-gui vive em main.qml e
 * configGeneral.qml, que são os únicos consumidores deste componente.
 *
 * Uso:
 *   CliRunner {
 *       id: cli
 *       onFinished: (cmd, exitCode, stdout, stderr) => { ... }
 *       onTimedOut: (cmd) => { ... }
 *   }
 *   cli.exec("openfortivpn-gui status --json", 5000)
 *
 * Só uma invocação por vez é suportada por instância (uso esperado nesta feature: main.qml e
 * configGeneral.qml cada um cria sua própria instância). Uma segunda chamada a exec() antes da
 * primeira terminar é ignorada (busy-guard) para nunca perder o rastro de qual timer/callback
 * pertence a qual comando.
 */
import QtQuick

import org.kde.plasma.plasma5support as Plasma5Support

QtObject {
    id: root

    readonly property bool busy: _pendingCommand !== ""

    property string _pendingCommand: ""

    signal finished(string cmd, int exitCode, string stdout, string stderr)
    signal timedOut(string cmd)

    function exec(cmd, timeoutMs) {
        if (root.busy) {
            console.warn("CliRunner: exec() ignorado — já existe um comando em andamento:", root._pendingCommand);
            return false;
        }
        root._pendingCommand = cmd;
        _watchdog.interval = timeoutMs;
        _watchdog.restart();
        _dataSource.connectSource(cmd);
        return true;
    }

    property Plasma5Support.DataSource _dataSource: Plasma5Support.DataSource {
        engine: "executable"
        connectedSources: []

        onNewData: (sourceName, data) => {
            if (sourceName !== root._pendingCommand) {
                // Resposta de um comando que já sofreu timeout (watchdog já disparou e
                // desconectou a fonte) chegando atrasada — ignorar.
                disconnectSource(sourceName);
                return;
            }
            _watchdog.stop();
            root._pendingCommand = "";
            disconnectSource(sourceName);
            root.finished(sourceName, data["exit code"], data["stdout"] || "", data["stderr"] || "");
        }
    }

    property Timer _watchdog: Timer {
        repeat: false
        onTriggered: {
            const cmd = root._pendingCommand;
            root._pendingCommand = "";
            // Desconectar uma fonte "executable" ainda em execução mata o processo associado —
            // é o mecanismo usado aqui como timeout de invocação (research.md §3).
            root._dataSource.disconnectSource(cmd);
            root.timedOut(cmd);
        }
    }
}
