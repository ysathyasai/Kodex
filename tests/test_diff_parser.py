import unittest

from diff_parser import GitDiffParser


class FileMarkerTests(unittest.TestCase):
    def test_hunk_content_does_not_overwrite_file_paths(self):
        diff = """diff --git a/notes.txt b/notes.txt
--- a/notes.txt
+++ b/notes.txt
@@ -3,1 +3,1 @@
--- old paragraph rule
+++ new paragraph rule
diff --git a/second.txt b/second.txt
--- a/second.txt
+++ b/second.txt
@@ -1 +1 @@
-before
+after
"""
        result = GitDiffParser.parse(diff)
        self.assertEqual([f.display_path for f in result.files], ["notes.txt", "second.txt"])
        first = result.files[0]
        self.assertEqual((first.old_path, first.new_path, first.status), ("notes.txt", "notes.txt", "modified"))
        self.assertEqual((result.total_additions, result.total_deletions), (2, 2))
        self.assertEqual(
            [(line.line_type, line.content, line.old_line_num, line.new_line_num)
             for line in first.hunks[0].lines],
            [("-", "-- old paragraph rule", 3, None), ("+", "++ new paragraph rule", None, 3)],
        )

    def test_new_and_deleted_file_markers_still_work(self):
        diff = """diff --git a/new.txt b/new.txt
new file mode 100644
--- /dev/null
+++ b/new.txt
@@ -0,0 +1 @@
+++ added paragraph rule
diff --git a/old.txt b/old.txt
deleted file mode 100644
--- a/old.txt
+++ /dev/null
@@ -1 +0,0 @@
--- removed paragraph rule
"""
        result = GitDiffParser.parse(diff)
        self.assertEqual(
            [(f.old_path, f.new_path, f.status, f.additions, f.deletions) for f in result.files],
            [(None, "new.txt", "added", 1, 0), ("old.txt", None, "deleted", 0, 1)],
        )
        self.assertEqual((result.total_additions, result.total_deletions), (1, 1))

    def test_plain_unified_diff_still_reads_paths_without_git_header(self):
        result = GitDiffParser.parse("--- original.txt\n+++ changed.txt\n@@ -4 +4 @@\n-before\n+after\n")
        self.assertEqual(len(result.files), 1)
        change = result.files[0]
        self.assertEqual((change.old_path, change.new_path), ("original.txt", "changed.txt"))
        self.assertEqual((change.additions, change.deletions), (1, 1))

    def test_quoted_git_paths_decode_utf8_and_escaped_quotes(self):
        for spelling in (r'caf\303\251 \"notes\".txt', r'café \"notes\".txt'):
            with self.subTest(spelling=spelling):
                name = f'contrib {spelling}'
                diff = (
                    f'diff --git "a/{name}" "b/{name}"\n'
                    f'--- "a/{name}"\t\n'
                    f'+++ "b/{name}"\t\n'
                    '@@ -1 +1 @@\n-old\n+new\n'
                )
                [change] = GitDiffParser.parse(diff).files
                self.assertEqual(change.old_path, 'contrib café "notes".txt')
                self.assertEqual(change.new_path, change.old_path)
                self.assertEqual((change.additions, change.deletions), (1, 1))

    def test_header_only_binary_diff_keeps_spaces_in_identical_paths(self):
        diff = (
            'diff --git a/asset b/template blob.bin b/asset b/template blob.bin\n'
            'index e7be1ea..f9e371f 100644\n'
            'Binary files a/asset b/template blob.bin and b/asset b/template blob.bin differ\n'
        )
        [change] = GitDiffParser.parse(diff).files
        self.assertEqual(change.old_path, 'asset b/template blob.bin')
        self.assertEqual(change.new_path, change.old_path)
        self.assertEqual(change.hunks, [])

    def test_hunk_file_paths_preserve_spaces_and_strip_timestamp_delimiter(self):
        diff = ('--- a/old name.txt \t2000-01-01\n+++ b/new name.txt \t2000-01-02\n'
                '@@ -1 +1 @@\n-old\n+new\n')
        [change] = GitDiffParser.parse(diff).files
        self.assertEqual((change.old_path, change.new_path), ('old name.txt ', 'new name.txt '))

    def test_pure_rename_uses_extended_paths_and_preserves_zero_line_counts(self):
        diff = (
            'diff --git a/asset b/old notes.txt b/archive renamed notes.txt\n'
            'similarity index 100%\n'
            'rename from asset b/old notes.txt\n'
            'rename to archive renamed notes.txt\n'
        )
        parsed = GitDiffParser.parse(diff)
        [change] = parsed.files
        self.assertEqual((change.old_path, change.new_path, change.status),
                         ('asset b/old notes.txt', 'archive renamed notes.txt', 'renamed'))
        self.assertEqual((parsed.total_additions, parsed.total_deletions, change.hunks), (0, 0, []))
        self.assertEqual(parsed.to_dict()["files"][0]["status"], "renamed")

    def test_copy_accepts_quoted_metadata_and_keeps_source_path(self):
        encoded = r'caf\303\251'
        diff = (
            f'diff --git "a/{encoded}.txt" "b/{encoded} copy.txt"\n'
            'similarity index 100%\n'
            f'copy from "{encoded}.txt"\n'
            f'copy to "{encoded} copy.txt"\n'
        )
        parsed = GitDiffParser.parse(diff)
        [change] = parsed.files
        self.assertEqual((change.old_path, change.new_path, change.status),
                         ('café.txt', 'café copy.txt', 'copied'))
        self.assertEqual((parsed.total_additions, parsed.total_deletions), (0, 0))

    def test_rename_with_changes_keeps_status_and_line_numbers(self):
        diff = (
            'diff --git a/old.txt b/new.txt\n'
            'similarity index 80%\n'
            'rename from old.txt\n'
            'rename to new.txt\n'
            '--- a/old.txt\n+++ b/new.txt\n'
            '@@ -7 +7 @@\n-copy from is ordinary text here\n+rename to is ordinary text here\n'
        )
        [change] = GitDiffParser.parse(diff).files
        self.assertEqual((change.old_path, change.new_path, change.status), ('old.txt', 'new.txt', 'renamed'))
        self.assertEqual((change.additions, change.deletions), (1, 1))
        old, new = change.hunks[0].lines
        self.assertEqual((old.old_line_num, new.new_line_num), (7, 7))


class DiffFormatBudgetTests(unittest.TestCase):
    def setUp(self):
        self.parsed = GitDiffParser.parse(
            "--- a/notes.txt\n+++ b/notes.txt\n@@ -1 +1 @@\n-old\n+" + "café " * 100 + "\n"
        )

    def test_truncation_notice_is_included_in_the_character_budget(self):
        excerpt = GitDiffParser.format_for_llm(self.parsed, max_chars=140)
        self.assertLessEqual(len(excerpt), 140)
        self.assertIn("Diff truncated", excerpt)
        self.assertTrue(excerpt.startswith("### Diff Summary: "))

    def test_zero_and_tiny_budgets_stay_bounded(self):
        self.assertEqual(GitDiffParser.format_for_llm(self.parsed, max_chars=0), "")
        self.assertEqual(GitDiffParser.format_for_llm(self.parsed, max_chars=1), "…")
        with self.assertRaises(ValueError):
            GitDiffParser.format_for_llm(self.parsed, max_chars=-1)

    def test_exact_fit_preserves_the_untruncated_format(self):
        full = GitDiffParser.format_for_llm(self.parsed)
        self.assertIn("notes.txt (MODIFIED | +1 -1)", full)
        self.assertIn("café", full)
        self.assertNotIn("Diff truncated", full)
        self.assertEqual(GitDiffParser.format_for_llm(self.parsed, max_chars=len(full)), full)

    def test_formatting_stops_after_the_first_line_that_exceeds_budget(self):
        from unittest.mock import patch

        def lines():
            yield "summary"
            yield "a" * 200
            self.fail("formatting consumed another line after exceeding the budget")

        with patch.object(GitDiffParser, "_iter_review_lines", staticmethod(lambda _: lines()), create=True):
            excerpt = GitDiffParser.format_for_llm(self.parsed, max_chars=80)
        self.assertLessEqual(len(excerpt), 80)
        self.assertIn("Diff truncated", excerpt)


class DiffNewlineTests(unittest.TestCase):
    def test_unicode_separator_inside_patch_payload_is_not_a_new_line(self):
        diff = ("--- a/example.txt\n+++ b/example.txt\n@@ -1 +1 @@\n"
                "-old\u0085paragraph\n+new\u2028paragraph\u2029ending\n")
        change = GitDiffParser.parse(diff).files[0]
        self.assertEqual([line.content for line in change.hunks[0].lines],
                         ["old\u0085paragraph", "new\u2028paragraph\u2029ending"])
        self.assertEqual((change.additions, change.deletions), (1, 1))

    def test_crlf_transport_removes_one_carriage_return_from_each_record(self):
        patch = ("diff --git a/example.txt b/example.txt\n"
                 "--- a/example.txt\n+++ b/example.txt\n@@ -1 +1 @@\n-old\r\n+new\n")
        change = GitDiffParser.parse(patch.replace("\n", "\r\n")).files[0]
        self.assertEqual((change.old_path, change.new_path), ("example.txt", "example.txt"))
        self.assertEqual([line.content for line in change.hunks[0].lines], ["old\r", "new"])

    def test_parse_diff_file_keeps_carriage_returns_in_lf_patch_content(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from diff_parser import parse_diff_file

        with TemporaryDirectory() as directory:
            path = Path(directory, "line-endings.patch")
            path.write_bytes(b"--- a/file.txt\n+++ b/file.txt\n@@ -1 +1 @@\n-old\rline\r\n+new\r\n")
            change = parse_diff_file(path).files[0]
        self.assertEqual([line.content for line in change.hunks[0].lines], ["old\rline\r", "new\r"])


class UnifiedFileBoundariesTests(unittest.TestCase):
    def test_plain_unified_patch_keeps_each_file_and_its_own_counts(self):
        diff = (
            "--- first-before.txt\t2000-01-01\n+++ first-after.txt\t2000-01-02\n"
            "@@ -1 +1 @@\n-old first\n+new first\n"
            "--- second-before.txt\t2000-01-01\n+++ second-after.txt\t2000-01-02\n"
            "@@ -6,0 +7 @@\n+added second\n"
        )
        parsed = GitDiffParser.parse(diff)
        self.assertEqual(
            [(f.old_path, f.new_path, f.additions, f.deletions) for f in parsed.files],
            [("first-before.txt", "first-after.txt", 1, 1),
             ("second-before.txt", "second-after.txt", 1, 0)],
        )
        self.assertEqual((parsed.total_additions, parsed.total_deletions), (2, 1))
        self.assertEqual(parsed.files[1].hunks[0].lines[0].new_line_num, 7)

    def test_mixed_git_and_plain_headers_keep_changes_and_status_separate(self):
        diff = (
            "diff --git a/existing.txt b/existing.txt\n--- a/existing.txt\n+++ b/existing.txt\n"
            "@@ -1 +1 @@\n--- old literal\n+++ new literal\n"
            "--- /dev/null\n+++ b/new.txt\n@@ -0,0 +1 @@\n+added\n"
            "diff --git a/third.txt b/third.txt\n--- a/third.txt\n+++ b/third.txt\n"
            "@@ -4 +4 @@\n-before\n+after\n"
        )
        parsed = GitDiffParser.parse(diff)
        self.assertEqual([(f.display_path, f.status) for f in parsed.files],
                         [("existing.txt", "modified"), ("new.txt", "added"), ("third.txt", "modified")])
        self.assertEqual([l.content for l in parsed.files[0].hunks[0].lines],
                         ["-- old literal", "++ new literal"])
        self.assertEqual((parsed.total_additions, parsed.total_deletions), (3, 2))

    def test_later_hunks_in_one_file_do_not_start_another_file(self):
        [change] = GitDiffParser.parse(
            "--- old.txt\n+++ new.txt\n"
            "@@ -1 +1 @@\n-old first\n+new first\n"
            "@@ -12 +12 @@\n-old last\n+new last\n"
        ).files
        self.assertEqual((change.old_path, change.new_path, len(change.hunks)), ("old.txt", "new.txt", 2))
        self.assertEqual((change.additions, change.deletions), (2, 2))


class CohortClassificationTests(unittest.TestCase):
    def test_unrelated_filename_fragments_do_not_promote_files_to_database(self):
        from diff_parser import SemanticCohort as Cohort
        cases={
            "frontend/PrintableTable.tsx": Cohort.API_PRESENTATION,
            "services/stable_preferences.py": Cohort.BUSINESS_LOGIC,
            "graphql/checkout_schema.graphql": Cohort.API_PRESENTATION,
            "docs/stable_format.md": Cohort.GENERAL,
            "docs/updatesdb/notes.md": Cohort.GENERAL,
        }
        for path, expected in cases.items():
            with self.subTest(path=path):
                self.assertEqual(Cohort.classify(path), expected)

    def test_database_cohort_covers_explicit_schema_and_migration_conventions(self):
        from diff_parser import SemanticCohort as Cohort
        for path in ("db/schema.py", "prisma/schema.prisma", "sql/tables.sql", "src/db_schema.py",
                     r"src\migrations\001_init.py", "tools/alembic/env.py", "create_migration.py"):
            with self.subTest(path=path):
                self.assertEqual(Cohort.classify(path), Cohort.DATABASE_SCHEMA)

    def test_database_named_tests_and_fixtures_stay_in_quality_gates(self):
        from diff_parser import SemanticCohort as Cohort
        for path in ("tests/test_db_schema.py", "tests/fixtures/seed.sql", "db/migration_test.py"):
            with self.subTest(path=path):
                self.assertEqual(Cohort.classify(path), Cohort.TESTS_FIXTURES)
