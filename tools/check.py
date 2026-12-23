"""Checks the documentation against the real qu tool.

- Every example has to parse, and every mistake shown has to give exactly the
  output on the page.
- Every error message in a table has to be one the compiler has.
- Every link has to go somewhere.

Run it with: py tools/check.py (python3 on Mac and Linux)
It needs Rust, and the QuLang repo in the folder next to this one. A different
place can be given instead, e.g. py tools/check.py ../somewhere/QuLang

An example is a <pre class="example qu">. One that isn't a whole policy gets the
two header lines added first. These attributes change how it's read:
  data-mistake   it has a mistake, and the <pre class="output"> after it says which
  data-each="when" or data-each="needs"   every line is a condition of its own
"""

import re
import subprocess
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

SITE = Path(__file__).resolve().parent.parent
QULANG = Path(sys.argv[1]) if len(sys.argv) > 1 else SITE.parent / "QuLang"
HEADER = 'policy acme\nuse catalogue "nist-2026"\n\n'
ITEMS = ("param", "facts", "rule", "prefer", "forbid")


class Page(HTMLParser):
    """Collects the examples, outputs, messages, links and ids of one page."""

    def __init__(self, path):
        super().__init__()
        self.path = path
        self.blocks = []  # (kind, attributes, line, text)
        self.links = []  # (line, address)
        self.ids = set()
        self.open = None
        self.placeholders = 0
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = (attrs.get("class") or "").split()
        if "id" in attrs:
            self.ids.add(attrs["id"])
        if "placeholder" in classes:
            self.placeholders += 1
        for name in ("href", "src"):
            if name in attrs:
                self.links.append((self.getpos()[0], attrs[name]))
        for kind in ("example", "output", "message"):
            if kind in classes:
                self.open = (tag, kind, attrs, self.getpos()[0], [])

    def handle_data(self, data):
        if self.open:
            self.open[4].append(data)

    def handle_endtag(self, tag):
        if self.open and self.open[0] == tag:
            _, kind, attrs, line, text = self.open
            self.blocks.append((kind, attrs, line, "".join(text)))
            self.open = None


def qu_parse(source, folder):
    """Runs qu parse on some text, in a file named after its policy. Returns its
    errors, or ""."""
    name = re.search(r"^policy +(\w+)", source, re.MULTILINE)
    file = f"{name[1] if name else 'policy'}.qu"
    (folder / file).write_text(source, encoding="utf-8", newline="\n")
    result = subprocess.run([QU, "parse", file], cwd=folder, capture_output=True, encoding="utf-8")
    if result.returncode not in (0, 1):
        return f"qu crashed\n{result.stderr}"
    return result.stderr


def policies_in(attrs, text):
    """The whole policies an example stands for."""
    text = text.strip("\n") + "\n"
    if each := attrs.get("data-each"):
        lines = [line.split("#")[0].strip() for line in text.splitlines()]
        rest = "\n    needs quantum_safe" if each == "when" else ""
        return [f"{HEADER}rule r\n    {each} {line}{rest}\n" for line in lines if line]
    code = [line for line in text.splitlines() if line.strip() and not line.startswith("#")]
    first = code[0].split()[0] if code else ""
    return [HEADER + text if first in ITEMS else text]


def check_examples(page, folder, compiler):
    count = 0
    for at, (kind, attrs, line, text) in enumerate(page.blocks):
        if kind == "message":
            count += 1
            if text not in compiler:
                yield line, f"the compiler has no message {text!r}"
        if kind != "example":
            continue
        count += 1
        if "data-mistake" in attrs:
            shown = page.blocks[at + 1] if at + 1 < len(page.blocks) else ("", {}, 0, "")
            real = qu_parse(text.strip("\n") + "\n", folder)
            if shown[0] != "output":
                yield line, "this mistake has no output after it"
            elif shown[3].strip() != real.strip():
                yield line, f"the output shown isn't what qu gives, which is\n{real}"
        else:
            for policy in policies_in(attrs, text):
                if errors := qu_parse(policy, folder):
                    yield line, f"this example doesn't parse\n{errors}"
    page.checked = count


def check_links(page, pages):
    for line, address in page.links:
        parts = urlsplit(address)
        if parts.scheme or parts.netloc:
            continue
        target = (page.path.parent / unquote(parts.path)).resolve() if parts.path else page.path
        if not target.is_file():
            yield line, f"broken link to {address}"
        elif parts.fragment and target in pages and parts.fragment not in pages[target].ids:
            yield line, f"nothing on that page is called #{parts.fragment}, in the link {address}"


subprocess.run(["cargo", "build", "-q", "--locked", "-p", "qu"], cwd=QULANG, check=True)
QU = str((QULANG / "target" / "debug" / ("qu.exe" if sys.platform == "win32" else "qu")).resolve())
COMPILER = "".join(
    path.read_text(encoding="utf-8").replace('\\"', '"')
    for path in (QULANG / "crates" / "qulang" / "src").glob("*.rs")
)

pages = {path: Page(path) for path in sorted(SITE.rglob("*.html"))}
problems = 0
with tempfile.TemporaryDirectory() as folder:
    for page in pages.values():
        found = [*check_examples(page, Path(folder), COMPILER), *check_links(page, pages)]
        for line, message in found:
            print(f"{page.path.relative_to(SITE).as_posix()}:{line}: {message}")
        problems += len(found)

checked = sum(page.checked for page in pages.values())
links = sum(len(page.links) for page in pages.values())
print(f"{len(pages)} pages, {checked} examples and messages, {links} links, {problems} problems")
unfinished = [page.path.relative_to(SITE).as_posix() for page in pages.values() if page.placeholders]
if unfinished:
    print("still has placeholders:", ", ".join(unfinished))
sys.exit(1 if problems else 0)
