import copy
import hashlib
import io
import json
import re
import secrets
import shutil
import sqlite3
import subprocess
import sys
import time
import zipfile
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

import jsonschema
import psutil

from local import now

HERE = Path(__file__).parent
ROLES = {
    "paragraph": "Paragraph",
    "heading": "Heading",
    "subheading": "Subheading",
    "list": "List",
    "table": "Table",
    "image": "Image description",
    "link": "Link",
    "artifact": "Decorative / skip",
}
LANGS = {"en": "English", "te": "తెలుగు", "hi": "हिन्दी"}


def check(value, message):
    if not value:
        raise ValueError(message)


def db(root):
    c = sqlite3.connect(root / "review.db")
    c.execute(
        "create table if not exists docs(id text primary key,title text,revision integer,data text)"
    )
    return c


def load(root, key):
    row = db(root).execute("select data from docs where id=?", (key,)).fetchone()
    check(row, "Workspace not found")
    return json.loads(row[0])


def save(root, doc):
    old = doc["revision"]
    doc["revision"] += 1
    for i, b in enumerate(doc["blocks"], 1):
        b["reading_order"] = i
    jsonschema.validate(doc, json.loads((HERE / "schemas/document.schema.json").read_text()))
    with db(root) as c:
        if old == 0:
            c.execute(
                "insert into docs values(?,?,?,?)", (doc["id"], doc["title"], 1, json.dumps(doc))
            )
        else:
            check(
                c.execute(
                    "update docs set revision=?,data=? where id=? and revision=?",
                    (old + 1, json.dumps(doc), doc["id"], old),
                ).rowcount,
                "Newer changes exist. Reopen the document.",
            )


def process(folder, lang):
    with subprocess.Popen(
        [sys.executable, str(HERE / "worker.py"), str(folder), lang],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    ) as p:
        start = time.monotonic()
        proc = psutil.Process(p.pid)
        while p.poll() is None:
            try:
                tasks = [proc] + proc.children(recursive=True)
                if (
                    time.monotonic() - start > 90
                    or sum(t.memory_info().rss for t in tasks) > 800 * 1024**2
                ):
                    for t in reversed(tasks):
                        try:
                            t.kill()
                        except psutil.NoSuchProcess:
                            pass
                    raise ValueError("PDF worker exceeded time or memory limit")
            except psutil.NoSuchProcess:
                pass
            time.sleep(0.06)
        check(
            p.returncode == 0,
            "Could not process PDF. Check the file, page limits and any selected Tesseract languages.",
        )


def intake(root, data, title, lang=""):
    check(data.startswith(b"%PDF-") and len(data) <= 20 * 1024**2, "Select a PDF up to 20 MiB")
    if lang:
        check(
            shutil.which("tesseract"),
            "Tesseract is unavailable. Install it with the selected languages or use PDF text.",
        )
    key = secrets.token_hex(12)
    folder = root / key
    folder.mkdir(mode=0o700)
    try:
        (folder / "input.pdf").write_bytes(data)
        process(folder, lang)
        doc = json.loads((folder / "result.json").read_text(encoding="utf8"))
        doc.update(
            id=key,
            title=title.strip()[:150] or "Untitled",
            schema_version=1,
            revision=0,
            created=now(),
            source_sha256=hashlib.sha256(data).hexdigest(),
            events=[],
            ocr=lang,
            confirmed_pages=[],
        )
        save(root, doc)
        return key
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    finally:
        for f in ("input.pdf", "result.json"):
            (folder / f).unlink(missing_ok=True)


def valid_link(href):
    try:
        url = urlsplit(href)
        return (
            url.scheme == "https"
            and url.hostname
            and not url.username
            and not url.password
            and not re.search(r"[\s\\]", href)
        )
    except ValueError:
        return False


def edit(doc, n, form):
    check(int(form["revision"]) == doc["revision"], "This tab is out of date. Reopen the document.")
    local = {b["id"]: b for b in doc["blocks"] if b["page"] == n}
    order = form.getlist("order")
    check(local and sorted(order) == sorted(local), "Incomplete page submission")
    updated = []
    changed = []
    for key in order:
        b = copy.deepcopy(local[key])
        kind = form["role_" + key]
        language = form["lang_" + key]
        check(kind in ROLES and language in LANGS, "Unsupported block")
        text = form["text_" + key]
        href = form["href_" + key] if kind == "link" else ""
        done = bool(form.get("check_" + key))
        check(len(text) <= 20000 and len(href) <= 1500, "Block too large")
        if kind == "link" and (done or href):
            check(valid_link(href), "A link needs an HTTPS destination without credentials")
        if done and kind != "artifact":
            check(text.strip(), "Transcribe the block or mark it decorative")
            if kind == "table":
                rows = [row.split("|") for row in text.strip().splitlines()]
                check(
                    len(rows) > 1
                    and len(rows[0]) > 1
                    and all(len(r) == len(rows[0]) and all(x.strip() for x in r) for r in rows),
                    "Tables need a header and equal-width rows separated by |",
                )
        b.update(
            language=language,
            reviewed_text=text,
            kind=kind,
            href=href,
            status="reviewed" if done else "pending",
        )
        if b != local[key]:
            changed.append(key)
        updated.append(b)
    add = form.get("action") == "add"
    if add:
        check(len(updated) < 220, "Page limit reached")
        b = copy.deepcopy(updated[-1])
        b.update(
            id="m" + secrets.token_hex(6),
            source_method="manual",
            raw_text="",
            reviewed_text="",
            kind="paragraph",
            status="pending",
            href="",
            bbox=[0, 0, 1, 1],
            flags=[],
            confidence=None,
        )
        updated.append(b)
    doc["confirmed_pages"] = [x for x in doc["confirmed_pages"] if x != n]
    if form.get("order_ok") and not add:
        doc["confirmed_pages"].append(n)
    doc["blocks"] = (
        [b for b in doc["blocks"] if b["page"] < n]
        + updated
        + [b for b in doc["blocks"] if b["page"] > n]
    )
    doc["events"].append(dict(at=now(), page=n, changed=changed, order=[b["id"] for b in updated]))
    doc["events"] = doc["events"][-100:]


def qa(doc):
    blocks = doc["blocks"]
    pending = [b["id"] for b in blocks if b["status"] != "reviewed"]
    sensitive = [
        b["id"]
        for b in blocks
        if b["kind"] != "artifact"
        and re.search(r"[\w.-]+@[\w.-]+|\d(?:[ -]?\d){9,}", b["reviewed_text"])
    ]
    unordered = [p["page"] for p in doc["pages"] if p["page"] not in doc["confirmed_pages"]]
    visible = [b["kind"] for b in blocks if b["kind"] != "artifact"]
    title = visible and visible[0] == "heading" and visible.count("heading") == 1
    checks = {
        "source_language": "pass" if doc["language"] else "fail",
        "source_tag_tree": "pass" if doc["tag_tree"] else "fail",
        "pdf_ua": "not-tested",
        "heading_structure": "pass" if title else "fail",
        "reading_order": "requires-human-review" if unordered else "pass",
        "block_review": "requires-human-review" if pending else "pass",
        "sensitive_patterns": "requires-human-review" if sensitive else "not-tested",
    }
    return dict(
        source_sha256=doc["source_sha256"],
        reviewed=len(blocks) - len(pending),
        total=len(blocks),
        pending=pending,
        order_pending=unordered,
        possible_personal_data=sensitive,
        checks=checks,
        ready=bool(title and not pending and not unordered),
        revision=doc["revision"],
        trace=[
            dict(
                id=b["id"],
                page=b["page"],
                status=b["status"],
                role=b["kind"],
                method=b["source_method"],
                flags=b["flags"],
            )
            for b in blocks
        ],
    )


def markup(b):
    x = escape(b["reviewed_text"])
    role = b["kind"]
    attr = f'lang="{b["language"]}" id="{b["id"]}" data-page="{b["page"]}"'
    if role == "artifact":
        return ""
    if role == "list":
        return f"<ul {attr}>" + "".join("<li>" + i + "</li>" for i in x.splitlines()) + "</ul>"
    if role == "table":
        rows = []
        for i, row in enumerate(x.strip().splitlines()):
            cells = "".join(
                f'<th scope="col">{v}</th>' if i == 0 else f"<td>{v}</td>" for v in row.split("|")
            )
            rows.append("<tr>" + cells + "</tr>")
        return f"<table {attr}>" + "".join(rows) + "</table>"
    if role == "link" and valid_link(b["href"]):
        return f'<p {attr}><a rel="noreferrer" href="{escape(b["href"])}">{x}</a></p>'
    tag = {"heading": "h1", "subheading": "h2", "image": "aside"}.get(role, "p")
    if role == "image":
        x = (
            "["
            + {"te": "చిత్ర వివరణ", "hi": "चित्र विवरण", "en": "Image description"}[b["language"]]
            + "] "
            + x
        )
    return f"<{tag} {attr}>{x}</{tag}>"


def wrap(title, body):
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'
        + escape(title)
        + "</title><style>body{max-width:44rem;margin:auto;padding:2rem;font:1.2rem/1.75 system-ui;color:#152432;overflow-wrap:anywhere}th,td{padding:.5rem;border:1px solid #555}pre{white-space:pre-wrap;font-size:1rem}header{color:#7f370c;border-bottom:1px solid;padding:1rem 0}</style></head><body>"
        + body
        + "</body></html>"
    )


def package(doc, approved):
    q = qa(doc)
    check(
        not approved or q["ready"],
        "Review all blocks, confirm each page order and start with one heading",
    )
    status = (
        "Reviewer-approved alternative" if approved else "DRAFT · Review incomplete or unconfirmed"
    )
    html = wrap(
        doc["title"],
        "<header>"
        + status
        + " · Refer to the original notice for official information.</header><main>"
        + "".join(map(markup, doc["blocks"]))
        + "</main>",
    )
    q.update(status=status, html_sha256=hashlib.sha256(html.encode()).hexdigest())
    text = json.dumps(q, indent=2, ensure_ascii=False)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("alternative.html" if approved else "draft.html", html)
        z.writestr("qa.json", text)
        z.writestr(
            "qa.html",
            wrap(
                "Review evidence",
                "<h1>Review evidence</h1><p>"
                + status
                + ". No compliance certification.</p><pre>"
                + escape(text)
                + "</pre>",
            ),
        )
    out.seek(0)
    return out
