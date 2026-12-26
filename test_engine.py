import hashlib
import json
import zipfile

import pytest
from werkzeug.datastructures import MultiDict

import engine as e
import worker


@pytest.mark.parametrize("pdf", sorted((e.HERE / "fixtures").glob("*.pdf")), ids=lambda p: p.stem)
def test_corpus(tmp_path, pdf):
    source = pdf.read_bytes()
    (tmp_path / "input.pdf").write_bytes(source)
    worker.inspect(tmp_path, "")
    doc = json.loads((tmp_path / "result.json").read_text(encoding="utf8"))
    assert doc["blocks"] and (tmp_path / "input.pdf").read_bytes() == source
    assert doc["pages"][0]["kind"] == ("scan or blank" if pdf.stem.endswith("-8") else "text")
    if pdf.stem.endswith("-8"):
        assert doc["blocks"][0]["source_method"] == "manual"
    if pdf.stem == "mixed-1":
        assert {"te", "hi", "en"} == {b["language"] for b in doc["blocks"]}


def test_review(tmp_path):
    path = e.HERE / "fixtures/mixed-1.pdf"
    data = path.read_bytes()
    key = e.intake(tmp_path, data, "Sample")
    doc = e.load(tmp_path, key)
    assert not e.qa(doc)["ready"] and e.qa(doc)["order_pending"] == [1]
    with pytest.raises(ValueError):
        e.package(doc, True)
    form = MultiDict(dict(order_ok="on", revision=1))
    for i, b in enumerate(reversed(doc["blocks"])):
        k = b["id"]
        form.add("order", k)
        form["role_" + k] = [
            "heading",
            "list",
            "table",
            "link",
            "paragraph",
            "image",
            "subheading",
        ][i]
        form["text_" + k] = ["<script>", "One\nTwo", "A|B\n1|2", "Visit", "Hello", "A map", "End"][
            i
        ]
        form["lang_" + k] = b["language"]
        form["check_" + k] = "on"
        form["href_" + k] = "https://example.org"
    e.edit(doc, 1, form)
    e.save(tmp_path, doc)
    assert (
        e.qa(doc)["ready"] and doc["source_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    )
    with pytest.raises(ValueError):
        e.edit(doc, 1, form)
    with zipfile.ZipFile(e.package(doc, True)) as z:
        html = z.read("alternative.html")
        assert all(
            x in html
            for x in (
                b"<h1",
                b"<table",
                b'lang="hi"',
                b'lang="te"',
                b"&lt;script&gt;",
                b"<ul",
                b"data-page",
            )
        )
        assert b"raw_text" not in z.read("qa.json")


def test_malformed(tmp_path):
    with pytest.raises(ValueError):
        e.intake(tmp_path, b"%PDF-broken", "Broken")
    assert not list(tmp_path.glob("*/input.pdf"))


def test_links():
    assert not e.valid_link("javascript:alert(1)") and not e.valid_link("https://u:p@fake.org")


def test_ocr(monkeypatch):
    class Stub:
        stdout = b"level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n5\t1\t1\t1\t1\t1\t0\t0\t50\t50\t42\tText"

    monkeypatch.setattr(worker.subprocess, "run", lambda *a, **kw: Stub())
    assert list(worker.ocr("fake", "eng", 100, 100)) == [("Text", [0, 0, 0.5, 0.5], 42)]
