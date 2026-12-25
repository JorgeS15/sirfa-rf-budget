"""Língua da interface: inglês (por omissão) ou português.

Os textos escrevem-se aos pares, no sítio onde são usados: T("English", "Português"). A língua é a da
sessão que está a correr (cada sessão do Streamlit tem o seu fio de execução).
"""

from __future__ import annotations

import threading

IDIOMAS = {"en": "English", "pt": "Português"}
_local = threading.local()


def definir(lang: str) -> None:
    _local.lang = lang if lang in IDIOMAS else "en"


def atual() -> str:
    return getattr(_local, "lang", "en")


def T(en, pt):
    """O texto na língua atual."""
    return pt if atual() == "pt" else en


def texto(v) -> str:
    """Texto guardado numa tabela: uma string (igual nas duas línguas) ou um par (inglês, português)."""
    return T(*v) if isinstance(v, tuple) else v


def decimal(s: str) -> str:
    """Separador decimal: ponto em inglês, vírgula em português."""
    return T(s, s.replace(".", ","))


def caminho(c: str) -> str:
    """Nome do caminho do filtro comutado (os valores internos são «auto», «filtros» e «bypass»)."""
    return T({"filtros": "filters"}.get(c, c), c)


# Nomes e etiquetas dos presets de exemplo. Guardam-se sempre em português; só mudam ao mostrar.
_ETIQUETAS = {
    "TX principal": "Main TX",
    "Filtro PB 8 GHz": "8 GHz LP filter",
    "Filtro RX": "RX filter",
    "Filtro TX": "TX filter",
    "Filtro": "Filter",
    "Amplificador TX": "TX amplifier",
    "Acoplador": "Coupler",
    "Divisor": "Splitter",
    "LNA → divisor → ATT → ATT": "LNA → splitter → ATT → ATT",
    "LNA → divisor → LNA → ATT → ATT": "LNA → splitter → LNA → ATT → ATT",
    "LNA → divisor → ATT → LNA → ATT": "LNA → splitter → ATT → LNA → ATT",
}
_ORIGINAIS = {v: k for k, v in _ETIQUETAS.items()}


def etiqueta(s: str | None) -> str:
    s = s or ""
    return T(_ETIQUETAS.get(s, s), s)


def etiqueta_original(s: str) -> str:
    """Inverso de etiqueta, para guardar o que se escreveu no editor."""
    return T(_ORIGINAIS.get(s, s), s)
