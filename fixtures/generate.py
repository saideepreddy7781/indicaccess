"""Developer-only sample builder. Run with Playwright, Chrome and @fontsource packages."""

import base64
import shutil
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

root = Path(__file__).parent


def font(name, script, alias):
    src = Path(sys.argv[1]) / "@fontsource" / name
    shutil.copyfile(src / "LICENSE", root / (name + "-LICENSE.txt"))
    raw = (src / "files" / f"{name}-{script}-400-normal.woff2").read_bytes()
    return (
        "@font-face{font-family:"
        + alias
        + ";src:url(data:font/woff2;base64,"
        + base64.b64encode(raw).decode()
        + ")}"
    )


css = (
    font("noto-sans", "latin", "Latin")
    + font("noto-sans-telugu", "telugu", "Telugu")
    + font("noto-sans-devanagari", "devanagari", "Hindi")
)
css += """
body{margin:0;padding:50px;font:22px/1.6 Latin,Telugu,Hindi;color:#182c45}
h1,h2{font-weight:400;line-height:1.5}
h1{font-size:40px;margin:26px 0 24px}h2{font-size:28px;color:#8d3f12}
b{font-weight:400;color:#8d3f12;font-size:18px}
hr{border:1px solid #ccab91}p{margin:15px 0}
"""
phrases = {
    "en": [
        "Library workshop",
        "Bring a notebook and a pencil.",
        "Registration",
        "Room 204, Central Library",
    ],
    "te": ["గ్రంథాలయ శిక్షణ", "నోటు పుస్తకం తీసుకురండి.", "నమోదు", "కేంద్ర గ్రంథాలయం, గది 204"],
    "hi": ["पुस्तकालय कार्यशाला", "एक नोटबुक और पेंसिल लाएँ।", "पंजीकरण", "केंद्रीय पुस्तकालय, कमरा 204"],
    "mixed": [
        "గ్రంథాలయ శిక్షణ",
        "Bring a notebook and a pencil.",
        "पंजीकरण",
        "Room 204, Central Library",
    ],
}
with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    page = browser.new_page(viewport={"width": 700, "height": 900})
    for lang, lines in phrases.items():
        for i in range(8):
            title, body, signup, room = lines
            attr = "" if i % 2 == 0 else 'lang="' + (lang if lang != "mixed" else "te") + '"'
            src = f"""<!doctype html><html {attr}><style>{css}</style><body><b>LEARNING CENTRE &nbsp; / &nbsp; SAMPLE {i + 1:02}</b><hr>
            <h1>{title}</h1><p>{12 + i} March 2027 · 10:30 AM</p><p>{room}</p><p>{body}</p>
            <h2>{signup}</h2><p>https://example.org/workshop</p></body></html>"""
            page.set_content(src)
            page.evaluate("document.fonts.ready")
            if i == 7:
                image = base64.b64encode(page.screenshot()).decode()
                page.set_content(
                    f'<body style="margin:0"><img width="700" src="data:image/png;base64,{image}">'
                )
            page.pdf(
                path=root / f"{lang}-{i + 1}.pdf",
                width="700px",
                height="900px",
                tagged=i % 3 == 0,
                print_background=True,
            )
    browser.close()
