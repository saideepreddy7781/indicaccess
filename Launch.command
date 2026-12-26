#!/bin/zsh
cd "$(dirname "$0")" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"
uv run --locked --python 3.12 --no-dev python app.py || { echo "See README.md for setup."; read -r; }
