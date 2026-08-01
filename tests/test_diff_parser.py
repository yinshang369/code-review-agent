from code_review_agent.diff_parser import parse_unified_diff


PATCH = """diff --git a/src/app.py b/src/app.py
index 1111111..2222222 100644
--- a/src/app.py
+++ b/src/app.py
@@ -2,3 +2,4 @@ def hello():
     value = 1
-    return value
+    value += 1
+    return value
diff --git a/README.md b/README.md
index 3333333..4444444 100644
--- a/README.md
+++ b/README.md
@@ -1 +1,2 @@
 title
+more
"""


def test_parse_unified_diff_keeps_file_patches_hunks_and_added_line_numbers():
    """Removing hunk parsing or using old-line numbers must break this."""
    files = parse_unified_diff(PATCH)

    assert [file.path for file in files] == ["src/app.py", "README.md"]
    assert files[0].patch == PATCH.split("diff --git a/README.md", 1)[0]
    assert files[0].hunks[0].added_lines == (3, 4)
    assert files[1].hunks[0].added_lines == (2,)
