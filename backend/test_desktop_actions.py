import unittest
from unittest.mock import patch

from tools.desktop_actions import desktop_action


class DesktopActionTests(unittest.TestCase):
    def test_only_allowlisted_apps_are_resolved(self):
        self.assertEqual(desktop_action("Open Notepad.")["app"], "notepad")
        self.assertEqual(desktop_action("Calculator kholo")["app"], "calculator")
        self.assertIsNone(desktop_action("Open powershell"))
        self.assertIsNone(desktop_action("Open notepad.exe & calc.exe"))

    def test_bridge_requires_loopback_and_valid_credential(self):
        from fastapi.testclient import TestClient
        from web.app import app

        token = "x" * 48
        path = "/api/local-desktop/launch"
        headers = {"Authorization": f"Bearer {token}"}
        with patch.dict("os.environ", {"SARALA_DESKTOP_TOKEN": token}), patch("web.app.launch_desktop_app") as launch:
            with TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000)) as client:
                self.assertEqual(client.post(path, json={"app": "notepad"}).status_code, 403)
                self.assertEqual(client.post(path, json={"app": "powershell"}, headers=headers).status_code, 422)
                launch.assert_not_called()
                launch.return_value = {"status": "launched"}
                self.assertEqual(client.post(path, json={"app": "notepad"}, headers=headers).status_code, 200)
                launch.assert_called_once_with("notepad")
            with TestClient(app, base_url="http://127.0.0.1", client=("203.0.113.7", 50000)) as client:
                self.assertEqual(client.post(path, json={"app": "notepad"}, headers=headers).status_code, 403)
