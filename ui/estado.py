"""Estado partilhado entre páginas: parâmetros globais, presets e cálculos em cache."""

from __future__ import annotations

import json

import streamlit as st

from sirfa import agc, analise as an, cadeia as cd, componentes as cp, idioma, presets as ps
from sirfa.idioma import T
from sirfa.parametros import Globais, de_dict, para_dict


# Os resultados em cache trazem textos (nomes de andares, avisos), por isso a língua («lang») entra na chave.
def presets() -> dict:
    ss = st.session_state
    if "presets" not in ss:
        ss["presets"] = ps.carregar()
        ss["presets_ver"] = 0
    return ss["presets"]


def globais() -> Globais:
    return st.session_state.get("globais") or Globais()


def cadeias(g: Globais | None = None) -> tuple[list[dict], list[dict]]:
    g = g or globais()
    p = presets()
    tx = p["tx"].get(g.tx_preset) or next(iter(p["tx"].values()))
    rx = p["rx"].get(g.rx_preset) or next(iter(p["rx"].values()))
    return tx, rx


def _k(obj) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str)


@st.cache_data(show_spinner=False, max_entries=64)
def _tx_ponto(tx_json: str, g_json: str, lang: str):
    return an.tx_ponto(json.loads(tx_json), de_dict(json.loads(g_json)))


@st.cache_data(show_spinner=False, max_entries=64)
def _agc_rx(rx_json: str, g_json: str, gamas_json: str, manual_json: str, lang: str):
    manual = json.loads(manual_json)
    return an.agc_rx_completo(
        json.loads(rx_json), de_dict(json.loads(g_json)), json.loads(gamas_json), tuple(manual) if manual else None
    )


@st.cache_data(show_spinner=False, max_entries=32)
def _grelha_tx(tx_json: str, caminho: str, suave: bool, f_comut: float = 6.0):
    return agc.grelha_tx(json.loads(tx_json), cp.F_CURVAS, caminho, suave, f_comut)


@st.cache_data(show_spinner=False, max_entries=128)
def _analisar(rows_json: str, f_json: str, est_json: str, lang: str):
    return cd.analisar(json.loads(rows_json), json.loads(f_json), cd.Estado(**json.loads(est_json)))


def analisar(rows: list[dict], f, est: cd.Estado) -> cd.Resultado:
    return _analisar(
        _k(rows), _k([float(x) for x in (f if hasattr(f, "__len__") else [f])]), _k(est.__dict__), idioma.atual()
    )


def tx_ponto(g: Globais | None = None) -> cd.Resultado:
    g = g or globais()
    tx, _ = cadeias(g)
    return _tx_ponto(_k(tx), _k(para_dict(g)), idioma.atual())


def gamas(g: Globais | None = None) -> list[tuple]:
    g = g or globais()
    return an.gama_pin(g, tx_ponto(g))


def agc_rx(g: Globais | None = None, manual: tuple | None = None) -> dict:
    g = g or globais()
    _, rx = cadeias(g)
    return _agc_rx(_k(rx), _k(para_dict(g)), _k(gamas(g)), _k(list(manual) if manual else None), idioma.atual())


def grelha_tx(caminho: str, g: Globais | None = None) -> dict:
    g = g or globais()
    tx, _ = cadeias(g)
    return _grelha_tx(_k(tx), caminho, g.adf_suave, g.f_comut)


@st.cache_data(show_spinner=False, max_entries=32)
def _varrimento_rx(rx_json: str, tx_json: str, g_json: str, alvo: float, passo: float, lang: str):
    return an.varrimento_rx(json.loads(rx_json), json.loads(tx_json), de_dict(json.loads(g_json)), alvo, passo)


def varrimento_rx(g: Globais | None = None, passo: float = 0.1) -> dict:
    """AGC RX de f1 a f2 com o alvo comum do AGC (o das frequências de análise; o de f1 se forem diferentes)."""
    g = g or globais()
    tx, rx = cadeias(g)
    alvo = float(agc_rx(g)["alvos"][0])
    with st.spinner(T("Calculating the RX AGC across the whole band…", "A calcular o AGC RX em toda a banda…")):
        return _varrimento_rx(_k(rx), _k(tx), _k(para_dict(g)), alvo, passo, idioma.atual())
