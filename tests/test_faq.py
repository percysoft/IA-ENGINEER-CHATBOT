"""Pruebas del clasificador de FAQs dentro del producto."""
from __future__ import annotations

import chat_service


def test_pregunta_de_negocio_va_a_la_faq(servicio):
    r = servicio.responder("¿cuánto cuesta el envío?", "alumno", "s-faq")
    assert r.ruta == "faq"
    assert r.faq_id == "FAQ-002"
    assert r.modo == "sin_llm"
    assert "envío" in r.respuesta.lower()


def test_garantia_va_a_la_faq(servicio):
    r = servicio.responder("¿cuánto dura la garantía?", "alumno", "s-faq")
    assert r.ruta == "faq"
    assert r.faq_id


def test_saludo_no_es_faq(servicio):
    r = servicio.responder("hola, buenas tardes", "alumno", "s-faq")
    assert r.ruta != "faq"
    assert r.clasificacion["ruta"] == "llm"


def test_peticion_de_accion_no_se_responde_con_faq(servicio_con_modelo):
    """'págala con tarjeta' es una acción sobre un pedido: la decide el modelo."""
    r = servicio_con_modelo.responder("págala con tarjeta", "alumno", "s-accion")
    assert r.ruta != "faq"
    assert "accion" in (r.clasificacion["motivo"] or "").lower()


def test_id_de_pedido_fuerza_el_modelo(servicio_con_modelo):
    r = servicio_con_modelo.responder("¿cómo va PED-1A2B3C4D?", "alumno", "s-accion")
    assert r.ruta != "faq"


def test_la_clasificacion_queda_en_la_respuesta(servicio):
    r = servicio.responder("¿hacen envíos a domicilio?", "alumno", "s-faq")
    assert r.clasificacion is not None
    for clave in ("ruta", "similitud", "similitud_segunda", "motivo"):
        assert clave in r.clasificacion


def test_umbral_configurable(entorno, monkeypatch):
    """Si el umbral sube por encima de la similitud real, la FAQ no gana."""
    import config
    import rag_service

    monkeypatch.setattr(config, "FAQ_UMBRAL", 0.99)
    buscador = rag_service.BuscadorDocumentos(chunks=[], motor="tfidf")
    s = chat_service.ServicioChat(buscador=buscador)
    r = s.responder("¿el envío tiene algún costo extra para provincia?", "alumno", "s-umbral")
    assert r.ruta != "faq"
