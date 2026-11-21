"""Cotización de envío: reglas y ejemplos de politicas_tienda_electrodomesticos_2.pdf (páginas 1 a 3)."""
from __future__ import annotations

import pytest

import envio

LAVADORA, FRIGORIFICO = "LAV-2903304", "FRI-2906551"           # pesadas por categoría
TELEFONO, BOMBILLA, TELEVISOR = "TEF-2912641", "LUZ-2770686", "TEL-2796034"   # ligeros
LAVAVAJILLAS = "LVJ-2650980"                                     # clasificación pendiente (NULL)


# ------------------------------------------------- los tres ejemplos resueltos del PDF
def test_ejemplo_1_lavadora_a_san_borja_con_ascensor(entorno):
    r = envio.cotizar("San Borja", [LAVADORA], niveles_por_escalera=0)
    assert r["estado"] == "cotizado" and r["total"] == 35           # S/ 15 de base + S/ 20 de manejo
    assert (r["base_distrito"], r["manejo"], r["escaleras"]) == (15, 20, 0)


def test_ejemplo_1_lavadora_a_san_borja_cuarto_piso_sin_ascensor(entorno):
    # del primer al cuarto piso son TRES niveles
    r = envio.cotizar("San Borja", [LAVADORA], niveles_por_escalera=3)
    assert r["total"] == 65 and r["escaleras"] == 30                # 15 + 20 + 3 × 10


def test_ejemplo_1_recibir_en_el_ingreso_cuesta_lo_mismo_que_con_ascensor(entorno):
    assert envio.cotizar("San Borja", [LAVADORA], niveles_por_escalera=0)["total"] == 35


def test_ejemplo_2_refrigeradora_y_lavadora_a_surco_tercer_piso(entorno):
    # tercer piso = DOS niveles; base 20 + manejo 2 × 20 + escaleras 2 niveles × 2 equipos × 10
    r = envio.cotizar("Surco", [LAVADORA, FRIGORIFICO], niveles_por_escalera=2)
    assert r["estado"] == "cotizado" and r["total"] == 100
    assert (r["base_distrito"], r["manejo"], r["escaleras"]) == (20, 40, 40)
    assert r["distrito"] == "Santiago de Surco"                      # «Surco» es alias


def test_ejemplo_3_producto_ligero_a_miraflores_sin_preguntar_por_el_edificio(entorno):
    # el PDF usa una licuadora; aquí un teléfono, también ligero: solo base distrital
    r = envio.cotizar("Miraflores", [TELEFONO])
    assert r["estado"] == "cotizado" and r["total"] == 15 and "pregunta" not in r


# ------------------------------------------------------------------- reglas
def test_los_ligeros_pagan_solo_la_base_aunque_sean_varios_y_el_piso_sea_alto(entorno):
    r = envio.cotizar("Miraflores", [{"codigo": TELEFONO, "cantidad": 3}, BOMBILLA, TELEVISOR], niveles_por_escalera=7)
    assert r["estado"] == "cotizado" and r["total"] == 15 and r["escaleras"] == 0


def test_cada_unidad_pesada_suma_manejo_y_escaleras(entorno):
    r = envio.cotizar("San Isidro", [{"codigo": LAVADORA, "cantidad": 2}], niveles_por_escalera=1)
    assert r["equipos_pesados"] == 2 and r["total"] == 10 + 2 * 20 + 1 * 10 * 2      # 90


def test_mezcla_de_pesados_y_ligeros_solo_cobra_manejo_por_los_pesados(entorno):
    r = envio.cotizar("Lince", [LAVADORA, TELEFONO, {"codigo": BOMBILLA, "cantidad": 4}], niveles_por_escalera=0)
    assert r["equipos_pesados"] == 1 and r["total"] == 15 + 20


def test_con_un_equipo_pesado_y_sin_dato_de_acceso_se_hace_la_pregunta_del_pdf(entorno):
    r = envio.cotizar("San Borja", [LAVADORA])
    assert r["estado"] == "falta_dato" and r["pregunta"] == "¿Cuántos pisos hay que subir por escalera con el equipo?"
    assert "total" not in r                                          # no se inventa un precio


def test_desde_cuatro_niveles_se_evalua_el_caso_y_no_se_da_precio(entorno):
    assert envio.cotizar("Miraflores", [LAVADORA], niveles_por_escalera=3)["estado"] == "cotizado"
    r = envio.cotizar("Miraflores", [LAVADORA], niveles_por_escalera=4)
    assert r["estado"] == "requiere_cotizacion_previa" and "total" not in r


def test_si_el_equipo_no_pasa_por_el_acceso_se_evalua_el_caso(entorno):
    r = envio.cotizar("Miraflores", [LAVADORA], niveles_por_escalera=0, no_pasa_por_el_acceso=True)
    assert r["estado"] == "requiere_cotizacion_previa"


def test_una_clasificacion_pendiente_no_se_adivina(entorno):
    r = envio.cotizar("Miraflores", [LAVAVAJILLAS], niveles_por_escalera=0)
    assert r["estado"] == "pendiente_clasificacion"
    assert r["productos_pendientes"][0]["codigo"] == LAVAVAJILLAS and "total" not in r


def test_un_producto_pendiente_bloquea_la_cotizacion_aunque_haya_otros_ligeros(entorno):
    assert envio.cotizar("Miraflores", [TELEFONO, LAVAVAJILLAS])["estado"] == "pendiente_clasificacion"


# ---------------------------------------------------------------- distritos
def test_los_43_distritos_y_sus_7_tarifas():
    t = envio.tarifas()
    distritos = [d for tr in t["tramos"] for d in tr["distritos"]]
    assert len(distritos) == 43 == len(set(distritos))
    assert sorted(tr["base"] for tr in t["tramos"]) == [10, 15, 20, 25, 30, 40, 55]


@pytest.mark.parametrize("texto,canonico,base", [
    ("San Isidro", "San Isidro", 10), ("miraflores", "Miraflores", 15), ("Surco", "Santiago de Surco", 20),
    ("SJL", "San Juan de Lurigancho", 30), ("Chosica", "Lurigancho (Chosica)", 40), ("Rímac", "Rímac", 25),
    ("rimac", "Rímac", 25), ("Cercado de Lima", "Lima (Cercado de Lima)", 20), ("Pucusana", "Pucusana", 55),
    ("magdalena", "Magdalena del Mar", 15), ("VES", "Villa El Salvador", 30),
])
def test_busqueda_de_distritos_con_alias_y_sin_tildes(texto, canonico, base):
    assert envio.buscar_distrito(texto) == (canonico, base)


def test_fuera_de_cobertura_se_dice_con_claridad(entorno):
    for lugar in ("Callao", "Arequipa", "Huancayo"):
        r = envio.cotizar(lugar, [LAVADORA], 0)
        assert r["estado"] == "error" and r["motivo"] == "distrito_sin_cobertura" and "Callao" in r["mensaje"]


def test_se_detecta_un_distrito_dentro_de_una_frase():
    assert envio.menciona_distrito("¿cuánto cuesta enviar una lavadora a San Borja?")
    assert envio.menciona_distrito("vivo en surco, en un cuarto piso")
    assert not envio.menciona_distrito("¿cuánto cuesta el envío?")
    assert not envio.menciona_distrito("compara las lavadoras Candy y Kenwood")


def test_errores_de_entrada(entorno):
    assert envio.cotizar("Miraflores", [])["motivo"] == "sin_productos"
    assert envio.cotizar("Miraflores", ["NOEXISTE"])["motivo"] == "producto_inexistente"
    assert envio.cotizar("Miraflores", [LAVADORA], niveles_por_escalera=-1)["motivo"] == "niveles_invalidos"


def test_la_explicacion_detalla_el_calculo(entorno):
    r = envio.cotizar("San Borja", [LAVADORA], niveles_por_escalera=3)
    assert "S/ 15" in r["explicacion"] and "S/ 20" in r["explicacion"] and "S/ 30" in r["explicacion"]
    assert r["explicacion"].endswith("= S/ 65.") and r["plazo_entrega"] == "2 a 4 días hábiles"
