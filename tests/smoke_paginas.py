"""Teste rápido: abre cada página com o AppTest, nas duas línguas, e falha se alguma lançar exceção.
Verifica também que mudar a língua não perde os parâmetros e não muda os números.
Correr: python tests/smoke_paginas.py"""

import os
import re
import sys

from streamlit.testing.v1 import AppTest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from sirfa import idioma  # noqa: E402

PAGINAS = [
    "inicio",
    "diagrama",
    "balanco",
    "resposta_tx",
    "agc_rx",
    "banda_rx",
    "ruido_rx",
    "ligacao",
    "verificacoes",
    "fontes",
]
# Palavras que não podem aparecer com a interface em inglês
PORTUGUES = re.compile(r"[ãõç]|\b(de(?!-)|da|em|para|sem|não|máx|mín|típ|antena|filtro|cadeia|ruído)\b", re.I)


def abrir(pagina: str, lang: str) -> AppTest:
    at = AppTest.from_file("../app.py", default_timeout=180)
    at.query_params["lang"] = lang
    idioma.definir(lang)  # o AppTest volta a formatar as opções neste fio de execução
    at.run()
    if pagina != "inicio":
        at.switch_page(f"paginas/{pagina}.py")
        at.run()
    return at


def textos(at: AppTest) -> list[str]:
    out = []
    for tipo in ("title", "subheader", "markdown", "caption", "warning", "info", "error", "success"):
        out += [str(e.value) for e in getattr(at, tipo)]
    for tipo in ("radio", "checkbox", "selectbox", "number_input", "slider", "select_slider", "button", "toggle"):
        for e in getattr(at, tipo):
            out += [e.label, *(str(o) for o in getattr(e, "options", []) or []), str(getattr(e, "help", "") or "")]
    out += [m.label for m in at.metric] + [str(m.value) for m in at.metric]
    for d in at.dataframe:
        out += [str(c) for c in d.value.columns] + [str(v) for v in d.value.to_numpy().ravel()]
    return [t for t in out if "data:image" not in t and t != "Language / Idioma" and t != "Português"]


def numeros(at: AppTest) -> list[str]:
    return [re.sub(r"[^\d.+−-]+", " ", str(m.value)).strip() for m in at.metric]


falhas = 0
for p in PAGINAS:
    vistos = {}
    for lang in ("en", "pt"):
        at = abrir(p, lang)
        erros = [str(e.value)[:600] for e in at.exception]
        if lang == "en":
            erros += [f"em português: {t[:160]}" for t in textos(at) if PORTUGUES.search(t)]
        vistos[lang] = numeros(at)
        falhas += bool(erros)
        print(p, lang, "FALHA" if erros else "ok", *erros, sep="\n  " if erros else " ")
    if vistos["en"] != vistos["pt"]:
        falhas += 1
        print(p, "FALHA: números diferentes entre línguas", vistos)

# Mudar a língua a meio: os parâmetros globais mantêm-se
at = abrir("agc_rx", "en")
at.number_input(key="g_dist_mm").set_value(123.0)
at.select_slider(key="g_att_tx").set_value(5.0)
at.run()
at.radio(key="idioma").set_value("pt")
at.run()
idioma.definir("pt")
estado = (at.title[0].value, at.number_input(key="g_dist_mm").value, at.select_slider(key="g_att_tx").value)
ok = not at.exception and estado == ("AGC RX — em função da potência na antena", 123.0, 5.0)
falhas += not ok
print("mudar de língua", "ok" if ok else f"FALHA {estado} {[str(e.value) for e in at.exception]}")
sys.exit(1 if falhas else 0)
