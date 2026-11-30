"""Límite de peticiones por IP y sesión: lógica pura (reloj falso) y API (429)."""
from __future__ import annotations

import pytest

from limitador import LimitadorVentana


class Reloj:
    def __init__(self) -> None:
        self.t = 1000.0

    def __call__(self) -> float:
        return self.t


def _lim(max_ip=3, max_sesion=2, ventana=60.0):
    reloj = Reloj()
    return LimitadorVentana(max_ip, max_sesion, ventana, reloj=reloj), reloj


def test_permite_hasta_el_limite_de_sesion_y_luego_rechaza():
    lim, _ = _lim()
    assert lim.comprobar("1.1.1.1", "s1").permitido
    assert lim.comprobar("1.1.1.1", "s1").permitido
    d = lim.comprobar("1.1.1.1", "s1")
    assert not d.permitido and d.motivo == "sesion" and d.reintentar_en_s >= 1


def test_limite_por_ip_aunque_se_roten_sesiones():
    lim, _ = _lim(max_ip=3, max_sesion=10)
    for i in range(3):
        assert lim.comprobar("2.2.2.2", f"s{i}").permitido
    d = lim.comprobar("2.2.2.2", "otra")
    assert not d.permitido and d.motivo == "ip"


def test_otra_ip_y_otra_sesion_no_se_ven_afectadas():
    lim, _ = _lim()
    lim.comprobar("1.1.1.1", "s1"); lim.comprobar("1.1.1.1", "s1")
    assert not lim.comprobar("1.1.1.1", "s1").permitido
    assert lim.comprobar("9.9.9.9", "s2").permitido


def test_la_ventana_se_desliza_y_libera_cupo():
    lim, reloj = _lim()
    lim.comprobar("1.1.1.1", "s1"); lim.comprobar("1.1.1.1", "s1")
    assert not lim.comprobar("1.1.1.1", "s1").permitido
    reloj.t += 61
    assert lim.comprobar("1.1.1.1", "s1").permitido


def test_una_peticion_rechazada_no_gasta_cupo_de_la_otra_clave():
    lim, reloj = _lim(max_ip=10, max_sesion=1)
    assert lim.comprobar("1.1.1.1", "s1").permitido
    for _ in range(20):                                   # rechazadas por sesión
        assert not lim.comprobar("1.1.1.1", "s1").permitido
    reloj.t += 61
    assert lim.comprobar("1.1.1.1", "s1").permitido       # la IP no quedó agotada


def test_cero_desactiva_el_limite():
    lim, _ = _lim(max_ip=0, max_sesion=0)
    assert not lim.activo
    assert all(lim.comprobar("1.1.1.1", "s1").permitido for _ in range(500))


def test_el_barrido_libera_claves_inactivas():
    lim, reloj = _lim(max_ip=1000, max_sesion=1000)
    for i in range(LimitadorVentana.BARRIDO_CADA - 1):
        lim.comprobar(f"ip{i}", f"s{i}")
    reloj.t += 120
    lim.comprobar("nueva", "nueva")                       # dispara el barrido
    assert len(lim._ips) == 1 and len(lim._sesiones) == 1


# --- API ---------------------------------------------------------------------
@pytest.fixture()
def cliente_limitado(monkeypatch):
    from fastapi.testclient import TestClient

    import app as app_mod

    monkeypatch.setattr(app_mod, "LIMITADOR", LimitadorVentana(100, 2, 60))
    monkeypatch.setattr(app_mod, "obtener_servicio", lambda: type(
        "S", (), {"responder": lambda *a, **k: type("R", (), {"to_dict": lambda s: {
            "respuesta": "ok", "usuario_id": "u", "session_id": "s"}})()})())
    return TestClient(app_mod.app)


def test_api_devuelve_429_con_retry_after(cliente_limitado):
    cuerpo = {"mensaje": "hola", "session_id": "abuso"}
    assert cliente_limitado.post("/api/chat", json=cuerpo).status_code == 200
    assert cliente_limitado.post("/api/chat", json=cuerpo).status_code == 200
    r = cliente_limitado.post("/api/chat", json=cuerpo)
    assert r.status_code == 429
    assert int(r.headers["retry-after"]) >= 1
    assert "Demasiadas solicitudes" in r.json()["detail"]


def test_api_otra_sesion_sigue_respondiendo(cliente_limitado):
    for _ in range(3):
        cliente_limitado.post("/api/chat", json={"mensaje": "hola", "session_id": "a"})
    assert cliente_limitado.post("/api/chat", json={"mensaje": "hola", "session_id": "b"}).status_code == 200


def test_api_no_limita_endpoints_de_lectura(cliente_limitado):
    for _ in range(10):
        assert cliente_limitado.get("/api/health").status_code == 200


def test_x_forwarded_for_se_ignora_sin_proxy_de_confianza(monkeypatch):
    import app as app_mod
    from types import SimpleNamespace

    monkeypatch.setattr(app_mod.config, "CONFIAR_PROXY", False)
    peticion = SimpleNamespace(headers={"x-forwarded-for": "6.6.6.6"},
                               client=SimpleNamespace(host="127.0.0.1"))
    assert app_mod._ip_cliente(peticion) == "127.0.0.1"
    monkeypatch.setattr(app_mod.config, "CONFIAR_PROXY", True)
    assert app_mod._ip_cliente(peticion) == "6.6.6.6"
