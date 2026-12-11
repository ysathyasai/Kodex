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

    def test_retained_rules_are_inserted_as_literal_text_nodes(self):
        start = TEMPLATE.index("function renderRetainedRules(")
        end = TEMPLATE.index("// Fetch Memories", start)
        helper = TEMPLATE[start:end]
        self.assertIn("document.createDocumentFragment()", helper)
        self.assertIn("text.textContent", helper)
        self.assertIn("context.textContent", helper)
        self.assertIn("list.replaceChildren(cards)", helper)
        self.assertNotIn("innerHTML", helper)

    def test_retained_rules_count_only_named_entries_and_preserve_empty_state(self):
        start = TEMPLATE.index("function renderRetainedRules(")
        end = TEMPLATE.index("function showReviewError", start)
        block = TEMPLATE[start:end]
        self.assertIn("Array.isArray(rawMemories)", block)
        self.assertIn("typeof m?.text === 'string' && m.text.trim()", block)
        self.assertIn("countBadge.textContent", block)
        self.assertIn("No rules retained yet.", block)
        self.assertIn("renderRetainedRules(list, countBadge, data.memories);", block)

    def test_memory_refresh_rejects_an_out_of_order_response_after_json_parsing(self):
        start = TEMPLATE.index("async function fetchMemories()")
        end = TEMPLATE.index("function showReviewError", start)
        block = TEMPLATE[start:end]
        self.assertLess(block.index("const requestId = ++memoryRequestId"), block.index("await fetch("))
        guard = block.index("if (requestId !== memoryRequestId) return;")
        self.assertLess(block.index("await res.json()"), guard)
        self.assertLess(guard, block.index("refBox.innerText ="))
        self.assertLess(guard, block.index("renderRetainedRules("))

    def test_failed_memory_refresh_does_not_replace_the_last_successful_snapshot(self):
        start = TEMPLATE.index("async function fetchMemories()")
        end = TEMPLATE.index("function showReviewError", start)
        block = TEMPLATE[start:end]
        self.assertLess(block.index("if (!res.ok)"), block.index("renderRetainedRules("))
        self.assertLess(block.index("Array.isArray(data?.memories)"), block.index("renderRetainedRules("))
        self.assertIn("Showing the last successful result.", block)
        self.assertIn("Could not load retained rules.", block)
        self.assertIn("if (requestId !== memoryRequestId) return;", block[block.index("} catch (err)") :])

    def test_memory_panel_announces_status_without_claiming_live_connectivity(self):
        self.assertIn('id="memoryStatus" role="status"', TEMPLATE)
        self.assertIn("Retained rules not loaded yet.", TEMPLATE)
        self.assertNotIn('Hindsight Cloud: <span class="text-emerald-400">Live</span>', TEMPLATE)
        self.assertIn("namespace.textContent", TEMPLATE)

    def test_feedback_submission_deduplicates_pending_requests_and_preserves_new_drafts(self):
        start = TEMPLATE.index("async function submitFeedback()")
        end = TEMPLATE.index("// Clear Memory Bank", start)
        block = TEMPLATE[start:end]
        self.assertLess(block.index("if (button.disabled) return;"), block.index("await fetch("))
        self.assertLess(block.index("button.disabled = true;"), block.index("await fetch("))
        self.assertIn("const submittedDraft = input.value;", block)
        self.assertIn("if (input.value === submittedDraft) input.value = '';", block)
        self.assertIn("finally {\n                button.disabled = false;", block)

    def test_feedback_submission_requires_http_success_before_announcing_retention(self):
        start = TEMPLATE.index("async function submitFeedback()")
        end = TEMPLATE.index("// Clear Memory Bank", start)
        block = TEMPLATE[start:end]
        self.assertIn('id="feedbackStatus" role="status"', TEMPLATE)
        self.assertLess(block.index("if (!res.ok || data?.status !== 'success')"), block.index("status.textContent = 'Feedback saved.'"))
        self.assertLess(block.index("if (!res.ok || data?.status !== 'success')"), block.index("fetchMemories();"))

    def test_memory_reset_requires_confirmation_and_blocks_duplicate_requests(self):
        start = TEMPLATE.index("async function clearMemoryBank()")
        end = TEMPLATE.index("// Initial load", start)
        block = TEMPLATE[start:end]
        self.assertLess(block.index("if (button.disabled) return;"), block.index("if (!confirm("))
        self.assertLess(block.index("if (!confirm("), block.index("button.disabled = true;"))
        self.assertLess(block.index("button.disabled = true;"), block.index("method: 'DELETE'"))
        self.assertIn("finally {\n                button.disabled = false;", block)

    def test_memory_reset_reports_acknowledgment_only_after_a_successful_response(self):
        start = TEMPLATE.index("async function clearMemoryBank()")
        end = TEMPLATE.index("// Initial load", start)
        block = TEMPLATE[start:end]
        self.assertIn('id="memoryResetStatus" role="status"', TEMPLATE)
        self.assertLess(block.index("if (!res.ok || data?.status !== 'success')"), block.index("Reset acknowledged."))
        self.assertLess(block.index("if (!res.ok || data?.status !== 'success')"), block.index("await fetchMemories()"))
        self.assertIn("Could not confirm the reset.", block)
        self.assertNotIn("repo-standards", block)
