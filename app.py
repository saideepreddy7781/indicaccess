import argparse
import io
import json
import shutil
from pathlib import Path

from flask import redirect, render_template, request, send_file

import engine as e
from local import create, serve, workspace


def dashboard(root):
    app = create("IndicAccess", "#86401f", "అ")
    app.config.update(MAX_FORM_PARTS=2000, MAX_FORM_MEMORY_SIZE=8000000)

    @app.get("/")
    def home():
        rows = (
            e.db(root).execute("select id,title,revision from docs order by rowid desc").fetchall()
        )
        return render_template("index.html", rows=rows, ocr=bool(shutil.which("tesseract")))

    @app.post("/open")
    def open_doc():
        if request.form.get("demo"):
            data = (e.HERE / "fixtures/mixed-1.pdf").read_bytes()
            title = "Library workshop · sample"
            lang = ""
        else:
            data = request.files["pdf"].read()
            title = request.form["title"]
            lang = request.form["lang"]
        key = e.intake(root, data, title, lang)
        return redirect("/review/" + key + "/1")

    @app.get("/image/<key>/<int:n>")
    def image(key, n):
        e.load(root, key)
        return send_file(root / key / f"{n}.png")

    @app.route("/review/<key>/<int:n>", methods=["GET", "POST"])
    def review(key, n):
        doc = e.load(root, key)
        e.check(1 <= n <= len(doc["pages"]), "Unknown page")
        if request.method == "POST":
            e.check(
                int(request.form["revision"]) == doc["revision"],
                "Older revision. Refresh to continue.",
            )
            action = request.form.get("action", "save")
            if action in ("draft", "approved"):
                e.check(
                    action == "draft" or request.form.get("privacy"),
                    "Review the privacy warning before approval",
                )
                return send_file(
                    e.package(doc, action == "approved"),
                    as_attachment=True,
                    download_name=f"indic-{action}.zip",
                )
            e.edit(doc, n, request.form)
            e.save(root, doc)
            return redirect(f"/review/{key}/{n}?saved=1" + ("#last" if action == "add" else ""))
        return render_template(
            "review.html",
            doc=doc,
            q=e.qa(doc),
            n=n,
            page=doc["pages"][n - 1],
            roles=e.ROLES,
            langs=e.LANGS,
        )

    @app.get("/model/<key>")
    def model(key):
        return send_file(
            io.BytesIO(json.dumps(e.load(root, key), ensure_ascii=False, indent=2).encode()),
            as_attachment=True,
            download_name="private-review.json",
        )

    @app.post("/delete/<key>")
    def delete(key):
        e.load(root, key)
        e.check(request.form.get("confirm"), "Confirm deletion")
        with e.db(root) as c:
            c.execute("delete from docs where id=?", (key,))
        shutil.rmtree(root / key, ignore_errors=True)
        return redirect("/")

    return app


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--inspect", type=Path)
    p.add_argument("--ocr", default="")
    a = p.parse_args()
    root = workspace()
    if a.inspect:
        key = e.intake(root, a.inspect.read_bytes(), a.inspect.stem, a.ocr)
        print(key, json.dumps(e.qa(e.load(root, key)), indent=2))
    else:
        serve(dashboard(root), 8714)
