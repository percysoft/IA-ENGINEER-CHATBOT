"""Construye `data/catalogo.json` uniendo las fichas EPREL con el Excel de precios.

    python -m ingesta.construir_catalogo

Fuentes:
  - fichas/*.pdf                      -> especificaciones (extraer_fichas.py)
  - ingesta/Resumen_Productos.xlsx    -> marca, modelo y precio de 45 productos
  - ingesta/precios_complementarios.json -> precio de las 5 TVs que el Excel no trae
El stock es sintético y reproducible (semilla fija); se documenta en el propio archivo.
"""
from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

import openpyxl

from ingesta.extraer_fichas import extraer_todas

RAIZ = Path(__file__).resolve().parent.parent
EXCEL = RAIZ / "ingesta" / "Resumen_Productos.xlsx"
PRECIOS_EXTRA = RAIZ / "ingesta" / "precios_complementarios.json"
SALIDA = RAIZ / "data" / "catalogo.json"

MONEDA = "USD"
SEMILLA_STOCK = 2026
PRODUCTOS_SIN_STOCK = 2          # a propósito: sirven para probar el escenario de error

NOMBRE_CATEGORIA = {
    "lavadora": "Lavadora", "lavasecadora": "Lavasecadora", "lavavajillas": "Lavavajillas",
    "frigorifico": "Frigorífico", "aire_acondicionado": "Aire acondicionado",
    "calentador_agua": "Calentador de agua", "television": "Televisor", "tableta": "Tableta",
    "telefono": "Teléfono inteligente", "fuente_luminosa": "Bombilla",
}
PREFIJO = {
    "lavadora": "LAV", "lavasecadora": "LSC", "lavavajillas": "LVJ", "frigorifico": "FRI",
    "aire_acondicionado": "AIR", "calentador_agua": "CAL", "television": "TEL",
    "tableta": "TAB", "telefono": "TEF", "fuente_luminosa": "LUZ",
}
# Razón social del PDF/Excel -> nombre comercial corto, para que el bot hable natural.
MARCA_CORTA = {"Shenzhen Viwoods Technology & Design Co., Ltd.": "Viwoods"}


def nombre_producto(categoria: str, marca: str, modelo: str) -> str:
    """'Lavadora Candy BPI 49SBL10U-S'; no repite la marca si el modelo ya la trae."""
    if modelo.lower().startswith(marca.lower()):
        return f"{NOMBRE_CATEGORIA[categoria]} {modelo}"
    return f"{NOMBRE_CATEGORIA[categoria]} {marca} {modelo}"


ALIAS_CATEGORIA_EXCEL = {"Tableta": "tableta", "Teléfono inteligente": "telefono"}

# Clasificación para el envío (política de la tienda): es_pesado = True / False / None (pendiente).
#  · Siempre pesadas por categoría (el PDF las enumera): refrigeradoras, lavadoras y lavasecas
#    (también secadoras, congeladoras y cocinas de pie, que no están en este catálogo).
#  · El resto depende del peso embalado (>= 25 kg), dato que NO está en las fichas EPREL:
#      - tabletas, teléfonos y bombillas: ligeras con certeza (ninguna llega a 25 kg);
#      - televisores: ligeros por estimación (un 50" ronda los 10-15 kg), pendiente de confirmar;
#      - lavavajillas, aires acondicionados y calentadores: NULL, hasta que la tienda verifique el peso.
ES_PESADO_POR_CATEGORIA: dict[str, tuple[bool | None, str]] = {
    "lavadora": (True, "categoria_pesada"), "lavasecadora": (True, "categoria_pesada"),
    "frigorifico": (True, "categoria_pesada"),
    "tableta": (False, "peso_imposible"), "telefono": (False, "peso_imposible"),
    "fuente_luminosa": (False, "peso_imposible"),
    "television": (False, "estimado_equipo"),
    "lavavajillas": (None, "pendiente_de_verificar"), "aire_acondicionado": (None, "pendiente_de_verificar"),
    "calentador_agua": (None, "pendiente_de_verificar"),
}


def clasificar_envio(categoria: str) -> dict[str, Any]:
    pesado, origen = ES_PESADO_POR_CATEGORIA[categoria]
    return {"es_pesado": pesado, "es_pesado_origen": origen}


def leer_excel() -> dict[int, dict[str, Any]]:
    hoja = openpyxl.load_workbook(EXCEL, data_only=True)["Catalogo_EPREL"]
    filas = {}
    for codigo, producto, marca, modelo, precio in hoja.iter_rows(min_row=2, values_only=True):
        if codigo is None:
            continue
        filas[int(codigo)] = {"marca": str(marca).strip(), "modelo": str(modelo).strip(),
                              "precio": float(precio), "categoria_excel": producto}
    return filas


def _g(d: dict[str, Any], clave: str) -> Any:
    return d.get(clave)


def texto_specs(categoria: str, clase: str | None, d: dict[str, Any]) -> str:
    """Resumen legible de una línea (campo `specs`, lo que el bot lee primero)."""
    p: list[str] = []
    add = p.append
    if categoria == "lavadora":
        add(f"{_g(d,'capacidad_kg')} kg"); add(f"{_g(d,'centrifugado_rpm')} rpm")
        add(f"{_g(d,'consumo_kwh_ciclo')} kWh/ciclo"); add(f"{_g(d,'agua_l_ciclo')} L/ciclo")
    elif categoria == "lavasecadora":
        add(f"lava {_g(d,'capacidad_lavado_kg')} kg / seca {_g(d,'capacidad_secado_kg')} kg")
        add(f"{_g(d,'consumo_kwh_ciclo_lavado')} kWh por lavado")
    elif categoria == "lavavajillas":
        add(f"{_g(d,'cubiertos')} cubiertos"); add(f"{_g(d,'consumo_kwh_ciclo')} kWh/ciclo")
        add(f"{_g(d,'agua_l_ciclo')} L/ciclo"); add(f"{_g(d,'ruido_db')} dB")
    elif categoria == "frigorifico":
        add(f"{_g(d,'volumen_total_l')} L"); add(f"{_g(d,'consumo_kwh_anio')} kWh/año"); add(f"{_g(d,'ruido_db')} dB")
    elif categoria == "aire_acondicionado":
        if _g(d, "seer"):
            add(f"SEER {_g(d,'seer')}"); add(f"{_g(d,'consumo_kwh_anio_frio')} kWh/año en frío")
        add(f"refrigerante {_g(d,'refrigerante')}"); add(f"{_g(d,'ruido_interior_db')} dB interior")
    elif categoria == "calentador_agua":
        add(f"perfil de carga {_g(d,'perfil_carga')}"); add(f"eficiencia {_g(d,'eficiencia_pct')} %")
        add(f"{_g(d,'consumo_kwh_anio')} kWh/año")
        if _g(d, "consumo_combustible_gj"):
            add(f"{_g(d,'consumo_combustible_gj')} GJ/año de combustible (gas)")
    elif categoria == "television":
        add(f"{_g(d,'diagonal_pulgadas')} pulgadas"); add(_g(d, "resolucion")); add(_g(d, "tecnologia_panel"))
        add(f"{_g(d,'potencia_encendido_w')} W")
    elif categoria in ("tableta", "telefono"):
        add(_g(d, "sistema_operativo")); add(f"batería {_g(d,'bateria_mah')} mAh")
        add(f"autonomía {_g(d,'autonomia_h')} h"); add(_g(d, "proteccion_ip"))
        add(f"reparabilidad {_g(d,'clase_reparabilidad')}"); add(f"{_g(d,'anios_actualizaciones')} años de actualizaciones")
    elif categoria == "fuente_luminosa":
        add(_g(d, "tecnologia")); add(f"casquillo {_g(d,'casquillo')}"); add(f"{_g(d,'lumenes')} lm")
        add(f"{_g(d,'potencia_w')} W")
    if clase:
        p.insert(0, f"clase energética {clase}")
    return ", ".join(str(x) for x in p if x not in (None, "None", "None kg"))


def construir() -> dict[str, Any]:
    excel = leer_excel()
    extra = json.loads(PRECIOS_EXTRA.read_text(encoding="utf-8"))["precios"]
    fichas = extraer_todas()
    rng = random.Random(SEMILLA_STOCK)

    productos: list[dict[str, Any]] = []
    for f in fichas:
        codigo = f["codigo_eprel"]
        fila = excel.get(codigo)
        if fila:
            marca, modelo, precio, origen = fila["marca"], fila["modelo"], fila["precio"], "excel"
        else:
            marca, modelo = f.get("marca"), f.get("modelo")
            precio, origen = extra.get(str(codigo)), "estimado_equipo"
        categoria = f["categoria"]
        marca = MARCA_CORTA.get(marca, marca)
        productos.append({
            "codigo": f"{PREFIJO[categoria]}-{codigo}",
            "codigo_eprel": codigo,
            "nombre": nombre_producto(categoria, marca, modelo),
            "categoria": categoria,
            "marca": marca,
            "modelo": modelo,
            "precio": precio,
            "moneda": MONEDA,
            "precio_origen": origen,
            "stock": rng.randint(3, 30),
            "clase_energetica": f["clase_energetica"],
            "specs": texto_specs(categoria, f["clase_energetica"], f["specs_detalle"]),
            "specs_detalle": f["specs_detalle"],
            "garantia_proveedor_meses": f.get("garantia_proveedor_meses"),
            "ficha_pdf": f["ficha_pdf"],
            **clasificar_envio(categoria),
        })

    for p in rng.sample(productos, PRODUCTOS_SIN_STOCK):     # casos de "sin stock" para las pruebas
        p["stock"] = 0
    productos.sort(key=lambda p: (p["categoria"], p["codigo_eprel"]))

    return {
        "tienda": {
            "nombre": "ElectroHogar",
            "descripcion": "Tienda online de electrodomésticos y tecnología para el hogar, "
                           "con fichas técnicas oficiales de etiquetado energético de la UE (EPREL).",
            "moneda": MONEDA,
            "nota_datos": f"Precios: Excel del equipo y estimados (ver precio_origen). Stock sintético, semilla {SEMILLA_STOCK}.",
        },
        "productos": productos,
    }


if __name__ == "__main__":
    import sys

    sys.stdout.reconfigure(encoding="utf-8")
    catalogo = construir()
    SALIDA.write_text(json.dumps(catalogo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"OK: {len(catalogo['productos'])} productos -> {SALIDA.relative_to(RAIZ)}")
