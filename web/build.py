"""Junta em _site/ a página que corre a ferramenta no browser (publicada no GitHub Pages).

Correr, na raiz do repositório:
    npm pack @stlite/browser@<versão> && tar xzf stlite-browser-*.tgz     (cria a pasta package/)
    python web/build.py package/build
    python -m http.server -d _site
"""

import json
import shutil
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / "_site"


def ficheiros() -> dict[str, str]:
    nomes = ["app.py", "pyproject.toml"]
    for pasta in ("sirfa", "ui", "paginas"):
        nomes += [str(p.relative_to(RAIZ).as_posix()) for p in sorted((RAIZ / pasta).rglob("*"))]
    nomes = [n for n in nomes if n.endswith((".py", ".csv", ".toml"))]
    return {n: (RAIZ / n).read_text(encoding="utf-8") for n in nomes}


def main(stlite: Path) -> None:
    shutil.rmtree(SAIDA, ignore_errors=True)
    shutil.copytree(stlite, SAIDA / "stlite", ignore=shutil.ignore_patterns("*.map", "*.d.ts"))
    for nome in ("index.html", "page.css", "page.js"):
        shutil.copy(RAIZ / "web" / nome, SAIDA)
    # Os endereços das páginas (…/balanco) não existem como ficheiros: o GitHub Pages serve o 404.html
    shutil.copy(SAIDA / "index.html", SAIDA / "404.html")
    linhas = (RAIZ / "web" / "requirements.txt").read_text(encoding="utf-8").splitlines()
    app = {"requirements": [x for x in linhas if x and not x.startswith("#")], "files": ficheiros()}
    (SAIDA / "app.json").write_text(json.dumps(app, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
