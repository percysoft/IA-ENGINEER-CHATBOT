"""evaluar.py — reproduce las métricas de calidad que cita la documentación.

    python evaluar.py            # FAQ + RAG con embeddings reales (la primera vez descarga el modelo)
    python evaluar.py --rapido   # FAQ + RAG solo con TF-IDF (sin descargar nada)

Mide cuatro cosas, sin llamar a ningún modelo de lenguaje:
  1. Catálogo: cuántos productos y qué tan completas están las fichas.
  2. FAQ: con frases que NO están en las variaciones del banco (tests/datos/faq_casos.py).
  3. Enrutado: que una pregunta de producto o un saludo nunca se conteste con una FAQ.
  4. RAG: si el documento correcto aparece entre los 3 primeros resultados.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "tests"))

import chat_service  # noqa: E402
import rag_service  # noqa: E402
from datos.faq_casos import CONJUNTO_A, CONJUNTO_B, CONJUNTO_C, CONJUNTO_D, NO_FAQ_A, NO_FAQ_B, NO_FAQ_C, NO_FAQ_D  # noqa: E402

# (pregunta, documento que debe aparecer)
POLITICA = "politicas_tienda_electrodomesticos_2.pdf"
CASOS_RAG = [
    ("¿qué significa la clase de centrifugado?", "Guia_Etiqueta_Energetica.pdf"),
    ("¿cuánto tarda el reembolso?", POLITICA),
    ("¿quién instala el aire acondicionado?", POLITICA),
    ("qué es el SEER", "Guia_Etiqueta_Energetica.pdf"),
    ("calentador de gas consumo en GJ", "Guia_Etiqueta_Energetica.pdf"),
    ("¿cuántos kg de lavadora para una familia?", "Guia_Compra_Electrodomesticos.pdf"),
    ("¿qué hago si mi pedido llegó golpeado?", POLITICA),
    ("¿cuánto cuesta el recojo por cambio de opinión?", POLITICA),
    ("¿cómo presento un reclamo?", POLITICA),
    ("¿qué significa IP68?", "Guia_Etiqueta_Energetica.pdf"),
]

# (consulta, texto que DEBE aparecer en alguno de los 3 fragmentos): mide que la RESPUESTA llegue al modelo,
# no solo el documento. Incluye consultas cortas, que son las que escribe el propio modelo.
CASOS_RAG_TEXTO = [
    ("clase de centrifugado", "humedad"), ("¿qué significa la clase de centrifugado?", "humedad"),
    ("centrifugado", "humedad"), ("qué es el SEER", "SEER mide"), ("calentador de gas GJ", "gigajulios"),
    ("IP68", "inmersión"), ("kg de lavadora para una familia", "9 o 10 kg"), ("temperatura de color bombilla", "kelvin"),
    ("qué significa la clase A a G", "más eficiente"), ("ruido en dB", "decibelios"),
    ("recojo por cambio de opinión", "recojo a domicilio cuesta"), ("libro de reclamaciones", "Libro de Reclamaciones"),
    ("equipos pesados", "refrigeradoras, lavadoras"), ("reembolso en días hábiles", "reembolso al medio de pago original"),
    ("subida por escalera", "por nivel"), ("plazo de entrega", "Entregamos en"), ("instalación", "se contrata por separado"),
    ("plazo para responder un reclamo", "15 días hábiles"), ("devolver con la caja abierta", "caja abierta"),
    ("me llegó el modelo equivocado", "modelo equivocado"), ("garantía del modelo", "ficha o el certificado"),
]


def evaluar_catalogo() -> None:
    productos = json.loads((RAIZ / "data" / "catalogo.json").read_text(encoding="utf-8"))["productos"]
    categorias = {p["categoria"] for p in productos}
    estimados = sum(p["precio_origen"] != "excel" for p in productos)
    print(f"CATÁLOGO  {len(productos)} productos · {len(categorias)} categorías · "
          f"{len(productos) - estimados} precios del Excel y {estimados} estimados")


def evaluar_faq(servicio: chat_service.ServicioChat) -> None:
    for nombre, casos, no_faq in (("A (se usó para ajustar)", CONJUNTO_A, NO_FAQ_A),
                                  ("B (reserva, no se usó)", CONJUNTO_B, NO_FAQ_B),
                                  ("C (FAQs del PDF de la tienda)", CONJUNTO_C, NO_FAQ_C),
                                  ("D (limpio, escrito tras elegir el ajuste)", CONJUNTO_D, NO_FAQ_D)):
        directas = correctas = con_contexto = 0
        for texto, esperada in casos:
            d = servicio.clasificar(texto)                 # el mismo camino que el chat real
            cercana = d.faq.id if d.faq else (d.faq_similar.id if d.faq_similar else None)
            if d.ruta == "faq":
                directas += 1
                correctas += d.faq.id == esperada
                con_contexto += d.faq.id == esperada
            elif d.ruta == "llm" and cercana == esperada:
                con_contexto += 1
        mal = [t for t in no_faq if servicio.clasificar(t).ruta != "llm"]
        n = len(casos)
        print(f"FAQ {nombre}: respuesta directa {directas}/{n} ({directas / n:.0%}), "
              f"{correctas} correctas · con la FAQ correcta como contexto {con_contexto}/{n} "
              f"({con_contexto / n:.0%}) · producto o cortesía mal enrutado {len(mal)}/{len(no_faq)}")


def evaluar_rag(motor: str) -> None:
    buscador = rag_service.BuscadorDocumentos(motor=motor)
    primeros = entre_3 = 0
    for pregunta, documento in CASOS_RAG:
        docs = [h["documento"] for h in buscador.buscar(pregunta, k=3)]
        primeros += bool(docs) and docs[0] == documento
        entre_3 += documento in docs
    n = len(CASOS_RAG)
    print(f"RAG ({motor}, {len(buscador.chunks)} fragmentos): documento correcto primero {primeros}/{n}, "
          f"entre los 3 primeros {entre_3}/{n}")
    con_respuesta = 0
    for pregunta, clave in CASOS_RAG_TEXTO:
        textos = " ".join(h["texto"] for h in buscador.buscar(pregunta, k=3)).lower()
        con_respuesta += clave.lower() in textos
    print(f"RAG ({motor}): la respuesta está en los 3 primeros fragmentos {con_respuesta}/{len(CASOS_RAG_TEXTO)} "
          f"(consultas cortas incluidas)")


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Métricas de calidad de ElectroBot.")
    parser.add_argument("--rapido", action="store_true", help="RAG solo con TF-IDF (sin descargas)")
    args = parser.parse_args()

    evaluar_catalogo()
    servicio = chat_service.ServicioChat(buscador=rag_service.BuscadorDocumentos(chunks=[], motor="tfidf"))
    evaluar_faq(servicio)
    evaluar_rag("tfidf" if args.rapido else "auto")


if __name__ == "__main__":
    main()
