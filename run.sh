#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
uv run --with-requirements requirements.txt streamlit run app.py
