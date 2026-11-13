"""Peças de gráficos reutilizáveis (Plotly)."""

from __future__ import annotations

import numpy as np
import plotly.graph_objects as go

COR_F = ["#1f4e9c", "#c0392b"]          # f1, f2
COR_CAM = {"filtros": "#1f4e9c", "bypass": "#c0392b"}
PALETA = ["#1f4e9c", "#b7950b", "#16a085", "#8e44ad", "#c0392b", "#2c3e50", "#7f8c8d", "#d35400"]
DET_FILL = "rgba(46, 139, 87, 0.10)"
BYP_FILL = "rgba(230, 126, 34, 0.10)"
MAU_FILL = "rgba(200, 0, 0, 0.08)"


def rgba(cor: str, a: float) -> str:
    h = cor.lstrip("#")
    return f"rgba({int(h[0:2], 16)}, {int(h[2:4], 16)}, {int(h[4:6], 16)}, {a})"


def banda(fig, x, lo, hi, cor, row=None, col=None, alpha=0.15, nome=None, mostrar=False, grupo=None):
    """Área sombreada entre lo e hi."""
    kw = {} if row is None else dict(row=row, col=col)
    fig.add_trace(go.Scatter(x=x, y=hi, mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip",
                             legendgroup=grupo), **kw)
    fig.add_trace(go.Scatter(x=x, y=lo, mode="lines", line=dict(width=0), fill="tonexty",
                             fillcolor=rgba(cor, alpha), name=nome, showlegend=mostrar and nome is not None,
                             hoverinfo="skip", legendgroup=grupo), **kw)


def eixo_estatico(lo: float, hi: float, passo: float = 5.0, folga: float = 2.0) -> list[float]:
    return [passo * np.floor((lo - folga) / passo), passo * np.ceil((hi + folga) / passo)]


def runs(xs, flags):
    """Intervalos contínuos de x onde flag é verdadeiro."""
    out, ini, prev = [], None, None
    for x, f in zip(xs, flags):
        if f and ini is None:
            ini = x
        if not f and ini is not None:
            out.append((ini, prev))
            ini = None
        prev = x
    if ini is not None:
        out.append((ini, prev))
    return out


def layout(fig, altura: int, legenda_topo: bool = False):
    fig.update_layout(height=altura, plot_bgcolor="white", hovermode="x unified",
                      margin=dict(l=55, r=20, t=60 if legenda_topo else 40, b=50),
                      legend=(dict(orientation="h", y=1.02, x=0.5, xanchor="center", yanchor="bottom")
                              if legenda_topo else dict(orientation="h", y=-0.15, x=0.5, xanchor="center")))
    fig.update_xaxes(gridcolor="#eee")
    fig.update_yaxes(gridcolor="#eee")
    return fig
