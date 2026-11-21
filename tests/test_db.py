"""Pruebas de la base de datos: transacciones, mensajes y métricas."""
from __future__ import annotations

import pytest

import db


def test_inicializar_es_idempotente(entorno):
    antes = db.estadisticas()["productos"]
    db.inicializar()
    assert db.estadisticas()["productos"] == antes
    assert antes == 50


def test_reserva_atomica_no_vende_lo_que_no_hay(entorno):
    stock = db.obtener_producto("FRI-2914604")["stock"]
    pedidos = []
    for _ in range(stock):
        pedidos.append(db.reservar_pedido("alumno", "FRI-2914604", 1)["pedido_id"])
    with pytest.raises(db.ErrorPedido):
        db.reservar_pedido("alumno", "FRI-2914604", 1)
    assert db.obtener_producto("FRI-2914604")["stock"] == 0
    assert len(pedidos) == stock


def test_reserva_rechaza_cantidad_invalida(entorno):
    with pytest.raises(db.ErrorPedido):
        db.reservar_pedido("alumno", "LAV-2903304", 0)
    with pytest.raises(db.ErrorPedido):
        db.reservar_pedido("alumno", "NO-EXISTE", 1)


def test_pago_actualiza_el_estado_y_registra_el_pago(entorno):
    pedido = db.reservar_pedido("alumno", "LAV-2903304", 1)
    pago = db.registrar_pago("alumno", pedido["pedido_id"], "transferencia")
    assert pago["estado"] == "pagado"
    assert db.consultar_pedido(pedido["pedido_id"])["estado"] == "pagado"
    assert len(db.pagos_de(pedido["pedido_id"])) == 1
    assert db.ventas_de("alumno")[0]["pedido_id"] == pedido["pedido_id"]


def test_no_se_cobra_un_pedido_cancelado(entorno):
    pedido = db.reservar_pedido("alumno", "LAV-2903304", 1)
    db.cancelar_pedido(pedido["pedido_id"])
    with pytest.raises(db.ErrorPedido):
        db.registrar_pago("alumno", pedido["pedido_id"], "tarjeta")


def test_ventas_solo_cuenta_pagados(entorno):
    a = db.reservar_pedido("alumno", "LAV-2903304", 1)
    b = db.reservar_pedido("alumno", "LVJ-2650980", 1)
    db.registrar_pago("alumno", b["pedido_id"], "efectivo")
    ids = [v["pedido_id"] for v in db.ventas_de()]
    assert b["pedido_id"] in ids
    assert a["pedido_id"] not in ids


def test_guardar_turno_y_leer_historial(entorno):
    db.guardar_turno("t-1", "s-1", "alumno", "hola", "buenas", ruta="directa",
                     tokens=(10, 5), latencia_ms=120, herramientas=[{"nombre": "x"}])
    mensajes = db.mensajes_de("s-1")
    assert [m["rol"] for m in mensajes] == ["user", "assistant"]
    assert mensajes[1]["tokens_entrada"] == 10
    assert mensajes[1]["latencia_ms"] == 120
    assert mensajes[0]["contenido_redactado"] == "hola"


def test_metricas_por_ruta(entorno):
    db.guardar_turno("t-1", "s-1", "a", "hola", "buenas", ruta="faq", latencia_ms=100)
    db.guardar_turno("t-2", "s-1", "a", "hola", "buenas", ruta="faq", latencia_ms=300)
    db.guardar_turno("t-3", "s-1", "a", "hola", "buenas", ruta="accion", latencia_ms=200)
    metricas = db.metricas()
    assert metricas["turnos"] == 3
    rutas = {f["ruta"]: f["turnos"] for f in metricas["por_ruta"]}
    assert rutas["faq"] == 2
    assert metricas["latencia_p95"] >= metricas["latencia_p50"]


def test_borrar_sesion(entorno):
    db.guardar_turno("t-1", "s-9", "a", "hola", "buenas")
    assert db.borrar_sesion("s-9") == 2
    assert db.mensajes_de("s-9") == []


def test_busqueda_por_palabras(entorno):
    assert db.buscar_productos("lavadoras")[0]["categoria"] == "lavadora"
    assert db.buscar_productos("televisores")[0]["categoria"] == "television"
    assert db.buscar_productos("impresoras 3d") == []


def test_busqueda_con_sinonimos_y_sin_tildes(entorno):
    assert {p["categoria"] for p in db.buscar_productos("nevera", limite=10)} == {"frigorifico"}
    assert {p["categoria"] for p in db.buscar_productos("frigorífico", limite=10)} == {"frigorifico"}
    assert db.buscar_productos("celular", limite=10)[0]["categoria"] == "telefono"
    assert db.buscar_productos("aire acondicionado", limite=10)[0]["categoria"] == "aire_acondicionado"


def test_lavadora_no_trae_lavasecadoras(entorno):
    assert {p["categoria"] for p in db.buscar_productos("lavadoras", limite=20)} == {"lavadora"}


def test_filtro_de_precio_maximo(entorno):
    productos = db.buscar_productos("lavadoras", precio_max=400, limite=20)
    assert productos and all(p["precio"] <= 400 for p in productos)


def test_filtro_por_marca_y_clase(entorno):
    assert all(p["marca"] == "Siemens" for p in db.buscar_productos(marca="Siemens"))
    assert all(p["clase_energetica"] == "A" for p in db.buscar_productos(categoria="lavadora", clase_energetica="A"))


def test_categoria_con_alias(entorno):
    assert db.categoria_canonica("Aire acondicionado") == "aire_acondicionado"
    assert db.categoria_canonica("tv") == "television"
    assert db.categoria_canonica(None) is None


def test_solo_con_stock_excluye_agotados(entorno):
    todos = db.buscar_productos(limite=20)
    agotados = [p for p in db.buscar_productos(limite=20, solo_con_stock=False) if p["stock"] == 0]
    con_stock = db.buscar_productos(limite=20, solo_con_stock=True)
    assert all(p["stock"] > 0 for p in con_stock)
    assert len(con_stock) <= len(todos) - len(agotados) or not agotados


def test_ficha_completa_trae_las_especificaciones(entorno):
    p = db.obtener_producto("LAV-2903304", detalle=True)
    assert p["specs_detalle"]["capacidad_kg"] == 7 and p["marca"] == "SIGNATURE"
    assert "specs_detalle" not in db.obtener_producto("LAV-2903304")


def test_un_saludo_no_lista_el_catalogo(entorno):
    assert db.buscar_productos("hola, buenas tardes", exigir_consulta=True) == []


def test_una_base_con_el_catalogo_viejo_se_migra(tmp_path, monkeypatch):
    import sqlite3
    ruta = tmp_path / "vieja.db"
    con = sqlite3.connect(ruta)
    con.executescript("create table productos (codigo text primary key, nombre text not null, "
                      "categoria text not null, precio real not null, specs text not null, "
                      "stock integer not null);"
                      "insert into productos values ('LAPTOP001','Laptop','laptop',900,'x',5);")
    con.close()
    monkeypatch.setattr(db, "RUTA_DB", ruta)
    estado = db.inicializar()
    assert estado["productos"] == 50
    assert db.obtener_producto("LAPTOP001") is None
    assert db.obtener_producto("LAV-2903304")["marca"] == "SIGNATURE"


def test_un_numero_solo_coincide_como_numero_completo(entorno):
    texto = "lavadora signature 7 kg, 1400 rpm"
    assert db._coincide("1400", texto) is True
    assert db._coincide("400", texto) is False          # no es el número 400
    assert db._coincide("rpm", texto) is True            # las palabras sí coinciden por fragmento


def test_extraer_precio_maximo_del_texto():
    assert db.extraer_precio_max("lavadoras de menos de 400") == (400.0, "lavadoras de")
    assert db.extraer_precio_max("quiero una nevera")[0] is None
    assert db.extraer_precio_max("hasta $1,500 en aires")[0] == 1500.0


def test_una_base_anterior_a_la_politica_de_envio_se_migra_sin_perder_pedidos(tmp_path, monkeypatch):
    """Agregar es_pesado no debe borrar los pedidos de una base existente (solo rellena la clasificación)."""
    import sqlite3
    ruta = tmp_path / "anterior.db"
    monkeypatch.setattr(db, "RUTA_DB", ruta)
    db.inicializar()
    p = db.reservar_pedido("ana", "LAV-2903304", 1)
    con = sqlite3.connect(ruta)                    # simula la base anterior: sin columnas de envío
    con.executescript("alter table productos drop column es_pesado; alter table productos drop column es_pesado_origen; alter table productos drop column garantia_meses;")
    con.close()
    db.inicializar()
    assert db.consultar_pedido(p["pedido_id"])["estado"] == "reservado"          # el pedido sigue ahí
    assert db.obtener_producto("LAV-2903304")["es_pesado"] is True               # y ya está clasificado
    assert db.obtener_producto("LVJ-2650980")["es_pesado"] is None               # pendiente: NULL, no False
    assert db.obtener_producto("TEF-2912641")["es_pesado"] is False


def test_es_pesado_distingue_pesado_ligero_y_pendiente(entorno):
    assert db.obtener_producto("FRI-2906551")["es_pesado"] is True
    assert db.obtener_producto("LUZ-2770686")["es_pesado"] is False
    assert db.obtener_producto("AIR-2901151")["es_pesado"] is None


def test_la_ficha_trae_la_garantia_que_declara_el_proveedor(entorno):
    assert db.obtener_producto("LAV-2903304", detalle=True)["garantia_proveedor_meses"] == 24
    assert db.obtener_producto("LVJ-2650980", detalle=True)["garantia_proveedor_meses"] == 24
    assert db.obtener_producto("AIR-2901151", detalle=True)["garantia_proveedor_meses"] is None   # no figura en su ficha


def test_cada_producto_declara_su_moneda_para_no_confundirla_con_los_soles_del_envio(entorno):
    assert db.obtener_producto("LAV-2903304")["moneda"] == "USD"
    assert all(p["moneda"] == "USD" for p in db.buscar_productos(limite=20))
