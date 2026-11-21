"""Calidad del banco de FAQs de ElectroHogar y de las guardias que lo protegen (Fase 3).

Dos conjuntos de frases NO incluidas en las variaciones del banco (ver tests/datos/faq_casos.py):
  A = se usó para ajustar el banco;  B = reserva, se escribió antes y no se usó para ajustar.
Las FAQs son de temas críticos (pagos, garantía, devoluciones): lo que importa es que una respuesta
directa NUNCA sea la equivocada. Lo que el clasificador no resuelve lo atiende el modelo con la FAQ
más cercana como contexto verificado.
"""
from __future__ import annotations

import pytest

import chat_service
import rag_service
import security
from datos.faq_casos import (CONJUNTO_A, CONJUNTO_B, CONJUNTO_C, CONJUNTO_D, NO_FAQ_A, NO_FAQ_B, NO_FAQ_C,
                             NO_FAQ_D)


@pytest.fixture(scope="module")
def servicio_faq():
    return chat_service.ServicioChat(buscador=rag_service.BuscadorDocumentos(chunks=[], motor="tfidf"))


def _clasificar(servicio, texto):
    # igual que el turno real: la guardia de producto decide si se salta la FAQ
    return servicio.clasificar(texto)           # el mismo método que usa el turno real


def _medir(servicio, casos):
    directas = correctas = con_contexto = 0
    for texto, esperada in casos:
        d = _clasificar(servicio, texto)
        cercana = d.faq.id if d.faq else (d.faq_similar.id if d.faq_similar else None)
        if d.ruta == "faq":
            directas += 1
            correctas += d.faq.id == esperada
            con_contexto += d.faq.id == esperada
        elif d.ruta == "llm" and cercana == esperada:
            con_contexto += 1
    return directas, correctas, con_contexto


@pytest.mark.parametrize("nombre,casos,minimo_contexto", [
    ("A", CONJUNTO_A, 0.90),        # medido: 96 %
    ("B", CONJUNTO_B, 0.70),        # medido: 75 %
    ("C", CONJUNTO_C, 0.55),        # medido: 62 % (FAQs nuevas, con pocas variaciones)
    ("D", CONJUNTO_D, 0.80),        # medido: 85 % (conjunto limpio)
])
def test_ninguna_respuesta_directa_es_equivocada_y_casi_todas_encuentran_su_faq(
        servicio_faq, nombre, casos, minimo_contexto):
    directas, correctas, con_contexto = _medir(servicio_faq, casos)
    assert directas == correctas, f"conjunto {nombre}: una FAQ respondió algo equivocado"
    assert con_contexto / len(casos) >= minimo_contexto


@pytest.mark.parametrize("texto", NO_FAQ_A + NO_FAQ_B + NO_FAQ_C + NO_FAQ_D)
def test_producto_y_cortesia_no_se_responden_con_una_faq(servicio_faq, texto):
    d = _clasificar(servicio_faq, texto)
    assert d.ruta == "llm", f"{texto!r} fue a {d.ruta}"


def test_dudas_de_politicas_siguen_yendo_a_la_faq(servicio_faq):
    # la guardia de producto no debe robarle las preguntas de negocio
    for texto, esperada in [("¿cuánto cuesta el envío?", "FAQ-002"),
                            ("¿cuánto dura la garantía?", "FAQ-003"),
                            ("¿cuáles son los métodos de pago disponibles?", "FAQ-001")]:
        d = _clasificar(servicio_faq, texto)
        assert d.ruta == "faq" and d.faq.id == esperada


# ------------------------------------------------------- guardia de producto
def test_guardia_de_producto(servicio_faq):
    g = servicio_faq.guardia_producto
    assert g("hola") and g("gracias")
    assert g("hola, necesito ayuda")                  # saludo con petición vaga
    assert g("ficha técnica de la Neff")              # marca
    assert g("quiero el SN97E801CE")                  # modelo
    assert g("muéstrame los aires acondicionados A++")  # categoría + intención
    assert g("¿cuánto cuesta el envío?") is None
    assert g("¿cuánto dura la garantía?") is None
    assert g("hola, ¿cuál es el horario de atención y qué días atienden ustedes?") is None


# ------------------------------------------------------------ temas críticos
def test_tema_critico_cuenta_palabras_y_no_fragmentos():
    temas = ["pago", "paga", "envio", "volumen"]
    assert security.tema_critico("¿puedo pagar con tarjeta?", ["paga"])
    assert security.tema_critico("mi pago no aparece", temas)
    assert not security.tema_critico("¿el televisor tiene modo apagado?", temas)   # a-PAGO
    assert not security.tema_critico("la pantalla está apagada", ["paga"])          # a-PAGA-da


def test_la_lista_de_temas_criticos_no_incluye_palabras_de_ficha_tecnica():
    from ingesta.politicas import TEMAS_CRITICOS
    assert "volumen" not in TEMAS_CRITICOS and "tasa" not in TEMAS_CRITICOS


def test_un_producto_con_palabra_critica_no_se_escala_a_un_humano(servicio_faq):
    d = _clasificar(servicio_faq, "¿qué volumen tiene el frigorífico y hacen entrega en 24 horas?")
    assert d.ruta != "escalar"


def test_la_palabra_compra_como_sustantivo_no_manda_la_faq_al_modelo(servicio_faq):
    """'compra' (sustantivo) no es la orden de comprar: 'devolver mi compra' es una duda de política."""
    d = _clasificar(servicio_faq, "quiero devolver mi compra")
    assert d.ruta == "faq" and d.faq.id == "FAQ-004"


def test_las_ordenes_de_accion_siguen_yendo_al_modelo(servicio_faq):
    for texto in ("págala con tarjeta", "reserva 2 lavadoras", "cancela el pedido", "cómprala", "¿cómo va PED-1A2B3C4D?"):
        d = _clasificar(servicio_faq, texto)
        assert d.ruta == "llm", texto


# ----------------------------------------------- la FAQ cercana llega al modelo
def test_la_faq_parecida_viaja_al_modelo_como_contexto(servicio_con_modelo):
    from conftest import respuesta
    s = servicio_con_modelo
    s.router_falso.respuestas = [respuesta("ok")]
    r = s.responder("¿en qué plazo me regresan el pago de lo devuelto?", "alumno", "s-ctx")
    assert r.ruta != "faq"                                       # no la responde la FAQ directamente...
    sistema = s.router_falso.llamadas[-1]["mensajes"][0]["content"]
    assert "FAQ-005" in sistema and "5 días hábiles" in sistema         # ...pero el modelo recibe la FAQ verificada
    assert "VERIFICADAS" in sistema


def test_un_saludo_no_lleva_contexto_de_faq(servicio_con_modelo):
    from conftest import respuesta
    s = servicio_con_modelo
    s.router_falso.respuestas = [respuesta("¡hola!")]
    s.responder("hola, buenas tardes", "alumno", "s-ctx-hola")
    assert "VERIFICADAS" not in s.router_falso.llamadas[-1]["mensajes"][0]["content"]


def test_sin_faq_parecida_no_se_inyecta_ruido(servicio_con_modelo):
    from conftest import respuesta
    s = servicio_con_modelo
    s.router_falso.respuestas = [respuesta("ok")]
    s.responder("xyzzy qwerty plugh", "alumno", "s-ctx-ruido")
    assert "VERIFICADAS" not in s.router_falso.llamadas[-1]["mensajes"][0]["content"]


# ----------------- una FAQ "parecida" no debe contestar otra cosa (hallado con un modelo real)
def test_la_clase_de_centrifugado_no_se_contesta_con_la_faq_de_clase_energetica(servicio_faq):
    d = _clasificar(servicio_faq, "¿qué significa la clase de centrifugado?")
    assert d.ruta == "llm" and "centrifugado" in d.motivo
    assert d.faq_similar.id == "FAQ-009"                  # pero la FAQ sigue como contexto verificado


def test_la_pregunta_original_de_la_faq_sigue_respondiendose_directo(servicio_faq):
    for texto, esperada in [("¿qué significa la clase de eficiencia energética?", "FAQ-009"),
                            ("¿cuánto cuesta el envío?", "FAQ-002"),
                            ("¿cuándo llegará mi pedido?", "FAQ-013")]:
        d = _clasificar(servicio_faq, texto)
        assert d.ruta == "faq" and d.faq.id == esperada, texto


def test_terminos_de_conversacion_no_cuentan_como_tema_nuevo(servicio_faq):
    faq = next(f for f in servicio_faq.faq.faqs if f.id == "FAQ-006")
    assert servicio_faq.terminos_fuera_de_la_faq("necesito hablar con un asesor", faq) == []


# ----------------------------------- «mi pedido»: si ya tiene pedidos, lo consulta el modelo
def test_preguntar_por_mi_pedido_va_al_modelo_si_el_cliente_ya_tiene_uno(servicio_faq, entorno):
    import db
    db.reservar_pedido("cliente-con-pedido", "LAV-2903304", 1)
    pregunta = "¿en qué estado está mi pedido?"
    con = servicio_faq.clasificar(pregunta, "cliente-con-pedido")
    sin = servicio_faq.clasificar(pregunta, "cliente-nuevo")
    assert con.ruta == "llm" and "pedido propio" in con.motivo
    assert sin.ruta == "faq" and sin.faq.id == "FAQ-010"          # sin pedidos: la FAQ explica cómo


def test_una_duda_de_proceso_sobre_pedidos_sigue_siendo_de_la_faq(servicio_faq, entorno):
    import db
    db.reservar_pedido("cliente-con-pedido", "LAV-2903304", 1)
    d = servicio_faq.clasificar("¿cómo hago seguimiento de mi compra?", "cliente-con-pedido")
    assert d.ruta in ("faq", "llm") and "pedido propio" not in d.motivo


# --------------------------------------- un distrito en el mensaje = cotización, no FAQ
def test_nombrar_un_distrito_manda_la_consulta_al_modelo(servicio_faq):
    for texto in ("¿cuánto cuesta enviar una lavadora a San Borja?", "envío a Surco, tercer piso sin ascensor"):
        d = _clasificar(servicio_faq, texto)
        assert d.ruta == "llm", texto
    assert servicio_faq.guardia_producto("¿cuánto cuesta enviar a Miraflores?") is not None
    assert "distrito" in servicio_faq.guardia_producto("¿cuánto cuesta enviar a Miraflores?")


def test_la_pregunta_general_de_envio_sigue_siendo_una_faq(servicio_faq):
    d = _clasificar(servicio_faq, "¿cuánto cuesta el envío?")
    assert d.ruta == "faq" and d.faq.categoria == "envios"
