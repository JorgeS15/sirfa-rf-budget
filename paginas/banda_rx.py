"""Página «AGC RX na banda»: o AGC RX varrido de f1 a f2 (não só nas duas frequências de análise)."""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from sirfa.idioma import T, caminho, etiqueta
from ui import estado, graficos as gr

g = estado.globais()
st.title(T("RX AGC across the whole band", "AGC RX em toda a banda"))
passo = st.select_slider(
    T("Frequency step (GHz)", "Passo em frequência (GHz)"), options=[0.05, 0.1, 0.25, 0.5], value=0.1, key="br_passo"
)
V = estado.varrimento_rx(g, passo)
f = np.array(V["f"])
n_ok, n = np.array(V["n_ok"]), np.array(V["n"])
falha = f[n_ok < n]
st.caption(
    T(
        f"Chain **{etiqueta(g.rx_preset)}**, RX filter in {caminho(g.caminho_rx)}. The detector target is the "
        f"one the AGC uses at the analysis frequencies (**{V['alvo']:+.1f} dBm**",
        f"Cadeia **{etiqueta(g.rx_preset)}**, filtro RX em {caminho(g.caminho_rx)}. O alvo do detetor é o que "
        f"o AGC usa nas frequências de análise (**{V['alvo']:+.1f} dBm**",
    )
    + (
        T(
            ", the f1 one, because the target mode in the sidebar changes with frequency",
            ", o de f1, porque o modo de alvo da barra lateral muda por frequência",
        )
        if g.alvo_modo in ("topo", "centro")
        else ""
    )
    + T(
        f"). AD8318 range interpolated linearly between {g.f1:g} and {g.f2:g} GHz [assumption]. Pin, "
        "margins and SNR as on the “RX AGC” page.",
        f"). Gama do AD8318 interpolada linearmente entre {g.f1:g} e {g.f2:g} GHz [assunção]. Pin, margens "
        "e SNR como na página «AGC RX».",
    )
)

c = st.columns(4)
c[0].metric(
    T("Frequencies that pass", "Frequências que cumprem"),
    T(f"{len(f) - len(falha)} of {len(f)}", f"{len(f) - len(falha)} de {len(f)}"),
)
c[1].metric(
    T("Min. margin to P1dB (worst case)", "Margem mín. ao P1dB (pior caso)"),
    f"{min(V['margem']):+.1f} dB",
    help=T(
        f"At {f[int(np.argmin(V['margem']))]:g} GHz — {V['critico'][int(np.argmin(V['margem']))]}",
        f"Em {f[int(np.argmin(V['margem']))]:g} GHz — {V['critico'][int(np.argmin(V['margem']))]}",
    ),
)
c[2].metric(
    T("Min. SNR of the weak signal (typ. / worst)", "SNR mín. do sinal fraco (típ. / pior)"),
    f"{min(V['snr_typ']):.1f} / {min(V['snr_pior']):.1f} dB",
)
c[3].metric(
    T("Window common to the whole band", "Janela comum a toda a banda"),
    "; ".join(T(f"{a:+.1f} to {b:+.1f}", f"{a:+.1f} a {b:+.1f}") for a, b in V["comum"]) + " dBm"
    if V["comum"]
    else T("none", "nenhuma"),
)
if len(falha):
    st.error(
        T(
            "With this target the AGC does not resolve every Pin at: ",
            "Com este alvo o AGC não resolve todo o Pin em: ",
        )
        + ", ".join(f"{x:g}" for x in falha)
        + " GHz."
    )
elif not V["comum"]:
    st.warning(
        T(
            "The AGC passes with this target, but there is no window common to the whole band with the "
            "requested tolerance.",
            "O AGC cumpre com este alvo, mas não há uma janela comum a toda a banda com a tolerância pedida.",
        )
    )
else:
    st.success(
        T("The AGC passes across the whole band with this target.", "O AGC cumpre em toda a banda com este alvo.")
    )

fig = make_subplots(
    rows=4,
    cols=1,
    shared_xaxes=True,
    vertical_spacing=0.05,
    subplot_titles=[
        T("Possible target window and target used", "Janela de alvos possível e alvo usado"),
        T("Resolved Pin points (%)", "Pontos de Pin resolvidos (%)"),
        T("Minimum margin to P1dB, worst case (dB)", "Margem mínima até ao P1dB, pior caso (dB)"),
        T("SNR of the weakest signal (dB)", "SNR do sinal mais fraco (dB)"),
    ],
)
fig.add_trace(
    go.Scatter(
        x=f,
        y=V["det_max"],
        mode="lines",
        line=dict(color="#999", dash="dot"),
        name=T("AD8318 limits", "limites do AD8318"),
    ),
    row=1,
    col=1,
)
fig.add_trace(
    go.Scatter(x=f, y=V["det_min"], mode="lines", line=dict(color="#999", dash="dot"), showlegend=False), row=1, col=1
)
# janela por frequência: cada troço contínuo desenhado como barra vertical
lo = [w[0][0] if w else np.nan for w in V["janela"]]
hi = [max(b for _, b in w) if w else np.nan for w in V["janela"]]
fig.add_trace(
    go.Bar(
        x=f,
        y=np.array(hi) - np.array(lo),
        base=lo,
        marker_color=gr.rgba(gr.COR_F[0], 0.35),
        width=passo * 0.8,
        name=T("target window (per frequency)", "janela de alvos (por frequência)"),
        customdata=hi,
        hovertemplate=T(
            "%{x:g} GHz: %{base:.1f} to %{customdata:.1f} dBm<extra></extra>",
            "%{x:g} GHz: %{base:.1f} a %{customdata:.1f} dBm<extra></extra>",
        ),
    ),
    row=1,
    col=1,
)
fig.add_hline(
    y=V["alvo"],
    line=dict(color="#222", width=2),
    row=1,
    col=1,
    annotation_text=T(f"target {V['alvo']:+.1f} dBm", f"alvo {V['alvo']:+.1f} dBm"),
    annotation_position="top left",
)
for a, b in V["comum"]:
    fig.add_hrect(y0=a, y1=b, fillcolor=gr.DET_FILL, line_width=0, layer="below", row=1, col=1)
fig.add_trace(
    go.Bar(
        x=f,
        y=100 * n_ok / n,
        width=passo * 0.8,
        showlegend=False,
        marker_color=[gr.COR_F[0] if k == nn else "#d62728" for k, nn in zip(n_ok, n)],
        hovertemplate="%{x:g} GHz: %{y:.0f} %<extra></extra>",
    ),
    row=2,
    col=1,
)
fig.add_trace(
    go.Scatter(
        x=f,
        y=V["margem"],
        mode="lines+markers",
        line=dict(color=gr.COR_F[1]),
        showlegend=False,
        text=V["critico"],
        hovertemplate="%{x:g} GHz: %{y:+.1f} dB<br>%{text}<extra></extra>",
    ),
    row=3,
    col=1,
)
fig.add_hline(y=g.margem_p1db, line=dict(color="#222", dash="dash"), row=3, col=1)
fig.add_trace(
    go.Scatter(
        x=f,
        y=V["snr_typ"],
        mode="lines",
        line=dict(color=gr.COR_F[0], width=2.5),
        name=T("Typical SNR", "SNR típica"),
    ),
    row=4,
    col=1,
)
fig.add_trace(
    go.Scatter(
        x=f,
        y=V["snr_pior"],
        mode="lines",
        line=dict(color=gr.COR_F[0], dash="dash"),
        name=T("Worst-case SNR", "SNR pior caso"),
    ),
    row=4,
    col=1,
)
fig.add_hline(y=g.snr_min, line=dict(color="#999", dash="dot"), row=4, col=1)
_top = np.nanmax(np.r_[hi, V["alvo"]]) if np.isfinite(np.nanmax(np.r_[hi, V["alvo"]])) else V["alvo"]
fig.update_yaxes(title_text="dBm", range=[min(V["det_min"]) - 3, _top + 8], row=1, col=1)
fig.update_yaxes(range=[0, 105], row=2, col=1)
fig.update_xaxes(title_text=T("Frequency (GHz)", "Frequência (GHz)"), row=4, col=1)
gr.layout(fig, 1000, legenda_topo=True)
st.plotly_chart(fig, width="stretch")
st.caption(
    T(
        "Row 1 (zoomed on the useful range; the upper AD8318 limit is out of view): blue bar = targets the "
        "AGC hits (±tolerance) for every Pin, without compression and with the reading inside the detector "
        "range; shaded band = window common to the whole band. Row 2: in red, the frequencies where some Pin "
        "fails with the target used.",
        "Linha 1 (com zoom na zona útil; o limite superior do AD8318 fica fora de vista): barra azul = alvos "
        "para os quais o AGC acerta (±tolerância) em todo o Pin, sem compressão e com a leitura dentro da "
        "gama do detetor; faixa sombreada = janela comum a toda a banda. Linha 2: a vermelho as frequências "
        "onde algum Pin falha com o alvo usado.",
    )
)

df = pd.DataFrame(
    {
        "Freq. (GHz)": f,
        "Pin (dBm)": [T(f"{a:+.1f} to {b:+.1f}", f"{a:+.1f} a {b:+.1f}") for a, b in V["pin"]],
        T("Target window (dBm)", "Janela de alvos (dBm)"): [
            "; ".join(T(f"{a:+.1f} to {b:+.1f}", f"{a:+.1f} a {b:+.1f}") for a, b in w) or T("none", "nenhuma")
            for w in V["janela"]
        ],
        T("Resolved Pin", "Pin resolvidos"): [f"{k}/{nn}" for k, nn in zip(n_ok, n)],
        T("Min. margin (dB)", "Margem mín. (dB)"): np.round(V["margem"], 1),
        T("Critical stage", "Andar crítico"): V["critico"],
        T("Weak SNR typ. (dB)", "SNR fraco típ. (dB)"): np.round(V["snr_typ"], 1),
        T("Weak SNR worst (dB)", "SNR fraco pior (dB)"): np.round(V["snr_pior"], 1),
        T("Max. attenuation used (dB, each)", "Atenuação máx. usada (dB, cada)"): V["att_max"],
    }
)
with st.expander(T("Table by frequency", "Tabela por frequência")):
    st.dataframe(df, width="stretch", hide_index=True)
    st.download_button(
        T("Download CSV", "Descarregar CSV"), df.to_csv(index=False).encode("utf-8"), "agc_rx_banda.csv", "text/csv"
    )
