"""Clasificador FAQ de la Sesión 5.

Implementa la parte "precisión" de la arquitectura híbrida de las diapositivas
8 y 9:

    pregunta -> vectorización -> similitud con la base FAQ
             -> alta similitud: respuesta exacta (precisión)
             -> baja similitud: el LLM responde con las FAQs similares como
                contexto verificado (amplitud)

Motor por defecto: TF-IDF de palabras (1-2 gramos) + n-gramas de caracteres
(3-5). Es rápido, funciona sin internet y es fácil de explicar en clase.
Opcionalmente se puede usar sentence-transformers (`FAQ_VECTORIZADOR=sbert`),
pero el curso no lo exige: si falta o falla, se vuelve a TF-IDF.

Además de la similitud, el clasificador aplica dos guardias de precisión:

- *guardia de producto*: si el usuario menciona un producto concreto y pide
  precio, stock o especificaciones, se consulta el catálogo con el LLM antes
  de arriesgar una respuesta FAQ genérica;
- *umbral de contexto*: si el tema es crítico y no hay una FAQ suficientemente
  similar, no se deja al LLM inventar: se escala a un asesor humano.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.pipeline import FeatureUnion

from security import normalizar, tema_critico

BASE_DIR = Path(__file__).resolve().parent
FAQ_PATH = BASE_DIR / "data" / "faq.json"


# ---------------------------------------------------------------------------
# Estructuras
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class FAQ:
    id: str
    categoria: str
    critico: bool
    pregunta: str
    variaciones: tuple[str, ...]
    respuesta: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "categoria": self.categoria,
            "critico": self.critico,
            "pregunta": self.pregunta,
            "variaciones": list(self.variaciones),
            "respuesta": self.respuesta,
        }


@dataclass
class Decision:
    ruta: Literal["faq", "llm", "escalar"]
    similitud: float
    similitud_segunda: float
    faq: FAQ | None
    faq_similar: FAQ
    tema_critico: bool
    motivo: str
    candidatos: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ruta": self.ruta,
            "similitud": round(self.similitud, 4),
            "similitud_segunda": round(self.similitud_segunda, 4),
            "faq_id": self.faq.id if self.faq else None,
            "faq_similar_id": self.faq_similar.id,
            "tema_critico": self.tema_critico,
            "motivo": self.motivo,
            "candidatos": self.candidatos,
        }


# ---------------------------------------------------------------------------
# Carga del banco FAQ
# ---------------------------------------------------------------------------
def cargar_banco_faq(ruta: Path | str = FAQ_PATH) -> dict[str, Any]:
    with open(ruta, encoding="utf-8") as fh:
        return json.load(fh)


def _construir_faqs(datos: dict[str, Any]) -> list[FAQ]:
    return [
        FAQ(
            id=f["id"],
            categoria=f["categoria"],
            critico=bool(f["critico"]),
            pregunta=f["pregunta"],
            variaciones=tuple(f.get("variaciones", [])),
            respuesta=f["respuesta"],
        )
        for f in datos["faqs"]
    ]


# ---------------------------------------------------------------------------
# Índice / clasificador
# ---------------------------------------------------------------------------
class IndiceFAQ:
    """Vectoriza la base FAQ y decide si una pregunta se responde con FAQ o LLM."""

    def __init__(
        self,
        faqs: list[FAQ],
        temas_criticos: list[str],
        umbral: float = 0.55,
        umbral_contexto: float = 0.25,
        margen: float = 0.03,
        top_k: int = 3,
        vectorizador: str = "tfidf",
        minimo_contexto: float | None = None,
    ) -> None:
        self.faqs = faqs
        self.temas_criticos = temas_criticos
        self.umbral = umbral
        self.umbral_contexto = umbral_contexto
        # Piso propio para inyectar FAQs en el prompt del LLM (no es el mismo
        # que el umbral de "tema crítico sin contexto").
        self.minimo_contexto = (
            umbral_contexto if minimo_contexto is None else minimo_contexto
        )
        self.margen = margen
        self.top_k = top_k
        self.vectorizador_solicitado = vectorizador
        self.aviso: str | None = None

        self.textos: list[str] = []
        self.propietarios: list[FAQ] = []
        for faq in faqs:
            for texto in (faq.pregunta, *faq.variaciones):
                self.textos.append(texto)
                self.propietarios.append(faq)

        self.motor, self._modelo = self._crear_motor(vectorizador)
        self._matriz = self._vectorizar(self.textos)

    # -- motor -------------------------------------------------------------
    def _crear_motor(self, vectorizador: str) -> tuple[str, Any]:
        pedido = (vectorizador or "tfidf").lower()
        if pedido == "sbert":
            try:
                from sentence_transformers import SentenceTransformer

                modelo = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
                return "sbert", modelo
            except Exception as exc:  # noqa: BLE001 - falta la lib, sin red, Keras…
                self.aviso = (
                    "No se pudo cargar sentence-transformers "
                    f"({type(exc).__name__}); se usa TF-IDF como respaldo."
                )
                return "tfidf", None
        return "tfidf", None

    def _vectorizar(self, textos: list[str]) -> Any:
        if self.motor == "sbert":
            return np.asarray(self._modelo.encode(textos), dtype=np.float32)
        self._union = FeatureUnion(
            [
                (
                    "palabras",
                    TfidfVectorizer(
                        ngram_range=(1, 2),
                        sublinear_tf=True,
                        # Quien escribe sin tildes no debe caer al LLM: se
                        # comparan las palabras sin acentos.
                        strip_accents="unicode",
                    ),
                ),
                (
                    "caracteres",
                    TfidfVectorizer(
                        analyzer="char_wb",
                        ngram_range=(3, 5),
                        sublinear_tf=True,
                        strip_accents="unicode",
                    ),
                ),
            ]
        )
        return self._union.fit_transform(textos)

    # -- similitud ---------------------------------------------------------
    def similitudes(self, texto: str) -> np.ndarray:
        """Similitud coseno contra cada pregunta/variación de la base."""
        if self.motor == "sbert":
            consulta = np.asarray(self._modelo.encode([texto]), dtype=np.float32)
            return cosine_similarity(consulta, self._matriz)[0]
        consulta = self._union.transform([texto])
        return cosine_similarity(consulta, self._matriz)[0]

    def _puntajes(self, texto: str) -> list[tuple[FAQ, float]]:
        """Mejor similitud por FAQ, ordenada de mayor a menor."""
        sims = self.similitudes(texto)
        mejores: dict[str, float] = {}
        for indice, similitud in enumerate(sims):
            faq = self.propietarios[indice]
            if similitud > mejores.get(faq.id, -1.0):
                mejores[faq.id] = float(similitud)
        ordenadas = sorted(
            ((faq, mejores[faq.id]) for faq in self.faqs),
            key=lambda par: par[1],
            reverse=True,
        )
        return ordenadas

    # -- decisión ----------------------------------------------------------
    def clasificar(
        self,
        texto: str,
        forzar_llm: bool = False,
        motivo_forzado: str | None = None,
    ) -> Decision:
        """Decide la ruta para ``texto``.

        Reglas, en orden:
        1. guardia de producto o seguimiento conversacional -> LLM;
        2. similitud >= umbral y margen suficiente -> FAQ exacta;
        3. tema crítico y similitud < umbral_contexto -> escalar a humano;
        4. resto -> LLM con las FAQs similares como contexto verificado.
        """
        puntajes = self._puntajes(texto)
        mejor_faq, mejor = puntajes[0]
        segunda = puntajes[1][1] if len(puntajes) > 1 else 0.0
        critico = tema_critico(texto, self.temas_criticos)
        candidatos = [
            {"faq_id": faq.id, "similitud": round(sim, 4)} for faq, sim in puntajes[: self.top_k]
        ]

        if forzar_llm:
            return Decision(
                ruta="llm",
                similitud=mejor,
                similitud_segunda=segunda,
                faq=None,
                faq_similar=mejor_faq,
                tema_critico=critico,
                motivo=motivo_forzado
                or (
                    "producto concreto (precio/stock/especificaciones): "
                    "se consulta el catálogo"
                ),
                candidatos=candidatos,
            )

        if mejor >= self.umbral and (mejor - segunda) >= self.margen:
            return Decision(
                ruta="faq",
                similitud=mejor,
                similitud_segunda=segunda,
                faq=mejor_faq,
                faq_similar=mejor_faq,
                tema_critico=critico,
                motivo=f"similitud {mejor:.2f} >= {self.umbral:.2f}",
                candidatos=candidatos,
            )

        if critico and mejor < self.umbral_contexto:
            return Decision(
                ruta="escalar",
                similitud=mejor,
                similitud_segunda=segunda,
                faq=None,
                faq_similar=mejor_faq,
                tema_critico=True,
                motivo=(
                    f"tema crítico sin FAQ suficientemente similar "
                    f"({mejor:.2f} < {self.umbral_contexto:.2f})"
                ),
                candidatos=candidatos,
            )

        return Decision(
            ruta="llm",
            similitud=mejor,
            similitud_segunda=segunda,
            faq=None,
            faq_similar=mejor_faq,
            tema_critico=critico,
            motivo=f"similitud {mejor:.2f} < {self.umbral:.2f}: LLM con contexto verificado",
            candidatos=candidatos,
        )

    # -- contexto ----------------------------------------------------------
    def contexto(self, texto: str, top_k: int | None = None,
                 minimo: float | None = None) -> str:
        """FAQs para inyectar en el prompt del LLM.

        Solo entran las que superan `minimo` (por defecto ``umbral_contexto``):
        inyectar una FAQ con similitud 0.08 no aporta contexto verificado, solo
        ruido que el modelo puede citar como si fuera relevante.
        """
        cantidad = top_k or self.top_k
        piso = self.minimo_contexto if minimo is None else minimo
        bloques = []
        for faq, sim in self._puntajes(texto)[:cantidad]:
            if sim < piso:
                continue
            etiqueta = "CRÍTICA" if faq.critico else "general"
            bloques.append(
                f"[{faq.id} · {faq.categoria} · {etiqueta} · similitud {sim:.2f}]\n"
                f"P: {faq.pregunta}\n"
                f"R: {faq.respuesta}"
            )
        return "\n\n".join(bloques)

    def info(self) -> dict[str, Any]:
        return {
            "motor": self.motor,
            "motor_solicitado": self.vectorizador_solicitado,
            "aviso": self.aviso,
            "umbral_faq": self.umbral,
            "umbral_contexto": self.umbral_contexto,
            "margen": self.margen,
            "top_k": self.top_k,
            "faqs": len(self.faqs),
            "textos_indexados": len(self.textos),
        }


__all__ = [
    "FAQ",
    "Decision",
    "IndiceFAQ",
    "cargar_banco_faq",
    "_construir_faqs",
    "normalizar",
]
