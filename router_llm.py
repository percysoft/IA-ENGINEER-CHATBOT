"""Puente al router común (`../_comun/llm_router.py`).

Sirve para escribir `from router_llm import get_client` (o get_langchain_model)
desde este taller sin instalar nada ni duplicar el router: busca la carpeta
`_comun` hacia arriba y la agrega al path.
"""
from __future__ import annotations

import pathlib
import sys


def _carpeta_comun() -> pathlib.Path:
    for padre in pathlib.Path(__file__).resolve().parents:
        candidato = padre / "_comun" / "llm_router.py"
        if candidato.is_file():
            return candidato.parent
    raise ImportError(
        "No se encontró _comun/llm_router.py. Copia la carpeta _comun junto a "
        "los talleres o instala el módulo con pip."
    )


_RUTA = _carpeta_comun()
if str(_RUTA) not in sys.path:
    sys.path.insert(0, str(_RUTA))

from llm_router import (  # noqa: E402  (import tardío a propósito)
    Endpoint,
    RespuestaLLM,
    Router,
    SinProveedores,
    crear_router,
    get_client,
    get_langchain_model,
    listar_endpoints,
)

__all__ = [
    "Endpoint", "RespuestaLLM", "Router", "SinProveedores", "crear_router",
    "get_client", "get_langchain_model", "listar_endpoints",
]
