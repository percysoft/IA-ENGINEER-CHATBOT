"""Pruebas de las herramientas (function calling) contra la base de datos."""
from __future__ import annotations

import db
import tools


def test_buscar_productos_encuentra_plurales(servicio):
    resultado = servicio.herramientas.ejecutar("buscar_productos",
                                               {"consulta": "lavadoras disponibles"}, "alumno")
    assert resultado["encontrados"] >= 1
    assert all(p["categoria"] == "lavadora" for p in resultado["productos"])


def test_buscar_productos_acepta_filtros(servicio):
    r = servicio.herramientas.ejecutar(
        "buscar_productos", {"categoria": "frigorifico", "precio_max": 200, "limite": 10}, "alumno")
    assert r["encontrados"] >= 1
    assert all(p["categoria"] == "frigorifico" and p["precio"] <= 200 for p in r["productos"])


def test_ficha_producto_devuelve_las_especificaciones(servicio):
    r = servicio.herramientas.ejecutar("ficha_producto", {"codigo": "LAV-2903304"}, "alumno")
    assert r["specs_detalle"]["centrifugado_rpm"] == 1400
    assert "error" in servicio.herramientas.ejecutar("ficha_producto", {"codigo": "NOEXISTE"}, "alumno")


def test_consultar_stock_devuelve_unidades(servicio):
    resultado = servicio.herramientas.ejecutar("consultar_stock", {"codigo": "LAV-2903304"}, "alumno")
    assert resultado["codigo"] == "LAV-2903304"
    assert resultado["stock"] > 0
    assert resultado["precio"] > 0


def test_consultar_stock_de_codigo_inexistente(servicio):
    resultado = servicio.herramientas.ejecutar("consultar_stock", {"codigo": "NO-EXISTE"}, "alumno")
    assert "error" in resultado


def test_reservar_descuenta_stock(servicio, entorno):
    antes = db.obtener_producto("LAV-2903304")["stock"]
    resultado = servicio.herramientas.ejecutar(
        "reservar_pedido", {"codigo": "LAV-2903304", "cantidad": 2}, "alumno")
    assert resultado["pedido_id"].startswith("PED-")
    assert resultado["estado"] == "reservado"
    assert db.obtener_producto("LAV-2903304")["stock"] == antes - 2


def test_reservar_mas_de_lo_que_hay_falla(servicio):
    resultado = servicio.herramientas.ejecutar(
        "reservar_pedido", {"codigo": "LAV-2903304", "cantidad": 5000}, "alumno")
    assert "error" in resultado
    assert "quedan" in resultado["error"].lower()


def test_cobrar_marca_el_pedido_pagado(servicio, entorno):
    pedido = servicio.herramientas.ejecutar(
        "reservar_pedido", {"codigo": "LAV-2903304", "cantidad": 1}, "alumno")["pedido_id"]
    pago = servicio.herramientas.ejecutar(
        "cobrar_pedido", {"pedido_id": pedido, "metodo": "tarjeta"}, "alumno")
    assert pago["estado"] == "pagado"
    assert pago["pago_id"].startswith("PAG-")
    assert db.consultar_pedido(pedido)["estado"] == "pagado"


def test_no_se_cobra_dos_veces(servicio):
    pedido = servicio.herramientas.ejecutar(
        "reservar_pedido", {"codigo": "LAV-2903304", "cantidad": 1}, "alumno")["pedido_id"]
    servicio.herramientas.ejecutar("cobrar_pedido", {"pedido_id": pedido, "metodo": "tarjeta"},
                                   "alumno")
    segundo = servicio.herramientas.ejecutar(
        "cobrar_pedido", {"pedido_id": pedido, "metodo": "tarjeta"}, "alumno")
    assert "error" in segundo
    assert "pagado" in segundo["error"]


def test_no_se_cobra_el_pedido_de_otro(servicio):
    pedido = servicio.herramientas.ejecutar(
        "reservar_pedido", {"codigo": "LVJ-2650980", "cantidad": 1}, "dueno")["pedido_id"]
    resultado = servicio.herramientas.ejecutar(
        "cobrar_pedido", {"pedido_id": pedido, "metodo": "tarjeta"}, "intruso")
    assert "error" in resultado
    assert "otro cliente" in resultado["error"]


def test_metodo_de_pago_invalido(servicio):
    pedido = servicio.herramientas.ejecutar(
        "reservar_pedido", {"codigo": "LVJ-2650980", "cantidad": 1}, "alumno")["pedido_id"]
    resultado = servicio.herramientas.ejecutar(
        "cobrar_pedido", {"pedido_id": pedido, "metodo": "bitcoin"}, "alumno")
    assert "error" in resultado


def test_cancelar_devuelve_el_stock(servicio):
    antes = db.obtener_producto("FRI-2906551")["stock"]
    pedido = servicio.herramientas.ejecutar(
        "reservar_pedido", {"codigo": "FRI-2906551", "cantidad": 3}, "alumno")["pedido_id"]
    servicio.herramientas.ejecutar("cancelar_pedido", {"pedido_id": pedido}, "alumno")
    assert db.obtener_producto("FRI-2906551")["stock"] == antes
    assert db.consultar_pedido(pedido)["estado"] == "cancelado"


def test_buscar_politica_usa_el_rag(servicio):
    resultado = servicio.herramientas.ejecutar("buscar_politica", {"pregunta": "garantía"},
                                               "alumno")
    assert resultado["hallazgos"]
    assert resultado["hallazgos"][0]["score"] > 0


def test_herramienta_desconocida_no_rompe(servicio):
    resultado = servicio.herramientas.ejecutar("borrar_todo", {}, "alumno")
    assert "error" in resultado


def test_los_esquemas_declaran_las_doce_herramientas():
    nombres = {e["name"] for e in tools.esquemas()}
    assert nombres == {"buscar_productos", "ficha_producto", "comparar_productos", "recomendar_productos", "cotizar_envio", "mis_pedidos", "consultar_stock", "reservar_pedido",
                       "consultar_pedido", "cancelar_pedido", "cobrar_pedido",
                       "buscar_politica"}


def test_comparar_productos_como_herramienta(servicio):
    r = servicio.herramientas.ejecutar(
        "comparar_productos", {"codigos": ["FRI-2896682", "FRI-2906551"]}, "alumno")
    assert r["categoria"] == "frigorifico" and "mejor_en" in r
    assert "error" in servicio.herramientas.ejecutar("comparar_productos", {"codigos": ["x"]}, "alumno")


def test_recomendar_productos_como_herramienta(servicio):
    r = servicio.herramientas.ejecutar(
        "recomendar_productos", {"categoria": "lavavajillas", "criterio": "ruido", "limite": 2}, "alumno")
    assert len(r["ranking"]) == 2 and r["metrica"] == "ruido"


def test_mis_pedidos_lista_solo_los_del_cliente_de_la_sesion(servicio):
    servicio.herramientas.ejecutar("reservar_pedido", {"codigo": "LAV-2903304", "cantidad": 1}, "ana")
    servicio.herramientas.ejecutar("reservar_pedido", {"codigo": "FRI-2906551", "cantidad": 2}, "ana")
    servicio.herramientas.ejecutar("reservar_pedido", {"codigo": "LAV-2903304", "cantidad": 1}, "beto")
    r = servicio.herramientas.ejecutar("mis_pedidos", {}, "ana")
    assert r["total"] == 2 and {p["usuario_id"] for p in r["pedidos"]} == {"ana"}
    assert r["pendiente_de_pago"] == 349 + 2 * 139


def test_mis_pedidos_distingue_pagados_y_avisa_si_no_hay(servicio):
    p = servicio.herramientas.ejecutar("reservar_pedido", {"codigo": "LAV-2903304", "cantidad": 1}, "ana")
    servicio.herramientas.ejecutar("cobrar_pedido", {"pedido_id": p["pedido_id"], "metodo": "tarjeta"}, "ana")
    r = servicio.herramientas.ejecutar("mis_pedidos", {}, "ana")
    assert r["pagado"] == 349 and r["pendiente_de_pago"] == 0 and r["pedidos"][0]["estado"] == "pagado"
    assert "aviso" in servicio.herramientas.ejecutar("mis_pedidos", {}, "nadie")


def test_cotizar_envio_como_herramienta(servicio):
    r = servicio.herramientas.ejecutar("cotizar_envio", {
        "distrito": "San Borja", "productos": [{"codigo": "LAV-2903304", "cantidad": 1}],
        "niveles_por_escalera": 3}, "alumno")
    assert r["estado"] == "cotizado" and r["total"] == 65


def test_cotizar_envio_pide_el_dato_que_falta_en_lugar_de_inventarlo(servicio):
    r = servicio.herramientas.ejecutar("cotizar_envio", {"distrito": "Surco", "productos": [{"codigo": "FRI-2906551"}]}, "alumno")
    assert r["estado"] == "falta_dato" and "escalera" in r["pregunta"]


def test_cotizar_envio_con_argumentos_incompletos_no_rompe(servicio):
    assert servicio.herramientas.ejecutar("cotizar_envio", {}, "alumno")["estado"] == "error"
