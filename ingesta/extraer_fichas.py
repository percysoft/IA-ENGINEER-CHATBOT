"""Extrae los datos de las fichas EPREL (PDF) a diccionarios por producto.

Cada categoría sigue un reglamento europeo distinto, así que hay un conjunto de
reglas (expresiones regulares) por categoría. El texto del PDF llega partido por
guiones y saltos de línea; antes de buscar se normaliza.

Uso rápido:
    python -m ingesta.extraer_fichas            # imprime un resumen de los 50 PDFs
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pypdf

CARPETA_FICHAS = Path(__file__).resolve().parent.parent / "fichas"

# nombre dentro del archivo -> categoría del catálogo
CATEGORIAS_ARCHIVO = {
    "lavasecadora": "lavasecadora",
    "lavadora": "lavadora",
    "lavavajillas": "lavavajillas",
    "frigorifico": "frigorifico",
    "aireacondicionado": "aire_acondicionado",
    "calentadoragua": "calentador_agua",
    "television": "television",
    "tablet": "tableta",
    "telefono": "telefono",
    "fuenteluminosa": "fuente_luminosa",
}


# ---------------------------------------------------------------- texto ----
def leer_texto(ruta: Path) -> str:
    """Texto completo del PDF, con guiones de fin de línea unidos y espacios colapsados."""
    lector = pypdf.PdfReader(str(ruta))
    bruto = "\n".join((p.extract_text() or "") for p in lector.pages)
    return normalizar(bruto)


def normalizar(texto: str) -> str:
    texto = re.sub(r"-\n", "", texto)          # "Profun-\ndidad" -> "Profundidad"
    return re.sub(r"\s+", " ", texto).strip()  # también une NBSP y saltos de línea


def a_numero(valor: str | None) -> float | int | None:
    """'1 400' -> 1400 · '0,359' -> 0.359 · '-' o vacío -> None."""
    if valor is None:
        return None
    valor = valor.strip().replace(" ", "").replace("\xa0", "").replace(" ", "")
    if valor in {"", "-", "noaplicable"}:
        return None
    valor = valor.replace(",", ".")
    try:
        numero = float(valor)
    except ValueError:
        return None
    return int(numero) if numero.is_integer() else numero


def _buscar(texto: str, patron: str, indice: int = 0, tipo: str = "num") -> Any:
    """Aplica `patron` y devuelve el grupo 1 de la coincidencia número `indice`."""
    encontrados = re.findall(patron, texto)
    if len(encontrados) <= indice:
        return None
    valor = encontrados[indice]
    if isinstance(valor, tuple):
        valor = valor[0]
    return a_numero(valor) if tipo == "num" else valor.strip()


# ------------------------------------------------------------ categorías ----
def _comunes_dimensiones(t: str, en_mm: bool = False) -> dict[str, Any]:
    claves = ("alto", "ancho", "fondo")
    sufijo = "mm" if en_mm else "cm"
    fin = r"(?= ?[A-Za-zÍ])"                      # el número termina donde empieza una palabra
    patrones = (rf"Altura (\d[\d ]*?){fin}", rf"Anchura (\d[\d ]*?){fin}", rf"Profundidad (\d[\d ]*?){fin}")
    valores = {f"{c}_{sufijo}": _buscar(t, p) for c, p in zip(claves, patrones)}
    if not en_mm:                                   # algunas fichas rotulan "cm" pero declaran milímetros
        valores = {k: (v / 10 if v and v > 250 else v) for k, v in valores.items()}
        valores = {k: (int(v) if isinstance(v, float) and v.is_integer() else v) for k, v in valores.items()}
    return valores


def _lavadora(t: str) -> dict[str, Any]:
    return {
        "capacidad_kg": _buscar(t, r"Capacidad asignada ?\(a\) \(kg\) ([\d,]+)"),
        "centrifugado_rpm": _buscar(t, r"Capacidad asignada (\d[\d ]*?) Mitad", indice=1),
        "consumo_kwh_ciclo": _buscar(t, r"utilice el aparato\. ([\d,]+) Consumo de agua"),
        "agua_l_ciclo": _buscar(t, r"dureza del agua\. ([\d,]+)"),
        "clase_centrifugado": _buscar(t, r"centrifugado ?\(a\) ([A-G])", tipo="txt"),
        "duracion": _buscar(t, r"\(h:min\) (?:Capacidad )?(\d+:\d+)", tipo="txt"),
        "tipo_instalacion": _buscar(t, r"Tipo de (libre instalación|encastrable|[a-z ]+?)(?: Página|$)", tipo="txt"),
        **_comunes_dimensiones(t),
        "_clase": _buscar(t, r"Clase de eficiencia energética ?\(a\) ([A-G])", tipo="txt"),
    }


def _lavasecadora(t: str) -> dict[str, Any]:
    return {
        "capacidad_lavado_kg": _buscar(t, r"de lavado ?\(a\) ([\d,]+)"),
        "capacidad_secado_kg": _buscar(t, r"Capacidad asignada ?\(b\) ([\d,]+)"),
        "consumo_kwh_ciclo_lavado": _buscar(t, r"utilice el aparato\. ([\d,]+)", indice=0),
        "consumo_kwh_ciclo_lavado_secado": _buscar(t, r"utilice el aparato\. ([\d,]+)", indice=1),
        **_comunes_dimensiones(t),
        "_clase": _buscar(t, r"IEEW ?\(a\) ([A-G])", tipo="txt"),
    }


def _lavavajillas(t: str) -> dict[str, Any]:
    return {
        "cubiertos": _buscar(t, r"\(ps\) (\d+)"),
        "consumo_kwh_ciclo": _buscar(t, r"se utilice el aparato\. ([\d,]+)"),
        "agua_l_ciclo": _buscar(t, r"dureza del agua\. ([\d,]+)"),
        "duracion": _buscar(t, r"\(h:min\) (\d+:\d+)", tipo="txt"),
        "ruido_db": _buscar(t, r"re 1 pW\) (\d+)"),
        "clase_ruido": _buscar(t, r"emitido ?\(a\) ([A-D]) Modo", tipo="txt"),
        "tipo_instalacion": _buscar(t, r"Tipo ([A-Za-záéíóú ]+?) Ruido acústico", tipo="txt"),
        **_comunes_dimensiones(t),
        "_clase": _buscar(t, r"Clase de eficiencia energética ?\(a\) ([A-G])", tipo="txt"),
    }


def _frigorifico(t: str) -> dict[str, Any]:
    return {
        "volumen_total_l": _buscar(t, r"Volumen total \(dm³ o l\) (\d+)"),
        "consumo_kwh_anio": _buscar(t, r"Consumo de energía anual \(kWh/a\) (\d+)"),
        "ruido_db": _buscar(t, r"re 1 pW\] (\d+)"),
        "tipo_instalacion": _buscar(t, r"Tipo de diseño: (.+?) (?:Armarios|Otros)", tipo="txt"),
        **_comunes_dimensiones(t, en_mm=True),
        "_clase": _buscar(t, r"Clase de eficiencia energética ([A-G]) Ruido", tipo="txt"),
    }


def _aire(t: str) -> dict[str, Any]:
    return {
        "seer": _buscar(t, r"\(SEER\) ([\d,]+)"),
        "consumo_kwh_anio_frio": _buscar(t, r"Consumo de energía ([\d ]+?) kWh/año"),
        "carga_diseno_kw": _buscar(t, r"Carga de diseño ([\d,]+) kW"),
        "scop": _buscar(t, r"\(SCOP\) \(temporada media\) ([\d,]+)"),
        "ruido_interior_db": _buscar(t, r"internos de potencia acústica \(modo refrigeración\) (\d+)"),
        "ruido_exterior_db": _buscar(t, r"externos de potencia acústica \(modo refrigeración\) (\d+)"),
        "refrigerante": _buscar(t, r"Nombre del refrigerante (\S+)", tipo="txt"),
        "gwp": _buscar(t, r"GWP del refrigerante (\d+)"),
        "_clase": _buscar(t, r"\(SEER\) [\d,]+ Clase de eficiencia energética (\S+)", tipo="txt"),
    }


def _calentador(t: str) -> dict[str, Any]:
    return {
        "perfil_carga": _buscar(t, r"Perfil de carga declarado (\w+)", tipo="txt"),
        "eficiencia_pct": _buscar(t, r"Eficiencia energética del caldeo de agua (\d+) %"),
        "consumo_kwh_anio": _buscar(t, r"Consumo anual de electricidad ([\d ]+?) kWh"),
        "consumo_combustible_gj": _buscar(t, r"Consumo anual de combustible ([\d,]+) GJ"),
        "ruido_db": _buscar(t, r"\(en el interior\) (\d+) dB"),
        "_clase": _buscar(t, r"Clase de eficiencia energética del caldeo de agua (\S+)", tipo="txt"),
    }


def _television(t: str) -> dict[str, Any]:
    return {
        "diagonal_pulgadas": _buscar(t, r"Diagonal de la pantalla (\d+) pulgadas"),
        "diagonal_cm": _buscar(t, r"Diagonal de la pantalla ([\d,]+) cm"),
        "resolucion": _buscar(t, r"Resolución de pantalla ([\d ]+x[\d ]+) pixels", tipo="txt"),
        "tecnologia_panel": _buscar(t, r"Tecnología usada en el panel (.+?) (?:\d+\.|Control)", tipo="txt"),
        "frecuencia_hz": _buscar(t, r"\(por defecto\) (\d+) Hz"),
        "potencia_encendido_w": _buscar(t, r"modo encendido en SDR ([\d,]+) W"),
        "hdr_clase": _buscar(t, r"alto rango dinámico \(HDR\) ([A-G]|no aplicable)", tipo="txt"),
        "_clase": _buscar(t, r"rango dinámico normal \(SDR\) ([A-G])", tipo="txt"),
        "_marca": _buscar(t, r"del proveedor (.+?) Dirección del proveedor", tipo="txt"),
        "_modelo": _buscar(t, r"Identificador del modelo (.+?) \d+\. Clase", tipo="txt"),
    }


def _movil(t: str) -> dict[str, Any]:
    return {
        "sistema_operativo": _buscar(t, r"Sistema operativo (\w+)", tipo="txt"),
        "autonomia_h": _buscar(t, r"ENDdispositivo\[h\]\) (\d+)"),
        "ciclos_bateria": _buscar(t, r"\[ciclos\] ([\d ]+?) \d+\. Capacidad"),
        "bateria_mah": _buscar(t, r"mAh\]\) ([\d ]+?) \d+\. Suministrado"),
        "bateria_sustituible": _buscar(t, r"sustituible por el usuario (Sí|No)", tipo="txt"),
        "caidas_sin_deterioro": _buscar(t, r"caídas sin deterioro \[n\] (\d+)"),
        "proteccion_ip": _buscar(t, r"penetración (IP\w+)", tipo="txt"),
        "dureza_mohs": _buscar(t, r"Mohs (\d)"),
        "clase_reparabilidad": _buscar(t, r"índice que figura a continuación\) ([A-E])", tipo="txt"),
        "indice_reparabilidad": _buscar(t, r"Índice de reparabilidad ([\d,]+)"),
        "anios_actualizaciones": _buscar(t, r"funcionalidad del sistema operativo \(años\) (\d+)"),
        "puerto_carga": _buscar(t, r"extremo del dispositivo\) (\S+)", tipo="txt"),
        "_clase": _buscar(t, r"Clase de eficiencia energética ([A-G]) 7\.", tipo="txt"),
        "_marca": _buscar(t, r"1\. Marca comercial (.+?) 2\. Identificador", tipo="txt"),
        "_modelo": _buscar(t, r"2\. Identificador del modelo (.+?) 3\. Parámetros", tipo="txt"),
    }


def _temperaturas(texto: str | None) -> Any:
    """'3 000 o 4 000 o 6 000' -> [3000, 4000, 6000] · '4 000' -> 4000."""
    if not texto:
        return None
    valores = [a_numero(x) for x in texto.split(" o ")]
    valores = [v for v in valores if v is not None]
    return valores[0] if len(valores) == 1 else (valores or None)


def _fuente_luminosa(t: str) -> dict[str, Any]:
    return {
        "tecnologia": _buscar(t, r"iluminación utilizada: (\w+)", tipo="txt"),
        "casquillo": _buscar(t, r"interfaz eléctrica\) (\w+)", tipo="txt"),
        "consumo_kwh_1000h": _buscar(t, r"entero más próximo (\d+) Clase"),
        "lumenes": _buscar(t, r"(\d[\d ]*?) en (?:Esfera|Cono)"),
        "temperatura_color_k": _temperaturas(_buscar(t, r"que puede regularse (.+?) Potencia en modo encendido", tipo="txt")),
        "potencia_w": _buscar(t, r"\(Pencendido\), expresada en W ([\d,]+)"),
        "_clase": _buscar(t, r"Clase de eficiencia energética ([A-G])", tipo="txt"),
    }


EXTRACTORES = {
    "lavadora": _lavadora,
    "lavasecadora": _lavasecadora,
    "lavavajillas": _lavavajillas,
    "frigorifico": _frigorifico,
    "aire_acondicionado": _aire,
    "calentador_agua": _calentador,
    "television": _television,
    "tableta": _movil,
    "telefono": _movil,
    "fuente_luminosa": _fuente_luminosa,
}


# --------------------------------------------------------------- garantía ----
def _garantia_meses(texto: str) -> int | None:
    """Garantía que declara el proveedor, en MESES. Cada reglamento la escribe distinto:

      «garantía ofrecida por el proveedor: 24 meses»       (lavadoras, lavavajillas…)
      «garantía ofrecida por el fabricante: 24 meses»      (frigoríficos)
      «garantía general ofrecida por el proveedor 2 Años»  (televisores)
      «garantía ofrecida por el proveedor [meses] 12»      (teléfonos y tabletas)
    """
    m = re.search(r"garant[ií]a (?:general )?ofrecida por el (?:proveedor|fabricante):? (\d+) (meses|años)", texto, re.I)
    if m:
        return int(m.group(1)) * (12 if m.group(2).lower().startswith("a") else 1)
    m = re.search(r"garant[ií]a ofrecida por el (?:proveedor|fabricante) \[meses\] (\d+)", texto, re.I)
    return int(m.group(1)) if m else None


# ------------------------------------------------------------- principal ----
def categoria_de(nombre_archivo: str) -> str:
    base = nombre_archivo.lower().replace("_", "")
    for clave, categoria in CATEGORIAS_ARCHIVO.items():      # "lavasecadora" va antes que "lavadora"
        if clave in base:
            return categoria
    raise ValueError(f"No se reconoce la categoría de {nombre_archivo}")


def extraer_ficha(ruta: Path) -> dict[str, Any]:
    """Devuelve {codigo_eprel, categoria, clase_energetica, specs, archivo, ...} de un PDF."""
    texto = leer_texto(ruta)
    categoria = categoria_de(ruta.name)
    crudo = EXTRACTORES[categoria](texto)
    privados = {k: crudo.pop(k) for k in [k for k in crudo if k.startswith("_")]}
    codigo = _buscar(texto, r"Número de registro EPREL: (\d+)", tipo="txt")
    garantia = _garantia_meses(texto)
    ficha = {
        "codigo_eprel": int(codigo) if codigo else None,
        "categoria": categoria,
        "clase_energetica": privados.get("_clase"),
        "specs_detalle": {k: v for k, v in crudo.items() if v is not None},
        "campos_faltantes": sorted(k for k, v in crudo.items() if v is None),
        "ficha_pdf": f"fichas/{ruta.name}",
    }
    if garantia:
        ficha["garantia_proveedor_meses"] = garantia
    for destino, origen in (("marca", "_marca"), ("modelo", "_modelo")):
        if privados.get(origen):
            ficha[destino] = privados[origen]
    return ficha


def extraer_todas(carpeta: Path = CARPETA_FICHAS) -> list[dict[str, Any]]:
    return [extraer_ficha(p) for p in sorted(carpeta.glob("*.pdf"))]


if __name__ == "__main__":
    import json
    import sys

    sys.stdout.reconfigure(encoding="utf-8")
    for f in extraer_todas():
        print(f["codigo_eprel"], f["categoria"], f["clase_energetica"], json.dumps(f["specs_detalle"], ensure_ascii=False))
        if f["campos_faltantes"]:
            print("   FALTAN:", ", ".join(f["campos_faltantes"]))
