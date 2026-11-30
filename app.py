"""app.py — API de ElectroBot, el chatbot de ElectroHogar.

    GET    /                        front (chat + pedidos + logs)
    GET    /api/health              estado, corpus, modo y contadores
    GET    /api/productos           catálogo con filtros
    GET    /api/pedidos/{usuario}   pedidos del cliente
    GET    /api/politicas           documentos indexados por el RAG
    POST   /api/chat                turno completo (FAQ, herramientas, RAG); 429 si excede el límite
    GET    /api/sesion/{id}         historial guardado en la base
    DELETE /api/sesiones/{id}       borra la conversación de una sesión
    GET    /api/logs                últimas líneas del log (filtros)
    GET    /api/metricas            turnos por ruta, tokens y latencias
    GET    /api/ventas.csv          pedidos pagados en CSV
"""
from __future__ import annotations

import csv
import io
import os
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

from fastapi import FastAPI, HTTPException, Query, Request  # noqa: E402
from fastapi.responses import FileResponse, Response, StreamingResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

import config  # noqa: E402
import db  # noqa: E402
import logs  # noqa: E402
from chat_service import ServicioChat  # noqa: E402
from limitador import LimitadorVentana  # noqa: E402
from presupuesto import PresupuestoTokens  # noqa: E402

ARRANQUE = time.time()
_SERVICIO: ServicioChat | None = None
_CANDADO_SERVICIO = threading.Lock()
LIMITADOR = LimitadorVentana(config.LIMITE_IP, config.LIMITE_SESION, config.LIMITE_VENTANA_S)


def _ip_cliente(peticion: Request) -> str:
    """IP de quien llama. X-Forwarded-For solo se respeta si hay un proxy de confianza."""
    if config.CONFIAR_PROXY:
        reenviada = peticion.headers.get("x-forwarded-for", "")
        if reenviada:
            return reenviada.split(",")[0].strip()
    return peticion.client.host if peticion.client else "desconocida"


def obtener_servicio() -> ServicioChat:
    """Se construye una sola vez (leer 3 PDFs y armar el índice cuesta).

    Con candado: dos peticiones simultáneas al arrancar no construyen dos
    servicios, que es la forma más fácil de quedarse sin memoria.
    """
    global _SERVICIO
    if _SERVICIO is None:
        with _CANDADO_SERVICIO:
            if _SERVICIO is None:
                _SERVICIO = ServicioChat()
    return _SERVICIO


@asynccontextmanager
async def ciclo_de_vida(_: FastAPI):
    """Indexa los documentos en segundo plano: el servidor abre al instante."""
    def _indexar() -> None:
        try:
            servicio = obtener_servicio()
            logs.info("corpus.indexando", chunks=len(servicio.buscador.chunks))
            total = servicio.buscador.indexar()
            info = servicio.buscador.info()
            logs.info("corpus.listo", chunks=total, motor=info["motor"])
        except Exception as exc:                       # noqa: BLE001
            logs.error("corpus.error", motivo=f"{type(exc).__name__}: {exc}")

    hilo = threading.Thread(target=_indexar, daemon=True, name="indexar-corpus")
    hilo.start()
    yield


app = FastAPI(
    title="ElectroBot — chatbot de ElectroHogar",
    description="Chatbot con FAQs, function calling, RAG con MMR y logs por turno.",
    version="1.0.0",
    lifespan=ciclo_de_vida,
)

ESTATICOS = BASE_DIR / "static"
if ESTATICOS.is_dir():
    app.mount("/static", StaticFiles(directory=ESTATICOS), name="static")


# ---------------------------------------------------------------------------
# Modelos
# ---------------------------------------------------------------------------
class ChatRequest(BaseModel):
    mensaje: str = Field(..., min_length=1, max_length=2000)
    usuario_id: str = Field(default="cliente", max_length=60)
    session_id: str = Field(default="demo", max_length=60)


class HerramientaUsada(BaseModel):
    nombre: str
    argumentos: dict[str, Any] = {}
    ok: bool = True
    ms: int = 0
    resumen: str = ""


class ChatResponse(BaseModel):
    respuesta: str
    usuario_id: str
    session_id: str
    ruta: str = "directa"
    fuente: str = ""
    faq_id: str | None = None
    similitud: float | None = None
    herramientas: list[HerramientaUsada] = []
    pedidos: list[str] = []
    pagos: list[str] = []
    documentos: list[dict[str, Any]] = []
    modo: str = "real"
    modelo: str = "—"
    endpoint: str = ""
    latencia_ms: int = 0
    tokens: list[int] = []
    turno: int = 1
    turno_id: str = ""
    aviso: str | None = None
    clasificacion: dict[str, Any] | None = None


# ---------------------------------------------------------------------------
# Rutas
# ---------------------------------------------------------------------------
def _estado_presupuesto() -> dict[str, Any]:
    """Tokens gastados hoy frente al tope; sin servicio aún se usa un presupuesto con la config."""
    servicio = _SERVICIO
    presupuesto = servicio.presupuesto if servicio is not None else PresupuestoTokens(
        config.PRESUPUESTO_TOKENS_DIA, config.PRESUPUESTO_TOKENS_SESION)
    return presupuesto.estado()


@app.get("/", include_in_schema=False)
def portada() -> Any:
    index = ESTATICOS / "index.html"
    if index.is_file():
        return FileResponse(index)
    return {"mensaje": "ElectroBot API", "docs": "/docs"}


@app.get("/api/health")
def health() -> dict[str, Any]:
    # El arranque no debe depender de leer 3 PDFs: si el servicio aún no está,
    # se informa "iniciando" en vez de bloquear la petición un minuto.
    servicio = _SERVICIO
    if servicio is None:
        return {
            "estado": "iniciando",
            "uptime_s": int(time.time() - ARRANQUE),
            "modelo": "cargando…",
            "endpoint_configurado": False,
            "corpus": {"documentos": 0, "chunks": 0, "motor": "sin indexar",
                       "aviso": None, "indexado": False, "palabras_por_chunk": [0, 0, 0]},
            "faqs": {},
            "config": config.resumen(),
            "log": str(config.LOG_ARCHIVO),
            "presupuesto": _estado_presupuesto(),
            **db.estadisticas(),
        }
    endpoints = getattr(servicio.router, "endpoints", []) or []
    corpus = servicio.buscador.info()
    return {
        "estado": "ok",
        "uptime_s": int(time.time() - ARRANQUE),
        "modelo": getattr(endpoints[0], "modelo", "sin modelo") if endpoints else "sin modelo",
        "endpoint_configurado": bool(endpoints),
        "corpus": {"documentos": len(corpus["documentos"]), "chunks": corpus["chunks"],
                   "motor": corpus["motor"], "aviso": corpus["aviso"],
                   "indexado": corpus["indexado"],
                   "palabras_por_chunk": corpus["palabras_por_chunk"]},
        "faqs": servicio.faq.info(),
        "config": config.resumen(),
        "log": str(config.LOG_ARCHIVO),
        "presupuesto": _estado_presupuesto(),
        **db.estadisticas(),
    }


@app.get("/api/productos")
def productos(consulta: str = "", categoria: str | None = None, limite: int = 20,
              marca: str | None = None, precio_max: float | None = None,
              precio_min: float | None = None, clase_energetica: str | None = None,
              solo_con_stock: bool = False) -> dict[str, Any]:
    items = db.buscar_productos(consulta, categoria, limite, precio_max=precio_max,
                                precio_min=precio_min, marca=marca,
                                clase_energetica=clase_energetica,
                                solo_con_stock=solo_con_stock, maximo=60)
    return {"total": len(items), "productos": items}


@app.get("/api/productos/{codigo}")
def producto(codigo: str) -> dict[str, Any]:
    """Ficha técnica completa de un producto."""
    ficha = db.obtener_producto(codigo, detalle=True)
    if ficha is None:
        raise HTTPException(status_code=404, detail=f"No existe el producto {codigo!r}.")
    return ficha


@app.get("/api/pedidos/{usuario_id}")
def pedidos(usuario_id: str) -> dict[str, Any]:
    items = db.pedidos_de(usuario_id)
    return {
        "usuario_id": usuario_id,
        "total": len(items),
        "pendiente": round(sum(p["total"] for p in items if p["estado"] == "reservado"), 2),
        "pagado": round(sum(p["total"] for p in items if p["estado"] == "pagado"), 2),
        "pedidos": items,
    }


@app.get("/api/politicas")
def politicas() -> dict[str, Any]:
    info = obtener_servicio().buscador.info()
    return {"total": len(info["documentos"]), "documentos": info["documentos"],
            "chunks": info["chunks"], "motor": info["motor"]}


@app.post("/api/chat", response_model=ChatResponse)
def chat(peticion: ChatRequest, request: Request) -> ChatResponse:
    ip = _ip_cliente(request)
    decision = LIMITADOR.comprobar(ip, peticion.session_id)
    if not decision.permitido:
        logs.aviso("limite.excedido", motivo=decision.motivo, ip=ip,
                   sesion=peticion.session_id, reintentar_s=decision.reintentar_en_s)
        raise HTTPException(
            status_code=429,
            detail=(f"Demasiadas solicitudes ({'desde tu red' if decision.motivo == 'ip' else 'en esta sesión'}). "
                    f"Intenta de nuevo en {decision.reintentar_en_s} s."),
            headers={"Retry-After": str(decision.reintentar_en_s)},
        )
    try:
        resultado = obtener_servicio().responder(peticion.mensaje, peticion.usuario_id,
                                       peticion.session_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return ChatResponse(**resultado.to_dict())


@app.get("/api/sesion/{session_id}")
def sesion(session_id: str, limite: int = 50) -> dict[str, Any]:
    items = db.mensajes_de(session_id, limite)
    return {"session_id": session_id, "total": len(items), "mensajes": items}


@app.delete("/api/sesiones/{session_id}")
def borrar_sesion(session_id: str) -> dict[str, Any]:
    borrados = obtener_servicio().reiniciar(session_id)
    logs.info("sesion.borrada", sesion=session_id, mensajes=borrados)
    return {"session_id": session_id, "borrados": borrados}


@app.get("/api/logs")
def ver_logs(n: int = Query(default=80, ge=1, le=500), nivel: str | None = None,
             turno: str | None = None) -> dict[str, Any]:
    eventos = logs.leer(limite=n, nivel=nivel, turno=turno)
    return {"archivo": str(config.LOG_ARCHIVO), "nivel_minimo": config.LOG_NIVEL,
            "total": len(eventos), "eventos": eventos}


@app.get("/api/metricas")
def metricas() -> dict[str, Any]:
    return db.metricas()


@app.get("/api/ventas.csv")
def ventas_csv(usuario_id: str | None = None) -> StreamingResponse:
    filas = db.ventas_de(usuario_id)
    buffer = io.StringIO()
    escritor = csv.writer(buffer, delimiter=";")
    escritor.writerow(["pedido", "usuario", "codigo", "producto", "cantidad",
                       "precio_unitario", "total", "estado", "creado_en"])
    for fila in filas:
        escritor.writerow([fila["pedido_id"], fila["usuario_id"], fila["codigo"],
                           fila["nombre"], fila["cantidad"], fila["precio_unitario"],
                           fila["total"], fila["estado"], fila["creado_en"]])
    salida = Response(content=buffer.getvalue(), media_type="text/csv; charset=utf-8",
                      headers={"Content-Disposition": "attachment; filename=ventas.csv"})
    return salida


if __name__ == "__main__":
    import uvicorn

    puerto = int(os.getenv("PORT", "8032"))
    print(f"ElectroBot — ElectroHogar en http://127.0.0.1:{puerto}")
    uvicorn.run("app:app", host="127.0.0.1", port=puerto, reload=False)
