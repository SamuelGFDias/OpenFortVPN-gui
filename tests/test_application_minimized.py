"""Testa só a interface do construtor de `VpnApp` quanto ao modo de inicialização
(`--minimized`, specs/002-background-startup) — não instancia `do_activate()` (que exige um
`Gtk.Application` registrado num loop principal), respeitando o Princípio V da constitution
(ui/ não é coberta por teste automatizado que dependa de renderização gráfica real).

Instanciar `VpnApp` sem ativar a aplicação não requer display — só constrói o objeto GTK e monta
os contratos de `services/`, sem tocar em janela/tray/loop de eventos.
"""

from ui.application import VpnApp

# application_id distintos dos usados pela GUI real ou por dev/render_smoke.sh, para nunca
# colidir com uma instância em execução via singleton D-Bus.
_TEST_APP_ID_MINIMIZED = "local.openfortivpn.gui.test.minimized"
_TEST_APP_ID_DEFAULT = "local.openfortivpn.gui.test.default"
_TEST_APP_ID_EXPLICIT_FALSE = "local.openfortivpn.gui.test.explicit-false"


def test_vpn_app_minimized_true_armazena_flag():
    app = VpnApp(application_id=_TEST_APP_ID_MINIMIZED, minimized=True)

    assert app._minimized is True


def test_vpn_app_default_e_minimized_false_sao_equivalentes():
    default_app = VpnApp(application_id=_TEST_APP_ID_DEFAULT)
    explicit_false_app = VpnApp(application_id=_TEST_APP_ID_EXPLICIT_FALSE, minimized=False)

    assert default_app._minimized is False
    assert explicit_false_app._minimized is False
