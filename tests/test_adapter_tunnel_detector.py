from services.windows.adapter_tunnel_detector import AdapterTunnelDetector


def detector(*adapters):
    return AdapterTunnelDetector(list_adapters=lambda: list(adapters))


def test_adaptador_do_app_com_ip_conta_como_tunel():
    d = detector(("OpenFortVPN", True, ["10.0.0.7"]))
    assert d.snapshot() == frozenset({"OpenFortVPN"})
    assert d.detect_new_interface(frozenset()) == "OpenFortVPN"
    assert d.is_interface_present("OpenFortVPN")


def test_outros_tuneis_sao_ignorados():
    d = detector(("Tailscale", True, ["100.72.0.1"]), ("Wi-Fi", True, ["192.168.0.2"]))
    assert d.snapshot() == frozenset()


def test_adaptador_sem_ip_do_servidor_ainda_nao_conta():
    assert detector(("OpenFortVPN", True, ["169.254.1.1"])).snapshot() == frozenset()
    assert detector(("OpenFortVPN", True, [])).snapshot() == frozenset()
    assert detector(("OpenFortVPN", False, ["10.0.0.1"])).snapshot() == frozenset()


def test_interface_do_baseline_nao_e_nova():
    d = detector(("OpenFortVPN", True, ["10.0.0.1"]))
    assert d.detect_new_interface(frozenset({"OpenFortVPN"})) is None
