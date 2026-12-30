"""Check that knowledge writes are bounded and only report durable success."""

import unittest
from unittest.mock import Mock

from postgrest.exceptions import APIError

from core.admin_service import AdminService, DuplicateKnowledgeDocumentError, MAX_KNOWLEDGE_CHUNK_CHARS


class KnowledgeIngestionTests(unittest.TestCase):
    def setUp(self):
        self.service = AdminService()
        self.service.supabase = Mock(is_connected=True)

    def test_preserves_short_paragraphs_and_bounds_long_chunks(self):
        result = self.service.ingest_document(
            title="Example", content="छोटा पाठ\n\n" + ("word " * 400),
            created_by="admin-id", source_filename="example.txt",
        )
        method, payload = self.service.supabase.client.rpc.call_args.args
        self.assertEqual(method, "ingest_knowledge_document")
        self.assertEqual(payload["document"]["created_by"], "admin-id")
        self.assertEqual(payload["document"]["source_filename"], "example.txt")
        self.assertEqual(payload["chunks"][0]["content"], "छोटा पाठ")
        self.assertEqual(result["chunks_count"], len(payload["chunks"]))
        self.assertTrue(all(len(chunk["content"]) <= MAX_KNOWLEDGE_CHUNK_CHARS for chunk in payload["chunks"]))
        self.service.supabase.client.rpc.return_value.execute.assert_called_once()

    def test_storage_failures_propagate(self):
        self.service.supabase.client.rpc.return_value.execute.side_effect = OSError("storage failed")
        with self.assertRaisesRegex(RuntimeError, "could not be saved"):
            self.service.ingest_document(title="Example", content="Content")
        self.service.supabase.is_connected = False
        with self.assertRaisesRegex(RuntimeError, "storage is unavailable"):
            self.service.ingest_document(title="Example", content="Content")

    def test_empty_content_does_not_reach_storage(self):
        with self.assertRaises(ValueError):
            self.service.ingest_document(title="Example", content="   ")
        self.service.supabase.client.rpc.assert_not_called()

    def test_duplicate_conflict_preserves_existing_document(self):
        self.service.supabase.client.rpc.return_value.execute.side_effect = APIError({
            "code": "23505",
            "message": 'duplicate key violates unique constraint "uq_knowledge_documents_content_digest"',
        })
        with self.assertRaises(DuplicateKnowledgeDocumentError):
            self.service.ingest_document(title="Duplicate", content="Content")
