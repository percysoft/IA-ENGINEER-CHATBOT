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
from datos.faq_casos import CONJUNTO_A, CONJUNTO_B, NO_FAQ_A, NO_FAQ_B  # noqa: E402

# (pregunta, documento que debe aparecer)
CASOS_RAG = [
    ("¿qué significa la clase de centrifugado?", "Guia_Etiqueta_Energetica.pdf"),
    ("¿cuánto tarda el reembolso?", "Politica_Devoluciones_y_Desistimiento.pdf"),
    ("¿quién instala el aire acondicionado?", "Politica_Garantia_y_Servicio_Tecnico.pdf"),
    ("qué es el SEER", "Guia_Etiqueta_Energetica.pdf"),
    ("calentador de gas consumo en GJ", "Guia_Etiqueta_Energetica.pdf"),
    ("¿cuántos kg de lavadora para una familia?", "Guia_Compra_Electrodomesticos.pdf"),
    ("¿qué pasa si el transportista pierde mi pedido?", "Politica_Envios_y_Entregas.pdf"),
    ("¿el software del televisor entra en la garantía?", "Politica_Garantia_y_Servicio_Tecnico.pdf"),
    ("¿guardan los datos de mi tarjeta?", "Politica_Pagos_y_Facturacion.pdf"),
    ("¿qué significa IP68?", "Guia_Etiqueta_Energetica.pdf"),
]


def evaluar_catalogo() -> None:
    productos = json.loads((RAIZ / "data" / "catalogo.json").read_text(encoding="utf-8"))["productos"]
    categorias = {p["categoria"] for p in productos}
    estimados = sum(p["precio_origen"] != "excel" for p in productos)
    print(f"CATÁLOGO  {len(productos)} productos · {len(categorias)} categorías · "
          f"{len(productos) - estimados} precios del Excel y {estimados} estimados")


def evaluar_faq(servicio: chat_service.ServicioChat) -> None:
    for nombre, casos, no_faq in (("A (se usó para ajustar)", CONJUNTO_A, NO_FAQ_A),
                                  ("B (reserva, no se usó)", CONJUNTO_B, NO_FAQ_B)):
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
