"""envio.py — cotiza el envío según la política de la tienda (tarifas por distrito de Lima).

Reglas (politicas_tienda_electrodomesticos_2.pdf, páginas 1 a 3), implementadas tal cual:

  envío = base del distrito (una vez por pedido y dirección)
        + S/ 20 por cada UNIDAD pesada                     (manejo)
        + S/ 10 por cada nivel de escalera, por cada unidad pesada, hasta 3 niveles

  · Los productos ligeros pagan solo la base, aunque sean varios o el piso sea alto.
  · A partir de 4 niveles por escalera, o si el equipo no pasa por el acceso, no se da precio:
    la tienda evalúa el caso antes de confirmarlo.
  · Cada unidad se clasifica por separado (`es_pesado`); si esa clasificación está pendiente
    (NULL) no se puede cotizar y se dice, en lugar de adivinar.
  · Entrega en el ingreso o con ascensor apto hasta el destino = 0 niveles por escalera.

Lógica pura: no inventa nada; todo número sale de `data/tarifas_envio.json`.
El precio del producto se suma aparte.
"""
from __future__ import annotations

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any

import db

RUTA_TARIFAS = Path(__file__).resolve().parent / "data" / "tarifas_envio.json"
PREGUNTA_ESCALERAS = "¿Cuántos pisos hay que subir por escalera con el equipo?"


def _norm(texto: str) -> str:
    sin = "".join(c for c in unicodedata.normalize("NFD", (texto or "").lower()) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9ñ ]+", " ", sin).strip()


@lru_cache(maxsize=1)
def tarifas() -> dict[str, Any]:
    return json.loads(RUTA_TARIFAS.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _indice() -> dict[str, tuple[str, int]]:
    """nombre o alias normalizado -> (distrito canónico, base)."""
    t = tarifas()
    base_de = {d: tramo["base"] for tramo in t["tramos"] for d in tramo["distritos"]}
    indice: dict[str, tuple[str, int]] = {}
    for distrito, base in base_de.items():
        indice[_norm(distrito)] = (distrito, base)
        # «Lurigancho (Chosica)» también se dice «Lurigancho»; «Lima (Cercado de Lima)» -> «Lima»
        sin_parentesis = _norm(re.sub(r"\(.*?\)", "", distrito))
        indice.setdefault(sin_parentesis, (distrito, base))
    for alias, distrito in t["alias"].items():
        indice[_norm(alias)] = (distrito, base_de[distrito])
    return indice


def buscar_distrito(texto: str) -> tuple[str, int] | None:
    """Distrito (canónico, base) que nombra `texto`, o None. Acepta alias («Surco», «SJL»)."""
    indice = _indice()
    limpio = _norm(texto)
    if limpio in indice:
        return indice[limpio]
    return mencionado(limpio)


def mencionado(texto_normalizado: str) -> tuple[str, int] | None:
    """Distrito mencionado DENTRO de una frase (gana el nombre más largo)."""
    for clave in sorted(_indice(), key=len, reverse=True):
        if re.search(rf"(?<![a-z0-9ñ]){re.escape(clave)}(?![a-z0-9ñ])", texto_normalizado):
            return _indice()[clave]
    return None


def menciona_distrito(texto: str) -> bool:
    return mencionado(_norm(texto)) is not None


def _normalizar_productos(productos: Any) -> list[tuple[str, int]]:
    """Acepta ['LAV-1', ...] o [{'codigo': 'LAV-1', 'cantidad': 2}, ...]."""
    salida: list[tuple[str, int]] = []
    for p in productos or []:
        if isinstance(p, str):
            salida.append((p.strip(), 1))
        elif isinstance(p, dict) and p.get("codigo"):
            salida.append((str(p["codigo"]).strip(), max(1, int(p.get("cantidad") or 1))))
    return salida


def cotizar(distrito: str, productos: Any, niveles_por_escalera: int | None = None,
            no_pasa_por_el_acceso: bool = False) -> dict[str, Any]:
    """Cotiza el envío. Devuelve siempre un dict con `estado`:

    cotizado · falta_dato (pregunta pisos) · requiere_cotizacion_previa · pendiente_clasificacion · error
    """
    t = tarifas()
    simbolo = t["simbolo"]
    encontrado = buscar_distrito(distrito)
    if encontrado is None:
        return {"estado": "error", "motivo": "distrito_sin_cobertura",
                "mensaje": f"No encuentro «{distrito}» entre los distritos de reparto. {t['cobertura']}",
                "distritos_disponibles": [d for tr in t["tramos"] for d in tr["distritos"]]}
    nombre_distrito, base = encontrado

    lista = _normalizar_productos(productos)
    if not lista:
        return {"estado": "error", "motivo": "sin_productos",
                "mensaje": "Necesito al menos un producto (código y cantidad) para cotizar el envío."}

    unidades: list[dict[str, Any]] = []
    inexistentes, pendientes = [], []
    for codigo, cantidad in lista:
        p = db.obtener_producto(codigo)
        if p is None:
            inexistentes.append(codigo)
            continue
        if p.get("es_pesado") is None:
            pendientes.append({"codigo": p["codigo"], "nombre": p["nombre"]})
        unidades.append({"codigo": p["codigo"], "nombre": p["nombre"], "cantidad": cantidad,
                         "pesado": p.get("es_pesado")})
    if inexistentes:
        return {"estado": "error", "motivo": "producto_inexistente",
                "mensaje": f"No existen estos productos: {', '.join(inexistentes)}. Usa buscar_productos."}
    if pendientes:
        return {"estado": "pendiente_clasificacion", "distrito": nombre_distrito, "productos_pendientes": pendientes,
                "mensaje": "La clasificación de peso (es_pesado) de estos modelos está pendiente de verificar "
                           "por la tienda, así que no puedo confirmar el costo del envío. Atención al Cliente "
                           "puede cotizarlo."}

    pesadas = sum(u["cantidad"] for u in unidades if u["pesado"])
    detalle = [{"codigo": u["codigo"], "nombre": u["nombre"], "cantidad": u["cantidad"],
                "clasificacion": "pesado" if u["pesado"] else "ligero"} for u in unidades]
    comun = {"distrito": nombre_distrito, "moneda": t["moneda"], "simbolo": simbolo, "productos": detalle,
             "plazo_entrega": t["plazo_entrega"], "nota": "El precio de los productos se suma aparte."}

    if pesadas == 0:                                  # solo ligeros: base distrital, sin preguntar el acceso
        return {"estado": "cotizado", **comun, "base_distrito": base, "manejo": 0, "escaleras": 0, "total": base,
                "explicacion": f"Solo hay productos ligeros: se cobra la base de {nombre_distrito} ({simbolo} {base}), "
                               "aunque se compren varios o se entreguen en un piso alto."}

    if no_pasa_por_el_acceso:
        return {"estado": "requiere_cotizacion_previa", **comun, "base_distrito": base,
                "mensaje": "Si el equipo no pasa por el acceso, la tienda evalúa el caso antes de confirmar un precio."}
    if niveles_por_escalera is None:
        return {"estado": "falta_dato", **comun, "base_distrito": base, "equipos_pesados": pesadas,
                "pregunta": PREGUNTA_ESCALERAS,
                "ayuda": "Entrega en el ingreso o con ascensor apto hasta el destino = 0. Del piso 1 al piso 4 son 3 niveles."}
    niveles = int(niveles_por_escalera)
    if niveles < 0:
        return {"estado": "error", "motivo": "niveles_invalidos", "mensaje": "Los niveles por escalera no pueden ser negativos."}
    if niveles > t["max_niveles_cotizables"]:
        return {"estado": "requiere_cotizacion_previa", **comun, "base_distrito": base, "niveles_por_escalera": niveles,
                "mensaje": f"Con {niveles} niveles por escalera (más de {t['max_niveles_cotizables']}) la tienda "
                           "cotiza previamente el caso antes de confirmar un precio."}

    manejo = t["manejo_por_equipo_pesado"] * pesadas
    escaleras = t["por_nivel_de_escalera_por_equipo_pesado"] * niveles * pesadas
    total = base + manejo + escaleras
    return {"estado": "cotizado", **comun, "base_distrito": base, "equipos_pesados": pesadas,
            "manejo": manejo, "niveles_por_escalera": niveles, "escaleras": escaleras, "total": total,
            "explicacion": (f"{simbolo} {base} de base ({nombre_distrito}) + {simbolo} {manejo} de manejo "
                            f"({_pl(pesadas, 'equipo pesado', 'equipos pesados')} × {simbolo} {t['manejo_por_equipo_pesado']})"
                            + (f" + {simbolo} {escaleras} por escaleras ({_pl(niveles, 'nivel', 'niveles')} × "
                               f"{_pl(pesadas, 'equipo', 'equipos')} × {simbolo} {t['por_nivel_de_escalera_por_equipo_pesado']})"
                               if niveles else "")
                            + f" = {simbolo} {total}.")}


def _pl(n: int, singular: str, plural: str) -> str:
    return f"{n} {singular if n == 1 else plural}"


def texto_cotizacion(r: dict[str, Any]) -> str:
    """Respuesta en texto plano (modo demo y respaldo)."""
    if r.get("estado") == "cotizado":
        return f"Envío a {r['distrito']}: {r['simbolo']} {r['total']}. {r['explicacion']} Entrega en {r['plazo_entrega']}."
    return r.get("pregunta") or r.get("mensaje") or "No pude cotizar el envío."
