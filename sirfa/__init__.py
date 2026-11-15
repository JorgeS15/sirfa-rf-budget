"""Modelo do SIRFA (sem Streamlit)."""

import os
import re

# Versão da ferramenta: vem do pyproject.toml (uma só fonte); ver CHANGELOG.md
try:
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "pyproject.toml"),
              encoding="utf-8") as _fh:
        VERSAO = re.search(r'^version\s*=\s*"([^"]+)"', _fh.read(), re.M).group(1)
except (OSError, AttributeError):
    VERSAO = "?"
