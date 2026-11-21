"""Pruebas del comparador y el recomendador (Fase 2). Los valores salen de las fichas EPREL."""
from __future__ import annotations

import comparador


# ------------------------------------------------------------------ comparar
def test_compara_dos_frigorificos_y_dice_cual_es_mejor(entorno):
    r = comparador.comparar(["FRI-2896682", "FRI-2906551"])
    assert r["categoria"] == "frigorifico"
    assert len(r["productos"]) == 2
    # HYUNDAI 131 kWh/año vs KOMFOTTEU 80 kWh/año; HYUNDAI 39 dB vs 41 dB; 88 L vs 46 L
    assert "FRI-2906551" in r["mejor_en"]["consumo anual"]
    assert "FRI-2896682" in r["mejor_en"]["ruido"]
    assert "FRI-2896682" in r["mejor_en"]["volumen"]
    assert "FRI-2906551" in r["mas_barato"]


def test_empate_cuando_los_modelos_son_iguales(entorno):
    r = comparador.comparar(["LVJ-2650980", "LVJ-2650985"])   # los dos Siemens declaran lo mismo
    assert r["mejor_en"]["consumo por ciclo"] == "empate"
    assert r["mejor_clase_energetica"] == "empate"


def test_no_compara_categorias_distintas(entorno):
    r = comparador.comparar(["LAV-2903304", "FRI-2906551"])
    assert "misma categoría" in r["error"]


def test_comparar_valida_la_cantidad_y_los_codigos(entorno):
    assert "al menos dos" in comparador.comparar(["LAV-2903304"])["error"]
    assert "al menos dos" in comparador.comparar([])["error"]
    assert "NOEXISTE" in comparador.comparar(["LAV-2903304", "NOEXISTE"])["error"]
    cinco = [f"LAV-{c}" for c in (2903304, 2900931, 2857611, 2906771, 2906778)]
    assert "hasta 4" in comparador.comparar(cinco)["error"]


def test_comparar_ignora_codigos_repetidos(entorno):
    assert "al menos dos" in comparador.comparar(["LAV-2903304", "LAV-2903304"])["error"]


def test_comparar_avisa_cuando_a_la_ficha_le_falta_un_dato(entorno):
    # el aire portátil LIFEZEAL no declara SEER ni consumo anual
    r = comparador.comparar(["AIR-2906470", "AIR-2906462"])
    assert "AIR-2906470" in r["sin_dato_en_la_ficha"]["eficiencia estacional (SEER)"]


def test_texto_de_comparacion_es_legible(entorno):
    texto = comparador.texto_comparacion(comparador.comparar(["FRI-2896682", "FRI-2906551"]))
    assert "Comparación" in texto and "FRI-2906551" in texto and "Más barato" in texto


# ----------------------------------------------------------------- recomendar
def test_recomienda_el_frigorifico_que_menos_consume(entorno):
    r = comparador.recomendar("frigorifico", "consumo")
    assert r["ranking"][0]["valor"] == "80 kWh/año"
    assert r["ranking"][0]["codigo"] in {"FRI-2906551", "FRI-2906554"}


def test_el_consumo_avisa_que_es_absoluto(entorno):
    assert "más pequeños gastan menos" in comparador.recomendar("frigorifico", "consumo")["nota"]


def test_el_calentador_de_gas_no_gana_por_su_consumo_electrico(entorno):
    # el ZD13 declara 11 kWh de electricidad pero 6 GJ de gas (~1.667 kWh): no es el más barato de usar
    r = comparador.recomendar("calentador_agua", "consumo", limite=10)
    codigos = [p["codigo"] for p in r["ranking"]]
    assert codigos[0] == "CAL-2699250"
    assert codigos.index("CAL-2902217") > 0


def test_recomendar_respeta_el_presupuesto(entorno):
    r = comparador.recomendar("frigorifico", "consumo", precio_max=150)
    assert r["ranking"] and all(p["precio"] <= 150 for p in r["ranking"])


def test_recomendar_por_precio(entorno):
    r = comparador.recomendar("television", "precio")
    assert r["ranking"][0]["precio"] == 119.0


def test_recomendar_por_clase_energetica(entorno):
    r = comparador.recomendar("aire acondicionado", "eficiencia")
    assert r["criterio"] == "clase energética"
    assert r["ranking"][0]["clase_energetica"] == "A++"


def test_los_aires_sin_dato_se_reportan_no_se_inventan(entorno):
    r = comparador.recomendar("aire_acondicionado", "consumo", limite=10)
    assert r["sin_dato_en_la_ficha"] == ["AIR-2906470"]
    assert "AIR-2906470" not in [p["codigo"] for p in r["ranking"]]


def test_criterio_y_categoria_con_sinonimos(entorno):
    assert comparador.recomendar("nevera", "silenciosa")["categoria"] == "frigorifico"
    assert comparador.recomendar("tv", "barato")["criterio"] == "precio"
    assert comparador.criterio_canonico("Más eficiente") == "clase"


def test_criterio_que_no_aplica_a_la_categoria(entorno):
    r = comparador.recomendar("lavadora", "autonomia")
    assert "error" in r and "consumo" in r["error"]


def test_categoria_desconocida(entorno):
    assert "desconocida" in comparador.recomendar("impresora", "consumo")["error"]


def test_sin_resultados_con_filtros_imposibles(entorno):
    r = comparador.recomendar("frigorifico", "consumo", precio_max=10)
    assert r["ranking"] == [] and "No hay productos" in r["nota"]
