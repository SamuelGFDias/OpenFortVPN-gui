/*
 * Painel de configurações do widget (FR-008): exatamente duas opções mutuamente exclusivas —
 * "usar o perfil padrão atual" (default, FR-009) ou "perfil específico", escolhido por nome
 * entre os perfis existentes no momento em que esta página é aberta (FR-019, nunca digitação
 * livre).
 *
 * `cfg_UseDefaultProfile` e `cfg_FixedProfile` são símbolos injetados automaticamente pelo
 * carregador de configuração de plasmoid (KDeclarative ConfigPropertyMap), ligados por nome ao
 * esquema KConfigXT em contents/config/main.xml — ler/escrever esses nomes diretamente é a
 * convenção padrão de páginas de configuração de plasmoid, sem precisar declarar `property`.
 */
import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts

import org.kde.kirigami as Kirigami

import "." as Widget

Kirigami.FormLayout {
    id: page

    property string title: ""
    property bool cfg_UseDefaultProfile: true
    property bool cfg_UseDefaultProfileDefault: true
    property string cfg_FixedProfile: ""
    property string cfg_FixedProfileDefault: ""

    ListModel {
        id: profileListModel
    }

    QQC2.RadioButton {
        id: useDefaultRadio
        Kirigami.FormData.label: i18n("Perfil a usar:")
        text: i18n("Usar o perfil padrão atual")
        checked: cfg_UseDefaultProfile
        onToggled: if (checked) cfg_UseDefaultProfile = true
    }

    QQC2.RadioButton {
        id: useFixedRadio
        text: i18n("Perfil específico:")
        checked: !cfg_UseDefaultProfile
        onToggled: if (checked) cfg_UseDefaultProfile = false
    }

    RowLayout {
        Kirigami.FormData.label: i18n("Perfil:")

        QQC2.ComboBox {
            id: profileCombo
            Layout.fillWidth: true
            enabled: useFixedRadio.checked
            model: profileListModel
            textRole: "name"
            onActivated: (index) => {
                const entry = profileListModel.get(index);
                if (entry) {
                    cfg_FixedProfile = entry.name;
                }
            }
        }

        QQC2.BusyIndicator {
            visible: profileCli.busy
            running: visible
            implicitWidth: Kirigami.Units.iconSizes.small
            implicitHeight: implicitWidth
        }
    }

    QQC2.Label {
        visible: !profileCli.busy && profileListModel.count === 0
        text: i18n("Nenhum perfil de VPN encontrado — crie um na janela principal do openfortivpn-gui.")
        wrapMode: Text.WordWrap
        Layout.fillWidth: true
        opacity: 0.75
    }

    Widget.CliRunner {
        id: profileCli

        onFinished: (cmd, exitCode, stdout, stderr) => {
            profileListModel.clear();
            let currentIndex = -1;
            try {
                const payload = JSON.parse(stdout);
                const profiles = payload.profiles || [];
                for (let i = 0; i < profiles.length; i++) {
                    profileListModel.append({ name: profiles[i] });
                    if (profiles[i] === cfg_FixedProfile) {
                        currentIndex = i;
                    }
                }
            } catch (e) {
                // Lista fica vazia — usuário pode reabrir a página depois de corrigir o problema
                // (ex.: CLI fora do PATH); não é um estado de erro do widget em si, só da UI de
                // configuração.
            }
            profileCombo.currentIndex = currentIndex;
        }

        Component.onCompleted: exec("openfortivpn-gui status --json", 5000)
    }
}
