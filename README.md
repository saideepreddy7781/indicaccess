# IndicAccess

Turn an English, Telugu or Hindi PDF into a human-reviewed HTML alternative while preserving the source text and page references.

**0.1.0 preview** · Apache-2.0 · Local Python application · No hosted account required

![Mixed-language notice alongside its reading order and reviewed text](docs/preview.png)

## Quick start

Install [uv](https://docs.astral.sh/uv/) and Git, then run these commands in a terminal. On macOS, you can also double-click `Launch.command` in the cloned folder. First setup needs internet access to obtain the locked dependencies and Python if missing.

```sh
git clone https://github.com/saideepreddy7781/indicaccess.git
cd indicaccess
uv run --locked --python 3.12 --no-dev python app.py
```

Open the app at http://127.0.0.1:8714. Stop the server with Ctrl+C. After setup, run `uv run --offline --locked --python 3.12 --no-dev python app.py` for offline use. Set PORT to change ports or NO_BROWSER=1 to skip opening a tab. Use a single local user and keep the admin server on loopback.

Choose **Review a sample notice**. Compare the Telugu and Hindi blocks with the page. Mark the first line decorative, set the workshop title as the heading and correct any extraction mistakes. Confirm the blocks and order, save, then review the sharing checklist.

Local state lives under .local in this directory by default. Set WORKSPACE to use a dedicated private directory. Keep backups separate from the source repository.

## Import and review history

Import a PDF, compare each block with its source page and save the reading order before exporting the HTML alternative.

![PDF import and review history](docs/import.png)

## Review workflow

1. Open a PDF you are permitted to process. Choose native text, manual transcription or local OCR. The PDF worker checks the source language, tag-tree presence and font mappings, renders page images and proposes line-level blocks.
2. Hover or focus a block to highlight its approximate source area. Use the arrow buttons with Tab and Enter or drag blocks within a page. Add blocks for missing material or image descriptions. Split mixed-language content manually by editing the original block and adding a new one. Move the new block into position.
3. Choose English, Telugu or Hindi for each block. Correct the text against the page, including dates and numbers. Use one heading for the first visible block. Enter lists on separate lines, tables with | between cells and a header row, and meaningful link labels with an HTTPS destination. Mark purely decorative material to omit it.
4. Confirm every reviewed block and the completeness and order of each page. Save before changing pages. A revision check prevents stale tabs from overwriting newer work. The private JSON retains raw text, approximate boxes, methods and a record of recent changes.
5. Inspect the draft ZIP. Resolve warnings and review sensitive information before approving. The approved ZIP contains alternative.html, qa.html and qa.json. The QA record links each block ID to its page and includes hashes for the source and generated HTML. Approval records a reviewer's judgement. No WCAG, PDF/UA or legal certification is performed.

## Local OCR and checks

Install Tesseract separately with eng, tel and hin trained data for the languages needed. Confirm availability with `tesseract --list-langs`. Selecting OCR runs it on every rendered page, replacing the initial native text proposal. Without Tesseract, scan pages begin with an empty transcription and can be completed manually.

```sh
uv run python app.py --inspect fixtures/mixed-1.pdf
uv run python app.py --inspect fixtures/te-8.pdf --ocr tel+eng
```

Inputs are limited to 20 MiB and 30 unencrypted pages. A separate process is monitored for 90 seconds and 800 MiB aggregate resident memory. Its limits are best effort. It is not an OS sandbox. Native page text is capped at 30,000 characters and 220 blocks per page. Coordinates are normalized left, top, right, bottom from the upper left. Rotated and manually added blocks may cover the whole page. An image plus native text suggests mixed content. These classifications and script guesses require review.

## Evaluation

The 32 synthetic PDFs cover English, Hindi, Telugu and mixed notices with different dates, metadata and tag settings. Each eighth fixture is a raster scan. The tests exercise intake, page classification, provenance, stale revisions, escaped output and approval gates. OCR parsing uses simulated TSV. A live Tesseract run, screen-reader test and veraPDF integration remain open. Test heading navigation, correct language switching, dates, table headers, link activation and keyboard-only reordering with consenting reviewers before deployment.

To rebuild the optional corpus, use a development checkout with Chrome, Python Playwright and the @fontsource packages for noto-sans, noto-sans-telugu and noto-sans-devanagari. Run `python fixtures/generate.py /path/to/node_modules`. The [semantic schema](schemas/document.schema.json) documents saved review data. The app produces HTML alternatives only. It never rewrites PDF tags or opens embedded attachments.

## Contribute

Run `uv run --locked --python 3.12 python -m pytest -q`. The macOS preview run passed 37 tests. See [contribution guidance](CONTRIBUTING.md), [security and privacy](SECURITY.md), [third-party notices](THIRD_PARTY.md) and the [licence](LICENSE).
