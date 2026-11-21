"""La política de la tienda es el PDF aportado por el equipo: FAQs, tarifas y documento deben decir lo mismo."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

import config
import rag_service
from ingesta.politicas import (DOCUMENTOS, DOCUMENTOS_ANTIGUOS, PDF_POLITICAS, POLITICA, TEMAS_CRITICOS,
                               construir_faq)

RAIZ = Path(__file__).resolve().parent.parent


def _plano(texto: str) -> str:
    return re.sub(r"\s+", " ", texto)


@pytest.fixture(scope="module")
def faq_en_disco():
    return json.loads((RAIZ / "data" / "faq.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def texto_pdfs():
    return {ruta.name: _plano(" ".join(t for _, t in rag_service.leer_pdf(ruta)))
            for ruta in sorted(config.CARPETA_PDFS.glob("*.pdf"))}


@pytest.fixture(scope="module")
def politica_pdf(texto_pdfs):
    return texto_pdfs[PDF_POLITICAS]


# ------------------------------------------------------------------ banco
def test_el_faq_en_disco_esta_al_dia_con_la_fuente(faq_en_disco):
    """Si alguien edita politicas.py y olvida regenerar, esta prueba lo avisa."""
    assert faq_en_disco == construir_faq()


def test_estructura_del_banco(faq_en_disco):
    faqs = faq_en_disco["faqs"]
    ids = [f["id"] for f in faqs]
    assert len(faqs) == 17 and len(set(ids)) == 17
    assert faq_en_disco["tienda"] == "ElectroHogar"
    assert next(f["categoria"] for f in faqs if f["id"] == "FAQ-002") == "envios"      # lo esperan otras pruebas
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


def test_no_quedan_restos_de_las_politicas_inventadas(faq_en_disco, texto_pdfs):
    """Las políticas anteriores (UE, USD, contacto ficticio) contradecían al PDF y se eliminaron."""
    todo = (json.dumps(faq_en_disco, ensure_ascii=False) + " " + " ".join(texto_pdfs.values())).lower()
    for resto in ("techstore", "laptop", "ensambl", "mayoreo", "computech", "(555)", "contacto@electrohogar",
                  "$300", "desde $", "14 días", "garantía legal", "desistimiento", "2 años", "your europe"):
        assert resto not in todo, resto


def test_los_documentos_antiguos_ya_no_estan_en_pdfs(texto_pdfs):
    assert not set(DOCUMENTOS_ANTIGUOS) & set(texto_pdfs)
    assert set(texto_pdfs) == {PDF_POLITICAS, *(d["archivo"] for d in DOCUMENTOS)}


# ------------------------- las cifras de POLITICA salen del PDF de la tienda (no se copian a ciegas)
def test_las_cifras_coinciden_con_el_texto_del_pdf(politica_pdf):
    p = politica_pdf
    assert int(re.search(r"(\d+) días calendario siguientes a la entrega", p).group(1)) == POLITICA["cambio_opinion_dias"]
    assert int(re.search(r"máximo de (\d+) días hábiles\.", p).group(1)) == POLITICA["reembolso_dias_habiles"]
    assert int(re.search(r"máximo de (\d+) días hábiles improrrogables", p).group(1)) == POLITICA["reclamo_dias_habiles"]
    assert int(re.search(r"recojo a domicilio cuesta S/ (\d+)", p).group(1)) == POLITICA["recojo_cambio_opinion"]
    assert int(re.search(r"suma S/ (\d+) de manejo", p).group(1)) == POLITICA["manejo_pesado"]
    assert int(re.search(r"S/ (\d+) por cada nivel que se suba", p).group(1)) == POLITICA["por_nivel"]
    assert int(re.search(r"Desde (\d+) kg inclusive", p).group(1)) == POLITICA["peso_pesado_kg"]
    assert re.search(r"Entregamos en (\d+ a \d+ días hábiles)", p).group(1) == POLITICA["plazo_entrega"]
    assert int(re.search(r"en los (\d+) distritos", p).group(1)) == POLITICA["n_distritos"]


def test_las_tarifas_por_distrito_del_json_son_las_del_pdf(politica_pdf):
    """Los 43 distritos y sus 7 tarifas: JSON y PDF deben coincidir uno a uno."""
    cuerpo = politica_pdf.split("Despacho desde San Isidro")[1].split("Total del envío")[0]
    en_pdf: dict[str, int] = {}
    for base, lista in re.findall(r"S/ (\d+) de base · (.+?)(?=S/ \d+ de base|$)", cuerpo):
        for distrito in lista.strip().rstrip(".").split(", "):
            en_pdf[distrito.strip()] = int(base)
    tarifas = json.loads((RAIZ / "data" / "tarifas_envio.json").read_text(encoding="utf-8"))
    en_json = {d: t["base"] for t in tarifas["tramos"] for d in t["distritos"]}
    assert len(en_pdf) == 43
    assert en_json == en_pdf


def test_las_categorias_pesadas_del_json_son_las_del_pdf(politica_pdf):
    tarifas = json.loads((RAIZ / "data" / "tarifas_envio.json").read_text(encoding="utf-8"))
    for categoria in tarifas["categorias_siempre_pesadas"]:
        assert categoria in politica_pdf, categoria


# ------------------------------------------- las FAQs repiten las cifras de la política
def test_las_faqs_usan_las_cifras_de_la_politica(faq_en_disco):
    r = {f["id"]: f["respuesta"] for f in faq_en_disco["faqs"]}
    assert f"S/ {POLITICA['base_min']}" in r["FAQ-002"] and f"S/ {POLITICA['base_max']}" in r["FAQ-002"]
    assert f"S/ {POLITICA['manejo_pesado']}" in r["FAQ-002"] and f"hasta {POLITICA['max_niveles']} niveles" in r["FAQ-002"]
    assert f"{POLITICA['cambio_opinion_dias']} días calendario" in r["FAQ-004"]
    assert f"{POLITICA['reembolso_dias_habiles']} días hábiles" in r["FAQ-005"]
    assert f"{POLITICA['reclamo_dias_habiles']} días hábiles" in r["FAQ-011"] and "Indecopi" in r["FAQ-011"]
    assert POLITICA["plazo_entrega"] in r["FAQ-013"]
    assert f"{POLITICA['peso_pesado_kg']} kg" in r["FAQ-014"]
    assert f"S/ {POLITICA['recojo_cambio_opinion']}" in r["FAQ-015"]
    assert f"{POLITICA['n_distritos']} distritos" in r["FAQ-017"]


def test_las_faqs_no_inventan_lo_que_el_pdf_no_dice(faq_en_disco):
    """El PDF no trae canales de contacto, horarios ni facturación: la FAQ debe reconocerlo, no inventarlo."""
    r = {f["id"]: f["respuesta"] for f in faq_en_disco["faqs"]}
    assert "no tengo" in r["FAQ-006"].lower() and "@" not in r["FAQ-006"]
    assert not re.search(r"\b\d{1,2}:\d{2}\b", r["FAQ-006"])                    # ninguna hora inventada
    assert not any("factura" in f["pregunta"].lower() for f in faq_en_disco["faqs"])


def test_la_garantia_remite_a_la_ficha_del_modelo(faq_en_disco):
    r = next(f["respuesta"] for f in faq_en_disco["faqs"] if f["id"] == "FAQ-003")
    assert "ficha" in r and "certificado" in r and "Atención al Cliente" in r


def test_los_temas_criticos_cubren_las_politicas_nuevas():
    for tema in ("reclam", "queja", "indecopi", "recojo", "despacho"):
        assert tema in TEMAS_CRITICOS
    assert "volumen" not in TEMAS_CRITICOS and "factura" not in TEMAS_CRITICOS


# ------------------------------------------------------------------- PDFs
def test_las_guias_declaran_que_es_una_tienda_de_demostracion(texto_pdfs):
    for nombre in (d["archivo"] for d in DOCUMENTOS):
        assert "demostración" in texto_pdfs[nombre], nombre


def test_los_pdfs_conservan_las_tildes(texto_pdfs):
    todo = " ".join(texto_pdfs.values())
    for fragmento in ("garantía", "devolución", "electrodoméstico", "días hábiles", "Reclamaciones"):
        assert fragmento in todo, fragmento
    assert "�" not in todo


# -------------------------------------------------------------------- RAG
def test_el_rag_indexa_la_politica_y_las_guias():
    chunks = rag_service.construir_chunks()
    assert {c.documento for c in chunks} == {PDF_POLITICAS, *(d["archivo"] for d in DOCUMENTOS)}
    assert len(chunks) >= 25


@pytest.mark.parametrize("pregunta,clave", [
    ("¿cuánto cuesta el recojo por cambio de opinión?", "recojo a domicilio cuesta"),
    ("libro de reclamaciones queja y reclamo", "Libro de Reclamaciones"),
    ("qué equipos son pesados", "refrigeradoras, lavadoras"),
    ("reembolso en cuántos días hábiles", "reembolso al medio de pago original"),
    ("cuánto cuesta subir por escalera", "por nivel"),
    ("cuándo llegará mi pedido plazo de entrega", "Entregamos en"),
    ("instalación se contrata por separado", "instalación se contrata por separado"),
])
def test_el_rag_recupera_el_pasaje_de_la_politica(pregunta, clave):
    buscador = rag_service.BuscadorDocumentos(motor="tfidf")
    textos = _plano(" ".join(h["texto"] for h in buscador.buscar(pregunta, k=3)))
    assert clave in textos, textos[:200]
