"""Teste rápido: abre cada página com o AppTest e falha se alguma lançar exceção.
Correr: python tests/smoke_paginas.py"""
import sys

from streamlit.testing.v1 import AppTest

PAGINAS = ["inicio", "diagrama", "balanco", "resposta_tx", "agc_rx", "banda_rx", "ruido_rx", "ligacao", "verificacoes", "fontes"]
falhas = 0
for p in PAGINAS:
    at = AppTest.from_file("../app.py", default_timeout=180)
    at.run()
    if p != "inicio":
        at.switch_page(f"paginas/{p}.py")
        at.run()
    errs = [str(e.value)[:600] for e in at.exception]
    falhas += bool(errs)
    print(p, "EXCEÇÃO" if errs else "ok", errs or "")
sys.exit(1 if falhas else 0)
