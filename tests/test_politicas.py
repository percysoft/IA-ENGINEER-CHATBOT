"""Los PDFs de políticas y el banco de FAQs salen de una sola fuente: deben decir lo mismo."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

import config
import rag_service
from ingesta.politicas import DOCUMENTOS, POLITICA, TEMAS_CRITICOS, VARIACIONES_EXTRA, construir_faq

RAIZ = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def faq_en_disco():
    return json.loads((RAIZ / "data" / "faq.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def texto_pdfs():
    """Texto completo de cada PDF de pdfs/, por nombre de archivo."""
    return {ruta.name: " ".join(t for _, t in rag_service.leer_pdf(ruta))
            for ruta in sorted(config.CARPETA_PDFS.glob("*.pdf"))}


# ------------------------------------------------------------------ banco
def test_el_faq_en_disco_esta_al_dia_con_la_fuente(faq_en_disco):
    """Si alguien edita politicas.py y olvida regenerar, esta prueba lo avisa."""
    assert faq_en_disco == construir_faq()


def test_estructura_del_banco(faq_en_disco):
    faqs = faq_en_disco["faqs"]
    ids = [f["id"] for f in faqs]
    assert len(faqs) == 12 and len(set(ids)) == 12
    assert faq_en_disco["tienda"] == "ElectroHogar"
    assert "FAQ-002" == next(f["id"] for f in faqs if f["categoria"] == "envios")   # lo esperan otros tests
    for f in faqs:
        assert len(f["variaciones"]) >= 8, f["id"]
        assert 40 < len(f["respuesta"]) < 700, f["id"]
        assert f["pregunta"].strip()


def test_las_variaciones_no_se_repiten_entre_faqs(faq_en_disco):
    vistas: dict[str, str] = {}
    for f in faq_en_disco["faqs"]:
        for frase in [f["pregunta"], *f["variaciones"]]:
            clave = frase.lower().strip()
            assert vistas.setdefault(clave, f["id"]) == f["id"], f"{frase!r} está en dos FAQs"


def test_las_faqs_no_hablan_de_la_tienda_anterior(faq_en_disco):
    texto = json.dumps(faq_en_disco, ensure_ascii=False).lower()
    for palabra in ("techstore", "laptop", "ensambl", "mayoreo", "computech", "(555)"):
        assert palabra not in texto


# ---------------------------------------------------------- consistencia
def test_las_faqs_usan_las_cifras_de_la_politica(faq_en_disco):
    por_id = {f["id"]: f["respuesta"] for f in faq_en_disco["faqs"]}
    assert f"${POLITICA['envio_gratis_desde']}" in por_id["FAQ-002"]
    assert f"${POLITICA['costo_envio']}" in por_id["FAQ-002"]
    assert POLITICA["entrega_pequenos"] in por_id["FAQ-002"] and POLITICA["entrega_grandes"] in por_id["FAQ-002"]
    assert f"{POLITICA['garantia_legal_anios']} años" in por_id["FAQ-003"]
    assert f"{POLITICA['desistimiento_dias']} días" in por_id["FAQ-004"]
    assert f"{POLITICA['reembolso_dias']} días" in por_id["FAQ-005"]
    assert POLITICA["email"] in por_id["FAQ-006"]


def test_los_pdfs_dicen_lo_mismo_que_las_faqs(texto_pdfs):
    todo = " ".join(texto_pdfs.values())
    texto_envios = texto_pdfs["Politica_Envios_y_Entregas.pdf"]
    assert f"${POLITICA['envio_gratis_desde']}" in texto_envios and f"${POLITICA['costo_envio']}" in texto_envios
    assert POLITICA["entrega_pequenos"] in texto_envios and POLITICA["entrega_grandes"] in texto_envios
    assert f"{POLITICA['desistimiento_dias']} días" in texto_pdfs["Politica_Devoluciones_y_Desistimiento.pdf"]
    assert f"{POLITICA['reembolso_dias']} días" in texto_pdfs["Politica_Devoluciones_y_Desistimiento.pdf"]
    assert f"{POLITICA['garantia_legal_anios']} años" in texto_pdfs["Politica_Garantia_y_Servicio_Tecnico.pdf"]
    assert POLITICA["email"] in todo


def test_los_pdfs_declaran_que_es_una_tienda_de_demostracion(texto_pdfs):
    for nombre, texto in texto_pdfs.items():
        assert "demostración" in texto, nombre


# ------------------------------------------------------------------- PDFs
def test_hay_un_pdf_por_documento_y_ninguno_de_la_plantilla(texto_pdfs):
    assert set(texto_pdfs) == {d["archivo"] for d in DOCUMENTOS}
    for nombre, texto in texto_pdfs.items():
        assert "TechStore" not in texto and "HP" not in texto.split(), nombre


def test_los_pdfs_conservan_las_tildes(texto_pdfs):
    todo = " ".join(texto_pdfs.values())
    for fragmento in ("garantía", "devolución", "electrodomésticos", "días hábiles"):
        assert fragmento in todo, fragmento
    assert "�" not in todo                 # ningún carácter de reemplazo


# -------------------------------------------------------------------- RAG
def test_el_rag_indexa_los_documentos_nuevos():
    chunks = rag_service.construir_chunks()
    assert {c.documento for c in chunks} == {d["archivo"] for d in DOCUMENTOS}
    assert len(chunks) >= 15


@pytest.mark.parametrize("pregunta,documento", [
    ("¿cuánto tarda el reembolso?", "Politica_Devoluciones_y_Desistimiento.pdf"),
    ("¿el software del televisor entra en la garantía?", "Politica_Garantia_y_Servicio_Tecnico.pdf"),
    ("¿qué pasa si el transportista pierde mi pedido?", "Politica_Envios_y_Entregas.pdf"),
    ("¿guardan los datos de mi tarjeta?", "Politica_Pagos_y_Facturacion.pdf"),
    ("¿cuántos kg de lavadora necesito para una familia?", "Guia_Compra_Electrodomesticos.pdf"),
    ("calentador de gas consumo en GJ kWh", "Guia_Etiqueta_Energetica.pdf"),
])
def test_el_rag_encuentra_el_documento_correcto(pregunta, documento):
    buscador = rag_service.BuscadorDocumentos(motor="tfidf")
    docs = [h["documento"] for h in buscador.buscar(pregunta, k=3)]
    assert documento in docs, docs
