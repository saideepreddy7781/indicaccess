# Contributing to IndicAccess

Add a keyboard regression for reading order or a synthetic script-shaping case.

Use Python 3.12 with uv. Work on a short branch. Keep changes focused, add a failing test first and include the corrected behaviour. Tests use temporary workspaces. Do not commit .local, virtual environments, personal files, real hardware dumps or third-party material without permission.

```sh
uv sync --locked --python 3.12
uv run --locked python -m pytest -q
uvx ruff check .
uvx ruff format --check .
uv run --locked --with playwright python browser_check.py
```

The optional browser check requires installed Chrome. It uses a temporary workspace and checks an exported ZIP and narrow viewport layout. CI runs Python tests on Linux, macOS and Windows. Verify the workflow on your fork before relying on it. Review changes to uv.lock and THIRD_PARTY.md when updating dependencies.

Explain the user-facing change and limitations in your pull request. Include test commands and evidence. Use anonymised or synthetic examples only. Confirm you have rights to contribute under Apache-2.0. See SECURITY.md for confidential reports.

## Release checklist

- Test from a clean checkout, then repeat the sample offline.
- Run CI and keyboard navigation checks. Document actual device coverage and unresolved issues.
- Review sample and dependency notices. Inspect the source archive for private files.
- Enable private reports, review release notes, tag the reviewed commit and publish checksums alongside source archives.
