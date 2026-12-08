from controller.vpn_controller import VpnController
from core.models.vpn_start_error import VpnStartError
from tests.test_vpn_controller import (
    FakeAppStateStore,
    FakeHistoryStore,
    FakeProfileSource,
    FakeTunnelStateDetector,
    FakeVpnBackend,
)
from ui_windows.tray_session import CONNECT_TIMEOUT_SECONDS, TraySession


class FailingBackend(FakeVpnBackend):
    def start(self, profile_path):
        self.start_calls.append(profile_path)
        raise VpnStartError("autenticação recusada")


def make_session(backend=None, detector=None):
    backend = backend or FakeVpnBackend()
    detector = detector or FakeTunnelStateDetector()
    controller = VpnController(
        backend,
        detector,
        FakeProfileSource(("matriz.conf",)),
        FakeAppStateStore(),
        FakeHistoryStore(),
    )
    clock = [0.0]
    views, notes = [], []
    session = TraySession(controller, views.append, notes.append, clock=lambda: clock[0])
    session.initialize()
    return session, backend, detector, views, notes, clock


def drain(session):
    while not session._actions.empty():
        session._actions.get()()


def test_um_clique_conecta_e_outro_desconecta():
    session, backend, detector, views, notes, _ = make_session()

    session.request_toggle()
    assert session.view.status == "connecting"
    drain(session)
    detector.iface = "OpenFortVPN"
    session.tick()
    assert session.view.status == "connected"
    assert notes == ["VPN conectada"]

    session.request_toggle()
    drain(session)
    assert session.view.status == "disconnected"
    assert len(backend.stop_calls) == 1


def test_clique_duplo_nao_gera_segunda_tentativa_de_senha():
    session, backend, *_ = make_session(backend=FailingBackend())

    session.request_toggle()
    session.request_toggle()
    drain(session)

    assert len(backend.start_calls) == 1


def test_falha_de_autenticacao_fica_em_erro_sem_tentar_de_novo():
    session, backend, _, _, notes, _ = make_session(backend=FailingBackend())

    session.request_toggle()
    drain(session)
    session.tick()
    session.tick()

    assert session.view.status == "error"
    assert session.view.error == "autenticação recusada"
    assert notes == ["Falha na VPN: autenticação recusada"]
    assert len(backend.start_calls) == 1


def test_queda_do_tunel_notifica():
    session, backend, detector, _, notes, _ = make_session()
    session.connect()
    detector.iface = "OpenFortVPN"
    session.tick()

    backend.running = False
    session.tick()

    assert session.view.status == "disconnected"
    assert notes[-1] == "VPN desconectada"


def test_conexao_que_nao_sobe_estoura_o_tempo():
    session, backend, _, _, notes, clock = make_session()
    session.connect()

    clock[0] = CONNECT_TIMEOUT_SECONDS + 1
    session.tick()

    assert session.view.status == "error"
    assert len(backend.stop_calls) == 1
    assert "tempo esgotado" in notes[-1]
