"""rag_service.py — documentos → chunks → vectores → búsqueda con MMR.

Es el RAG de la sesión 6 convertido en módulo del producto, con dos cambios de
la sesión 7:

1. **MMR** (Maximal Marginal Relevance): se recuperan `RAG_K_INICIAL` chunks y se
   eligen `RAG_K_FINAL` que sean relevantes **y** distintos entre sí. Sin MMR, tres
   chunks seguidos del mismo párrafo ocupan todo el contexto y el modelo repite
   la misma frase tres veces.
2. **Umbral explícito**: si nada supera `RAG_UMBRAL`, no se inyecta contexto y la
   respuesta se marca como tal. Es mejor decir "no está en los documentos" que
   citar un párrafo que no responde.

El motor de embeddings es local (granite 97M). Si no está disponible, cae a
TF-IDF sobre los chunks: peor calidad, pero el producto y las pruebas siguen
funcionando sin descargar 195 MB ni necesitar red.
"""
from __future__ import annotations

import logging
import re
import threading
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Sequence

import numpy as np

import config

logging.getLogger("pypdf").setLevel(logging.ERROR)   # avisos de fuentes en los PDFs

# ---------------------------------------------------------------------------
# Chunking por oraciones, con solape por palabras
# ---------------------------------------------------------------------------
@lru_cache(maxsize=1)
def _nlp():
    """Modelo español de spaCy; si falta, se devuelve None y se usa la regex."""
    try:
        import spacy

        return spacy.load("es_core_news_sm")
    except Exception:                       # noqa: BLE001 - sin modelo o sin spaCy
        return None


RE_FRONTERA = re.compile(r"(?<=[.!?…])\s+(?=[¿¡A-ZÁÉÍÓÚÑ0-9])")
# El modelo confunde abreviaturas con finales de oración ("El Dr." / "Pérez…").
RE_ABREVIATURA = re.compile(
    r"(?:\b(?:dr|dra|sr|sra|srta|ing|lic|prof|etc|s\.a|ltda|n|num|pág|pag|art|inc|cap|fig)\.)$",
    re.IGNORECASE,
)


def _unir_abreviaturas(oraciones: list[str]) -> list[str]:
    unidas: list[str] = []
    for oracion in oraciones:
        if unidas and RE_ABREVIATURA.search(unidas[-1]):
            unidas[-1] = f"{unidas[-1]} {oracion}"
        else:
            unidas.append(oracion)
    return unidas


def dividir_oraciones(texto: str) -> list[str]:
    nlp = _nlp()
    if nlp is None:
        limpio = " ".join(texto.split())
        return _unir_abreviaturas([o.strip() for o in RE_FRONTERA.split(limpio) if o.strip()])
    return _unir_abreviaturas([o.text.strip() for o in nlp(texto).sents if o.text.strip()])


def trocear(texto: str, max_palabras: int = 0, overlap_palabras: int = 0) -> list[str]:
    """Agrupa oraciones hasta `max_palabras` y solapa las últimas N palabras."""
    max_palabras = max_palabras or config.CHUNK_MAX_PALABRAS
    overlap_palabras = overlap_palabras or config.CHUNK_OVERLAP_PALABRAS
    chunks: list[str] = []
    actual: list[str] = []
    for oracion in dividir_oraciones(texto):
        palabras = oracion.split()
        if not palabras:
            continue
        if len(palabras) > max_palabras:                 # oración gigante
            if actual:
                chunks.append(" ".join(actual))
                actual = []
            for i in range(0, len(palabras), max_palabras):
                chunks.append(" ".join(palabras[i:i + max_palabras]))
            continue
        if actual and len(actual) + len(palabras) > max_palabras:
            chunks.append(" ".join(actual))
            cola = actual[-overlap_palabras:] if overlap_palabras else []
            while cola and len(cola) + len(palabras) > max_palabras:
                cola = cola[1:]
            actual = list(cola)
        actual.extend(palabras)
    if actual:
        chunks.append(" ".join(actual))
    return chunks


# ---------------------------------------------------------------------------
# Embeddings
# ---------------------------------------------------------------------------
_CANDADO_MODELO = threading.Lock()


@lru_cache(maxsize=1)
def _modelo():
    import torch
    from sentence_transformers import SentenceTransformer

    # Dos hilos cargando 195 MB a la vez pueden tumbar el proceso por memoria.
    with _CANDADO_MODELO:
        return SentenceTransformer(config.MODELO_EMBEDDINGS,
                                   model_kwargs={"dtype": torch.float32})


def embed_denso(textos: Sequence[str]) -> np.ndarray:
    matriz = _modelo().encode(list(textos), normalize_embeddings=True,
                              batch_size=32, show_progress_bar=False)
    return np.asarray(matriz, dtype="float32")


# ---------------------------------------------------------------------------
# Documentos
# ---------------------------------------------------------------------------
@dataclass
class Chunk:
    id: str
    documento: str
    pagina: int
    orden: int
    texto: str

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "documento": self.documento, "pagina": self.pagina,
                "chunk": self.orden, "texto": self.texto}


def leer_pdf(ruta: Path) -> list[tuple[int, str]]:
    from pypdf import PdfReader

    lector = PdfReader(str(ruta))
    return [(i + 1, pagina.extract_text() or "") for i, pagina in enumerate(lector.pages)]


MIN_PALABRAS = 12          # un trozo de 3 palabras no responde nada

# Sin quitar las palabras vacías, "receta de pizza con anchoas" puntúa contra
# cualquier chunk. sklearn solo trae la lista inglesa: aquí va la española.
_STOPWORDS_BASE = [
    "de", "la", "que", "el", "en", "y", "a", "los", "del", "se", "las", "por", "un",
    "para", "con", "no", "una", "su", "al", "lo", "como", "más", "pero", "sus", "le",
    "ya", "o", "este", "sí", "porque", "esta", "entre", "cuando", "muy", "sin", "sobre",
    "también", "me", "hasta", "hay", "donde", "quien", "desde", "todo", "nos", "durante",
    "todos", "uno", "les", "ni", "contra", "otros", "ese", "eso", "ante", "ellos", "e",
    "esto", "mí", "antes", "algunos", "qué", "unos", "yo", "otro", "otras", "otra", "él",
    "tanto", "esa", "estos", "mucho", "quienes", "nada", "muchos", "cual", "poco", "ella",
    "estar", "estas", "algunas", "algo", "nosotros", "mi", "mis", "tú", "te", "ti", "tu",
    "tus", "ellas", "nosotras", "vosotros", "vosotras", "os", "mío", "mía", "míos", "mías",
    "tuyo", "tuya", "tuyos", "tuyas", "suyo", "suya", "suyos", "suyas", "nuestro",
    "nuestra", "nuestros", "nuestras", "vuestro", "vuestra", "vuestros", "vuestras",
    "esos", "esas", "estoy", "estás", "está", "estamos", "estáis", "están", "ser", "soy",
    "eres", "somos", "sois", "son", "fue", "era", "han", "has", "hemos", "tiene", "tienen",
]


def _sin_acentos(palabra: str) -> str:
    import unicodedata

    return "".join(c for c in unicodedata.normalize("NFD", palabra)
                   if unicodedata.category(c) != "Mn")


# El tokenizador quita los acentos: la lista debe ir sin ellos o no coincide.
STOPWORDS_ES = sorted({_sin_acentos(p) for p in _STOPWORDS_BASE})


def construir_chunks(carpeta: Path | None = None) -> list[Chunk]:
    carpeta = carpeta or config.CARPETA_PDFS
    chunks: list[Chunk] = []
    for ruta in sorted(Path(carpeta).glob("*.pdf")):
        for pagina, texto in leer_pdf(ruta):
            for orden, trozo in enumerate(trocear(texto)):
                if len(trozo.split()) < MIN_PALABRAS:
                    continue
                chunks.append(Chunk(
                    id=f"{ruta.stem}-p{pagina}-c{orden}",
                    documento=ruta.name, pagina=pagina, orden=orden, texto=trozo,
                ))
    return chunks


# ---------------------------------------------------------------------------
# Buscador
# ---------------------------------------------------------------------------
@dataclass
class BuscadorDocumentos:
    """Índice en memoria: chunks + matriz de vectores + búsqueda con MMR."""

    chunks: list[Chunk] | None = None          # None = leer los PDFs de pdfs/
    motor: str = "auto"                      # auto | denso | tfidf
    embedder: Callable[[Sequence[str]], np.ndarray] | None = None
    _matriz: Any = None
    _motor_usado: str = ""
    aviso: str = ""
    _candado: Any = field(default_factory=threading.Lock, repr=False)

    # -- índice ------------------------------------------------------------
    def __post_init__(self) -> None:
        if self.chunks is None:                   # lista vacía = índice vacío a propósito
            self.chunks = construir_chunks()

    def _vectores(self, textos: Sequence[str]) -> Any:
        if self.embedder is not None:
            return np.asarray(self.embedder(list(textos)), dtype="float32")
        if self.motor in ("auto", "denso"):
            try:
                return embed_denso(textos)
            except Exception as exc:               # noqa: BLE001 - sin modelo ni red
                if self.motor == "denso":
                    raise
                self.aviso = (f"Embeddings locales no disponibles "
                              f"({type(exc).__name__}); se usa TF-IDF sobre los chunks.")
        from sklearn.feature_extraction.text import TfidfVectorizer

        if self._matriz is None or not hasattr(self, "_tfidf"):
            self._tfidf = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True,
                                          strip_accents="unicode", min_df=1,
                                          stop_words=STOPWORDS_ES)
            return self._tfidf.fit_transform(textos)
        return self._tfidf.transform(textos)

    def indexar(self) -> int:
        if self._matriz is not None:
            return len(self.chunks)
        with self._candado:                     # una sola indexación a la vez
            if self._matriz is None:
                self._matriz = self._vectores([c.texto for c in self.chunks])
                self._motor_usado = ("denso" if isinstance(self._matriz, np.ndarray)
                                     else "tfidf")
        return len(self.chunks)

    # -- consulta ----------------------------------------------------------
    def _similitudes(self, pregunta: str) -> np.ndarray:
        consulta = self._vectores([pregunta])
        if isinstance(self._matriz, np.ndarray):
            return self._matriz @ np.asarray(consulta, dtype="float32")[0]
        from sklearn.metrics.pairwise import cosine_similarity

        return cosine_similarity(consulta, self._matriz)[0]

    def _similitud_entre(self, indices: Sequence[int]) -> np.ndarray:
        """Matriz de similitudes entre los chunks candidatos (para el MMR)."""
        if isinstance(self._matriz, np.ndarray):
            sub = self._matriz[list(indices)]
            return sub @ sub.T
        from sklearn.metrics.pairwise import cosine_similarity

        return cosine_similarity(self._matriz[list(indices)])

    def mmr(self, pregunta: str, k: int | None = None, inicial: int | None = None,
            lam: float | None = None, umbral: float | None = None) -> list[dict[str, Any]]:
        """Relevancia (lam) menos redundancia (1 - lam), como en la diapositiva."""
        if not self.chunks:
            return []
        k = k or config.RAG_K_FINAL
        inicial = inicial or config.RAG_K_INICIAL
        lam = config.RAG_MMR_LAMBDA if lam is None else lam

        self.indexar()
        if umbral is None:
            # el coseno de TF-IDF vive en otra escala que el denso
            umbral = (config.RAG_UMBRAL if self._motor_usado == "denso"
                      else config.RAG_UMBRAL_TFIDF)
        sim_q = self._similitudes(pregunta)
        candidatos = [int(i) for i in np.argsort(-sim_q)[: max(inicial, k)]
                      if float(sim_q[i]) >= umbral]
        if not candidatos:
            return []

        matriz = self._similitud_entre(candidatos)
        posicion = {indice: pos for pos, indice in enumerate(candidatos)}
        elegidos: list[int] = []
        while candidatos and len(elegidos) < k:
            if not elegidos:
                mejor = max(candidatos, key=lambda i: float(sim_q[i]))
            else:
                def puntuar(i: int) -> float:
                    redundancia = max(float(matriz[posicion[i], posicion[j]]) for j in elegidos)
                    return lam * float(sim_q[i]) - (1 - lam) * redundancia

                mejor = max(candidatos, key=puntuar)
            elegidos.append(mejor)
            candidatos.remove(mejor)

        return [
            {
                "id": self.chunks[i].id,
                "documento": self.chunks[i].documento,
                "pagina": self.chunks[i].pagina,
                "chunk": self.chunks[i].orden,
                "texto": self.chunks[i].texto,
                "score": round(float(sim_q[i]), 4),
            }
            for i in elegidos
        ]

    # Alias: el resto del producto pregunta por "buscar"
    def buscar(self, pregunta: str, k: int | None = None, umbral: float | None = None,
               inicial: int | None = None, lam: float | None = None) -> list[dict[str, Any]]:
        return self.mmr(pregunta, k=k, inicial=inicial, lam=lam, umbral=umbral)

    def contexto(self, pregunta: str, k: int | None = None) -> str:
        hallazgos = self.buscar(pregunta, k=k)
        if not hallazgos:
            return ""
        return "\n\n".join(
            f"[{h['documento']} · pág. {h['pagina']} · chunk {h['chunk']} · "
            f"similitud {h['score']:.2f}]\n{h['texto']}"
            for h in hallazgos
        )

    # -- información -------------------------------------------------------
    def info(self) -> dict[str, Any]:
        # No indexa: quien consulta /api/health no debe esperar 25 s al modelo.
        documentos = sorted({c.documento for c in self.chunks})
        return {
            "documentos": documentos,
            "chunks": len(self.chunks),
            "motor": self._motor_usado or "sin indexar",
            "indexado": self._matriz is not None,
            "aviso": self.aviso or None,
            "palabras_por_chunk": ([min(self._largos()), round(float(np.median(self._largos()))), max(self._largos())]
                                   if self.chunks else [0, 0, 0]),
        }

    def _largos(self) -> list[int]:
        return [len(c.texto.split()) for c in self.chunks]


__all__ = ["BuscadorDocumentos", "Chunk", "construir_chunks", "trocear", "dividir_oraciones"]
