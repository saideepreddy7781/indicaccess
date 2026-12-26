"""Bounded PDF worker. The parent process monitors elapsed time and memory."""

import csv
import io
import json
import re
import subprocess
import sys
from pathlib import Path

import pypdfium2 as pdf
from pypdf import PdfReader


def native(page):
    text = page.get_textpage()
    if text.count_chars() > 30000:
        raise ValueError("Page text limit")
    w, h = page.get_size()
    chars = []
    boxes = []

    def line():
        x = "".join(chars).strip()
        if x:
            if boxes and not page.get_rotation():
                lefts, b, r, t = zip(*boxes)
                rect = [min(lefts) / w, 1 - max(t) / h, max(r) / w, 1 - min(b) / h]
            else:
                rect = [0, 0, 1, 1]
            yield x, rect, None
        chars.clear()
        boxes.clear()

    for i in range(text.count_chars()):
        char = text.get_text_range(i, 1)
        if char in ("\n", "\r"):
            yield from line()
        else:
            chars.append(char)
            if char.strip():
                try:
                    boxes.append(text.get_charbox(i))
                except Exception:
                    pass
    yield from line()


def ocr(image, lang, w, h):
    if lang not in ("eng", "tel", "hin", "tel+eng", "hin+eng", "eng+tel+hin"):
        raise ValueError
    raw = subprocess.run(
        ["tesseract", str(image), "stdout", "-l", lang, "tsv"],
        capture_output=True,
        check=True,
        timeout=25,
    ).stdout
    lines = {}
    for row in csv.DictReader(io.StringIO(raw.decode()), delimiter="\t", quoting=csv.QUOTE_NONE):
        if row["level"] != "5" or not row["text"].strip():
            continue
        x, y, b, d = [int(row[k]) for k in ("left", "top", "width", "height")]
        key = tuple(row[k] for k in ("block_num", "par_num", "line_num"))
        lines.setdefault(key, []).append(
            (row["text"], x / w, y / h, (x + b) / w, (y + d) / h, float(row["conf"]))
        )
    for values in lines.values():
        words, lefts, t, r, b, c = zip(*values)
        yield " ".join(words), [min(lefts), min(t), max(r), max(b)], round(min(c), 1)


def inspect(folder, lang):
    path = folder / "input.pdf"
    reader = PdfReader(path)
    if reader.is_encrypted:
        raise ValueError
    doc = pdf.PdfDocument(path)
    if not 1 <= len(doc) <= 30:
        raise ValueError
    root = reader.root_object
    out = dict(
        language=str(root.get("/Lang", ""))[:40],
        tag_tree="/StructTreeRoot" in root,
        pages=[],
        blocks=[],
    )
    for n, page in enumerate(doc, 1):
        w, h = page.get_size()
        if min(w, h) < 1 or max(w, h) > 10000:
            raise ValueError
        info = reader.pages[n - 1]
        resources = info.get("/Resources", {}).get_object() if "/Resources" in info else {}
        fonts = resources["/Font"].get_object() if "/Font" in resources else {}
        missing = sum("/ToUnicode" not in f.get_object() for f in fonts.values())
        images = any(True for _ in page.get_objects(filter=[pdf.raw.FPDF_PAGEOBJ_IMAGE]))
        image = folder / f"{n}.png"
        bitmap = page.render(scale=min(3, 1700 / max(w, h)), draw_annots=False)
        pil = bitmap.to_pil()
        pil.save(image)
        data = list(native(page))
        kind = "mixed" if images and data else "text" if data else "scan or blank"
        method = "pdf"
        if lang:
            data = list(ocr(image, lang, pil.width, pil.height))
            method = "ocr"
        if not data:
            data = [("", [0, 0, 1, 1], None)]
            method = "manual"
        if len(data) > 220:
            raise ValueError
        out["pages"].append(dict(page=n, width=w, height=h, kind=kind, missing_maps=missing))
        for i, (text, box, conf) in enumerate(data, 1):
            language = (
                "te" if re.search("[ఀ-౿]", text) else "hi" if re.search("[ऀ-ॿ]", text) else "en"
            )
            flags = []
            if language != "en":
                flags.append("Check Indic shaping and spacing")
            if re.search("[\ufffd\ue000-\uf8ff\u200b-\u200f]", text):
                flags.append("Unusual character")
            if conf is not None and conf < 80:
                flags.append("Low OCR confidence")
            if not text:
                flags.append("Transcription required")
            out["blocks"].append(
                dict(
                    id=f"p{n}b{i}",
                    page=n,
                    bbox=[min(1, max(0, round(x, 5))) for x in box],
                    source_method=method,
                    confidence=conf,
                    raw_text=text,
                    reviewed_text=text,
                    language=language,
                    kind="paragraph",
                    status="pending",
                    flags=flags,
                    href="",
                )
            )
        page.close()
    (folder / "result.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf8")


if __name__ == "__main__":
    inspect(Path(sys.argv[1]), sys.argv[2])
