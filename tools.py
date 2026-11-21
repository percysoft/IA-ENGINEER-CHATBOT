"""tools.py — herramientas que el modelo puede ejecutar (function calling).

Cada herramienta declara su esquema JSON y su ejecutor. Los ejecutores **nunca
lanzan**: devuelven `{"error": ...}` para que el modelo pueda explicar el fallo
al cliente en vez de romper la conversación.

El `usuario_id` no lo elige el modelo: viene de la sesión. Así un cliente no
puede reservar pedidos a nombre de otro cambiando un argumento.
"""
from __future__ import annotations

from typing import Any, Callable

import comparador
import db
import envio
import rag_service

ESQUEMAS: list[dict[str, Any]] = [
    {
        "name": "buscar_productos",
        "description": "Busca electrodomésticos del catálogo por texto, categoría, marca, precio o "
                       "clase energética. Úsala antes de reservar si no conoces el código exacto. "
                       "Para 'menos de 450' usa precio_max, no pongas el número en la consulta.",
        "parameters": {
            "type": "object",
            "properties": {
                "consulta": {"type": "string",
                             "description": "Texto libre: 'lavadora', 'nevera pequeña', 'Siemens', 'LAV-2903304'"},
                "categoria": {"type": "string",
                              "description": "lavadora, lavasecadora, lavavajillas, frigorifico, "
                                             "aire_acondicionado, calentador_agua, television, "
                                             "tableta, telefono, fuente_luminosa"},
                "marca": {"type": "string", "description": "Ej. Candy, Siemens, KOMFOTTEU"},
                "precio_max": {"type": "number", "description": "Precio máximo en USD"},
                "precio_min": {"type": "number", "description": "Precio mínimo en USD"},
                "clase_energetica": {"type": "string",
                                     "description": "A, B, C, D, E, F, G (aire: A+, A++)"},
                "solo_con_stock": {"type": "boolean",
                                   "description": "true para excluir lo agotado"},
                "limite": {"type": "integer", "minimum": 1, "maximum": 20},
            },
            "required": [],
        },
    },
    {
        "name": "ficha_producto",
        "description": "Devuelve la ficha técnica completa de UN producto (medidas, consumo, "
                       "ruido, capacidad, etc.) según su ficha oficial de etiquetado energético. "
                       "Úsala cuando pregunten por especificaciones concretas.",
        "parameters": {
            "type": "object",
            "properties": {"codigo": {"type": "string", "description": "Ej. LAV-2903304"}},
            "required": ["codigo"],
        },
    },
    {
        "name": "comparar_productos",
        "description": "Compara de 2 a 4 modelos de la MISMA categoría y dice cuál es mejor en "
                       "consumo, ruido, capacidad, etc. según sus fichas oficiales. Úsala "
                       "cuando pidan comparar, o elegir entre varios modelos concretos.",
        "parameters": {
            "type": "object",
            "properties": {"codigos": {"type": "array", "items": {"type": "string"},
                                       "minItems": 2, "maxItems": 4,
                                       "description": "Códigos, ej. ['LAV-2903304','LAV-2900931']"}},
            "required": ["codigos"],
        },
    },
    {
        "name": "recomendar_productos",
        "description": "Recomienda los mejores modelos de una categoría según un criterio: "
                       "consumo (el que menos gasta), ruido, clase (eficiencia energética), "
                       "capacidad, autonomia, agua o precio. Úsala para '¿cuál es el más "
                       "eficiente / silencioso / barato?'. Calcula con las fichas, no de memoria.",
        "parameters": {
            "type": "object",
            "properties": {
                "categoria": {"type": "string",
                              "description": "lavadora, lavasecadora, lavavajillas, frigorifico, "
                                             "aire_acondicionado, calentador_agua, television, "
                                             "tableta, telefono, fuente_luminosa"},
                "criterio": {"type": "string",
                             "description": "consumo, ruido, clase, capacidad, autonomia, agua o precio"},
                "precio_max": {"type": "number", "description": "Presupuesto máximo en USD"},
                "solo_con_stock": {"type": "boolean"},
                "limite": {"type": "integer", "minimum": 1, "maximum": 10},
            },
            "required": ["categoria"],
        },
    },
    {
        "name": "consultar_stock",
        "description": "Devuelve cuántas unidades quedan de un producto concreto (por código).",
        "parameters": {
            "type": "object",
            "properties": {"codigo": {"type": "string", "description": "Código del producto"}},
            "required": ["codigo"],
        },
    },
    {
        "name": "reservar_pedido",
        "description": "Reserva unidades de un producto para el cliente actual. "
                       "Descuenta stock y crea el pedido. Solo después de confirmar "
                       "producto y cantidad con el cliente.",
        "parameters": {
            "type": "object",
            "properties": {
                "codigo": {"type": "string", "description": "Código del producto"},
                "cantidad": {"type": "integer", "minimum": 1,
                             "description": "Unidades a reservar"},
            },
            "required": ["codigo", "cantidad"],
        },
    },
    {
        "name": "cotizar_envio",
        "description": "Cotiza el costo de ENVÍO (en soles, S/) a un distrito de Lima según la política de la "
                       "tienda: base del distrito + S/ 20 por cada equipo pesado + S/ 10 por cada nivel de "
                       "escalera y equipo pesado (hasta 3 niveles). Necesita los modelos (códigos) y el distrito. "
                       "Si hay un equipo pesado y no sabes el acceso, la herramienta te devuelve la pregunta que "
                       "debes hacer al cliente. El precio de los productos NO está incluido. No calcules el envío "
                       "de memoria: usa esta herramienta.",
        "parameters": {
            "type": "object",
            "properties": {
                "distrito": {"type": "string", "description": "Ej. San Borja, Surco, SJL, Miraflores"},
                "productos": {"type": "array", "minItems": 1,
                              "items": {"type": "object",
                                        "properties": {"codigo": {"type": "string", "description": "Ej. LAV-2903304"},
                                                       "cantidad": {"type": "integer", "minimum": 1}},
                                        "required": ["codigo"]}},
                "niveles_por_escalera": {"type": "integer", "minimum": 0,
                                         "description": "Niveles que se suben A PIE con cada equipo: 0 si se entrega en "
                                                        "el ingreso o hay ascensor apto. Del piso 1 al piso 4 son 3 "
                                                        "niveles; piso 3 sin ascensor = 2. Omítelo si no lo sabes."},
                "no_pasa_por_el_acceso": {"type": "boolean",
                                          "description": "true si el cliente dice que el equipo no pasa por el acceso"},
            },
            "required": ["distrito", "productos"],
        },
    },
    {
        "name": "mis_pedidos",
        "description": "Lista TODOS los pedidos del cliente actual (id, producto, total y estado: "
                       "reservado, pagado o cancelado). Úsala cuando diga «mi pedido», «págala» o "
                       "«cancélalo» sin dar el id, y no lo recuerdes de la conversación: consúltalo aquí.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "consultar_pedido",
        "description": "Devuelve el estado, el total y el detalle de un pedido por su id.",
        "parameters": {
            "type": "object",
            "properties": {"pedido_id": {"type": "string", "description": "Ej. PED-1A2B3C4D"}},
            "required": ["pedido_id"],
        },
    },
    {
        "name": "cancelar_pedido",
        "description": "Cancela un pedido reservado y devuelve las unidades al stock.",
        "parameters": {
            "type": "object",
            "properties": {"pedido_id": {"type": "string"}},
            "required": ["pedido_id"],
        },
    },
    {
        "name": "cobrar_pedido",
        "description": "Cobra un pedido reservado del cliente actual. Métodos: tarjeta, "
                       "efectivo o transferencia. Un pedido no se cobra dos veces.",
        "parameters": {
            "type": "object",
            "properties": {
                "pedido_id": {"type": "string", "description": "Ej. PED-1A2B3C4D"},
                "metodo": {"type": "string",
                           "enum": ["tarjeta", "efectivo", "transferencia"]},
            },
            "required": ["pedido_id", "metodo"],
        },
    },
    {
        "name": "buscar_politica",
        "description": "Busca en los documentos de la tienda: políticas de envíos, devoluciones, "
                       "garantía, pagos y servicio técnico, y las guías para leer la etiqueta "
                       "energética y elegir un electrodoméstico.",
        "parameters": {
            "type": "object",
            "properties": {"pregunta": {"type": "string"}},
            "required": ["pregunta"],
        },
    },
]


class Herramientas:
    """Agrupa los ejecutores para poder inyectar el usuario de la sesión."""

    def __init__(self, buscador: "rag_service.BuscadorDocumentos | None" = None) -> None:
        self.buscador = buscador or rag_service.BuscadorDocumentos()

    # -- ejecutores --------------------------------------------------------
    def _buscar_productos(self, consulta: str = "", categoria: str | None = None,
                          limite: int = 5, marca: str | None = None,
                          precio_max: float | None = None, precio_min: float | None = None,
                          clase_energetica: str | None = None, solo_con_stock: bool = False,
                          **_: Any) -> dict[str, Any]:
        productos = db.buscar_productos(
            consulta or "", categoria, limite or 5, precio_max=precio_max,
            precio_min=precio_min, marca=marca, clase_energetica=clase_energetica,
            solo_con_stock=bool(solo_con_stock))
        return {"encontrados": len(productos), "productos": productos}

    def _comparar_productos(self, codigos: list[str] | None = None, **_: Any) -> dict[str, Any]:
        return comparador.comparar(codigos or [])

    def _recomendar_productos(self, categoria: str = "", criterio: str = "consumo",
                              precio_max: float | None = None, solo_con_stock: bool = False,
                              limite: int = 3, **_: Any) -> dict[str, Any]:
        return comparador.recomendar(categoria, criterio, precio_max=precio_max,
                                     solo_con_stock=bool(solo_con_stock), limite=limite or 3)

    def _ficha_producto(self, codigo: str = "", **_: Any) -> dict[str, Any]:
        producto = db.obtener_producto(codigo, detalle=True)
        if producto is None:
            return {"error": f"No existe el producto {codigo!r}."}
        return producto

    def _consultar_stock(self, codigo: str = "", **_: Any) -> dict[str, Any]:
        producto = db.obtener_producto(codigo)
        if producto is None:
            return {"error": f"No existe el producto {codigo!r}."}
        return {"codigo": producto["codigo"], "nombre": producto["nombre"],
                "stock": producto["stock"], "precio": producto["precio"]}

    def _reservar_pedido(self, usuario_id: str, codigo: str = "", cantidad: int = 1,
                         **_: Any) -> dict[str, Any]:
        try:
            return db.reservar_pedido(usuario_id, codigo, int(cantidad))
        except db.ErrorPedido as exc:
            return {"error": str(exc)}

    def _cotizar_envio(self, distrito: str = "", productos: list[Any] | None = None,
                       niveles_por_escalera: int | None = None, no_pasa_por_el_acceso: bool = False,
                       **_: Any) -> dict[str, Any]:
        return envio.cotizar(distrito, productos or [], niveles_por_escalera, bool(no_pasa_por_el_acceso))

    def _mis_pedidos(self, usuario_id: str, **_: Any) -> dict[str, Any]:
        """Pedidos del cliente de la sesión (el usuario lo fija la sesión, no el modelo)."""
        pedidos = db.pedidos_de(usuario_id)
        return {
            "total": len(pedidos),
            "pendiente_de_pago": round(sum(p["total"] for p in pedidos if p["estado"] == "reservado"), 2),
            "pagado": round(sum(p["total"] for p in pedidos if p["estado"] == "pagado"), 2),
            "pedidos": pedidos[:10],
            **({} if pedidos else {"aviso": "Este cliente todavía no tiene pedidos."}),
        }

    def _consultar_pedido(self, pedido_id: str = "", **_: Any) -> dict[str, Any]:
        pedido = db.consultar_pedido(pedido_id)
        return pedido or {"error": f"No existe el pedido {pedido_id!r}."}

    def _cancelar_pedido(self, usuario_id: str, pedido_id: str = "",
                         **_: Any) -> dict[str, Any]:
        pedido = db.consultar_pedido(pedido_id)
        if pedido is None:
            return {"error": f"No existe el pedido {pedido_id!r}."}
        if pedido["usuario_id"] != usuario_id:
            return {"error": "Ese pedido pertenece a otro cliente."}
        try:
            return db.cancelar_pedido(pedido_id)
        except db.ErrorPedido as exc:
            return {"error": str(exc)}

    def _cobrar_pedido(self, usuario_id: str, pedido_id: str = "",
                       metodo: str = "tarjeta", **_: Any) -> dict[str, Any]:
        pedido = db.consultar_pedido(pedido_id)
        if pedido is None:
            return {"error": f"No existe el pedido {pedido_id!r}."}
        if pedido["usuario_id"] != usuario_id:
            return {"error": "Ese pedido pertenece a otro cliente."}
        try:
            return db.registrar_pago(usuario_id, pedido_id, metodo)
        except db.ErrorPedido as exc:
            return {"error": str(exc)}

    def _buscar_politica(self, pregunta: str = "", **_: Any) -> dict[str, Any]:
        hallazgos = self.buscador.buscar(pregunta, k=3)
        if not hallazgos:
            return {"error": "No hay políticas relacionadas con esa consulta."}
        return {"hallazgos": hallazgos}

    # -- despacho ----------------------------------------------------------
    def ejecutar(self, nombre: str, argumentos: dict[str, Any],
                 usuario_id: str) -> dict[str, Any]:
        mapa: dict[str, Callable[..., dict[str, Any]]] = {
            "buscar_productos": self._buscar_productos,
            "ficha_producto": self._ficha_producto,
            "comparar_productos": self._comparar_productos,
            "recomendar_productos": self._recomendar_productos,
            "consultar_stock": self._consultar_stock,
            "reservar_pedido": self._reservar_pedido,
            "cotizar_envio": self._cotizar_envio,
            "mis_pedidos": self._mis_pedidos,
            "consultar_pedido": self._consultar_pedido,
            "cancelar_pedido": self._cancelar_pedido,
            "cobrar_pedido": self._cobrar_pedido,
            "buscar_politica": self._buscar_politica,
        }
        ejecutor = mapa.get(nombre)
        if ejecutor is None:
            return {"error": f"Herramienta desconocida: {nombre!r}"}
        try:
            return ejecutor(usuario_id=usuario_id, **(argumentos or {}))
        except TypeError as exc:
            return {"error": f"Argumentos inválidos para {nombre}: {exc}"}
        except Exception as exc:  # noqa: BLE001 - nunca tumbar el turno
            return {"error": f"{type(exc).__name__}: {exc}"}


def esquemas() -> list[dict[str, Any]]:
    return ESQUEMAS


__all__ = ["ESQUEMAS", "Herramientas", "esquemas"]
