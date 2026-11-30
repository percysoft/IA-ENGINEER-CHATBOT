"""config.py — un solo sitio para leer el `.env` y los umbrales del producto.

Nada de valores mágicos repartidos por el código: si un número se puede ajustar
en clase, se lee aquí y se documenta en el README.
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _num(nombre: str, por_defecto: float) -> float:
    try:
        return float(os.getenv(nombre, por_defecto))
    except (TypeError, ValueError):
        return float(por_defecto)


def _ent(nombre: str, por_defecto: int) -> int:
    return int(_num(nombre, por_defecto))


def _bool(nombre: str, por_defecto: bool = False) -> bool:
    valor = os.getenv(nombre)
    if valor is None:
        return por_defecto
    return valor.strip().lower() in {"1", "true", "si", "sí", "yes", "on"}


# -- rutas -------------------------------------------------------------------
RUTA_DB = os.getenv("DB_PATH", "data/tienda.db")
RUTA_CATALOGO = BASE_DIR / "data" / "catalogo.json"
RUTA_FAQ = BASE_DIR / "data" / "faq.json"
CARPETA_PDFS = BASE_DIR / os.getenv("PDF_DIR", "pdfs")
CARPETA_LOGS = BASE_DIR / os.getenv("LOG_DIR", "data/logs")

# -- clasificador de FAQs (sesión 5) -----------------------------------------
FAQ_UMBRAL = _num("FAQ_UMBRAL", 0.55)
FAQ_MARGEN = _num("FAQ_MARGEN", 0.03)
FAQ_CONTEXTO_MIN = _num("FAQ_CONTEXTO_MIN", 0.25)

# -- recuperación de documentos (sesión 6 + MMR de la 7) ---------------------
RAG_UMBRAL = _num("RAG_UMBRAL", 0.35)
# TF-IDF da cosenos mucho más bajos (0.1-0.3): el piso va en su propia escala
RAG_UMBRAL_TFIDF = _num("RAG_UMBRAL_TFIDF", 0.08)
RAG_K_INICIAL = _ent("RAG_K_INICIAL", 8)      # cuántos se recuperan antes del MMR
RAG_K_FINAL = _ent("RAG_K_FINAL", 3)          # cuántos llegan al prompt
RAG_MMR_LAMBDA = _num("RAG_MMR_LAMBDA", 0.5)  # 1 = solo relevancia, 0 = solo novedad
CHUNK_MAX_PALABRAS = _ent("CHUNK_MAX_PALABRAS", 110)
CHUNK_OVERLAP_PALABRAS = _ent("CHUNK_OVERLAP_PALABRAS", 20)
MODELO_EMBEDDINGS = os.getenv(
    "SENTENCE_TRANSFORMER_MODEL", "ibm-granite/granite-embedding-97m-multilingual-r2"
)

# -- conversación ------------------------------------------------------------
MAX_MENSAJES = _ent("MAX_MENSAJES", 8)        # ventana de memoria por sesión
MAX_SESIONES = _ent("MAX_SESIONES", 200)
MAX_VUELTAS = _ent("MAX_VUELTAS", 5)          # rondas de herramienta por turno
LIMITE_MENSAJE = _ent("LIMITE_MENSAJE", 2000)
RETENCION_DIAS = _ent("DB_RETENCION_DIAS", 90)

# -- presupuesto diario de tokens del LLM (0 = sin límite) --------------------
# Un turno con herramientas gasta ~15 000 tokens de entrada: 1 000 000 ≈ 65 turnos al día.
PRESUPUESTO_TOKENS_DIA = _ent("PRESUPUESTO_TOKENS_DIA", 1_000_000)
PRESUPUESTO_TOKENS_SESION = _ent("PRESUPUESTO_TOKENS_SESION", 150_000)
PRESUPUESTO_TZ_HORAS = _num("PRESUPUESTO_TZ_HORAS", -5)     # el día empieza a medianoche de Lima

# -- límite de peticiones a /api/chat (0 = sin límite) -----------------------
LIMITE_IP = _ent("RATE_LIMIT_IP", 30)               # peticiones por ventana, por IP
LIMITE_SESION = _ent("RATE_LIMIT_SESION", 15)       # peticiones por ventana, por sesión
LIMITE_VENTANA_S = _num("RATE_LIMIT_VENTANA_S", 60)
# Detrás de un proxy inverso la IP real llega en X-Forwarded-For. Solo se confía en esa
# cabecera si se activa: de lo contrario cualquiera podría falsearla y saltarse el límite.
CONFIAR_PROXY = _bool("RATE_LIMIT_CONFIAR_PROXY", False)

# -- logs (lo nuevo de la sesión 7) ------------------------------------------
LOG_CONSOLA = _bool("LOG_CONSOLA", True)
LOG_ARCHIVO = CARPETA_LOGS / os.getenv("LOG_ARCHIVO_NOMBRE", "eventos.jsonl")
LOG_NIVEL = os.getenv("LOG_NIVEL", "INFO").upper()
LOG_ROTACION_MB = _num("LOG_ROTACION_MB", 2.0)
LLM_LENTO_MS = _ent("LLM_LENTO_MS", 4000)

NIVELES = {"DEBUG": 10, "INFO": 20, "WARN": 30, "ERROR": 40}


def resumen() -> dict[str, object]:
    """Lo que `/api/health` enseña y el README documenta."""
    return {
        "faq_umbral": FAQ_UMBRAL,
        "faq_margen": FAQ_MARGEN,
        "rag_umbral": RAG_UMBRAL,
        "rag_umbral_tfidf": RAG_UMBRAL_TFIDF,
        "rag_k": [RAG_K_INICIAL, RAG_K_FINAL],
        "rag_mmr_lambda": RAG_MMR_LAMBDA,
        "chunk": [CHUNK_MAX_PALABRAS, CHUNK_OVERLAP_PALABRAS],
        "embeddings": MODELO_EMBEDDINGS,
        "log_nivel": LOG_NIVEL,
        "llm_lento_ms": LLM_LENTO_MS,
    }
