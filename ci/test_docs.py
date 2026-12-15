"""Check local Markdown links against the files Git will include in a PR."""
import os
from pathlib import Path
import posixpath
import re
import subprocess
import unittest
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r'\[[^]]*\]\(\s*(<[^>]+>|(?:[^()\s]|\([^()]*\))+)(?:\s+"[^"]*")?\s*\)')


def markdown_lines(text):
    """Preserve source line numbers while skipping fenced code blocks."""
    fence = None
    for number, line in enumerate(text.splitlines(), 1):
        if fence:
            marker = line.strip()
            if marker.startswith(fence) and not marker.strip(fence[0]):
                fence = None
        elif match := re.match(r" {0,3}(`{3,}|~{3,})", line):
            fence = match.group(1)
        else:
            yield number, line


def add_heading(anchors, title):
    # Mirror the simple ATX headings used in this repository, including duplicates.
    slug = re.sub(r"[^\w -]", "", title.strip().lower()).replace(" ", "-")
    anchor = slug
    suffix = 0
    while anchor in anchors:
        suffix += 1
        anchor = f"{slug}-{suffix}"
    anchors.add(anchor)
    return anchor


def broken_links(files, documents):
    targets = set(files)
    for path in files:
        targets.update(str(parent) for parent in Path(path).parents)

    headings = {}
    links = []
    for path, text in documents.items():
        headings[path] = set()
        for number, line in markdown_lines(text):
            if heading := re.match(r"^ {0,3}#{1,6}\s+(.+)", line):
                add_heading(headings[path], heading.group(1))
            for target in LINK.findall(re.sub(r"`[^`]*`", "", line)):
                url = urlsplit(target.strip("<>"))
                if url.scheme or url.netloc or url.path.startswith("/"):
                    continue
                dest = path
                if url.path:
                    relative = posixpath.join(posixpath.dirname(path), unquote(url.path))
                    dest = posixpath.normpath(relative)
                links.append((path, number, dest, unquote(url.fragment)))

    for path, number, dest, anchor in links:
        if dest not in targets:
            yield f"{path}:{number} リンク先がありません {dest!r}"
        elif anchor and dest in headings and anchor not in headings[dest]:
            yield f"{path}:{number} 見出しがありません {dest!r} #{anchor!r}"


class DocumentationTests(unittest.TestCase):
    def test_repository_links(self):
        raw = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
        tracked = (os.fsdecode(name) for name in raw.split(b"\0") if name)
        files = {name for name in tracked if (ROOT / name).exists()}
        documents = {
            path: (ROOT / path).read_text(encoding="utf-8")
            for path in sorted(files)
            if path.lower().endswith(".md") and not (ROOT / path).is_symlink()
        }
        self.assertTrue(documents)
        errors = list(broken_links(files, documents))
        if errors:
            self.fail("\n".join(errors))

    def test_missing_file_and_heading(self):
        docs = {
            "README.md": "# 概要\n[欠落](missing.md)\n[詳細](#詳細)",
            "docs/a.md": "[戻る](../README.md#概要)\n`[@](missing)`\n```\n[x](missing)\n```",
        }
        errors = list(broken_links(docs, docs))
        self.assertEqual(len(errors), 2)
        self.assertIn("missing.md", errors[0])
        self.assertIn("詳細", errors[1])

    def test_encoded_link_and_duplicate_heading(self):
        docs = {
            "docs/使用 例.md": "# 例\n# 例\n[最初](#例)",
            "README.md": "[次](docs/使用%20例.md#例-1) [一覧](docs/)",
        }
        self.assertEqual(list(broken_links(docs, docs)), [])


if __name__ == "__main__":
    unittest.main()
