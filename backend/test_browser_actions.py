import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from tools.browser_actions import browser_action


class BrowserActionsTests(unittest.TestCase):
    def test_multilingual_requests_have_same_destination(self):
        for message in (
            "Open YouTube and search lw avee.",
            "Search lw avee on YouTube.",
            "Sarala YouTube par lw avee search karo.",
            "यूट्यूब पर lw avee खोजो।",
        ):
            with self.subTest(message=message):
                action = browser_action(message)
                self.assertEqual(action["status"], "awaiting_permission")
                self.assertEqual(parse_qs(urlsplit(action["url"]).query), {"search_query": ["lw avee"]})

    def test_queries_cannot_change_destination_or_add_parameters(self):
        url = urlsplit(browser_action("Search a&next=https://example.org on Google")["url"])
        self.assertEqual(url.hostname, "www.google.com")
        self.assertEqual(parse_qs(url.query), {"q": ["a&next=https://example.org"]})

    def test_open_and_conversation_are_distinct(self):
        self.assertEqual(browser_action("YouTube kholo.")["url"], "https://www.youtube.com/")
        self.assertIsNone(browser_action("How do I open YouTube?"))
        self.assertIsNone(browser_action("Don't open YouTube."))

    def test_query_limit(self):
        with self.assertRaises(ValueError):
            browser_action(f"Search {'x' * 301} on Google")

    def test_chat_returns_approval_action_without_invoking_model(self):
        from fastapi.testclient import TestClient
        from web.app import app, brain

        with TestClient(app) as client, patch.object(brain, "process_input") as model:
            response = client.post("/chat", json={"message": "Open YouTube and search lw avee."})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["client_action"]["status"], "awaiting_permission")
        self.assertIsNone(response.json()["audio_url"])
        model.assert_not_called()
