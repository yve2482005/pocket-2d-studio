import unittest
from app.diagnostics import collect_diagnostics, format_diagnostics

class TestDiagnostics(unittest.TestCase):
    def test_report_complete_and_secret_free(self):
        report = collect_diagnostics()
        for key in ("app_version", "platform", "ai_mode", "offline_planner",
                    "gemini", "local_model", "export_backend",
                    "export_profiles", "storage"):
            self.assertIn(key, report)
        text = format_diagnostics(report)
        self.assertIn("Offline planner: available", text)
        self.assertIn("not configured", text)  # local model honest
        for forbidden in ("api_key", "x-goog", "AIza", "Bearer"):
            self.assertNotIn(forbidden, text)
if __name__ == "__main__":
    unittest.main()
