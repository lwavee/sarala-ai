"""Check semantic rank, persisted index reuse and content invalidation."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from core.knowledge import KnowledgeEngine


class LocalKnowledgeTests(unittest.TestCase):
    def test_index_reuses_unchanged_vectors_and_rebuilds_after_change(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            corpus = root / "corpus"
            corpus.mkdir()
            source = corpus / "butterflies.md"
            source.write_text("Juvenile caterpillars transform through metamorphosis.", encoding="utf-8")
            (corpus / "stone.txt").write_text("Granite slabs support counters.", encoding="utf-8")
            index = root / "vectors.json"
            query = "How does a hatchling become an adult insect?"

            def embed(model, inputs):
                return [[0, 1] if "Granite" in value else [1, 0] for value in inputs]

            with (
                patch.dict(os.environ, {"SARALA_OLLAMA_EMBEDDING_MODEL": "test-embed"}),
                patch("ai.providers.ollama_provider.OllamaAdapter.model_digest", return_value="test-digest"),
                patch("ai.providers.ollama_provider.OllamaAdapter.embed", side_effect=embed) as request,
            ):
                engine = KnowledgeEngine(corpus, index_path=index)
                self.assertIn("Source: butterflies.md", engine.search(query)[0])
                self.assertEqual(request.call_count, 2)
                self.assertTrue(index.exists())

                fresh_engine = KnowledgeEngine(corpus, index_path=index)
                self.assertIn("Source: butterflies.md", fresh_engine.search(query)[0])
                self.assertEqual(request.call_count, 3)

                source.write_text("Caterpillars pupate inside a chrysalis.", encoding="utf-8")
                fresh_engine.load_all_documents()
                self.assertIn("inside a chrysalis", fresh_engine.search(query)[0])
                self.assertEqual(request.call_count, 5)

    def test_keyword_search_works_without_local_model(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "notes.md").write_text("परीक्षा सोमवार को है।", encoding="utf-8")
            with patch.dict(os.environ, {"SARALA_OLLAMA_EMBEDDING_MODEL": ""}):
                engine = KnowledgeEngine(root)
                self.assertIn("सोमवार", engine.search("परीक्षा कब है?")[0])
