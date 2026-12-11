import ast
import re
from pathlib import Path
from typing import List
import unittest
from unittest.mock import Mock

from diff_parser import ParsedDiff
from review_verdict import ensure_review_verdict


def sanitize_draft(text):
    # Load just the provider-free formatter method, without importing or
    # initializing the app, Groq, configuration, logging, or storage.
    root = Path(__file__).resolve().parents[1]
    source = root / "review_engine.py"
    engine, = [node for node in ast.parse(source.read_text(encoding="utf-8")).body
               if isinstance(node, ast.ClassDef) and node.name == "CodeReviewEngine"]
    method, = [node for node in engine.body
               if isinstance(node, ast.FunctionDef) and node.name == "_sanitize_and_validate_review"]
    namespace = {"ParsedDiff": ParsedDiff, "List": List, "logger": Mock(),
                 "ensure_review_verdict": ensure_review_verdict, "re": re}
    exec(compile(ast.Module(body=[method], type_ignores=[]), str(source), "exec"), namespace)
    return namespace[method.name](None, text, ParsedDiff(), [], "Fixture", "fixture-1")


class ReviewVerdictTests(unittest.TestCase):
    def test_missing_verdict_requires_human_review_without_inventing_counts(self):
        result = sanitize_draft("Consider making the names easier to read.")
        self.assertIn("No verdict returned; human review needed.", result)
        self.assertNotIn("APPROVED", result)
        self.assertNotIn("Blockers (0)", result)
        self.assertNotIn("Warnings (0)", result)

    def test_a_heading_or_mention_is_not_a_verdict(self):
        text = "### Mergeability Verdict\nThe Verdict field is pending."
        self.assertIn("human review needed", sanitize_draft(text))

    def test_explicit_draft_verdicts_are_preserved(self):
        quote = chr(96)
        for value in ("✅ APPROVED", "✅ APPROVED WITH COMMENTS", "⚠️ NEEDS WORK", "🛑 BLOCKED"):
            with self.subTest(value=value):
                text = f"### Mergeability Verdict\n**Verdict**: {quote}{value}{quote}"
                self.assertEqual(ensure_review_verdict(text), text)
                self.assertNotIn("No verdict returned", sanitize_draft(text))

    def test_sample_text_inside_code_fences_does_not_become_a_verdict(self):
        text = "~~~text\nVerdict: APPROVED\n~~~"
        self.assertIn("human review needed", ensure_review_verdict(text))

    def test_missing_verdict_notice_is_visible_and_idempotent(self):
        text = "~~~text\nexample"
        reviewed = ensure_review_verdict(text)
        self.assertIn("\n~~~\n\n###", reviewed)
        self.assertEqual(ensure_review_verdict(reviewed), reviewed)


class ReviewDiagramTests(unittest.TestCase):
    def test_missing_architecture_diagram_reports_absence_instead_of_guessing(self):
        source = "## 📋 Walkthrough & Architecture Overview\nNotes from the review."
        result = sanitize_draft(source)
        self.assertIn("No sequence diagram was supplied", result)
        self.assertIn("Notes from the review.", result)
        self.assertNotIn("Gateway / Controller", result)
        self.assertNotIn("Storage / Downstream", result)

    def test_complete_model_sequence_diagram_is_preserved(self):
        fence = chr(96) * 3
        source = f"{fence}mermaid\nsequenceDiagram\n    Alice->>Bob: Hello\n{fence}"
        result = sanitize_draft(source)
        self.assertIn(source, result)
        self.assertNotIn("No sequence diagram was supplied", result)

    def test_incomplete_or_quoted_example_does_not_count_as_sequence_diagram(self):
        fence = chr(96) * 3
        for source in (
            f"{fence}mermaid\nsequenceDiagram\n",
            f"{fence}text\nsequenceDiagram\n{fence}",
            f"{fence}~{fence}\nmermaid sequenceDiagram in plain text",
        ):
            with self.subTest(source=source):
                result = sanitize_draft(source)
                self.assertTrue(result.startswith("No sequence diagram was supplied"))


class SimulationProvenanceTests(unittest.TestCase):
    def test_both_scripted_review_variants_label_the_body_before_the_findings(self):
        source = Path(__file__).resolve().parents[1] / "review_engine.py"
        engine, = [node for node in ast.parse(source.read_text(encoding="utf-8")).body
                   if isinstance(node, ast.ClassDef) and node.name == "CodeReviewEngine"]
        method, = [node for node in engine.body
                   if isinstance(node, ast.FunctionDef) and node.name == "_generate_simulated_enterprise_review"]
        namespace = {"ParsedDiff": ParsedDiff, "List": List, "config": Mock(GROQ_MODEL="fixture-model")}
        exec(compile(ast.Module(body=[method], type_ignores=[]), str(source), "exec"), namespace)
        render = namespace[method.name]
        for memories in ([], ["Prefer dict.get() for ordinary optional settings."]):
            with self.subTest(memories=memories):
                output = render(None, ParsedDiff(), memories, "Fixture style", "Fixture", "fixture-1")
                self.assertTrue(output.startswith("> **Simulated review"))
                self.assertIn("No model generated this review", output)
                self.assertIn("not merge guidance", output)
                self.assertLess(output.index("Simulated review"), output.index("Executive Summary"))
                self.assertIn("Walkthrough & Architecture Overview", output)
                self.assertNotIn("Powered by Groq", output)
