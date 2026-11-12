"""
Ponto de entrada da aplicação.  Executar com:  python -m streamlit run app.py

Páginas:
  - SIRFA: balanço de potência da cadeia RF8AUX (docs/Balanco_Potencia_RF8AUX.xlsx)
  - Cascata genérica: NF / IP3 / P1dB em cascata para qualquer cadeia RF/IF
"""
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).parent))


def _recarregar_modulos_alterados() -> None:
    """Recarrega os módulos do projeto cujo ficheiro mudou desde que foram importados.

    O Streamlit volta a correr as páginas a cada interação, mas não os módulos já importados; depois de
    um `git pull` (ou de uma atualização automática na Streamlit Community Cloud) ficariam versões antigas
    em memória. A ordem respeita as dependências (modelo → interface)."""
    import importlib
    import os
    import time

    for nome in ("sirfa_model", "tx_freq", "rx_chain", "rx_chain_ui", "rx_agc_ui"):
        mod = sys.modules.get(nome)
        if mod is None or not getattr(mod, "__file__", None):
            continue
        try:
            alterado = os.path.getmtime(mod.__file__) > getattr(mod, "_carregado_em", 0.0)
        except OSError:
            continue
        if alterado:
            mod = importlib.reload(mod)
            mod._carregado_em = time.time()


_recarregar_modulos_alterados()

st.set_page_config(page_title="RF Budget — SIRFA", layout="wide")

nav = st.navigation([
    st.Page("paginas/sirfa.py", title="SIRFA — balanço de potência", default=True),
    st.Page("paginas/cascata_generica.py", title="Cascata genérica (NF / IP3)"),
])
nav.run()
