"""Pruebas de la API HTTP con el cliente de FastAPI (sin red, sin clave)."""
from __future__ import annotations

import pytest

from conftest import llamada, respuesta


@pytest.fixture()
def cliente(entorno, monkeypatch):
    """Cliente HTTP con un servicio propio inyectado (sin corpus real)."""
    import rag_service
    import chat_service
    from fastapi.testclient import TestClient

    import app as app_mod

    chunks = [
        rag_service.Chunk(id="doc-1", documento="politicas.pdf", pagina=1, orden=0,
                          texto="La garantía cubre defectos de fabricación durante un año."),
        rag_service.Chunk(id="doc-2", documento="manual.pdf", pagina=7, orden=0,
                          texto="Para conectar un monitor externo use el cable VGA o HDMI."),
    ]
    router = type("R", (), {"endpoints": [], "chat": lambda *a, **k: respuesta("ok")})()
    servicio = chat_service.ServicioChat(
        buscador=rag_service.BuscadorDocumentos(chunks=chunks, motor="tfidf"),
        router=router)
    monkeypatch.setattr(app_mod, "obtener_servicio", lambda: servicio)
    monkeypatch.setattr(app_mod, "_SERVICIO", servicio)
    return TestClient(app_mod.app), servicio


def test_health_resume_el_estado(cliente):
    c, _ = cliente
    datos = c.get("/api/health").json()
    assert datos["estado"] == "ok"
    assert datos["corpus"]["chunks"] == 2
    assert datos["productos"] == 50
    assert "config" in datos and "rag_umbral" in datos["config"]


def test_productos_con_filtro(cliente):
    c, _ = cliente
    datos = c.get("/api/productos", params={"consulta": "lavadoras"}).json()
    assert datos["total"] >= 1
    assert all(p["categoria"] == "lavadora" for p in datos["productos"])


def test_politicas_lista_el_corpus(cliente):
    c, _ = cliente
    datos = c.get("/api/politicas").json()
    assert datos["chunks"] == 2
    assert set(datos["documentos"]) == {"politicas.pdf", "manual.pdf"}


def test_chat_responde_y_guarda(cliente):
    c, _ = cliente
    r = c.post("/api/chat", json={"mensaje": "¿cuánto cuesta el envío?", "usuario_id": "u1",
                                  "session_id": "s1"})
    assert r.status_code == 200
    datos = r.json()
    assert datos["ruta"] == "faq"
    assert datos["turno_id"]
    assert datos["respuesta"]


def test_chat_valida_mensaje_vacio(cliente):
    c, _ = cliente
    assert c.post("/api/chat", json={"mensaje": ""}).status_code == 422


def test_pedidos_del_cliente(cliente):
    c, servicio = cliente
    servicio.herramientas.ejecutar("reservar_pedido",
                                   {"codigo": "LAV-2903304", "cantidad": 1}, "u1")
    datos = c.get("/api/pedidos/u1").json()
    assert datos["total"] == 1
    assert datos["pendiente"] > 0


def test_logs_y_metricas(cliente):
    c, _ = cliente
    c.post("/api/chat", json={"mensaje": "hola", "usuario_id": "u1", "session_id": "s1"})
    eventos = c.get("/api/logs", params={"n": 20}).json()
    assert eventos["total"] > 0
    assert any(e["evento"] == "turno.fin" for e in eventos["eventos"])

    metricas = c.get("/api/metricas").json()
    assert metricas["turnos"] >= 1


def test_logs_filtra_por_turno(cliente):
    c, _ = cliente
    datos = c.post("/api/chat", json={"mensaje": "hola", "usuario_id": "u1",
                                      "session_id": "s1"}).json()
    filtrados = c.get("/api/logs", params={"turno": datos["turno_id"]}).json()
    assert filtrados["total"] >= 2
    assert all(e["turno"] == datos["turno_id"] for e in filtrados["eventos"])


def test_borrar_sesion(cliente):
    c, _ = cliente
    c.post("/api/chat", json={"mensaje": "hola", "usuario_id": "u1", "session_id": "s2"})
    borrado = c.delete("/api/sesiones/s2").json()
    assert borrado["borrados"] == 2
    assert c.get("/api/sesion/s2").json()["total"] == 0


def test_ventas_csv(cliente):
    c, servicio = cliente
    pedido = servicio.herramientas.ejecutar("reservar_pedido",
                                            {"codigo": "LAV-2903304", "cantidad": 1}, "u1")
    servicio.herramientas.ejecutar("cobrar_pedido",
                                   {"pedido_id": pedido["pedido_id"], "metodo": "tarjeta"}, "u1")
    r = c.get("/api/ventas.csv")
    assert r.status_code == 200
    assert "text/csv" in r.headers["content-type"]
    assert pedido["pedido_id"] in r.text
    assert r.text.splitlines()[0].startswith("pedido;usuario")


def test_la_portada_sirve_el_front(cliente):
    c, _ = cliente
    r = c.get("/")
    assert r.status_code == 200
    assert "p-actividad" in r.text and "id=\"logs\"" in r.text      # el log vive en la pestaña Actividad


def test_productos_acepta_filtros_de_precio_y_marca(cliente):
    c, _ = cliente
    datos = c.get("/api/productos", params={"categoria": "frigorifico", "precio_max": 200}).json()
    assert datos["total"] >= 1
    assert all(p["precio"] <= 200 for p in datos["productos"])
    siemens = c.get("/api/productos", params={"marca": "Siemens"}).json()["productos"]
    assert siemens and all(p["marca"] == "Siemens" for p in siemens)


def test_ficha_completa_de_un_producto(cliente):
    c, _ = cliente
    r = c.get("/api/productos/LAV-2903304")
    assert r.status_code == 200
    assert r.json()["specs_detalle"]["capacidad_kg"] == 7
    assert c.get("/api/productos/NOEXISTE").status_code == 404


def test_la_api_de_catalogo_puede_listar_los_50_productos(cliente):
    c, _ = cliente
    assert c.get("/api/productos", params={"limite": 60}).json()["total"] == 50
    assert c.get("/api/productos").json()["total"] == 20            # por defecto sigue siendo 20


def test_el_modelo_nunca_recibe_mas_de_20_productos(entorno):
    import db
    assert len(db.buscar_productos(limite=999)) == 20               # tope para las herramientas
    assert len(db.buscar_productos(limite=999, maximo=60)) == 50    # la API de catálogo sí puede más


def test_la_ficha_incluye_el_codigo_eprel_para_enlazar_la_ficha_oficial(cliente):
    c, _ = cliente
    assert c.get("/api/productos/LAV-2903304").json()["codigo_eprel"] == 2903304


def test_la_interfaz_se_sirve_y_es_responsive(cliente):
    c, _ = cliente
    html = c.get("/").text
    assert 'name="viewport"' in html                                # móvil
    for elemento in ('id="hilo"', 'id="entrada"', 'id="enviar"', 'id="catalogo"', 'id="logs"', "<dialog"):
        assert elemento in html, elemento
    assert "TechStore" not in html and "laptop" not in html.lower()
