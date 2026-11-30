"""db.py — base de datos del producto (SQLite, sin dependencias externas).

Tablas: productos (semilla del catálogo), usuarios y pedidos.
La reserva de un pedido es atómica: descuenta stock y crea el pedido en la
misma transacción, así dos reservas simultáneas no venden lo mismo dos veces.
"""
from __future__ import annotations

import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

BASE_DIR = Path(__file__).resolve().parent
RUTA_DB = Path(os.getenv("DB_PATH", "data/tienda.db"))
if not RUTA_DB.is_absolute():
    RUTA_DB = BASE_DIR / RUTA_DB

ESQUEMA = """
create table if not exists productos (
    codigo           text primary key,
    nombre           text not null,
    categoria        text not null,
    precio           real not null,
    specs            text not null,
    stock            integer not null,
    marca            text not null default '',
    modelo           text not null default '',
    clase_energetica text,
    codigo_eprel     integer,
    ficha_pdf        text,
    specs_json       text not null default '{}',
    es_pesado        integer,           -- 1 pesado · 0 ligero · NULL pendiente de verificar (envío)
    es_pesado_origen text,
    garantia_meses   integer            -- garantía que declara el proveedor en su ficha; NULL si no figura
);
create table if not exists usuarios (
    id          text primary key,
    nombre      text,
    email       text,
    creado_en   text not null
);
create table if not exists pedidos (
    id              text primary key,
    usuario_id      text not null references usuarios(id),
    codigo          text not null references productos(codigo),
    cantidad        integer not null,
    precio_unitario real not null,
    total           real not null,
    estado          text not null,          -- reservado | cancelado
    creado_en       text not null
);
create index if not exists idx_pedidos_usuario on pedidos(usuario_id);
create table if not exists pagos (
    id          text primary key,
    pedido_id   text not null references pedidos(id),
    metodo      text not null,              -- tarjeta | efectivo | transferencia
    monto       real not null,
    estado      text not null,              -- aprobado | rechazado
    creado_en   text not null
);
create table if not exists mensajes (
    id                   text primary key,
    turno_id             text not null,
    sesion_id            text not null,
    usuario_id           text not null,
    rol                  text not null,     -- user | assistant
    contenido_redactado  text not null,     -- SIEMPRE redactado, nunca el valor original
    ruta                 text,              -- faq | rag | herramientas | directa | filtro
    fuente               text,
    faq_id               text,
    similitud            real,
    tokens_entrada       integer default 0,
    tokens_salida        integer default 0,
    latencia_ms          integer default 0,
    herramientas_json    text,
    creado_en            text not null
);
create index if not exists idx_mensajes_sesion on mensajes(sesion_id);
create index if not exists idx_mensajes_turno on mensajes(turno_id);
create index if not exists idx_mensajes_creado on mensajes(creado_en);
"""


def _ahora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def conectar() -> Iterator[sqlite3.Connection]:
    """Conexión con filas tipo dict y transacción por bloque."""
    RUTA_DB.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(RUTA_DB, timeout=10, isolation_level=None)
    con.row_factory = sqlite3.Row
    try:
        con.execute("pragma journal_mode=WAL")
        con.execute("pragma foreign_keys=on")
        yield con
    finally:
        con.close()


# Columnas añadidas al esquema original (una base creada antes no las tiene).
COLUMNAS_NUEVAS = {
    "marca": "text not null default ''",
    "modelo": "text not null default ''",
    "clase_energetica": "text",
    "codigo_eprel": "integer",
    "ficha_pdf": "text",
    "specs_json": "text not null default '{}'",
    "es_pesado": "integer",
    "es_pesado_origen": "text",
    "garantia_meses": "integer",
}


def _migrar(con: sqlite3.Connection) -> bool:
    """Añade las columnas que falten. Devuelve True si la base traía el catálogo viejo.

    Un catálogo viejo (productos sin `marca`) no se puede conservar: sus códigos ya no
    existen, así que se vacían pedidos y pagos para recargar el catálogo vigente.
    """
    existentes = {f["name"] for f in con.execute("pragma table_info(productos)").fetchall()}
    for columna, definicion in COLUMNAS_NUEVAS.items():
        if columna not in existentes:
            con.execute(f"alter table productos add column {columna} {definicion}")
    return bool(con.execute(
        "select count(*) from productos where marca = ''").fetchone()[0])


def _fila_catalogo(p: dict[str, Any]) -> dict[str, Any]:
    """Producto del JSON -> parámetros de insert (con valores por defecto)."""
    return {
        "codigo": p["codigo"], "nombre": p["nombre"], "categoria": p["categoria"],
        "precio": p["precio"], "specs": p["specs"], "stock": p["stock"],
        "marca": p.get("marca", ""), "modelo": p.get("modelo", ""),
        "clase_energetica": p.get("clase_energetica"), "codigo_eprel": p.get("codigo_eprel"),
        "ficha_pdf": p.get("ficha_pdf"),
        "specs_json": json.dumps(p.get("specs_detalle", {}), ensure_ascii=False),
        "es_pesado": None if p.get("es_pesado") is None else int(bool(p["es_pesado"])),
        "es_pesado_origen": p.get("es_pesado_origen"),
        "garantia_meses": p.get("garantia_proveedor_meses"),
    }


def inicializar(recargar_catalogo: bool = False) -> dict[str, int]:
    """Crea el esquema, migra una base antigua y carga el catálogo si la tabla está vacía."""
    with open(BASE_DIR / "data" / "catalogo.json", encoding="utf-8") as f:
        catalogo = json.load(f)
    with conectar() as con:
        con.executescript(ESQUEMA)
        con.execute("begin")
        try:
            columnas = {f["name"] for f in con.execute("pragma table_info(productos)").fetchall()}
            tenia_envio = {"es_pesado", "garantia_meses"} <= columnas
            if _migrar(con):
                for tabla in ("pagos", "pedidos", "mensajes", "productos"):
                    con.execute(f"delete from {tabla}")
            hay = con.execute("select count(*) from productos").fetchone()[0]
            if recargar_catalogo:
                con.execute("delete from productos")
                hay = 0
            if hay and not tenia_envio:      # base anterior a la política de envío: se rellena sin tocar pedidos
                con.executemany(
                    "update productos set es_pesado = :es_pesado, es_pesado_origen = :es_pesado_origen, "
                    "garantia_meses = :garantia_meses where codigo = :codigo",
                    [_fila_catalogo(p) for p in catalogo["productos"]],
                )
            if not hay:
                con.executemany(
                    "insert into productos (codigo, nombre, categoria, precio, specs, stock, "
                    "marca, modelo, clase_energetica, codigo_eprel, ficha_pdf, specs_json, es_pesado, es_pesado_origen, garantia_meses) "
                    "values (:codigo, :nombre, :categoria, :precio, :specs, :stock, "
                    ":marca, :modelo, :clase_energetica, :codigo_eprel, :ficha_pdf, :specs_json, "
                    ":es_pesado, :es_pesado_origen, :garantia_meses)",
                    [_fila_catalogo(p) for p in catalogo["productos"]],
                )
            con.execute("commit")
        except Exception:
            con.execute("rollback")
            raise
    return estadisticas()


def estadisticas() -> dict[str, int]:
    with conectar() as con:
        return {
            "productos": con.execute("select count(*) from productos").fetchone()[0],
            "usuarios": con.execute("select count(*) from usuarios").fetchone()[0],
            "pedidos": con.execute("select count(*) from pedidos").fetchone()[0],
            "unidades": con.execute("select coalesce(sum(stock), 0) from productos").fetchone()[0],
            "pagos": con.execute("select count(*) from pagos").fetchone()[0],
            "mensajes": con.execute("select count(*) from mensajes").fetchone()[0],
        }


# ---------------------------------------------------------------------------
# Productos
# ---------------------------------------------------------------------------
MONEDA_CATALOGO = "USD"      # los precios del catálogo; las tarifas de envío de la política están en soles (S/)


def _fila_a_producto(fila: sqlite3.Row, detalle: bool = False) -> dict[str, Any]:
    """Producto como lo ve el bot. `detalle=True` añade la ficha técnica completa."""
    producto = {
        "codigo": fila["codigo"], "nombre": fila["nombre"],
        "categoria": fila["categoria"], "marca": fila["marca"], "modelo": fila["modelo"],
        "clase_energetica": fila["clase_energetica"], "precio": fila["precio"], "moneda": MONEDA_CATALOGO,
        "specs": fila["specs"], "stock": fila["stock"],
        "es_pesado": None if fila["es_pesado"] is None else bool(fila["es_pesado"]),
    }
    if detalle:
        producto["specs_detalle"] = json.loads(fila["specs_json"] or "{}")
        producto["ficha_pdf"] = fila["ficha_pdf"]
        producto["codigo_eprel"] = fila["codigo_eprel"]
        producto["garantia_proveedor_meses"] = fila["garantia_meses"]      # None = no figura en la ficha
    return producto


# -- búsqueda ---------------------------------------------------------------
# Palabras que no ayudan a encontrar un producto ("quiero una lavadora de menos de...").
PALABRAS_VACIAS = {
    "una", "uno", "unos", "unas", "del", "los", "las", "con", "sin", "por", "para", "que",
    "mas", "menos", "hay", "tiene", "tienen", "tienes", "quiero", "busco", "necesito", "dame",
    "dime", "muestrame", "cuanto", "cuesta", "cuestan", "precio", "precios", "disponible",
    "disponibles", "stock", "favor", "hola", "buenas", "tardes", "dias", "noches", "gracias",
    "como", "cual", "cuales", "son", "esta", "estan", "ese", "esa", "algun", "alguna",
    "modelo", "modelos", "producto", "productos", "tienda", "comprar", "ver", "otro", "otra",
}
# Lo que dice la gente -> palabra que aparece en el nombre o la categoría del catálogo.
SINONIMOS = {
    "nevera": "frigorifico", "refrigerador": "frigorifico", "refrigeradora": "frigorifico",
    "heladera": "frigorifico", "congelador": "frigorifico", "fridge": "frigorifico",
    "tele": "televisor", "televisores": "televisor", "television": "televisor", "tv": "televisor",
    "pantalla": "televisor",
    "celular": "telefono", "movil": "telefono", "smartphone": "telefono", "telefonos": "telefono",
    "tablet": "tableta", "tablets": "tableta",
    "foco": "bombilla", "lampara": "bombilla", "luz": "bombilla",
    "lavaplatos": "lavavajillas", "lavaplato": "lavavajillas",
    "termo": "calentador", "boiler": "calentador", "calefon": "calentador", "terma": "calentador",
    "split": "aire", "climatizador": "aire", "acondicionado": "aire",
    "secadora": "lavasecadora",
}
# Categoría que el bot puede pedir -> clave del catálogo.
ALIAS_CATEGORIA = {
    "lavadora": "lavadora", "lavasecadora": "lavasecadora", "lavavajillas": "lavavajillas",
    "frigorifico": "frigorifico", "aire": "aire_acondicionado",
    "aire_acondicionado": "aire_acondicionado", "calentador": "calentador_agua",
    "calentador_agua": "calentador_agua", "calentador_de_agua": "calentador_agua",
    "televisor": "television", "television": "television", "tableta": "tableta",
    "telefono": "telefono", "telefono_inteligente": "telefono", "bombilla": "fuente_luminosa",
    "fuente_luminosa": "fuente_luminosa",
}


def _sin_tildes(texto: str) -> str:
    import unicodedata
    descompuesto = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in descompuesto if unicodedata.category(c) != "Mn")


def _raiz(palabra: str) -> str:
    """'lavadoras' -> 'lavadora', 'televisores' -> 'televisor' (basta para buscar)."""
    for sufijo in ("es", "s"):
        if len(palabra) > 4 and palabra.endswith(sufijo):
            return palabra[: -len(sufijo)]
    return palabra


def _tokens(consulta: str) -> list[str]:
    import re
    salida: list[str] = []
    for palabra in re.split(r"\W+", _sin_tildes(consulta or "")):
        if len(palabra) < 3 or palabra in PALABRAS_VACIAS:
            continue
        palabra = SINONIMOS.get(palabra) or SINONIMOS.get(_raiz(palabra)) or _raiz(palabra)
        if palabra not in salida:
            salida.append(palabra)
    return salida


def _coincide(token: str, texto: str) -> bool:
    """Una palabra coincide como fragmento; un número solo si es el número completo."""
    import re
    if token.isdigit():
        return re.search(rf"(?<!\d){token}(?!\d)", texto) is not None
    return token in texto


def menciona_producto(texto: str) -> bool:
    """True si el texto nombra una marca, un modelo o un código del catálogo ("Neff", "SN97E801CE")."""
    import re
    palabras = {p for p in re.split(r"\W+", _sin_tildes(texto or "")) if len(p) >= 3}
    if not palabras:
        return False
    with conectar() as con:
        filas = con.execute("select marca, modelo, codigo from productos").fetchall()
    for fila in filas:
        vocab = {t for campo in (fila["marca"], fila["modelo"], fila["codigo"])
                 for t in re.split(r"\W+", _sin_tildes(campo)) if len(t) >= 3}
        if palabras & vocab:
            return True
    return False


def extraer_precio_max(mensaje: str) -> tuple[float | None, str]:
    """'lavadoras de menos de 400' -> (400.0, 'lavadoras de'). Para el modo demo."""
    import re
    patron = re.compile(r"(?:menos de|menor a|menor que|hasta|m[aá]ximo|por debajo de|bajo)\s*\$?\s*(\d+(?:[.,]\d+)?)",
                        re.IGNORECASE)
    m = patron.search(mensaje or "")
    if not m:
        return None, mensaje
    numero = m.group(1)
    if re.fullmatch(r"\d{1,3}(,\d{3})+", numero):        # "1,500" es mil quinientos
        numero = numero.replace(",", "")
    return float(numero.replace(",", ".")), (mensaje[:m.start()] + mensaje[m.end():]).strip()


def categoria_canonica(categoria: str | None) -> str | None:
    """'Aire acondicionado' / 'nevera' / 'tv' -> clave de categoría del catálogo."""
    if not categoria:
        return None
    clave = _sin_tildes(categoria).strip().replace(" ", "_")
    clave = SINONIMOS.get(clave, clave)
    clave = ALIAS_CATEGORIA.get(clave) or ALIAS_CATEGORIA.get(_raiz(clave))
    return clave or _sin_tildes(categoria).strip().replace(" ", "_")


def buscar_productos(consulta: str = "", categoria: str | None = None, limite: int = 5,
                     precio_max: float | None = None, precio_min: float | None = None,
                     marca: str | None = None, clase_energetica: str | None = None,
                     solo_con_stock: bool = False,
                     exigir_consulta: bool = False, maximo: int = 20) -> list[dict[str, Any]]:
    """Busca productos por texto libre y filtros; ordena por relevancia y luego por precio.

    `exigir_consulta=True` devuelve [] si el texto no trae ninguna palabra útil (así un
    saludo no lista todo el catálogo).
    """
    limite = max(1, min(int(limite or 5), maximo))     # el modelo recibe como mucho 20; la API de catálogo, 60
    with conectar() as con:
        filas = [_fila_a_producto(f) for f in con.execute("select * from productos").fetchall()]

    clave = categoria_canonica(categoria)
    if clave:
        filas = [f for f in filas if f["categoria"] == clave]
    if marca:
        filas = [f for f in filas if _sin_tildes(marca) in _sin_tildes(f["marca"])]
    if clase_energetica:
        filas = [f for f in filas if (f["clase_energetica"] or "").upper() == clase_energetica.upper()]
    if precio_max is not None:
        filas = [f for f in filas if f["precio"] <= float(precio_max)]
    if precio_min is not None:
        filas = [f for f in filas if f["precio"] >= float(precio_min)]
    if solo_con_stock:
        filas = [f for f in filas if f["stock"] > 0]

    palabras = _tokens(consulta)
    if palabras:
        puntuadas = []
        for f in filas:
            texto = _sin_tildes(f"{f['nombre']} {f['categoria'].replace('_', ' ')} {f['marca']} "
                                f"{f['modelo']} {f['codigo']} {f['specs']}")
            aciertos = sum(1 for p in palabras if _coincide(p, texto))
            if aciertos:
                puntuadas.append((aciertos, f))
        puntuadas.sort(key=lambda par: (-par[0], par[1]["precio"]))
        return [f for _, f in puntuadas][:limite]
    if exigir_consulta and not (clave or marca or clase_energetica
                                or precio_max is not None or precio_min is not None):
        return []
    return sorted(filas, key=lambda f: f["precio"])[:limite]


def obtener_producto(codigo: str, detalle: bool = False) -> dict[str, Any] | None:
    with conectar() as con:
        fila = con.execute("select * from productos where upper(codigo) = upper(?)",
                           (codigo,)).fetchone()
        return _fila_a_producto(fila, detalle) if fila else None


def stock_de(codigo: str) -> int | None:
    producto = obtener_producto(codigo)
    return None if producto is None else producto["stock"]


# ---------------------------------------------------------------------------
# Usuarios
# ---------------------------------------------------------------------------
def asegurar_usuario(usuario_id: str, nombre: str = "") -> dict[str, Any]:
    """Crea el usuario si no existe y lo devuelve."""
    usuario_id = (usuario_id or "anonimo").strip()
    with conectar() as con:
        con.execute("begin")
        try:
            con.execute(
                "insert into usuarios (id, nombre, email, creado_en) values (?, ?, ?, ?) "
                "on conflict(id) do nothing",
                (usuario_id, nombre or usuario_id, None, _ahora()),
            )
            fila = con.execute("select * from usuarios where id = ?", (usuario_id,)).fetchone()
            con.execute("commit")
        except Exception:
            con.execute("rollback")
            raise
    return {"id": fila["id"], "nombre": fila["nombre"], "creado_en": fila["creado_en"]}


# ---------------------------------------------------------------------------
# Pedidos
# ---------------------------------------------------------------------------
def _fila_a_pedido(fila: sqlite3.Row) -> dict[str, Any]:
    return {
        "pedido_id": fila["id"], "usuario_id": fila["usuario_id"],
        "codigo": fila["codigo"], "nombre": fila["nombre"],
        "cantidad": fila["cantidad"], "precio_unitario": fila["precio_unitario"],
        "total": fila["total"], "estado": fila["estado"], "creado_en": fila["creado_en"],
    }


class ErrorPedido(ValueError):
    """Pedido rechazado: producto inexistente, sin stock o pedido no cancelable."""


def reservar_pedido(usuario_id: str, codigo: str, cantidad: int) -> dict[str, Any]:
    """Reserva unidades: crea el pedido y descuenta stock en una transacción."""
    cantidad = int(cantidad)
    if cantidad <= 0:
        raise ErrorPedido("La cantidad debe ser mayor que cero.")

    producto = obtener_producto(codigo)
    if producto is None:
        raise ErrorPedido(f"No existe el producto {codigo!r}. Usa buscar_productos.")

    asegurar_usuario(usuario_id)

    with conectar() as con:
        con.execute("begin immediate")
        try:
            # Descuento atómico: solo pasa si hay stock suficiente.
            cur = con.execute(
                "update productos set stock = stock - ? where upper(codigo) = upper(?) and stock >= ?",
                (cantidad, codigo, cantidad),
            )
            if cur.rowcount == 0:
                disponible = con.execute(
                    "select stock from productos where upper(codigo) = upper(?)", (codigo,)
                ).fetchone()["stock"]
                con.execute("rollback")
                raise ErrorPedido(
                    f"Solo quedan {disponible} unidades de {producto['nombre']} "
                    f"(pediste {cantidad})."
                )
            pedido_id = f"PED-{uuid.uuid4().hex[:8].upper()}"
            total = round(producto["precio"] * cantidad, 2)
            con.execute(
                "insert into pedidos (id, usuario_id, codigo, cantidad, precio_unitario, "
                "total, estado, creado_en) values (?, ?, ?, ?, ?, ?, 'reservado', ?)",
                (pedido_id, usuario_id, producto["codigo"], cantidad,
                 producto["precio"], total, _ahora()),
            )
            con.execute("commit")
        except ErrorPedido:
            raise
        except Exception:
            con.execute("rollback")
            raise

    return {
        "pedido_id": pedido_id, "estado": "reservado", "usuario_id": usuario_id,
        "codigo": producto["codigo"], "nombre": producto["nombre"],
        "cantidad": cantidad, "precio_unitario": producto["precio"], "total": total,
        "stock_restante": producto["stock"] - cantidad,
    }


def consultar_pedido(pedido_id: str) -> dict[str, Any] | None:
    with conectar() as con:
        fila = con.execute(
            "select p.*, pr.nombre from pedidos p join productos pr on pr.codigo = p.codigo "
            "where upper(p.id) = upper(?)", (pedido_id,)
        ).fetchone()
    return _fila_a_pedido(fila) if fila else None


def pedidos_de(usuario_id: str) -> list[dict[str, Any]]:
    with conectar() as con:
        filas = con.execute(
            "select p.*, pr.nombre from pedidos p join productos pr on pr.codigo = p.codigo "
            "where p.usuario_id = ? order by p.creado_en desc", (usuario_id,)
        ).fetchall()
    return [_fila_a_pedido(f) for f in filas]


def cancelar_pedido(pedido_id: str) -> dict[str, Any]:
    """Cancela y devuelve las unidades al stock."""
    with conectar() as con:
        con.execute("begin immediate")
        try:
            fila = con.execute("select * from pedidos where upper(id) = upper(?)",
                               (pedido_id,)).fetchone()
            if fila is None:
                con.execute("rollback")
                raise ErrorPedido(f"No existe el pedido {pedido_id!r}.")
            if fila["estado"] != "reservado":
                con.execute("rollback")
                raise ErrorPedido(
                    f"El pedido {fila['id']} está en estado {fila['estado']!r}: no se puede cancelar."
                )
            con.execute("update productos set stock = stock + ? where codigo = ?",
                        (fila["cantidad"], fila["codigo"]))
            con.execute("update pedidos set estado = 'cancelado' where id = ?", (fila["id"],))
            con.execute("commit")
        except ErrorPedido:
            raise
        except Exception:
            con.execute("rollback")
            raise
    return {"pedido_id": fila["id"], "estado": "cancelado",
            "unidades_devueltas": fila["cantidad"]}


# ---------------------------------------------------------------------------
# Pagos
# ---------------------------------------------------------------------------
METODOS = ("tarjeta", "efectivo", "transferencia")


def registrar_pago(usuario_id: str, pedido_id: str, metodo: str = "tarjeta") -> dict[str, Any]:
    """Cobra un pedido reservado. No se paga dos veces ni el pedido de otro."""
    metodo = (metodo or "tarjeta").strip().lower()
    if metodo not in METODOS:
        raise ErrorPedido(f"Método no aceptado: {'/'.join(METODOS)}.")

    with conectar() as con:
        con.execute("begin immediate")
        try:
            fila = con.execute("select * from pedidos where upper(id) = upper(?)",
                               (pedido_id,)).fetchone()
            if fila is None:
                con.execute("rollback")
                raise ErrorPedido(f"No existe el pedido {pedido_id!r}.")
            if fila["usuario_id"] != usuario_id:
                con.execute("rollback")
                raise ErrorPedido("Ese pedido pertenece a otro cliente.")
            if fila["estado"] != "reservado":
                con.execute("rollback")
                raise ErrorPedido(
                    f"El pedido {fila['id']} está en estado {fila['estado']!r}: no se puede cobrar."
                )
            pago_id = f"PAG-{uuid.uuid4().hex[:8].upper()}"
            con.execute(
                "insert into pagos (id, pedido_id, metodo, monto, estado, creado_en) "
                "values (?, ?, ?, ?, 'aprobado', ?)",
                (pago_id, fila["id"], metodo, fila["total"], _ahora()),
            )
            con.execute("update pedidos set estado = 'pagado' where id = ?", (fila["id"],))
            con.execute("commit")
        except ErrorPedido:
            raise
        except Exception:
            con.execute("rollback")
            raise

    return {"pago_id": pago_id, "pedido_id": fila["id"], "metodo": metodo,
            "monto": fila["total"], "estado": "pagado"}


def pagos_de(pedido_id: str) -> list[dict[str, Any]]:
    with conectar() as con:
        filas = con.execute("select * from pagos where pedido_id = ? order by creado_en",
                            (pedido_id,)).fetchall()
    return [dict(f) for f in filas]


def ventas_de(usuario_id: str | None = None) -> list[dict[str, Any]]:
    """Pedidos pagados (para el reporte y el CSV)."""
    sql = ("select p.*, pr.nombre from pedidos p join productos pr on pr.codigo = p.codigo "
           "where p.estado = 'pagado'")
    params: list[Any] = []
    if usuario_id:
        sql += " and p.usuario_id = ?"
        params.append(usuario_id)
    sql += " order by p.creado_en"
    with conectar() as con:
        return [_fila_a_pedido(f) for f in con.execute(sql, params).fetchall()]


# ---------------------------------------------------------------------------
# Conversación (el texto se guarda REDACTADO: nunca el valor original)
# ---------------------------------------------------------------------------
def guardar_turno(turno_id: str, sesion_id: str, usuario_id: str, mensaje: str,
                  respuesta: str, ruta: str = "", fuente: str = "", faq_id: str | None = None,
                  similitud: float | None = None, tokens: tuple[int, int] = (0, 0),
                  latencia_ms: int = 0, herramientas: list[dict[str, Any]] | None = None) -> None:
    ahora = _ahora()
    filas = [
        (f"MSG-{uuid.uuid4().hex[:10]}", turno_id, sesion_id, usuario_id, "user",
         mensaje, ruta, fuente, faq_id, similitud, 0, 0, 0, None, ahora),
        (f"MSG-{uuid.uuid4().hex[:10]}", turno_id, sesion_id, usuario_id, "assistant",
         respuesta, ruta, fuente, faq_id, similitud, int(tokens[0]), int(tokens[1]),
         int(latencia_ms),
         json.dumps(herramientas or [], ensure_ascii=False), ahora),
    ]
    with conectar() as con:
        con.executemany(
            "insert into mensajes (id, turno_id, sesion_id, usuario_id, rol, "
            "contenido_redactado, ruta, fuente, faq_id, similitud, tokens_entrada, "
            "tokens_salida, latencia_ms, herramientas_json, creado_en) "
            "values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            filas,
        )


def mensajes_de(sesion_id: str, limite: int = 50) -> list[dict[str, Any]]:
    # rowid = orden real de inserción: los turnos se reconstruyen en secuencia
    with conectar() as con:
        filas = con.execute(
            "select * from mensajes where sesion_id = ? order by rowid desc limit ?",
            (sesion_id, limite)).fetchall()
    return [dict(f) for f in reversed(filas)]


def borrar_sesion(sesion_id: str) -> int:
    with conectar() as con:
        cur = con.execute("delete from mensajes where sesion_id = ?", (sesion_id,))
    return cur.rowcount


def tokens_usados(desde: str, sesion_id: str | None = None) -> int:
    """Tokens (entrada + salida) gastados desde `desde` (UTC ISO), global o de una sesión."""
    sql = ("select coalesce(sum(tokens_entrada + tokens_salida), 0) from mensajes "
           "where rol = 'assistant' and creado_en >= ?")
    params: list[Any] = [desde]
    if sesion_id is not None:
        sql += " and sesion_id = ?"
        params.append(sesion_id)
    with conectar() as con:
        return int(con.execute(sql, params).fetchone()[0])


def metricas() -> dict[str, Any]:
    with conectar() as con:
        filas = con.execute(
            "select ruta, count(*) as turnos, sum(tokens_entrada) as entrada, "
            "sum(tokens_salida) as salida, avg(latencia_ms) as latencia "
            "from mensajes where rol = 'assistant' group by ruta order by turnos desc"
        ).fetchall()
        latencias = [f[0] for f in con.execute(
            "select latencia_ms from mensajes where rol = 'assistant' and latencia_ms > 0 "
            "order by latencia_ms").fetchall()]
    def percentil(valores: list[float], p: float) -> int:
        if not valores:
            return 0
        pos = min(len(valores) - 1, int(round((len(valores) - 1) * p)))
        return int(valores[pos])
    return {
        "por_ruta": [dict(f) for f in filas],
        "turnos": sum(f["turnos"] for f in filas),
        "tokens_entrada": sum(f["entrada"] or 0 for f in filas),
        "tokens_salida": sum(f["salida"] or 0 for f in filas),
        "latencia_p50": percentil(latencias, 0.50),
        "latencia_p95": percentil(latencias, 0.95),
    }


def reiniciar_bd() -> dict[str, int]:
    """Borra pedidos, pagos y conversación; conserva catálogo y usuarios (pruebas)."""
    with conectar() as con:
        con.execute("begin")
        try:
            con.execute("delete from pagos")
            con.execute("delete from pedidos")
            con.execute("delete from mensajes")
            con.execute("update productos set stock = 0")
            con.execute("commit")
        except Exception:
            con.execute("rollback")
            raise
    return inicializar(recargar_catalogo=True)
