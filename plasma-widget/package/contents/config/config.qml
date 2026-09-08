/*
 * Declara a única página de configurações do widget ("Geral"): as duas opções mutuamente
 * exclusivas de origem do perfil (FR-008) — perfil específico ou perfil padrão atual — vivem em
 * configGeneral.qml. Ver specs/003-kde-plasma-widget/data-model.md.
 */
import QtQuick

import org.kde.plasma.configuration

ConfigModel {
    ConfigCategory {
        name: i18n("Geral")
        icon: "network-vpn"
        source: "configGeneral.qml"
    }
}
