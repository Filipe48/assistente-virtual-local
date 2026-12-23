from __future__ import annotations

import hashlib
import re
import sqlite3
import uuid
import zlib
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from assistant_core.embeddings import (
    LocalEmbeddingModel,
    cosine_similarity,
    deserialize_embedding,
    serialize_embedding,
)
from assistant_core.utils import keyword_terms, normalize_text


GENERIC_DOCUMENT_TERMS = {"pdf", "documento", "documentos", "biblioteca", "arquivo", "arquivos", "salvo", "salvos"}
DOCUMENT_QUERY_NOISE_TERMS = {
    "qual",
    "quais",
    "assunto",
    "principal",
    "resumo",
    "resuma",
    "resumir",
    "faca",
    "faça",
    "depois",
    "dps",
    "todo",
    "toda",
    "presente",
    "nesse",
    "neste",
    "desse",
    "deste",
    "sobre",
    "como",
    "onde",
    "quem",
    "quando",
    "porque",
    "por que",
    "para",
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_title(filename: str) -> str:
    stem = Path(filename or "documento.pdf").stem.replace("_", " ").replace("-", " ").strip()
    stem = re.sub(r"\s+", " ", stem)
    return stem or "Documento"


def _sha256_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _decode_pdf_literal(value: str) -> str:
    decoded: list[str] = []
    index = 0
    while index < len(value):
        char = value[index]
        if char != "\\":
            decoded.append(char)
            index += 1
            continue
        index += 1
        if index >= len(value):
            break
        escaped = value[index]
        if escaped in {"\\", "(", ")"}:
            decoded.append(escaped)
            index += 1
            continue
        if escaped == "n":
            decoded.append("\n")
            index += 1
            continue
        if escaped == "r":
            decoded.append("\r")
            index += 1
            continue
        if escaped == "t":
            decoded.append("\t")
            index += 1
            continue
        if escaped == "b":
            decoded.append("\b")
            index += 1
            continue
        if escaped == "f":
            decoded.append("\f")
            index += 1
            continue
        if escaped in {"\n", "\r"}:
            index += 1
            continue
        if escaped.isdigit():
            octal_digits = escaped
            index += 1
            for _ in range(2):
                if index < len(value) and value[index].isdigit():
                    octal_digits += value[index]
                    index += 1
                else:
                    break
            decoded.append(chr(int(octal_digits, 8)))
            continue
        decoded.append(escaped)
        index += 1
    return "".join(decoded)


def _extract_text_from_stream(stream_bytes: bytes) -> str:
    chunks: list[str] = []
    decoded = stream_bytes.decode("latin-1", errors="ignore")
    for match in re.findall(r"\((.*?)(?<!\\)\)\s*Tj", decoded, flags=re.DOTALL):
        literal = _decode_pdf_literal(match).strip()
        if literal:
            chunks.append(literal)
    for array_body in re.findall(r"\[(.*?)\]\s*TJ", decoded, flags=re.DOTALL):
        literals = re.findall(r"\((.*?)(?<!\\)\)", array_body, flags=re.DOTALL)
        text = "".join(_decode_pdf_literal(item) for item in literals).strip()
        if text:
            chunks.append(text)
    return "\n".join(chunks).strip()


def _extract_simple_pdf_pages(content: bytes) -> list[str]:
    decoded = content.decode("latin-1", errors="ignore")
    objects = {
        int(match.group(1)): match.group(2)
        for match in re.finditer(r"(\d+)\s+0\s+obj(.*?)endobj", decoded, flags=re.DOTALL)
    }
    pages: list[str] = []
    for object_id, body in sorted(objects.items()):
        if "/Type /Page" not in body or "/Type /Pages" in body:
            continue
        stream_object_id: int | None = None
        stream_match = re.search(r"/Contents\s+(\d+)\s+0\s+R", body)
        if stream_match:
            stream_object_id = int(stream_match.group(1))
        if stream_object_id is None or stream_object_id not in objects:
            pages.append("")
            continue
        stream_object = objects[stream_object_id]
        payload_match = re.search(r"stream\r?\n(.*?)\r?\nendstream", stream_object, flags=re.DOTALL)
        if payload_match is None:
            pages.append("")
            continue
        payload = payload_match.group(1).encode("latin-1", errors="ignore")
        if "/FlateDecode" in stream_object:
            try:
                payload = zlib.decompress(payload)
            except Exception:
                payload = b""
        pages.append(_extract_text_from_stream(payload))
    return pages


def extract_pdf_text_pages(file_path: Path) -> list[str]:
    try:
        from pypdf import PdfReader  # type: ignore[import-not-found]

        reader = PdfReader(str(file_path))
        return [(page.extract_text() or "").strip() for page in reader.pages]
    except Exception:
        pages = _extract_simple_pdf_pages(file_path.read_bytes())
        if not pages:
            raise RuntimeError(
                "Nao foi possivel extrair texto deste PDF. Para PDFs complexos, instale a dependencia 'pypdf'."
            )
        return pages


def _build_chunks(text: str, *, chunk_size_chars: int, chunk_overlap_chars: int) -> list[str]:
    normalized = (text or "").strip()
    if not normalized:
        return []
    if len(normalized) <= chunk_size_chars:
        return [normalized]

    chunks: list[str] = []
    start = 0
    overlap = min(chunk_overlap_chars, max(0, chunk_size_chars - 50))
    while start < len(normalized):
        end = min(len(normalized), start + chunk_size_chars)
        if end < len(normalized):
            split = normalized.rfind(" ", start + max(100, chunk_size_chars // 2), end)
            if split > start:
                end = split
        chunk = normalized[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(normalized):
            break
        start = max(start + 1, end - overlap)
    return chunks


def _document_search_terms(text: str, *, limit: int = 8) -> list[str]:
    normalized = normalize_text(text)
    terms: list[str] = []
    for token in keyword_terms(normalized, limit=max(limit * 2, 10)):
        if token in GENERIC_DOCUMENT_TERMS or token in DOCUMENT_QUERY_NOISE_TERMS:
            continue
        if token not in terms:
            terms.append(token)
        if len(terms) >= limit:
            break
    return terms


@dataclass(slots=True)
class DocumentRecord:
    id: str
    title: str
    original_filename: str
    storage_path: str
    sha256: str
    file_size: int
    page_count: int
    status: str
    created_at: str
    updated_at: str
    last_error: str

    def to_list_item(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "original_filename": self.original_filename,
            "page_count": self.page_count,
            "status": self.status,
            "updated_at": self.updated_at,
            "last_error": self.last_error,
        }


@dataclass(slots=True)
class DocumentChunkMatch:
    document_id: str
    document_title: str
    original_filename: str
    storage_path: str
    page_number: int
    chunk_index: int
    text: str
    score: float
    bm25_score: float | None = None
    semantic_score: float | None = None
    fusion_score: float | None = None
    rerank_score: float | None = None
    search_mode: str = "hybrid"

    def to_source(self) -> dict[str, Any]:
        snippet = self.text.strip().replace("\n", " ")
        if len(snippet) > 260:
            snippet = snippet[:257].rstrip() + "..."
        return {
            "label": f"{self.document_title} | p. {self.page_number}",
            "document_id": self.document_id,
            "document_title": self.document_title,
            "page": self.page_number,
            "snippet": snippet,
            "storage_path": self.storage_path,
            "score": round(self.score, 4),
            "search_mode": self.search_mode,
        }


class DocumentLibraryStore:
    def __init__(
        self,
        db_path: Path,
        *,
        files_dir: Path,
        max_file_size_mb: int = 20,
        chunk_size_chars: int = 900,
        chunk_overlap_chars: int = 160,
        embedding_model: LocalEmbeddingModel | None = None,
        hybrid_enabled: bool = True,
        semantic_threshold: float = 0.30,
        rrf_k: int = 60,
        bm25_weight: float = 0.5,
        dense_weight: float = 0.5,
    ) -> None:
        self.db_path = db_path
        self.files_dir = files_dir
        self.max_file_size_mb = max(1, int(max_file_size_mb))
        self.chunk_size_chars = max(200, int(chunk_size_chars))
        self.chunk_overlap_chars = max(0, int(chunk_overlap_chars))
        self.embedding_model = embedding_model
        self.hybrid_enabled = hybrid_enabled
        self.semantic_threshold = max(0.0, float(semantic_threshold))
        self.rrf_k = max(1, int(rrf_k))
        self.bm25_weight = max(0.0, float(bm25_weight))
        self.dense_weight = max(0.0, float(dense_weight))
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.files_dir.mkdir(parents=True, exist_ok=True)
        self._ensure_schema()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = self._connect()
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _ensure_schema(self) -> None:
        with self._connection() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    original_filename TEXT NOT NULL,
                    storage_path TEXT NOT NULL,
                    sha256 TEXT NOT NULL UNIQUE,
                    file_size INTEGER NOT NULL,
                    page_count INTEGER NOT NULL DEFAULT 0,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    last_error TEXT NOT NULL DEFAULT ''
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS document_chunks (
                    id TEXT PRIMARY KEY,
                    document_id TEXT NOT NULL,
                    page_number INTEGER NOT NULL,
                    chunk_index INTEGER NOT NULL,
                    text TEXT NOT NULL,
                    FOREIGN KEY(document_id) REFERENCES documents(id) ON DELETE CASCADE
                )
                """
            )
            conn.execute(
                """
                CREATE VIRTUAL TABLE IF NOT EXISTS document_chunks_fts
                USING fts5(text, content='document_chunks', content_rowid='rowid')
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS document_chunk_embeddings (
                    chunk_id TEXT PRIMARY KEY,
                    document_id TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    embedding_model TEXT NOT NULL,
                    embedding BLOB NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(document_id) REFERENCES documents(id) ON DELETE CASCADE
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_documents_updated_at ON documents(updated_at DESC)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_document_chunks_document_id ON document_chunks(document_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_chunk_embeddings_document_id ON document_chunk_embeddings(document_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_chunk_embeddings_hash ON document_chunk_embeddings(content_hash, embedding_model)")

    def _row_to_document(self, row: sqlite3.Row) -> DocumentRecord:
        return DocumentRecord(
            id=str(row["id"]),
            title=str(row["title"]),
            original_filename=str(row["original_filename"]),
            storage_path=str(row["storage_path"]),
            sha256=str(row["sha256"]),
            file_size=int(row["file_size"] or 0),
            page_count=int(row["page_count"] or 0),
            status=str(row["status"] or "pronto"),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
            last_error=str(row["last_error"] or ""),
        )

    def list_documents(self) -> list[DocumentRecord]:
        with self._connection() as conn:
            rows = conn.execute("SELECT * FROM documents ORDER BY updated_at DESC, created_at DESC").fetchall()
            return [self._row_to_document(row) for row in rows]

    def get_document(self, document_id: str) -> DocumentRecord | None:
        with self._connection() as conn:
            row = conn.execute("SELECT * FROM documents WHERE id = ?", (document_id,)).fetchone()
            if row is None:
                return None
            return self._row_to_document(row)

    def get_document_by_sha256(self, sha256: str) -> DocumentRecord | None:
        with self._connection() as conn:
            row = conn.execute("SELECT * FROM documents WHERE sha256 = ?", (sha256,)).fetchone()
            if row is None:
                return None
            return self._row_to_document(row)

    def match_document_in_text(self, text: str) -> DocumentRecord | None:
        normalized_query = normalize_text(text)
        matches: list[tuple[int, DocumentRecord]] = []
        for document in self.list_documents():
            normalized_title = normalize_text(document.title)
            if not normalized_title:
                continue
            if normalized_title in normalized_query:
                matches.append((len(normalized_title), document))
                continue
            title_terms = [term for term in keyword_terms(normalized_title, limit=6) if term not in GENERIC_DOCUMENT_TERMS]
            if title_terms and all(term in normalized_query for term in title_terms[: min(2, len(title_terms))]):
                matches.append((len(normalized_title), document))
        if not matches:
            return None
        matches.sort(key=lambda item: item[0], reverse=True)
        return matches[0][1]

    def import_pdf(self, original_filename: str, content: bytes) -> tuple[DocumentRecord, bool]:
        if not content:
            raise ValueError("O arquivo PDF veio vazio.")
        if not str(original_filename or "").lower().endswith(".pdf"):
            raise ValueError("Envie um arquivo PDF valido.")
        if len(content) > self.max_file_size_mb * 1024 * 1024:
            raise ValueError(f"O PDF excede o limite de {self.max_file_size_mb} MB.")

        sha256 = _sha256_bytes(content)
        existing = self.get_document_by_sha256(sha256)
        if existing is not None:
            return existing, False

        document_id = uuid.uuid4().hex[:12]
        now = _now_iso()
        stored_name = f"{document_id}.pdf"
        storage_path = self.files_dir / stored_name
        storage_path.write_bytes(content)
        title = _safe_title(original_filename)

        with self._connection() as conn:
            conn.execute(
                """
                INSERT INTO documents (
                    id, title, original_filename, storage_path, sha256, file_size,
                    page_count, status, created_at, updated_at, last_error
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    document_id,
                    title,
                    original_filename,
                    str(storage_path),
                    sha256,
                    len(content),
                    0,
                    "processando",
                    now,
                    now,
                    "",
                ),
            )

        try:
            return self.reindex_document(document_id), True
        except Exception as exc:
            self.record_indexing_error(document_id, str(exc))
            raise

    def reindex_document(self, document_id: str) -> DocumentRecord:
        document = self.get_document(document_id)
        if document is None:
            raise KeyError(document_id)
        storage_path = Path(document.storage_path)
        if not storage_path.exists():
            raise RuntimeError("O arquivo PDF armazenado nao foi encontrado no disco.")

        pages = extract_pdf_text_pages(storage_path)
        now = _now_iso()
        chunks: list[tuple[str, int, int, str, str]] = []
        for page_number, page_text in enumerate(pages, start=1):
            page_chunks = _build_chunks(
                page_text,
                chunk_size_chars=self.chunk_size_chars,
                chunk_overlap_chars=self.chunk_overlap_chars,
            )
            if not page_chunks and page_text.strip():
                page_chunks = [page_text.strip()]
            for chunk_index, chunk_text in enumerate(page_chunks, start=1):
                chunk_id = uuid.uuid4().hex[:16]
                content_hash = hashlib.sha256(chunk_text.encode("utf-8")).hexdigest()
                chunks.append((chunk_id, page_number, chunk_index, chunk_text, content_hash))

        # Check existing cached embeddings by content_hash
        model_name = self.embedding_model.model_name if self.embedding_model else "none"
        cached_embeddings: dict[str, bytes] = {}
        if self.embedding_model and chunks:
            with self._connection() as conn:
                hashes = list({c[4] for c in chunks})
                placeholders = ",".join("?" for _ in hashes)
                if placeholders:
                    rows = conn.execute(
                        f"SELECT content_hash, embedding FROM document_chunk_embeddings WHERE embedding_model = ? AND content_hash IN ({placeholders})",
                        [model_name, *hashes],
                    ).fetchall()
                    for r in rows:
                        cached_embeddings[str(r["content_hash"])] = bytes(r["embedding"])

        # Prepare embeddings for chunks
        chunk_embeddings: list[tuple[str, str, str, str, bytes, str]] = []
        if self.embedding_model:
            for chunk_id, page_number, chunk_index, chunk_text, content_hash in chunks:
                if content_hash in cached_embeddings:
                    emb_blob = cached_embeddings[content_hash]
                else:
                    vec = self.embedding_model.embed_text(chunk_text)
                    emb_blob = serialize_embedding(vec)
                    cached_embeddings[content_hash] = emb_blob
                chunk_embeddings.append(
                    (chunk_id, document_id, content_hash, model_name, emb_blob, now)
                )

        with self._connection() as conn:
            conn.execute("UPDATE documents SET status = ?, updated_at = ?, last_error = ? WHERE id = ?", ("processando", now, "", document_id))
            existing_rows = conn.execute("SELECT rowid, text FROM document_chunks WHERE document_id = ?", (document_id,)).fetchall()
            for row in existing_rows:
                conn.execute(
                    "INSERT INTO document_chunks_fts(document_chunks_fts, rowid, text) VALUES('delete', ?, ?)",
                    (int(row["rowid"]), str(row["text"])),
                )
            conn.execute("DELETE FROM document_chunk_embeddings WHERE document_id = ?", (document_id,))
            conn.execute("DELETE FROM document_chunks WHERE document_id = ?", (document_id,))
            for chunk_id, page_number, chunk_index, chunk_text, _ in chunks:
                cursor = conn.execute(
                    """
                    INSERT INTO document_chunks (id, document_id, page_number, chunk_index, text)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (chunk_id, document_id, page_number, chunk_index, chunk_text),
                )
                rowid = cursor.lastrowid
                if rowid is None:
                    raise RuntimeError("SQLite nao retornou rowid ao indexar chunk do documento.")
                conn.execute(
                    "INSERT INTO document_chunks_fts(rowid, text) VALUES (?, ?)",
                    (int(rowid), chunk_text),
                )

            if chunk_embeddings:
                conn.executemany(
                    """
                    INSERT INTO document_chunk_embeddings (chunk_id, document_id, content_hash, embedding_model, embedding, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    chunk_embeddings,
                )

            conn.execute(
                """
                UPDATE documents
                SET page_count = ?, status = ?, updated_at = ?, last_error = ?
                WHERE id = ?
                """,
                (len(pages), "pronto", now, "", document_id),
            )
            row = conn.execute("SELECT * FROM documents WHERE id = ?", (document_id,)).fetchone()
            if row is None:
                raise KeyError(document_id)
            return self._row_to_document(row)

    def record_indexing_error(self, document_id: str, error_message: str) -> DocumentRecord | None:
        with self._connection() as conn:
            row = conn.execute("SELECT * FROM documents WHERE id = ?", (document_id,)).fetchone()
            if row is None:
                return None
            updated_at = _now_iso()
            conn.execute(
                "UPDATE documents SET status = ?, updated_at = ?, last_error = ? WHERE id = ?",
                ("erro", updated_at, str(error_message or ""), document_id),
            )
            refreshed = conn.execute("SELECT * FROM documents WHERE id = ?", (document_id,)).fetchone()
            return self._row_to_document(refreshed) if refreshed is not None else None

    def delete_document(self, document_id: str) -> bool:
        document = self.get_document(document_id)
        if document is None:
            return False
        with self._connection() as conn:
            existing_rows = conn.execute("SELECT rowid, text FROM document_chunks WHERE document_id = ?", (document_id,)).fetchall()
            for row in existing_rows:
                conn.execute(
                    "INSERT INTO document_chunks_fts(document_chunks_fts, rowid, text) VALUES('delete', ?, ?)",
                    (int(row["rowid"]), str(row["text"])),
                )
            conn.execute("DELETE FROM document_chunk_embeddings WHERE document_id = ?", (document_id,))
            conn.execute("DELETE FROM document_chunks WHERE document_id = ?", (document_id,))
            cursor = conn.execute("DELETE FROM documents WHERE id = ?", (document_id,))
            deleted = cursor.rowcount > 0
        storage_path = Path(document.storage_path)
        if deleted and storage_path.exists():
            storage_path.unlink()
        return deleted

    def get_document_overview(self, document_id: str, *, limit: int = 6) -> list[DocumentChunkMatch]:
        sql = """
            SELECT
                dc.document_id,
                dc.page_number,
                dc.chunk_index,
                dc.text,
                d.title,
                d.original_filename,
                d.storage_path
            FROM document_chunks dc
            JOIN documents d ON d.id = dc.document_id
            WHERE dc.document_id = ? AND dc.chunk_index = 1
            ORDER BY dc.page_number, dc.chunk_index
            LIMIT ?
        """
        params: tuple[Any, ...] = (document_id, int(limit))
        with self._connection() as conn:
            rows = conn.execute(sql, params).fetchall()
            if not rows:
                rows = conn.execute(
                    """
                    SELECT
                        dc.document_id,
                        dc.page_number,
                        dc.chunk_index,
                        dc.text,
                        d.title,
                        d.original_filename,
                        d.storage_path
                    FROM document_chunks dc
                    JOIN documents d ON d.id = dc.document_id
                    WHERE dc.document_id = ?
                    ORDER BY dc.page_number, dc.chunk_index
                    LIMIT ?
                    """,
                    params,
                ).fetchall()
            return [
                DocumentChunkMatch(
                    document_id=str(row["document_id"]),
                    document_title=str(row["title"]),
                    original_filename=str(row["original_filename"]),
                    storage_path=str(row["storage_path"]),
                    page_number=int(row["page_number"] or 0),
                    chunk_index=int(row["chunk_index"] or 0),
                    text=str(row["text"] or ""),
                    score=1.0,
                    search_mode="overview",
                )
                for row in rows
            ]

    def search_chunks_bm25(self, query: str, *, document_id: str | None = None, limit: int = 20) -> list[DocumentChunkMatch]:
        terms = _document_search_terms(query, limit=8)
        if not terms:
            return []
        fts_query = " OR ".join(f"{term}*" for term in terms if term)
        if not fts_query:
            return []

        sql = """
            SELECT
                dc.document_id,
                dc.page_number,
                dc.chunk_index,
                dc.text,
                d.title,
                d.original_filename,
                d.storage_path,
                bm25(document_chunks_fts) AS raw_bm25
            FROM document_chunks_fts
            JOIN document_chunks dc ON dc.rowid = document_chunks_fts.rowid
            JOIN documents d ON d.id = dc.document_id
            WHERE document_chunks_fts MATCH ?
        """
        params: list[Any] = [fts_query]
        if document_id:
            sql += " AND dc.document_id = ?"
            params.append(document_id)
        sql += " ORDER BY raw_bm25 LIMIT ?"
        params.append(int(limit))

        with self._connection() as conn:
            rows = conn.execute(sql, tuple(params)).fetchall()
            return [
                DocumentChunkMatch(
                    document_id=str(row["document_id"]),
                    document_title=str(row["title"]),
                    original_filename=str(row["original_filename"]),
                    storage_path=str(row["storage_path"]),
                    page_number=int(row["page_number"] or 0),
                    chunk_index=int(row["chunk_index"] or 0),
                    text=str(row["text"] or ""),
                    score=float(row["raw_bm25"] or 0.0),
                    bm25_score=float(row["raw_bm25"] or 0.0),
                    search_mode="bm25",
                )
                for row in rows
            ]

    def search_chunks_dense(
        self,
        query: str,
        *,
        document_id: str | None = None,
        limit: int = 20,
        min_similarity: float = 0.0,
    ) -> list[DocumentChunkMatch]:
        if not self.embedding_model or not query.strip():
            return []

        query_vec = self.embedding_model.embed_text(query)

        sql = """
            SELECT
                dc.id,
                dc.document_id,
                dc.page_number,
                dc.chunk_index,
                dc.text,
                d.title,
                d.original_filename,
                d.storage_path,
                dce.embedding
            FROM document_chunks dc
            JOIN documents d ON d.id = dc.document_id
            JOIN document_chunk_embeddings dce ON dce.chunk_id = dc.id
        """
        params: list[Any] = []
        if document_id:
            sql += " WHERE dc.document_id = ?"
            params.append(document_id)

        candidates: list[tuple[float, sqlite3.Row]] = []
        with self._connection() as conn:
            rows = conn.execute(sql, tuple(params)).fetchall()
            for row in rows:
                blob = row["embedding"]
                if not blob:
                    continue
                chunk_vec = deserialize_embedding(blob)
                sim = cosine_similarity(query_vec, chunk_vec)
                if sim >= min_similarity:
                    candidates.append((sim, row))

        candidates.sort(key=lambda x: x[0], reverse=True)
        top_candidates = candidates[: int(limit)]

        return [
            DocumentChunkMatch(
                document_id=str(row["document_id"]),
                document_title=str(row["title"]),
                original_filename=str(row["original_filename"]),
                storage_path=str(row["storage_path"]),
                page_number=int(row["page_number"] or 0),
                chunk_index=int(row["chunk_index"] or 0),
                text=str(row["text"] or ""),
                score=float(sim),
                semantic_score=float(sim),
                search_mode="semantic",
            )
            for sim, row in top_candidates
        ]

    def search_chunks_hybrid(
        self,
        query: str,
        *,
        document_id: str | None = None,
        limit: int = 5,
        semantic_threshold: float | None = None,
    ) -> list[DocumentChunkMatch]:
        threshold = self.semantic_threshold if semantic_threshold is None else float(semantic_threshold)
        candidate_pool_size = max(int(limit) * 4, 20)

        bm25_matches = self.search_chunks_bm25(query, document_id=document_id, limit=candidate_pool_size)
        dense_matches = (
            self.search_chunks_dense(query, document_id=document_id, limit=candidate_pool_size, min_similarity=0.0)
            if self.embedding_model
            else []
        )

        if not bm25_matches and not dense_matches:
            return []

        # Map by unique chunk key: (document_id, page_number, chunk_index)
        chunks_by_key: dict[tuple[str, int, int], dict[str, Any]] = {}

        # Process BM25 rankings
        for rank, match in enumerate(bm25_matches, start=1):
            key = (match.document_id, match.page_number, match.chunk_index)
            chunks_by_key[key] = {
                "match": match,
                "bm25_rank": rank,
                "bm25_score": match.bm25_score,
                "dense_rank": None,
                "dense_score": None,
            }

        # Process Dense rankings
        for rank, match in enumerate(dense_matches, start=1):
            key = (match.document_id, match.page_number, match.chunk_index)
            if key in chunks_by_key:
                chunks_by_key[key]["dense_rank"] = rank
                chunks_by_key[key]["dense_score"] = match.semantic_score
            else:
                chunks_by_key[key] = {
                    "match": match,
                    "bm25_rank": None,
                    "bm25_score": None,
                    "dense_rank": rank,
                    "dense_score": match.semantic_score,
                }

        # Compute Reciprocal Rank Fusion & Reranking bonuses
        k = self.rrf_k
        query_terms = set(_document_search_terms(query, limit=10))
        normalized_query = normalize_text(query)

        scored_matches: list[DocumentChunkMatch] = []
        for key, entry in chunks_by_key.items():
            base_match: DocumentChunkMatch = entry["match"]
            bm25_rank = entry["bm25_rank"]
            dense_rank = entry["dense_rank"]
            dense_score = entry["dense_score"] or 0.0
            bm25_score = entry["bm25_score"]

            bm25_rrf = (self.bm25_weight / (k + bm25_rank)) if bm25_rank is not None else 0.0
            dense_rrf = (self.dense_weight / (k + dense_rank)) if dense_rank is not None else 0.0
            fusion_score = bm25_rrf + dense_rrf

            # Quality / Threshold rejection:
            # If item came ONLY from dense search (not BM25) and dense similarity < threshold, drop it
            if bm25_rank is None and dense_score < threshold:
                continue

            # Deterministic reranking bonuses:
            # 1. Lexical overlap bonus
            chunk_normalized = normalize_text(base_match.text)
            term_overlap = sum(1 for term in query_terms if term in chunk_normalized)
            lexical_bonus = (term_overlap / max(1, len(query_terms))) * 0.015 if query_terms else 0.0

            # 2. Document title match bonus
            title_bonus = 0.01 if normalize_text(base_match.document_title) in normalized_query else 0.0

            # 3. Dense similarity direct boost
            dense_boost = (dense_score * 0.02) if dense_score > 0 else 0.0

            rerank_score = fusion_score + lexical_bonus + title_bonus + dense_boost

            match_obj = DocumentChunkMatch(
                document_id=base_match.document_id,
                document_title=base_match.document_title,
                original_filename=base_match.original_filename,
                storage_path=base_match.storage_path,
                page_number=base_match.page_number,
                chunk_index=base_match.chunk_index,
                text=base_match.text,
                score=float(rerank_score),
                bm25_score=bm25_score,
                semantic_score=dense_score if dense_rank is not None else None,
                fusion_score=float(fusion_score),
                rerank_score=float(rerank_score),
                search_mode="hybrid",
            )
            scored_matches.append(match_obj)

        # Global threshold check: If BM25 returned 0 and all dense matches were below threshold, return empty
        if not bm25_matches and not scored_matches:
            return []

        scored_matches.sort(key=lambda m: m.score, reverse=True)
        return scored_matches[: int(limit)]

    def search_chunks(self, query: str, *, document_id: str | None = None, limit: int = 5) -> list[DocumentChunkMatch]:
        if self.hybrid_enabled and self.embedding_model is not None:
            return self.search_chunks_hybrid(query, document_id=document_id, limit=limit)
        return self.search_chunks_bm25(query, document_id=document_id, limit=limit)
