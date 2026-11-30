"""conftest.py — entorno de pruebas aislado: DB, logs y modelo falso.

Nada de red: el `RouterFalso` devuelve respuestas preparadas y el buscador usa
TF-IDF con pocos chunks. Así las pruebas miden el producto, no el proveedor.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))

from router_llm import RespuestaLLM, SinProveedores  # noqa: E402


@pytest.fixture(autouse=True)
def sin_modelo_real(monkeypatch):
    """Las pruebas NUNCA llaman a un proveedor real, aunque exista un .env con una clave.

    `config` carga el `.env` al importarse; aquí se vacían las variables del modelo para que
    un `ServicioChat()` sin router falso quede en modo demo, sin red ni costo.
    """
    for nombre in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL", "LLM_FALLBACKS",
                   *(f"LLM_{i}_{c}" for i in range(2, 10) for c in ("BASE_URL", "API_KEY", "MODEL"))):
        monkeypatch.setenv(nombre, "")


@pytest.fixture(autouse=True)
def limitador_limpio():
    """El limitador es estado global del proceso: cada prueba parte con los cupos vacíos."""
    try:
        import app as app_mod
    except Exception:                       # noqa: BLE001 - pruebas que no cargan la API
        yield
        return
    app_mod.LIMITADOR.reiniciar()
    yield
    app_mod.LIMITADOR.reiniciar()


class RouterFalso:
    """Devuelve las respuestas en orden y registra lo que recibió."""

    def __init__(self, respuestas: list[Any] | None = None, fallar: bool = False) -> None:
        self.respuestas = list(respuestas or [])
        self.fallar = fallar
        self.llamadas: list[dict[str, Any]] = []
        self.endpoints: list[Any] = []

    def chat(self, mensajes, tools=None, **kwargs) -> RespuestaLLM:
        self.llamadas.append({"mensajes": list(mensajes), "tools": tools, **kwargs})
        if self.fallar:
            raise SinProveedores("sin endpoint configurado (prueba)")
        if self.respuestas:
            return self.respuestas.pop(0)
        return RespuestaLLM(texto="respuesta de prueba", modelo="falso", endpoint="test",
                            uso={"prompt_tokens": 10, "completion_tokens": 5})


def respuesta(texto: str = "", tool_calls: list[dict] | None = None) -> RespuestaLLM:
    return RespuestaLLM(texto=texto, tool_calls=tool_calls or [], modelo="falso",
                        endpoint="test", modo="test",
                        uso={"prompt_tokens": 100, "completion_tokens": 20}, latencia=0.05)


def llamada(nombre: str, **argumentos: Any) -> dict:
    return {"id": f"call-{nombre}", "name": nombre, "arguments": argumentos}


@pytest.fixture()
def entorno(tmp_path, monkeypatch):
    """Aísla base de datos y logs en un directorio temporal."""
    import config

    monkeypatch.setattr(config, "RUTA_DB", tmp_path / "tienda.db")
    monkeypatch.setattr(config, "LOG_ARCHIVO", tmp_path / "eventos.jsonl")
    monkeypatch.setattr(config, "LOG_CONSOLA", False)
    monkeypatch.setattr(config, "LOG_NIVEL", "INFO")

    import db
    monkeypatch.setattr(db, "RUTA_DB", tmp_path / "tienda.db")

    db.inicializar(recargar_catalogo=True)
    return {"tmp": tmp_path, "db": db, "config": config}


def _chunks(rag_service):
    return [
        rag_service.Chunk(id="doc-garantia", documento="politicas.pdf", pagina=1, orden=0,
                          texto="La garantía cubre defectos de fabricación durante un año "
                                "desde la fecha de entrega del producto."),
        rag_service.Chunk(id="doc-envio", documento="politicas.pdf", pagina=2, orden=1,
                          texto="El envío es gratis para compras superiores a doscientos "
                                "dólares y demora de dos a cinco días hábiles."),
        rag_service.Chunk(id="doc-devolucion", documento="manual.pdf", pagina=3, orden=0,
                          texto="Para devolver un producto debe estar sin uso, con su empaque "
                                "original y dentro de los treinta días desde la entrega."),
        rag_service.Chunk(id="doc-monitor", documento="manual.pdf", pagina=4, orden=1,
                          texto="Para conectar un monitor externo use el cable VGA o HDMI y "
                                "presione fn más f2 para alternar la imagen de la pantalla."),
    ]


@pytest.fixture()
def servicio(entorno):
    """Servicio con buscador TF-IDF pequeño y router que cae a modo demo."""
    import chat_service
    import rag_service

    buscador = rag_service.BuscadorDocumentos(chunks=_chunks(rag_service), motor="tfidf")
    router = RouterFalso(fallar=True)
    s = chat_service.ServicioChat(buscador=buscador, router=router)
    s.router_falso = router
    return s


@pytest.fixture()
def servicio_con_modelo(entorno):
    """Igual que `servicio`, pero el modelo responde lo que diga cada prueba."""
    import chat_service
    import rag_service

    buscador = rag_service.BuscadorDocumentos(chunks=_chunks(rag_service), motor="tfidf")
    router = RouterFalso()
    s = chat_service.ServicioChat(buscador=buscador, router=router)
    s.router_falso = router
    return s
