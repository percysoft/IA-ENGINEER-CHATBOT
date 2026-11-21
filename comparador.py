"""comparador.py — compara modelos y recomienda por eficiencia, ruido, capacidad o precio.

Lógica pura (sin red ni FastAPI): recibe productos con su `specs_detalle` y devuelve
diccionarios que el modelo puede leer, más un formateador a texto plano que usa el
modo demo. Así el bot no calcula "el que menos consume" de memoria: lo calcula aquí.

Cada categoría declara qué métricas importan y en qué dirección es mejor el valor
(`min` = menos es mejor, `max` = más es mejor). Un modelo al que le falta el dato
no se descarta de la comparación: se avisa y se deja fuera de ese criterio.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

import db

GJ_A_KWH = 277.78                    # 1 GJ de combustible = 277,78 kWh
MAX_COMPARADOS = 4
CLASES = ["A+++", "A++", "A+", "A", "B", "C", "D", "E", "F", "G"]   # de mejor a peor


@dataclass(frozen=True)
class Metrica:
    campo: str            # clave en specs_detalle (o un campo calculado)
    etiqueta: str
    mejor: str            # "min" | "max"
    unidad: str
    tag: str              # criterio con el que se pide: consumo, ruido, capacidad, autonomia...


def _consumo_calentador(d: dict[str, Any]) -> float | None:
    """Electricidad + combustible convertido a kWh: un calentador de gas no consume 11 kWh."""
    kwh = d.get("consumo_kwh_anio")
    if kwh is None:
        return None
    return round(kwh + (d.get("consumo_combustible_gj") or 0) * GJ_A_KWH)


CALCULADOS: dict[str, Callable[[dict[str, Any]], float | None]] = {
    "consumo_equivalente_kwh_anio": _consumo_calentador,
}

METRICAS: dict[str, list[Metrica]] = {
    "lavadora": [
        Metrica("consumo_kwh_ciclo", "consumo por ciclo", "min", "kWh", "consumo"),
        Metrica("agua_l_ciclo", "agua por ciclo", "min", "L", "agua"),
        Metrica("capacidad_kg", "capacidad", "max", "kg", "capacidad"),
        Metrica("centrifugado_rpm", "centrifugado", "max", "rpm", "centrifugado"),
    ],
    "lavasecadora": [
        Metrica("consumo_kwh_ciclo_lavado", "consumo por lavado", "min", "kWh", "consumo"),
        Metrica("capacidad_lavado_kg", "capacidad de lavado", "max", "kg", "capacidad"),
        Metrica("capacidad_secado_kg", "capacidad de secado", "max", "kg", "secado"),
    ],
    "lavavajillas": [
        Metrica("consumo_kwh_ciclo", "consumo por ciclo", "min", "kWh", "consumo"),
        Metrica("agua_l_ciclo", "agua por ciclo", "min", "L", "agua"),
        Metrica("ruido_db", "ruido", "min", "dB", "ruido"),
        Metrica("cubiertos", "capacidad", "max", "cubiertos", "capacidad"),
    ],
    "frigorifico": [
        Metrica("consumo_kwh_anio", "consumo anual", "min", "kWh/año", "consumo"),
        Metrica("ruido_db", "ruido", "min", "dB", "ruido"),
        Metrica("volumen_total_l", "volumen", "max", "L", "capacidad"),
    ],
    "aire_acondicionado": [
        Metrica("consumo_kwh_anio_frio", "consumo anual en frío", "min", "kWh/año", "consumo"),
        Metrica("seer", "eficiencia estacional (SEER)", "max", "", "eficiencia"),
        Metrica("ruido_interior_db", "ruido interior", "min", "dB", "ruido"),
        Metrica("carga_diseno_kw", "potencia de refrigeración", "max", "kW", "capacidad"),
    ],
    "calentador_agua": [
        Metrica("consumo_equivalente_kwh_anio", "consumo anual equivalente", "min", "kWh/año", "consumo"),
        Metrica("eficiencia_pct", "eficiencia", "max", "%", "eficiencia"),
        Metrica("ruido_db", "ruido", "min", "dB", "ruido"),
    ],
    "television": [
        Metrica("potencia_encendido_w", "potencia encendida", "min", "W", "consumo"),
        Metrica("diagonal_pulgadas", "tamaño de pantalla", "max", "pulgadas", "capacidad"),
        Metrica("frecuencia_hz", "frecuencia de refresco", "max", "Hz", "refresco"),
    ],
    "tableta": [
        Metrica("autonomia_h", "autonomía", "max", "h", "autonomia"),
        Metrica("bateria_mah", "batería", "max", "mAh", "capacidad"),
        Metrica("indice_reparabilidad", "índice de reparabilidad", "max", "", "reparabilidad"),
        Metrica("anios_actualizaciones", "años de actualizaciones", "max", "años", "actualizaciones"),
    ],
    "fuente_luminosa": [
        Metrica("potencia_w", "potencia", "min", "W", "consumo"),
        Metrica("lumenes", "luminosidad", "max", "lm", "capacidad"),
    ],
}
METRICAS["telefono"] = METRICAS["tableta"]

# Categorías donde el consumo crece con el tamaño o la capacidad.
DEPENDE_DEL_TAMANO = {"lavadora", "lavasecadora", "lavavajillas", "frigorifico",
                      "aire_acondicionado", "calentador_agua", "television"}

# Cómo lo dice la gente -> tag de criterio
ALIAS_CRITERIO = {
    "consumo": "consumo", "energia": "consumo", "gasto": "consumo", "ahorro": "consumo",
    "ahorrar": "consumo", "consume": "consumo", "electricidad": "consumo",
    "ruido": "ruido", "silencioso": "ruido", "silenciosa": "ruido", "silencio": "ruido",
    "clase": "clase", "clase_energetica": "clase", "eficiencia": "clase", "eficiente": "clase",
    "precio": "precio", "barato": "precio", "barata": "precio", "economico": "precio",
    "economica": "precio",
    "capacidad": "capacidad", "tamano": "capacidad", "grande": "capacidad",
    "autonomia": "autonomia", "bateria": "autonomia", "agua": "agua",
    "centrifugado": "centrifugado", "secado": "secado",
    "reparabilidad": "reparabilidad", "actualizaciones": "actualizaciones",
}


# -- utilidades ------------------------------------------------------------
def valor_de(metrica: Metrica, detalle: dict[str, Any]) -> float | None:
    if metrica.campo in CALCULADOS:
        return CALCULADOS[metrica.campo](detalle)
    return detalle.get(metrica.campo)


def rango_clase(clase: str | None) -> int:
    return CLASES.index(clase) if clase in CLASES else len(CLASES)


def _num(v: float) -> str:
    return f"{v:g}" if isinstance(v, float) else str(v)


def _con_unidad(v: Any, unidad: str) -> str:
    return f"{_num(v)} {unidad}".strip()


def _resumen(p: dict[str, Any]) -> dict[str, Any]:
    return {k: p.get(k) for k in ("codigo", "nombre", "marca", "modelo", "precio",
                                  "clase_energetica", "stock")}


# -- comparar --------------------------------------------------------------
def comparar(codigos: list[str]) -> dict[str, Any]:
    """Compara 2 a 4 productos de la MISMA categoría. Devuelve `{"error": ...}` si no se puede."""
    codigos = [c for c in dict.fromkeys(str(c).strip() for c in (codigos or [])) if c]
    if len(codigos) < 2:
        return {"error": "Necesito al menos dos códigos de producto para comparar."}
    if len(codigos) > MAX_COMPARADOS:
        return {"error": f"Puedo comparar hasta {MAX_COMPARADOS} productos a la vez."}

    productos, inexistentes = [], []
    for codigo in codigos:
        p = db.obtener_producto(codigo, detalle=True)
        (productos if p else inexistentes).append(p or codigo)
    if inexistentes:
        return {"error": f"No existen estos productos: {', '.join(inexistentes)}. Usa buscar_productos."}
    categorias = {p["categoria"] for p in productos}
    if len(categorias) > 1:
        return {"error": "Solo puedo comparar productos de la misma categoría "
                         f"(recibí: {', '.join(sorted(categorias))})."}
    categoria = categorias.pop()
    metricas = METRICAS.get(categoria, [])

    filas, ganadores, sin_dato = [], {}, {}
    for p in productos:
        fila = _resumen(p)
        fila["valores"] = {}
        for m in metricas:
            v = valor_de(m, p["specs_detalle"])
            if v is None:
                sin_dato.setdefault(m.etiqueta, []).append(p["codigo"])
            else:
                fila["valores"][m.etiqueta] = _con_unidad(v, m.unidad)
        filas.append(fila)

    for m in metricas:
        con_valor = [(valor_de(m, p["specs_detalle"]), p) for p in productos
                     if valor_de(m, p["specs_detalle"]) is not None]
        if len(con_valor) < 2:
            continue
        mejor = (min if m.mejor == "min" else max)(v for v, _ in con_valor)
        empatados = [p for v, p in con_valor if v == mejor]
        if len(empatados) == len(con_valor):
            ganadores[m.etiqueta] = "empate"
        else:
            ganadores[m.etiqueta] = ", ".join(f"{p['nombre']} ({p['codigo']})" for p in empatados)

    barato = min(productos, key=lambda p: p["precio"])
    clases = sorted(productos, key=lambda p: rango_clase(p["clase_energetica"]))
    resultado: dict[str, Any] = {
        "categoria": categoria,
        "productos": filas,
        "mejor_en": ganadores,
        "mas_barato": f"{barato['nombre']} ({barato['codigo']}) a ${barato['precio']:.2f}",
        "mejor_clase_energetica": (
            "empate" if len({p["clase_energetica"] for p in productos}) == 1
            else f"{clases[0]['nombre']} ({clases[0]['codigo']}), clase {clases[0]['clase_energetica']}"),
    }
    if sin_dato:
        resultado["sin_dato_en_la_ficha"] = sin_dato
    return resultado


# -- recomendar ------------------------------------------------------------
def criterio_canonico(criterio: str | None) -> str:
    """'Más eficiente' / 'silenciosa' / 'clase_energetica' -> tag de criterio."""
    import re
    texto = db._sin_tildes(criterio or "consumo").strip()
    if texto.replace(" ", "_") in ALIAS_CRITERIO:               # "clase energetica" completo
        return ALIAS_CRITERIO[texto.replace(" ", "_")]
    for palabra in re.findall(r"[a-z_]+", texto):
        if palabra in ALIAS_CRITERIO:
            return ALIAS_CRITERIO[palabra]
        if db._raiz(palabra) in ALIAS_CRITERIO:
            return ALIAS_CRITERIO[db._raiz(palabra)]
    return re.sub(r"[^a-z_]", "", texto.replace(" ", "_")) or "consumo"


def recomendar(categoria: str, criterio: str = "consumo", precio_max: float | None = None,
               solo_con_stock: bool = False, limite: int = 3) -> dict[str, Any]:
    """Ordena los modelos de una categoría por un criterio y devuelve los mejores."""
    clave = db.categoria_canonica(categoria)
    if clave not in METRICAS:
        return {"error": f"Categoría desconocida: {categoria!r}. Opciones: "
                         f"{', '.join(sorted(METRICAS))}."}
    tag = criterio_canonico(criterio)
    limite = max(1, min(int(limite or 3), 10))

    candidatos = db.buscar_productos(categoria=clave, limite=20, precio_max=precio_max,
                                     solo_con_stock=solo_con_stock)
    if not candidatos:
        return {"categoria": clave, "criterio": tag, "ranking": [],
                "nota": "No hay productos de esa categoría con esos filtros."}
    completos = [db.obtener_producto(p["codigo"], detalle=True) for p in candidatos]

    if tag == "precio":
        orden = sorted(completos, key=lambda p: p["precio"])
        return {"categoria": clave, "criterio": "precio", "metrica": "precio",
                "ranking": [{**_resumen(p), "valor": f"${p['precio']:.2f}"} for p in orden[:limite]]}

    if tag == "clase":
        consumo = next((m for m in METRICAS[clave] if m.tag == "consumo"), None)

        def clave_orden(p: dict[str, Any]) -> tuple:
            v = valor_de(consumo, p["specs_detalle"]) if consumo else None
            return (rango_clase(p["clase_energetica"]), v if v is not None else float("inf"))
        orden = sorted(completos, key=clave_orden)
        ranking = [{**_resumen(p), "valor": f"clase {p['clase_energetica'] or 'sin dato'}"}
                   for p in orden[:limite]]
        res = {"categoria": clave, "criterio": "clase energética", "metrica": "clase energética",
               "ranking": ranking}
        if any(p["clase_energetica"] is None for p in completos):
            res["nota"] = "Algún modelo no declara clase energética en su ficha."
        return res

    metrica = next((m for m in METRICAS[clave] if m.tag == tag), None)
    if metrica is None:
        opciones = sorted({m.tag for m in METRICAS[clave]} | {"clase", "precio"})
        return {"error": f"Para {clave} puedo recomendar por: {', '.join(opciones)}."}

    con_valor = [(valor_de(metrica, p["specs_detalle"]), p) for p in completos]
    validos = sorted([(v, p) for v, p in con_valor if v is not None],
                     key=lambda par: par[0], reverse=(metrica.mejor == "max"))
    ranking = [{**_resumen(p), "valor": _con_unidad(v, metrica.unidad)} for v, p in validos[:limite]]
    res = {"categoria": clave, "criterio": tag, "metrica": metrica.etiqueta, "ranking": ranking}
    if tag == "consumo" and clave in DEPENDE_DEL_TAMANO:
        res["nota"] = ("El consumo es absoluto: los modelos más pequeños gastan menos. Para comparar "
                       "eficiencia a igual tamaño, usa la clase energética.")
    faltan = [p["codigo"] for v, p in con_valor if v is None]
    if faltan:
        res["sin_dato_en_la_ficha"] = faltan
    return res


# -- texto plano (modo demo y respaldo) ------------------------------------
def texto_comparacion(r: dict[str, Any]) -> str:
    if "error" in r:
        return r["error"]
    partes = []
    for fila in r["productos"]:
        datos = "; ".join(f"{k}: {v}" for k, v in fila["valores"].items())
        partes.append(f"• {fila['nombre']} ({fila['codigo']}) ${fila['precio']:.2f}, clase "
                      f"{fila['clase_energetica'] or 's/d'} — {datos}")
    mejores = "; ".join(f"{k}: {v}" for k, v in r["mejor_en"].items() if v != "empate")
    texto = "Comparación:\n" + "\n".join(partes)
    if mejores:
        texto += f"\nMejor en → {mejores}."
    return texto + f"\nMás barato: {r['mas_barato']}."


def texto_recomendacion(r: dict[str, Any]) -> str:
    if "error" in r:
        return r["error"]
    if not r["ranking"]:
        return r.get("nota", "No encontré productos para recomendar.")
    lista = "; ".join(f"{i}. {p['nombre']} ({p['codigo']}) ${p['precio']:.2f} · {p['valor']}"
                      for i, p in enumerate(r["ranking"], 1))
    texto = f"Mejores en {r['metrica']} ({r['categoria'].replace('_', ' ')}): {lista}."
    return f"{texto} Ojo: {r['nota']}" if r.get("nota") else texto
