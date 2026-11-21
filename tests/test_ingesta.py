"""Pruebas del pipeline de datos: PDFs EPREL -> catálogo (Rol 1)."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from ingesta.extraer_fichas import a_numero, categoria_de, extraer_ficha, normalizar
from ingesta.validar_catalogo import CATALOGO, RAIZ, validar

FICHAS = RAIZ / "fichas"


def ficha(codigo: int):
    ruta = next(FICHAS.glob(f"Fiche_{codigo}_*.pdf"))
    return extraer_ficha(ruta)


# ---------------------------------------------------------------- utilidades
def test_a_numero_formatos_espanoles():
    assert a_numero("1 400") == 1400
    assert a_numero("0,359") == 0.359
    assert a_numero("-") is None
    assert a_numero(None) is None


def test_normalizar_une_palabras_partidas():
    assert normalizar("Profun-\ndidad\n  55") == "Profundidad 55"


@pytest.mark.parametrize("archivo,esperada", [
    ("Fiche_1_ES_LavaSecadora1.pdf", "lavasecadora"),     # no debe confundirse con lavadora
    ("Fiche_1_ES_Lavadora1.pdf", "lavadora"),
    ("Fiche_1_ES_TelefonoInfeligente3.pdf", "telefono"),   # el archivo trae una errata
    ("Fiche_2831829_FuenteLuminosa1.pdf", "fuente_luminosa"),
])
def test_categoria_de_archivo(archivo, esperada):
    assert categoria_de(archivo) == esperada


# ------------------------------------- valores comprobados a mano contra el PDF
def test_lavadora_signature_coincide_con_la_ficha():
    d = ficha(2903304)["specs_detalle"]
    assert (d["capacidad_kg"], d["centrifugado_rpm"], d["consumo_kwh_ciclo"], d["agua_l_ciclo"]) == (7, 1400, 0.359, 45)


def test_lavavajillas_neff_coincide_con_la_ficha():
    f = ficha(2701612)
    assert f["clase_energetica"] == "A"
    assert f["specs_detalle"]["cubiertos"] == 14 and f["specs_detalle"]["ruido_db"] == 42


def test_aire_mitsubishi_coincide_con_la_ficha():
    f = ficha(2901151)
    assert f["clase_energetica"] == "A++"
    assert f["specs_detalle"]["seer"] == 6.3 and f["specs_detalle"]["gwp"] == 675


def test_frigorifico_altura_con_espacio_de_miles():
    assert ficha(2914604)["specs_detalle"]["alto_mm"] == 1785


def test_dimensiones_en_milimetros_se_pasan_a_cm():
    assert ficha(2857611)["specs_detalle"]["alto_cm"] == 84.5


def test_tv_trae_marca_y_modelo_del_pdf():
    f = ficha(2877370)
    assert (f["marca"], f["modelo"]) == ("Hisense", "50E72TUK")
    assert f["specs_detalle"]["diagonal_pulgadas"] == 50


def test_bombilla_con_varias_temperaturas_de_color():
    assert ficha(2862246)["specs_detalle"]["temperatura_color_k"] == [3000, 4000, 6000]


def test_calentador_de_gas_reporta_combustible():
    assert ficha(2902217)["specs_detalle"]["consumo_combustible_gj"] == 6


# ------------------------------------------------------------------ catálogo
@pytest.fixture(scope="module")
def catalogo():
    return json.loads(Path(CATALOGO).read_text(encoding="utf-8"))


def test_catalogo_real_es_valido(catalogo):
    errores, _ = validar(catalogo)
    assert errores == []


def test_catalogo_tiene_50_productos_y_10_categorias(catalogo):
    productos = catalogo["productos"]
    assert len(productos) == 50
    assert len({p["categoria"] for p in productos}) == 10


def test_hay_productos_sin_stock_para_probar_el_error(catalogo):
    assert any(p["stock"] == 0 for p in catalogo["productos"])


def test_el_validador_detecta_datos_rotos(catalogo):
    roto = copy.deepcopy(catalogo)
    roto["productos"][0]["precio"] = 0
    roto["productos"][1]["codigo"] = roto["productos"][2]["codigo"]
    roto["productos"][3]["ficha_pdf"] = "fichas/no_existe.pdf"
    errores, _ = validar(roto)
    texto = " ".join(errores)
    assert "precio inválido" in texto and "duplicado" in texto and "no existe" in texto


def test_la_garantia_se_extrae_de_los_cuatro_formatos_de_ficha():
    from ingesta.extraer_fichas import _garantia_meses
    assert _garantia_meses("garantía ofrecida por el proveedor: 24 meses") == 24          # lavadoras, lavavajillas
    assert _garantia_meses("garantía ofrecida por el fabricante: 24 meses") == 24         # frigoríficos
    assert _garantia_meses("garantía general ofrecida por el proveedor 2 Años") == 24     # televisores (años -> meses)
    assert _garantia_meses("garantía ofrecida por el proveedor [meses] 12") == 12         # teléfonos y tabletas
    assert _garantia_meses("sin ninguna mención") is None


def test_35_de_50_productos_declaran_garantia_y_los_de_aire_calentador_y_bombillas_no(catalogo):
    con = {p["categoria"] for p in catalogo["productos"] if p.get("garantia_proveedor_meses")}
    sin = {p["categoria"] for p in catalogo["productos"] if not p.get("garantia_proveedor_meses")}
    assert sum(bool(p.get("garantia_proveedor_meses")) for p in catalogo["productos"]) == 35
    assert sin == {"aire_acondicionado", "calentador_agua", "fuente_luminosa"} and not (con & sin)
