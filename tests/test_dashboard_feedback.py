from pathlib import Path
import re
import unittest

TEMPLATE = (Path(__file__).resolve().parents[1] / "templates" / "index.html").read_text(encoding="utf-8")


class DashboardFeedbackTests(unittest.TestCase):
    def test_review_errors_use_an_accessible_text_node(self):
        start = TEMPLATE.index("function showReviewError(")
        end = TEMPLATE.index("// Trigger Code Review", start)
        helper = TEMPLATE[start:end]
        self.assertIn("document.createElement('div')", helper)
        self.assertIn("setAttribute('role', 'alert')", helper)
        self.assertIn("notice.textContent", helper)
        self.assertIn("output.replaceChildren(notice)", helper)
        self.assertNotIn("innerHTML", helper)

    def test_both_failed_review_paths_use_the_text_only_alert(self):
        start = TEMPLATE.index("async function triggerReview()")
        end = TEMPLATE.index("// Render Markdown", start)
        block = TEMPLATE[start:end]
        self.assertIn("showReviewError(output, 'Error', json?.message, 'Review request failed (HTTP ", block)
        self.assertRegex(block, r"showReviewError\(output, 'Network Error', err\?\.message, 'Could not reach Kodex'\)")
        self.assertIsNone(re.search(r"innerHTML\s*=\s*[^\n]*(?:json\.message|err\.message)", block))

    def test_review_http_failures_cannot_render_a_success_draft(self):
        start = TEMPLATE.index("async function triggerReview()")
        end = TEMPLATE.index("// Render Markdown", start)
        block = TEMPLATE[start:end]
        self.assertLess(block.index("if (!res.ok)"), block.index("renderReviewMarkdown("))
        self.assertIn("Review request failed (HTTP", block)
        self.assertIn("meta.classList.add('hidden')", block)

    def test_review_json_and_transport_failures_have_distinct_messages(self):
        start = TEMPLATE.index("async function triggerReview()")
        end = TEMPLATE.index("// Render Markdown", start)
        block = TEMPLATE[start:end]
        self.assertIn("await res.json().catch(() => null)", block)
        self.assertIn("typeof reviewData?.review_markdown !== 'string'", block)
        self.assertIn("Unexpected review response from Kodex", block)
        self.assertIn("Could not display the review", block)
