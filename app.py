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

st.set_page_config(page_title="RF Budget — SIRFA", layout="wide")

nav = st.navigation([
    st.Page("paginas/sirfa.py", title="SIRFA — balanço de potência", default=True),
    st.Page("paginas/cascata_generica.py", title="Cascata genérica (NF / IP3)"),
])
nav.run()
