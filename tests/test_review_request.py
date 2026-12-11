import ast
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

APP_PATH = Path(__file__).resolve().parents[1] / "app.py"
DIFF = "--- a/notes.txt\n+++ b/notes.txt\n@@ -1 +1 @@\n-old note\n+updated note\n"


def call_review_route(payload):
    # Execute the exact route body with an inert request and renderer. Importing
    # the web app would also initialize configured provider clients.
    module = ast.parse(APP_PATH.read_text(encoding="utf-8"))
    route, = [node for node in module.body if isinstance(node, ast.FunctionDef) and node.name == "webhook_pr"]
    route.decorator_list = []
    review = Mock(return_value={"review_markdown": "Fixture draft"})
    ns = {
        "request": SimpleNamespace(get_json=lambda **_: payload),
        "jsonify": lambda value: value,
        "config": SimpleNamespace(HINDSIGHT_BANK_ID="fixture-bank"),
        "review_engine": SimpleNamespace(generate_review=review),
        "logger": Mock(),
        "Response": object,
    }
    exec(compile(ast.Module(body=[route], type_ignores=[]), str(APP_PATH), "exec"), ns)
    return ns["webhook_pr"](), review


class ReviewRequestTests(unittest.TestCase):
    def test_review_rejects_non_object_json_without_calling_the_engine(self):
        for payload in (None, ["review"], "review", 1, True):
            with self.subTest(payload=payload):
                (response, status), review = call_review_route(payload)
                self.assertEqual(status, 400)
                self.assertIn("JSON object", response["message"])
                review.assert_not_called()

    def test_review_requires_nonblank_diff_text_before_calling_the_engine(self):
        for diff in (None, "", "  \n", 123, ["note"], {"text": "note"}):
            with self.subTest(diff=diff):
                (response, status), review = call_review_route({"diff": diff})
                self.assertEqual(status, 400)
                self.assertIn("non-empty", response["message"])
                review.assert_not_called()

    def test_review_still_accepts_direct_payloads_and_keeps_diff_bytes(self):
        (response, status), review = call_review_route({"diff": DIFF, "pr_id": "PR-7", "title": "Notes"})
        self.assertEqual((response["status"], status), ("success", 200))
        review.assert_called_once_with(diff_text=DIFF, pr_id="PR-7", pr_title="Notes", bank_id="fixture-bank")

    def test_review_accepts_nested_diff_when_no_optional_author_is_available(self):
        (response, status), review = call_review_route(
            {"pull_request": {"diff": DIFF, "number": 8, "title": "More notes", "user": None}}
        )
        self.assertEqual((response["status"], status), ("success", 200))
        review.assert_called_once_with(diff_text=DIFF, pr_id="PR-#8", pr_title="More notes", bank_id="fixture-bank")
