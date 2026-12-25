"""A page's scripts share one top level: a name declared twice stops the whole screen."""
import re
import unittest
from collections import Counter
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"


def declared(source):
    """Names declared at the top level. The pages keep top-level code unindented."""
    found = []
    for line in source.splitlines():
        match = re.match(r"(?:async )?function (\w+)|class (\w+)", line)
        if match:
            found.append(match.group(1) or match.group(2))
            continue
        match = re.match(r"(?:const|let) (.*)", line)
        if not match:
            continue
        rest = re.sub(r'"[^"]*"|\'[^\']*\'|`[^`]*`', '""', match.group(1))
        depth, piece, pieces = 0, "", []
        for character in rest:
            depth += (character in "([{") - (character in ")]}")
            if character == ";" and depth == 0:
                break
            if character == "," and depth == 0:
                pieces.append(piece)
                piece = ""
            else:
                piece += character
        for part in [*pieces, piece]:
            name = re.match(r"\s*([A-Za-z_$][\w$]*)\s*(=|$)", part)
            if name:
                found.append(name.group(1))
    return found


class Scripts(unittest.TestCase):
    def test_no_page_declares_a_name_twice(self):
        for page in sorted(APP.glob("*.html")):
            if page.name == "survey_template.html":
                continue
            html = page.read_text(encoding="utf-8")
            parts = [(APP / name).read_text(encoding="utf-8")
                     for name in re.findall(r'<script src="/app/([\w.]+)"></script>', html)]
            parts += re.findall(r"<script>(.*?)</script>", html, re.S)
            twice = [n for n, count in Counter(declared("\n".join(parts))).items() if count > 1]
            self.assertEqual(twice, [], page.name)


if __name__ == "__main__":
    unittest.main()
