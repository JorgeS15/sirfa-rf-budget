"""SIRFA — análise da cadeia RF do leitor (balanço de potência, resposta TX, AGC RX, ruído).

Correr:  python -m streamlit run app.py
Estrutura:
  sirfa/   modelo sem Streamlit (componentes, cadeia, AGC, ligação, parâmetros, presets)
  ui/      barra lateral (parâmetros globais), editor de presets, diagrama, gráficos comuns
  paginas/ uma página por tarefa
"""

import importlib
import os
import sys
import time
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).parent))

_MODULOS = ["sirfa", "sirfa.componentes", "sirfa.ligacao", "sirfa.parametros", "sirfa.presets", "sirfa.cadeia",
            "sirfa.agc", "sirfa.analise", "ui.graficos", "ui.estado", "ui.diagrama", "ui.editor",
            "ui.relatorio", "ui.barra_lateral"]


def _recarregar_modulos_alterados() -> None:
    """Recarrega os módulos do projeto cujo ficheiro mudou desde que foram importados (o Streamlit
    volta a correr as páginas, mas não os módulos já importados — após um git pull ficariam antigos)."""
    em_cadeia = False                            # recarregado um módulo, recarregam-se os que vêm depois
    for nome in _MODULOS:                        # (podem ter feito «from x import y» do antigo)
        mod = sys.modules.get(nome)
        if mod is None or not getattr(mod, "__file__", None):
            continue
        # Sem marca = importado por uma versão anterior deste app.py (ou antes de ele correr): não se sabe
        # de quando é, por isso recarrega-se uma vez. Os módulos vão por ordem de dependência.
        try:
            alterado = (em_cadeia or not hasattr(mod, "_carregado_em")
                        or os.path.getmtime(mod.__file__) > mod._carregado_em)
        except OSError:
            continue
        if alterado:
            mod = importlib.reload(mod)
            mod._carregado_em = time.time()
            em_cadeia = True


_recarregar_modulos_alterados()

st.set_page_config(page_title="SIRFA — cadeia RF", layout="wide", initial_sidebar_state="expanded")

from ui import barra_lateral  # noqa: E402

barra_lateral.render()

paginas = [
    st.Page("paginas/inicio.py", title="Início", default=True),
    st.Page("paginas/diagrama.py", title="Diagrama de blocos"),
    st.Page("paginas/balanco.py", title="Balanço"),
    st.Page("paginas/resposta_tx.py", title="Resposta TX"),
    st.Page("paginas/agc_rx.py", title="AGC RX"),
    st.Page("paginas/banda_rx.py", title="AGC RX na banda"),
    st.Page("paginas/ruido_rx.py", title="Ruído e compressão RX"),
    st.Page("paginas/ligacao.py", title="Ligação pelo ar"),
    st.Page("paginas/verificacoes.py", title="Verificações"),
    st.Page("paginas/fontes.py", title="Fontes e fórmulas"),
]
st.navigation(paginas, position="top").run()
