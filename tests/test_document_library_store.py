from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tests.helpers import build_test_pdf

from assistant_core.document_library_store import DocumentLibraryStore


class DocumentLibraryStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp())
        self.store = DocumentLibraryStore(
            self.root / "document_library.sqlite3",
            files_dir=self.root / "files",
            max_file_size_mb=10,
            chunk_size_chars=120,
            chunk_overlap_chars=20,
        )

    def test_import_dedup_search_reindex_and_delete(self) -> None:
        original_pdf = build_test_pdf(
            [
                "O Pagani Utopia tem motor V12 biturbo e 864 cavalos.",
                "A velocidade maxima declarada e superior a 350 km/h.",
            ]
        )
        created, was_created = self.store.import_pdf("pagani_utopia.pdf", original_pdf)
        duplicate, was_created_duplicate = self.store.import_pdf("pagani_utopia.pdf", original_pdf)

        matches = self.store.search_chunks("Pagani Utopia motor V12", limit=3)
        self.assertTrue(was_created)
        self.assertFalse(was_created_duplicate)
        self.assertEqual(created.id, duplicate.id)
        self.assertEqual(created.page_count, 2)
        self.assertEqual(len(self.store.list_documents()), 1)
        self.assertTrue(matches)
        self.assertEqual(matches[0].page_number, 1)

        Path(created.storage_path).write_bytes(build_test_pdf(["A potencia declarada agora e 900 cavalos."]))
        reindexed = self.store.reindex_document(created.id)
        refreshed_matches = self.store.search_chunks("900 cavalos", document_id=created.id, limit=3)

        self.assertEqual(reindexed.page_count, 1)
        self.assertTrue(refreshed_matches)
        self.assertEqual(refreshed_matches[0].page_number, 1)

        storage_path = Path(created.storage_path)
        deleted = self.store.delete_document(created.id)
        self.assertTrue(deleted)
        self.assertFalse(storage_path.exists())
        self.assertEqual(self.store.list_documents(), [])


if __name__ == "__main__":
    unittest.main()
