/*
 * Visual do botão único de power, nos 4 estados definidos pela spec (FR-001, FR-002):
 * desconectado / conectando / conectado / erro — cada um distinguível sem depender de texto
 * permanente (cor do ícone +, no estado de erro, um selo de alerta sobreposto; no estado
 * "conectando", uma pulsação de opacidade).
 *
 * Componente puramente visual e sem estado próprio de negócio: recebe o estado atual via
 * `state` e emite `clicked()` — quem decide o que fazer com o clique é main.qml (root), que
 * reusa este componente tanto em compactRepresentation (painel) quanto em fullRepresentation
 * (área de trabalho). Ver specs/003-kde-plasma-widget/plan.md — Project Structure.
 */
import QtQuick

import org.kde.kirigami as Kirigami

Item {
    id: root

    // "disconnected" | "connecting" | "connected" | "error"
    property string state: "disconnected"

    signal clicked()

    readonly property color stateColor: {
        switch (root.state) {
        case "connected": return Kirigami.Theme.positiveTextColor;
        case "connecting": return Kirigami.Theme.neutralTextColor;
        case "error": return Kirigami.Theme.negativeTextColor;
        default: return Kirigami.Theme.disabledTextColor;
        }
    }

    Rectangle {
        anchors.fill: parent
        radius: width / 2
        color: root.stateColor
        opacity: 0.18
    }

    Kirigami.Icon {
        id: powerIcon
        anchors.fill: parent
        anchors.margins: parent.width * 0.18
        source: "system-shutdown"
        color: root.stateColor
        isMask: true

        SequentialAnimation on opacity {
            running: root.state === "connecting"
            loops: Animation.Infinite
            NumberAnimation { from: 1.0; to: 0.35; duration: 650; easing.type: Easing.InOutQuad }
            NumberAnimation { from: 0.35; to: 1.0; duration: 650; easing.type: Easing.InOutQuad }
            onRunningChanged: if (!running) powerIcon.opacity = 1.0
        }
    }

    Kirigami.Icon {
        id: errorBadge
        visible: root.state === "error"
        source: "emblem-warning"
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        width: Math.max(parent.width * 0.42, 12)
        height: width
    }

    MouseArea {
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: root.clicked()
    }
}
