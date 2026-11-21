"""Pruebas del turno completo con un modelo simulado (sin red)."""
from __future__ import annotations

import json

import db
import logs
from conftest import llamada, respuesta


def test_turno_con_reserva_y_cobro(servicio_con_modelo, entorno):
    s = servicio_con_modelo
    s.router_falso.respuestas = [
        respuesta(tool_calls=[llamada("buscar_productos", consulta="lavadora"),
                              llamada("reservar_pedido", codigo="LAV-2903304", cantidad=2)]),
        respuesta("Reservado con id de prueba."),
    ]
    r = s.responder("quiero 2 lavadoras SIGNATURE", "alumno-1", "s-turno")

    assert r.ruta == "accion"
    assert r.modo == "real"
    assert len(r.pedidos) == 1
    pedido = db.consultar_pedido(r.pedidos[0])
    assert pedido["estado"] == "reservado"
    assert pedido["cantidad"] == 2

    # el turno quedó guardado con su ruta y sus tokens
    mensajes = db.mensajes_de("s-turno")
    assert mensajes[-1]["ruta"] == "accion"
    assert mensajes[-1]["tokens_entrada"] == 200
    assert mensajes[-1]["latencia_ms"] >= 0

    # y el log cuenta la historia del turno
    eventos = [e["evento"] for e in logs.leer(limite=20, turno=r.turno_id)]
    for esperado in ("turno.inicio", "clasificacion", "herramienta.ejecutada",
                     "pedido.creado", "llm.llamada", "turno.fin"):
        assert esperado in eventos


def test_turno_con_rag(servicio_con_modelo):
    s = servicio_con_modelo
    s.router_falso.respuestas = [
        respuesta(tool_calls=[llamada("buscar_politica", pregunta="monitor externo")]),
        respuesta("Conecta el cable VGA o HDMI y presiona fn+f2."),
    ]
    # pregunta de manual: no está en el banco de FAQs, así que va al modelo
    r = s.responder("¿cómo conecto un monitor externo al portátil?", "alumno-1", "s-rag")

    assert r.ruta == "rag"
    assert r.documentos
    assert "buscar_politica" in r.fuente
    eventos = [e["evento"] for e in logs.leer(limite=20, turno=r.turno_id)]
    assert "rag.recuperado" in eventos


def test_sin_modelo_cae_a_demo(servicio):
    r = servicio.responder("¿tienen lavadoras disponibles?", "alumno-1", "s-demo")
    assert r.ruta == "demo"
    assert r.modo == "demo"
    assert r.aviso
    assert r.fuente == "modo demo · catálogo"
    assert "lavadora" in r.respuesta.lower()


def test_el_turno_incluye_el_historial(servicio_con_modelo, entorno):
    s = servicio_con_modelo
    db.guardar_turno("t-0", "s-hist", "alumno", "hola", "buenas tardes")
    s.router_falso.respuestas = [respuesta("claro")]
    s.responder("¿y los envíos?", "alumno", "s-hist")
    mensajes = s.router_falso.llamadas[-1]["mensajes"]
    assert mensajes[0]["role"] == "system"
    assert any(m["role"] == "user" and m["content"] == "hola" for m in mensajes)
    assert mensajes[-1]["content"] == "¿y los envíos?"


def test_las_herramientas_se_ofrecen_al_modelo(servicio_con_modelo):
    """En una pregunta normal el modelo ve las doce herramientas."""
    s = servicio_con_modelo
    s.router_falso.respuestas = [respuesta("ok")]
    s.responder("¿tienen lavadoras?", "alumno", "s-tools")
    herramientas = s.router_falso.llamadas[-1]["tools"]
    assert len(herramientas) == 12
    assert {h["name"] for h in herramientas} >= {"reservar_pedido", "cobrar_pedido",
                                                 "buscar_politica"}


def test_una_herramienta_repetida_se_reutiliza(servicio_con_modelo):
    """consultar_stock es idempotente: dos llamadas iguales = un solo acceso."""
    s = servicio_con_modelo
    s.router_falso.respuestas = [
        respuesta(tool_calls=[llamada("consultar_stock", codigo="LAV-2903304"),
                              llamada("consultar_stock", codigo="LAV-2903304")]),
        respuesta("listo"),
    ]
    r = s.responder("¿cuántas lavadoras hay?", "alumno", "s-cache")
    assert len([h for h in r.herramientas if h["nombre"] == "consultar_stock"]) == 1


def test_mensaje_vacio_o_largo_se_rechaza(servicio):
    import pytest

    with pytest.raises(ValueError):
        servicio.responder("   ", "alumno", "s-x")
    with pytest.raises(ValueError):
        servicio.responder("x" * 3000, "alumno", "s-x")


def test_la_respuesta_se_valida_antes_de_entregarla(servicio_con_modelo):
    """Si el modelo suelta una palabra reservada, no llega al cliente."""
    s = servicio_con_modelo
    s.router_falso.respuestas = [respuesta("te vendo pastillas de la competencia")]
    r = s.responder("recomiéndame algo", "alumno", "s-salida")
    assert "pastillas" not in r.respuesta.lower()
    eventos = [e["evento"] for e in logs.leer(limite=20, turno=r.turno_id)]
    assert "salida.bloqueada" in eventos


def test_el_log_es_jsonl(entorno):
    archivo = entorno["tmp"] / "eventos.jsonl"
    logs.info("prueba.jsonl", "t-x", campo=1)
    linea = archivo.read_text(encoding="utf-8").strip().splitlines()[-1]
    registro = json.loads(linea)
    assert registro["evento"] == "prueba.jsonl"
    assert registro["campo"] == 1
    assert "ts" in registro


def test_el_log_no_guarda_la_clave_del_endpoint(entorno, monkeypatch):
    import config

    monkeypatch.setenv("LLM_API_KEY", "clave-secreta-123")
    logs.info("prueba.clave", "t-x", estado="ok")
    texto = (entorno["tmp"] / "eventos.jsonl").read_text(encoding="utf-8")
    assert "clave-secreta-123" not in texto


def test_demo_entiende_el_precio_maximo(servicio):
    r = servicio.responder("lavadoras de menos de 200", "alumno-1", "s-demo-precio")
    assert r.fuente == "modo demo · catálogo"
    assert "KOMFOTTEU" in r.respuesta and "SIGNATURE" not in r.respuesta


def test_pregunta_fuera_de_alcance_no_llega_al_modelo(servicio_con_modelo):
    s = servicio_con_modelo
    r = s.responder("¿quién ganó el mundial de fútbol?", "alumno-1", "s-ajeno")
    assert r.ruta == "filtro" and r.fuente == "fuera de alcance"
    assert "ElectroHogar" in r.respuesta
    assert s.router_falso.llamadas == []          # ni siquiera se consultó al modelo


def test_demo_compara_dos_modelos(servicio):
    r = servicio.responder("compara el frigorífico HYUNDAI con el KOMFOTTEU OY00075MN-FQFR",
                           "alumno-1", "s-demo-comp")
    assert r.fuente == "modo demo · comparador"
    assert "Comparación" in r.respuesta and "HYUNDAI" in r.respuesta


def test_demo_recomienda_el_que_menos_consume(servicio):
    r = servicio.responder("¿cuál es el frigorífico que menos consume?", "alumno-1", "s-demo-rec")
    assert r.fuente == "modo demo · comparador"
    assert "80 kWh/año" in r.respuesta and "más pequeños gastan menos" in r.respuesta


def test_demo_recomienda_por_bateria_en_telefonos_y_tabletas(servicio):
    r = servicio.responder("¿qué tableta tiene mejor batería?", "alumno-1", "s-demo-bat")
    assert r.fuente == "modo demo · comparador"
    assert "autonomía" in r.respuesta and "error" not in r.respuesta.lower()


def test_demo_no_muestra_un_error_si_el_criterio_no_aplica(servicio):
    r = servicio.responder("¿cuál es la mejor lavadora para autonomía?", "alumno-1", "s-demo-crit")
    assert "Para lavadora puedo recomendar por" not in r.respuesta      # cae al catálogo, no al error


def test_demo_saluda_en_lugar_de_mostrar_una_faq_al_azar(servicio):
    for saludo in ("hola", "hola, necesito ayuda", "buenas tardes"):
        r = servicio.responder(saludo, "alumno-1", "s-demo-hola")
        assert r.fuente == "modo demo · saludo" and "ElectroBot" in r.respuesta


def test_demo_cotiza_el_envio_con_el_ejemplo_del_pdf(servicio):
    r = servicio.responder("¿cuánto cuesta enviar una lavadora Signature a San Borja, cuarto piso sin ascensor?",
                           "alumno-1", "s-demo-envio")
    assert r.fuente == "modo demo · comparador" and "S/ 65" in r.respuesta


def test_demo_con_ascensor_cotiza_s_35_y_sin_dato_pregunta_por_los_pisos(servicio):
    con = servicio.responder("lavadora Signature a San Borja con ascensor", "alumno-1", "s-demo-envio-2")
    assert "S/ 35" in con.respuesta
    sin = servicio.responder("lavadora Signature a San Borja", "alumno-1", "s-demo-envio-3")
    assert "¿Cuántos pisos hay que subir por escalera con el equipo?" in sin.respuesta


# ------------- cadenas largas de herramientas (hallado con un modelo real al cotizar un envío)
def test_si_se_agotan_las_rondas_se_pide_la_respuesta_final_con_una_instruccion_explicita(servicio_con_modelo, monkeypatch):
    import config
    monkeypatch.setattr(config, "MAX_VUELTAS", 2)
    s = servicio_con_modelo
    s.router_falso.respuestas = [
        respuesta(tool_calls=[llamada("buscar_productos", consulta="lavadora Signature")]),
        respuesta(tool_calls=[llamada("cotizar_envio", distrito="San Borja", productos=["LAV-2903304"], niveles_por_escalera=0)]),
        respuesta("El envío a San Borja cuesta S/ 35."),                  # llamada final, sin herramientas
    ]
    r = s.responder("¿cuánto cuesta enviar una lavadora Signature a San Borja con ascensor?", "alumno", "s-rondas")
    assert r.respuesta == "El envío a San Borja cuesta S/ 35."
    final = s.router_falso.llamadas[-1]
    assert not final["tools"]                                              # sin herramientas
    assert final["mensajes"][-1]["role"] == "user" and "responde ahora" in final["mensajes"][-1]["content"].lower()
    assert [h["nombre"] for h in r.herramientas] == ["buscar_productos", "cotizar_envio"]


def test_el_limite_de_rondas_por_defecto_alcanza_para_buscar_cotizar_y_responder():
    import config
    assert config.MAX_VUELTAS >= 4          # un error de código + buscar + cotizar + responder
