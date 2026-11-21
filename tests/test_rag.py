"""Pruebas del troceado y del RAG con MMR."""
from __future__ import annotations

import rag_service


def test_respeta_el_maximo_de_palabras():
    texto = " ".join("Esta es una oración de prueba con varias palabras seguidas."
                     for _ in range(40))
    chunks = rag_service.trocear(texto, max_palabras=50, overlap_palabras=10)
    assert chunks
    assert max(len(c.split()) for c in chunks) <= 50


def test_el_solape_es_por_palabras():
    oraciones = " ".join(f"Oración número {i} con contenido suficiente para el trozo." for i in range(30))
    chunks = rag_service.trocear(oraciones, max_palabras=40, overlap_palabras=12)
    assert len(chunks) > 1
    anterior, siguiente = chunks[0].split(), chunks[1].split()
    solape = 0
    for n in range(1, min(len(anterior), len(siguiente)) + 1):
        if anterior[-n:] == siguiente[:n]:
            solape = n
    assert solape > 0, "el segundo chunk debe empezar con la cola del primero"


def test_no_parte_abreviaturas_ni_decimales():
    oraciones = rag_service.dividir_oraciones(
        "El Dr. Pérez llegó a las 9.30 h. y cobró 3.5 soles. Luego cerró.")
    assert len(oraciones) == 2
    assert "Dr. Pérez" in oraciones[0]
    assert "3.5" in oraciones[0]


def test_trocear_una_oracion_gigante_la_parte_igual():
    texto = " ".join(f"palabra{i}" for i in range(120))
    chunks = rag_service.trocear(texto, max_palabras=50, overlap_palabras=5)
    assert len(chunks) == 3
    assert all(len(c.split()) <= 50 for c in chunks)


def test_busqueda_devuelve_lo_relevante(servicio):
    hallazgos = servicio.buscador.buscar("¿cuánto dura la garantía?", k=2)
    assert hallazgos
    assert hallazgos[0]["id"] == "doc-garantia"
    assert 0 < hallazgos[0]["score"] <= 1


def test_umbral_descarta_lo_que_no_tiene_que_ver(servicio):
    assert servicio.buscador.buscar("receta de pizza con anchoas", k=2) == []


def test_mmr_evita_tres_copias_del_mismo_parrafo():
    import rag_service as r

    repeticion = ("La garantía cubre defectos de fábrica durante un año desde la entrega "
                  "del producto y no cubre el mal uso.")
    chunks = [
        r.Chunk(id="dup-1", documento="a.pdf", pagina=1, orden=0, texto=repeticion),
        r.Chunk(id="dup-2", documento="a.pdf", pagina=1, orden=1, texto=repeticion + " "),
        r.Chunk(id="dup-3", documento="a.pdf", pagina=1, orden=2, texto=repeticion + "  "),
        r.Chunk(id="otro", documento="b.pdf", pagina=2, orden=0,
                texto="La garantía también cubre los accesorios originales del equipo."),
    ]
    buscador = r.BuscadorDocumentos(chunks=chunks, motor="tfidf")
    sin_mmr = [h["id"] for h in buscador.mmr("garantía", k=2, inicial=4, lam=1.0)]
    con_mmr = [h["id"] for h in buscador.mmr("garantía", k=2, inicial=4, lam=0.5)]
    assert len(set(sin_mmr)) == 2
    assert "otro" in con_mmr, "MMR debe preferir un chunk distinto antes que otro duplicado"


def test_el_contexto_cita_la_fuente(servicio):
    contexto = servicio.buscador.contexto("garantía")
    assert "politicas.pdf" in contexto
    assert "similitud" in contexto


def test_info_del_corpus(servicio):
    # info() no indexa: primero informa "sin indexar" y luego el motor real
    info = servicio.buscador.info()
    assert info["chunks"] == 4
    assert info["indexado"] is False
    assert len(info["documentos"]) == 2

    servicio.buscador.indexar()
    info = servicio.buscador.info()
    assert info["indexado"] is True
    assert info["motor"] == "tfidf"
