"""Search approved local Markdown and text references."""

import hashlib
import json
import logging
import math
import os
import re
import tempfile
import textwrap
from pathlib import Path
from threading import Lock

import httpx

logger = logging.getLogger("sarala.knowledge")
BACKEND_DIR = Path(__file__).resolve().parents[1]
MAX_DOCUMENT_BYTES = 256 * 1024
MAX_INDEX_CHUNKS = 500
CHUNK_CHARS = 1_200
SEARCH_STOP_WORDS = set(
    "an and are can do for from how in is it me of on or tell that the this to was what when where "
    "will with you your hai hain kya ka kab ke ki mein se aur है हैं क्या का कब के की में से और".split()
)


class KnowledgeEngine:
    """Use local embeddings when configured, with keyword search for fallback."""

    def __init__(self, knowledge_dir=None, *, index_path=None):
        self.knowledge_dir = Path(knowledge_dir or os.getenv("SARALA_KNOWLEDGE_DIR") or BACKEND_DIR / "knowledge")
        self.index_path = Path(index_path or BACKEND_DIR / "storage" / "knowledge_vectors.json")
        self.embedding_model = os.getenv("SARALA_OLLAMA_EMBEDDING_MODEL", "").strip()
        self.documents: list[tuple[str, set[str]]] = []
        self._vectors: list[list[float]] | None = None
        self._lock = Lock()
        self.load_all_documents()

    def load_all_documents(self):
        root = self.knowledge_dir.resolve()
        documents = []
        for path in sorted(root.rglob("*")):
            if path.suffix.lower() not in {".md", ".txt"} or not path.resolve().is_relative_to(root):
                continue
            try:
                if not path.is_file() or path.stat().st_size > MAX_DOCUMENT_BYTES:
                    continue
                text = path.read_text(encoding="utf-8")
            except (OSError, UnicodeError):
                logger.warning("A local knowledge file could not be read.")
                continue
            source = path.relative_to(root).as_posix()
            for paragraph in re.split(r"\n\s*\n", text):
                for chunk in textwrap.wrap(paragraph, CHUNK_CHARS, replace_whitespace=False):
                    body = chunk.strip()
                    if body:
                        documents.append((f"Source: {source}\n{body}", set(self._terms(body))))
        with self._lock:
            self.documents = documents
            self._vectors = None

    @staticmethod
    def _terms(value: str) -> list[str]:
        return re.findall(r"[a-zA-Z0-9\u0900-\u0963_]{2,}", value.lower())

    def _cached_vectors(self, key: str, count: int) -> list[list[float]] | None:
        try:
            cached = json.loads(self.index_path.read_text(encoding="utf-8"))
            if cached["key"] == key and len(cached["vectors"]) == count:
                return cached["vectors"]
        except (OSError, KeyError, ValueError, TypeError):
            pass
        return None

    def _write_vectors(self, key: str, vectors: list[list[float]]) -> None:
        try:
            self.index_path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=self.index_path.parent, ignore_cleanup_errors=True) as directory:
                temporary = Path(directory) / "index.json"
                with temporary.open("w", encoding="utf-8") as output:
                    json.dump({"key": key, "vectors": vectors}, output, allow_nan=False)
                temporary.replace(self.index_path)
        except (OSError, ValueError):
            logger.warning("Local knowledge vectors could not be cached to disk.")

    def _semantic_scores(self, query: str, texts: list[str]) -> dict[int, float]:
        from ai.providers.ollama_provider import OllamaAdapter

        adapter = OllamaAdapter()
        if self._vectors is None:
            model_digest = adapter.model_digest(self.embedding_model)
            if not model_digest:
                return {}
            fingerprint = json.dumps([self.embedding_model, model_digest, texts], ensure_ascii=False)
            key = hashlib.sha256(fingerprint.encode("utf-8")).hexdigest()
            vectors = self._cached_vectors(key, len(texts))
            if vectors is None:
                vectors = []
                for offset in range(0, len(texts), 32):
                    vectors.extend(adapter.embed(self.embedding_model, texts[offset:offset + 32]))
                if len(vectors) != len(texts):
                    raise ValueError("Embedding response did not match the local index size.")
                self._write_vectors(key, vectors)
            self._vectors = vectors
        query_vector, = adapter.embed(self.embedding_model, [query[:4_000]])
        query_norm = math.hypot(*query_vector)
        if not query_norm:
            return {}
        scores = {}
        for index, vector in enumerate(self._vectors):
            vector_norm = math.hypot(*vector)
            if vector_norm and len(vector) == len(query_vector):
                score = math.fsum(a * b for a, b in zip(query_vector, vector)) / (query_norm * vector_norm)
                if score >= 0.40:
                    scores[index] = score
        return scores

    def search(self, query: str, top_k: int = 2) -> list[str]:
        if not query.strip() or top_k <= 0:
            return []
        terms = set(self._terms(query)) - SEARCH_STOP_WORDS
        with self._lock:
            texts = [text for text, _ in self.documents]
            lexical = {
                index: len(terms & keywords)
                for index, (_, keywords) in enumerate(self.documents)
                if terms & keywords
            }
            semantic = {}
            if self.embedding_model and 0 < len(texts) <= MAX_INDEX_CHUNKS:
                try:
                    semantic = self._semantic_scores(query, texts)
                except (httpx.HTTPError, KeyError, ValueError, TypeError):
                    logger.debug("Local embeddings unavailable. Using keyword retrieval.")
        matches = sorted(
            lexical.keys() | semantic.keys(),
            key=lambda index: (semantic.get(index, 0), lexical.get(index, 0), -index),
            reverse=True,
        )
        return [texts[index] for index in matches[:top_k]]


knowledge_engine = KnowledgeEngine()
