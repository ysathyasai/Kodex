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
