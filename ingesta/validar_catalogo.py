"""Valida `data/catalogo.json`. Sale con código 1 si hay errores.

    python -m ingesta.validar_catalogo

Errores (rompen): estructura, duplicados, precio o stock inválidos, ficha PDF inexistente,
campos obligatorios vacíos. Avisos (no rompen): datos raros que vienen así en la ficha.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parent.parent
CATALOGO = RAIZ / "data" / "catalogo.json"

CAMPOS_PRODUCTO = ("codigo", "codigo_eprel", "nombre", "categoria", "marca", "modelo", "precio",
                   "moneda", "precio_origen", "stock", "specs", "specs_detalle", "ficha_pdf")
CLASES_VALIDAS = {"A", "B", "C", "D", "E", "F", "G", "A+", "A++", "A+++"}

# campos que TODA ficha de esa categoría debe traer
OBLIGATORIOS = {
    "lavadora": ("capacidad_kg", "centrifugado_rpm", "consumo_kwh_ciclo", "agua_l_ciclo"),
    "lavasecadora": ("capacidad_lavado_kg", "capacidad_secado_kg", "consumo_kwh_ciclo_lavado"),
    "lavavajillas": ("cubiertos", "consumo_kwh_ciclo", "agua_l_ciclo", "ruido_db"),
    "frigorifico": ("volumen_total_l", "consumo_kwh_anio", "ruido_db"),
    "aire_acondicionado": ("refrigerante", "ruido_interior_db"),
    "calentador_agua": ("perfil_carga", "eficiencia_pct", "consumo_kwh_anio"),
    "television": ("diagonal_pulgadas", "resolucion", "potencia_encendido_w"),
    "tableta": ("autonomia_h", "bateria_mah", "clase_reparabilidad"),
    "telefono": ("autonomia_h", "bateria_mah", "clase_reparabilidad"),
    "fuente_luminosa": ("lumenes", "potencia_w", "casquillo"),
}
# La ficha del aire acondicionado portátil LIFEZEAL no declara SEER ni clase (no es un error nuestro).
SIN_CLASE_PERMITIDO = {2906470}
# Política de envío: estas categorías son SIEMPRE pesadas (el PDF las enumera).
CATEGORIAS_PESADAS = {"lavadora", "lavasecadora", "frigorifico"}


def validar(catalogo: dict[str, Any], raiz: Path = RAIZ) -> tuple[list[str], list[str]]:
    errores: list[str] = []
    avisos: list[str] = []
    productos = catalogo.get("productos")
    if not isinstance(productos, list) or not productos:
        return ["el catálogo no tiene la lista 'productos'"], avisos
    if "tienda" not in catalogo:
        errores.append("falta la clave 'tienda'")

    codigos, eprel = set(), set()
    for p in productos:
        cod = p.get("codigo", "?")
        for campo in CAMPOS_PRODUCTO:
            if campo not in p or p[campo] in (None, ""):
                errores.append(f"{cod}: falta '{campo}'")
        if cod in codigos:
            errores.append(f"{cod}: código duplicado")
        codigos.add(cod)
        if p.get("codigo_eprel") in eprel:
            errores.append(f"{cod}: código EPREL duplicado")
        eprel.add(p.get("codigo_eprel"))

        if not isinstance(p.get("precio"), (int, float)) or p["precio"] <= 0:
            errores.append(f"{cod}: precio inválido ({p.get('precio')})")
        if not isinstance(p.get("stock"), int) or p["stock"] < 0:
            errores.append(f"{cod}: stock inválido ({p.get('stock')})")
        if p.get("ficha_pdf") and not (raiz / p["ficha_pdf"]).is_file():
            errores.append(f"{cod}: no existe {p['ficha_pdf']}")

        clase = p.get("clase_energetica")
        if clase is None and p.get("codigo_eprel") not in SIN_CLASE_PERMITIDO:
            errores.append(f"{cod}: sin clase energética")
        elif clase is not None and clase not in CLASES_VALIDAS:
            errores.append(f"{cod}: clase energética rara ({clase})")

        detalle = p.get("specs_detalle", {})
        for campo in OBLIGATORIOS.get(p.get("categoria"), ()):
            if detalle.get(campo) in (None, ""):
                errores.append(f"{cod}: la ficha no trae '{campo}'")

        if p.get("categoria") == "lavadora" and detalle.get("alto_cm") and detalle.get("fondo_cm"):
            if detalle["alto_cm"] < detalle["fondo_cm"]:
                avisos.append(f"{cod}: la ficha declara alto {detalle['alto_cm']} cm < fondo {detalle['fondo_cm']} cm (dato del proveedor)")
        if "es_pesado" not in p:
            errores.append(f"{cod}: falta 'es_pesado' (clasificación para el envío)")
        elif p.get("categoria") in CATEGORIAS_PESADAS and p["es_pesado"] is not True:
            errores.append(f"{cod}: {p['categoria']} es pesada por categoría y está marcada {p['es_pesado']}")
        if p.get("precio_origen") == "estimado_equipo":
            avisos.append(f"{cod}: precio estimado por el equipo (confirmar)")
    pendientes = sorted({p["categoria"] for p in productos if "es_pesado" in p and p["es_pesado"] is None})
    if pendientes:
        n = sum(1 for p in productos if "es_pesado" in p and p["es_pesado"] is None)
        avisos.append(f"{n} productos con es_pesado pendiente de verificar (peso embalado no declarado en la ficha): "
                      + ", ".join(pendientes))
    return errores, avisos


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    catalogo = json.loads(CATALOGO.read_text(encoding="utf-8"))
    errores, avisos = validar(catalogo)
    for a in avisos:
        print("AVISO :", a)
    for e in errores:
        print("ERROR :", e)
    print(f"\n{len(catalogo.get('productos', []))} productos · {len(errores)} errores · {len(avisos)} avisos")
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
