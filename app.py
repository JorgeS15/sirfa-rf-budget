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

_MODULOS = [
    "sirfa",
    "sirfa.idioma",
    "sirfa.componentes",
    "sirfa.ligacao",
    "sirfa.parametros",
    "sirfa.presets",
    "sirfa.cadeia",
    "sirfa.agc",
    "sirfa.analise",
    "ui.graficos",
    "ui.estado",
    "ui.diagrama",
    "ui.editor",
    "ui.relatorio",
    "ui.barra_lateral",
]


def _recarregar_modulos_alterados() -> None:
    """Recarrega os módulos do projeto cujo ficheiro mudou desde que foram importados (o Streamlit
    volta a correr as páginas, mas não os módulos já importados — após um git pull ficariam antigos)."""
    em_cadeia = False  # recarregado um módulo, recarregam-se os que vêm depois
    for nome in _MODULOS:  # (podem ter feito «from x import y» do antigo)
        mod = sys.modules.get(nome)
        if mod is None or not getattr(mod, "__file__", None):
            continue
        # Sem marca = importado por uma versão anterior deste app.py (ou antes de ele correr): não se sabe
        # de quando é, por isso recarrega-se uma vez. Os módulos vão por ordem de dependência.
        try:
            alterado = (
                em_cadeia or not hasattr(mod, "_carregado_em") or os.path.getmtime(mod.__file__) > mod._carregado_em
            )
        except OSError:
            continue
        if alterado:
            mod = importlib.reload(mod)
            mod._carregado_em = time.time()
            em_cadeia = True


_recarregar_modulos_alterados()

from sirfa import idioma  # noqa: E402
from sirfa.idioma import T  # noqa: E402

# Língua: a escolhida na barra lateral; no arranque, a do endereço (?lang=pt) ou a da página web
# (SIRFA_LANG, ver web/page.js); por omissão, inglês.
idioma.definir(st.session_state.get("idioma") or st.query_params.get("lang") or os.environ.get("SIRFA_LANG", "en"))

st.set_page_config(page_title=T("SIRFA — RF chain", "SIRFA — cadeia RF"), layout="wide", initial_sidebar_state="auto")

from ui import barra_lateral  # noqa: E402

barra_lateral.render()

paginas = [
    st.Page("paginas/inicio.py", title=T("Home", "Início"), default=True),
    st.Page("paginas/diagrama.py", title=T("Block diagram", "Diagrama de blocos")),
    st.Page("paginas/balanco.py", title=T("Power budget", "Balanço")),
    st.Page("paginas/resposta_tx.py", title=T("TX response", "Resposta TX")),
    st.Page("paginas/agc_rx.py", title=T("RX AGC", "AGC RX")),
    st.Page("paginas/banda_rx.py", title=T("RX AGC across the band", "AGC RX na banda")),
    st.Page("paginas/ruido_rx.py", title=T("RX noise and compression", "Ruído e compressão RX")),
    st.Page("paginas/ligacao.py", title=T("Over-the-air link", "Ligação pelo ar")),
    st.Page("paginas/verificacoes.py", title=T("Checks", "Verificações")),
    st.Page("paginas/fontes.py", title=T("Sources and formulas", "Fontes e fórmulas")),
]
navegacao = st.navigation(paginas, position="top")
# Na página web, quem abre um endereço direto (…/balanco) vai para essa página (ver web/page.js)
if pedida := os.environ.pop("SIRFA_PAGINA", ""):
    for pagina in paginas:
        if pagina.url_path == pedida:
            st.switch_page(pagina)
navegacao.run()
