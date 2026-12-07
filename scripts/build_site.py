#!/usr/bin/env python3
"""Stage the static VLADI website at either the domain root or a Pages project path."""
import argparse
import json
import re
import shutil
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
ROUTES = (
    "assets", "services", "tarkastus", "tarkastus-cloud", "tarkastus-pro",
    "tarkastus-site", "makeit", "renovateit", "makeit-gallery.html",
    "makeit-privacy.html", "app-ads.txt",
)
RE_ROUTE = re.compile(r'''(?<=[("'`])/(?=(?:''' + "|".join(re.escape(x) for x in ROUTES) + r''')(?:/|[?#"'`)]|$))''')
RE_ROOT = re.compile(r'''(\b(?:href|src)\s*=\s*["'])/(["'])''')

def stage(out: Path, base: str):
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    for entry in ROOT.iterdir():
        if entry.name.startswith(".") or entry.name in ("scripts", "CNAME") or entry.suffix == ".md":
            continue
        target = out / entry.name
        if entry.is_dir():
            shutil.copytree(entry, target)
        else:
            shutil.copy2(entry, target)
    (out / ".nojekyll").touch()
    if base:
        for path in out.rglob("*"):
            if path.suffix not in (".html", ".js", ".css", ".json"):
                continue
            text = path.read_text(encoding="utf-8")
            text = RE_ROUTE.sub(base + "/", text)
            text = RE_ROOT.sub(lambda m: m.group(1) + base + "/" + m.group(2), text)
            if path.name == "404.html":
                text = text.replace("5;url=/", "5;url=" + base + "/")
                text = text.replace(r"^\/tarkastus", "^" + base.replace("/", r"\/") + r"\/tarkastus")
            path.write_text(text, encoding="utf-8")

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
    def handle_starttag(self, tag, attrs):
        self.links.extend(value for key, value in attrs if key in ("href", "src") and value)

def validate(out: Path, base: str):
    required = [
        "index.html", "services/index.html", "tarkastus/index.html",
        "tarkastus/manual/index.html", "tarkastus/pro/manual/index.html",
        "tarkastus/site/manual/index.html", "tarkastus/delete-account/index.html",
        "tarkastus-cloud/privacy/index.html", "tarkastus-pro/privacy/index.html",
        "tarkastus-site/privacy/index.html", "renovateit/index.html",
        "makeit/index.html", "app-ads.txt",
    ]
    for name in required:
        assert (out / name).is_file(), f"Missing required page: {name}"
    homepage = (out / "index.html").read_text()
    translations = json.loads(re.search(r"const translations=(\{.*?\});", homepage).group(1))
    options = re.findall(r'<option value="([a-z]+)"', homepage)
    assert len(options) == 25 and set(options) == set(translations)
    assert all(len(v) == 14 for v in translations.values())
    for name in ("index.html", "services/index.html"):
        path = out / name
        parser = Links()
        parser.feed(path.read_text())
        for href in parser.links:
            url = urlsplit(href)
            if url.scheme or url.netloc or not url.path:
                continue
            raw = unquote(url.path)
            if raw.startswith("/"):
                if base and raw != base and not raw.startswith(base + "/"):
                    raise AssertionError(f"Unprefixed URL in {name}: {href}")
                target = out / raw[len(base):].lstrip("/")
            else:
                target = path.parent / raw
            if target.is_dir():
                target /= "index.html"
            assert target.is_file(), f"Broken local reference in {name}: {href}"
    assert not (out / "CNAME").exists()
    print(f"Validated {len(required)} required routes, 25 home languages and main/service links; base={base or '/'}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--base", default="")
    args = parser.parse_args()
    base = args.base.rstrip("/")
    assert not base or (base.startswith("/") and not base.startswith("//"))
    stage(args.out.resolve(), base)
    validate(args.out.resolve(), base)
