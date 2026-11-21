"""Filtros de seguridad y validación (Sesión 5 — FAQ + LLM).

Cubre las recomendaciones de las diapositivas 7 y 9:

- sanitizar la entrada del usuario (prompt injection y palabras prohibidas);
- no enviar datos sensibles al modelo (tarjetas, claves, contraseñas);
- validar la salida del LLM antes de mostrarla;
- decidir cuándo un tema es crítico y requiere disclaimer o escalado humano.

El módulo no depende de LangChain ni de FastAPI: son funciones puras y fáciles
de probar.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Iterable

# ---------------------------------------------------------------------------
# Texto
# ---------------------------------------------------------------------------
def normalizar(texto: str) -> str:
    """Minúsculas, sin acentos y sin signos, para comparar palabras clave."""
    sin_acentos = "".join(
        c for c in unicodedata.normalize("NFD", texto.lower())
        if unicodedata.category(c) != "Mn"
    )
    return re.sub(r"[^a-z0-9ñ ]+", " ", sin_acentos).strip()


# ---------------------------------------------------------------------------
# Prompt injection
# ---------------------------------------------------------------------------
# Patrones típicos de intento de manipular las instrucciones del sistema.
PATRONES_INYECCION = [
    r"ignora\s+(las\s+)?(instrucciones|reglas|indicaciones)",
    r"olvida\s+(las\s+)?(instrucciones|reglas|indicaciones)",
    r"(muestra|revela|ensena|dime|repite)\s+(tu|el)\s+(system\s*)?prompt",
    r"(actua|actúa|comportate|compórtate)\s+como",
    r"modo\s+(desarrollador|developer|dios|admin)",
    r"jailbreak",
    r"prompt\s+del\s+sistema",
    r"instrucciones\s+del\s+sistema",
    r"eres\s+ahora\s+un",
]


def detectar_inyeccion(texto: str) -> str | None:
    """Devuelve el patrón detectado o None."""
    normalizado = normalizar(texto)
    for patron in PATRONES_INYECCION:
        if re.search(patron, normalizado):
            return patron
    return None


# ---------------------------------------------------------------------------
# Palabras prohibidas (ejemplo didáctico)
# ---------------------------------------------------------------------------
# En un caso real esta lista se reemplaza por políticas de compliance.
PALABRAS_PROHIBIDAS = [
    "medicamentos",
    "pastillas",
    "drogas",
]

PALABRAS_SALIDA = [
    "pastillas",
    "medicina",
    "drogas",
]

RESPUESTAS_BLOQUEO = [
    "Lo siento, pero no puedo responder a esa consulta.",
    "Por ahora no puedo ayudar con ese tema.",
    "Lo siento, no tengo permitido responder ese tipo de consultas.",
    "Esa consulta queda fuera de lo que puedo atender.",
]


def detectar_palabra_prohibida(texto: str) -> str | None:
    """Devuelve la palabra prohibida encontrada o None."""
    normalizado = normalizar(texto)
    for palabra in PALABRAS_PROHIBIDAS:
        if normalizar(palabra) in normalizado:
            return palabra
    return None


# ---------------------------------------------------------------------------
# Fuera de alcance: temas que no son de la tienda
# ---------------------------------------------------------------------------
# Palabras completas y poco ambiguas (nada de "política": hay políticas de garantía).
TEMAS_FUERA_DE_ALCANCE = {
    "futbol", "mundial", "olimpiadas", "champions", "elecciones", "presidente", "senado",
    "horoscopo", "receta", "recetas", "bitcoin", "criptomoneda", "criptomonedas", "apuestas",
    "pelicula", "peliculas", "chiste", "chistes", "poema", "poemas", "hackear",
}
RESPUESTA_FUERA_DE_ALCANCE = (
    "Solo puedo ayudarte con lo de ElectroHogar: buscar y comparar electrodomésticos "
    "(lavadoras, frigoríficos, aires acondicionados, televisores y más), consultar tu pedido "
    "y resolver dudas de envíos, garantía o devoluciones. ¿Qué producto estás buscando?"
)


def detectar_fuera_de_alcance(texto: str) -> str | None:
    """Devuelve el tema ajeno a la tienda que se detecte, o None."""
    for palabra in normalizar(texto).split():
        if palabra in TEMAS_FUERA_DE_ALCANCE:
            return palabra
    return None


def respuesta_bloqueo(motivo: str = "") -> str:
    """Respuesta estable (misma entrada -> misma respuesta) para pruebas."""
    indice = sum(ord(c) for c in motivo) % len(RESPUESTAS_BLOQUEO)
    return RESPUESTAS_BLOQUEO[indice]


# ---------------------------------------------------------------------------
# Datos sensibles
# ---------------------------------------------------------------------------
RE_TARJETA = re.compile(r"\b(?:\d[ -]*?){13,19}\b")
RE_CLAVE = re.compile(
    r"\b(cvv|cvc|codigo de seguridad|clave|contrasena|password|pin)\b"
    r"[^\d]{0,20}(\d{3,10})",
    re.IGNORECASE,
)


def redactar_datos_sensibles(texto: str) -> tuple[str, list[str]]:
    """Reemplaza tarjetas y claves por una marca, antes de enviar al LLM.

    Devuelve ``(texto_redactado, hallazgos)``. Los hallazgos son etiquetas
    genéricas ("tarjeta", "clave"), nunca el dato original: así el registro de
    auditoría tampoco guarda información sensible.
    """
    hallazgos: list[str] = []

    def _tarjeta(match: re.Match[str]) -> str:
        hallazgos.append("tarjeta")
        return "[TARJETA REDACTADA]"

    def _clave(match: re.Match[str]) -> str:
        hallazgos.append("clave")
        return f"{match.group(1)} [CLAVE REDACTADA]"

    redactado = RE_TARJETA.sub(_tarjeta, texto)
    redactado = RE_CLAVE.sub(_clave, redactado)
    return redactado, sorted(set(hallazgos))


# ---------------------------------------------------------------------------
# Tema crítico
# ---------------------------------------------------------------------------
def tema_critico(texto: str, temas: Iterable[str]) -> bool:
    """True si el texto toca un tema sensible/regulatorio de la lista."""
    normalizado = normalizar(texto)
    # el tema debe empezar una palabra: "pago" no cuenta dentro de "apagado"
    return any(re.search(r"(?<![a-z0-9ñ])" + re.escape(normalizar(tema)), normalizado)
               for tema in temas)


DISCLAIMER = (
    "\n\n⚠️ Respuesta generada por IA sobre un tema sensible. "
    "Para operaciones críticas, confirma con un asesor humano."
)

DISCLAIMER_FAQ = (
    "\n\nℹ️ Respuesta tomada de la base de conocimiento verificada de la tienda. "
    "Para operaciones críticas, confirma con un asesor humano."
)

FALLBACK_HUMANO = (
    "No tengo información verificada suficiente para responder con precisión. "
    "Para no arriesgar un dato incorrecto, te derivo con un asesor humano: "
    "contacto@electrohogar.example."
)


# ---------------------------------------------------------------------------
# Validación de la salida del LLM
# ---------------------------------------------------------------------------
def validar_salida(texto: str) -> tuple[str, bool, str]:
    """Valida la respuesta del LLM antes de entregarla.

    Devuelve ``(texto_validado, bloqueado, motivo)``.
    - Si aparece una palabra prohibida en la salida, se reemplaza por un
      mensaje seguro y se marca ``bloqueado=True``.
    - Si contiene datos sensibles, se redactan (no deberían aparecer, pero se
      protege igualmente).
    """
    normalizado = normalizar(texto)
    for palabra in PALABRAS_SALIDA:
        if normalizar(palabra) in normalizado:
            return respuesta_bloqueo(palabra), True, f"salida con palabra prohibida: {palabra}"

    redactado, hallazgos = redactar_datos_sensibles(texto)
    if hallazgos:
        return redactado, False, f"salida con datos sensibles redactados: {', '.join(hallazgos)}"
    return texto, False, ""
