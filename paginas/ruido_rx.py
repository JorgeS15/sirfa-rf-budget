"""Página «Ruído e compressão RX»: NF (Friis), P1dB da cascata e comparação de cadeias."""

import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from sirfa import analise as an, cadeia as cd, componentes as cp
from sirfa.idioma import T, caminho, etiqueta
from sirfa.parametros import det_gama
from ui import estado, graficos as gr

g = estado.globais()
_, rx = estado.cadeias(g)
fs = [g.f1, g.f2]
gamas = estado.gamas(g)
B = {f: an.banda_ruido(g, f) for f in fs}  # no caminho «auto» depende da frequência
KTB = {f: cd.ktb_dbm(b) for f, b in B.items()}
st.title(T("RX noise and compression", "Ruído e compressão RX"))
st.caption(
    T(
        f"Chain: **{etiqueta(g.rx_preset)}**. Noise bandwidth B = ",
        f"Cadeia: **{etiqueta(g.rx_preset)}**. Banda de ruído B = ",
    )
    + " / ".join(f"{B[f]:g}" for f in fs)
    + T(
        f" GHz at {fs[0]:g} / {fs[1]:g} GHz (RX filter in {caminho(g.caminho_rx)}) → kT₀B = ",
        f" GHz a {fs[0]:g} / {fs[1]:g} GHz (filtro RX em {caminho(g.caminho_rx)}) → kT₀B = ",
    )
    + " / ".join(f"{KTB[f]:.1f}" for f in fs)
    + T(" dBm. Formulas in “Sources and formulas”.", " dBm. Fórmulas em «Fontes e fórmulas».")
)

c = st.columns([2, 1.3])
att_sel = c[0].select_slider(
    T(
        "State of the attenuators (dB, each) for the NF along the chain and the table",
        "Estado dos atenuadores (dB, cada) para a NF ao longo da cadeia e a tabela",
    ),
    options=cp.ATT_ESTADOS,
    value=0.0,
    disabled=not cd.tem(rx, "HMC425A"),
    key="rr_att",
)
lnab = c[1].radio(
    T("Bypassable LNA", "LNA com bypass"),
    [T("Amplifying", "A amplificar"), T("In bypass", "Em bypass")],
    horizontal=True,
    key="rr_lnab",
    disabled=not cd.tem(rx, *cp.GRUPOS_LNA),
) == T("In bypass", "Em bypass")
est = cd.Estado(att=att_sel, caminho=g.caminho_rx, f_comut=g.f_comut, lna_bypass=lnab, erro_att_tipico=False)

# ---------------------------------------------------------------- NF acumulada
st.markdown(
    T(
        f"**Cumulative noise figure (antenna → output of each stage), attenuators at {att_sel:g} dB**",
        f"**Figura de ruído acumulada (antena → saída de cada andar), atenuadores a {att_sel:g} dB**",
    )
)
fig = go.Figure()
r2 = estado.analisar(rx, fs, est)
xl = [f"{i + 1}<br>{a.nome}" for i, a in enumerate(r2.andares)]
for j, (f, cor) in enumerate(zip(fs, gr.COR_F)):
    nb, nw, nt = r2.nf_cum["melhor"][:, j], r2.nf_cum["pior"][:, j], r2.nf_cum["typ"][:, j]
    gr.banda(fig, xl, nb, nw, cor)
    fig.add_trace(
        go.Scatter(
            x=xl,
            y=nt,
            mode="lines+markers" + ("+text" if g.mostrar_valores else ""),
            text=[f"{v:.2f}" for v in nt],
            textposition="top center",
            textfont=dict(size=9, color=cor),
            line=dict(color=cor, width=2.5),
            name=f"{f:g} GHz",
            customdata=np.stack([nb, nw, r2.cum["typ"][:, j]], 1),
            hovertemplate=T(
                "NF %{y:.2f} dB (best %{customdata[0]:.2f}, worst "
                "%{customdata[1]:.2f})<br>cumulative gain %{customdata[2]:.1f} "
                "dB<extra></extra>",
                "NF %{y:.2f} dB (melhor %{customdata[0]:.2f}, pior "
                "%{customdata[1]:.2f})<br>ganho acumulado %{customdata[2]:.1f} "
                "dB<extra></extra>",
            ),
        )
    )
fig.update_yaxes(title_text=T("Cumulative NF (dB)", "NF acumulada (dB)"), rangemode="tozero")
gr.layout(fig, 420)
st.plotly_chart(fig, width="stretch")
st.caption(
    T(
        "Friis formula applied to each prefix of the chain. Band: best (max. gains, min. NF) to worst (min. "
        "gains, max. NF).",
        "Fórmula de Friis aplicada a cada prefixo da cadeia. Banda: melhor (ganhos máx., NF mín.) a pior "
        "(ganhos mín., NF máx.).",
    )
)

# ---------------------------------------------------------------- comparação de cadeias
st.markdown(
    T(
        "**Comparison of chains against the state of the attenuators**",
        "**Comparação de cadeias em função do estado dos atenuadores**",
    )
)
pres = estado.presets()["rx"]
comp = st.multiselect(
    T("Chains to compare", "Cadeias a comparar"),
    list(pres),
    default=[g.rx_preset],
    format_func=etiqueta,
    key="rr_cmp",
)
if g.rx_preset not in comp:
    comp = [g.rx_preset] + comp
STATES = cp.ATT_ESTADOS
figc = make_subplots(
    rows=4,
    cols=2,
    shared_xaxes=True,
    vertical_spacing=0.06,
    horizontal_spacing=0.07,
    subplot_titles=[f"{f:g} GHz" for f in fs] + [""] * 6,
)
tab = []
for k, nome in enumerate(comp):
    rows = pres[nome]
    nome = etiqueta(nome)
    cor = gr.PALETA[k % len(gr.PALETA)]
    sts = STATES if cd.tem(rows, "HMC425A") else [0.0]
    for j, f in enumerate(fs):
        col = j + 1
        pmin, pmax = gamas[j]
        ktb = KTB[f]
        Rs = [
            estado.analisar(
                rows,
                [f],
                cd.Estado(att=s, caminho=g.caminho_rx, f_comut=g.f_comut, lna_bypass=lnab, erro_att_tipico=False),
            )
            for s in sts
        ]
        xs = sts if len(sts) > 1 else [0.0, 31.5]
        rep = (lambda v: v) if len(sts) > 1 else (lambda v: v * 2)
        nft = rep([float(r.nf_tot["typ"][0]) for r in Rs])
        nfb = rep([float(r.nf_tot["melhor"][0]) for r in Rs])
        nfw = rep([float(r.nf_tot["pior"][0]) for r in Rs])
        snr = rep([pmin - ktb - float(r.nf_tot["typ"][0]) for r in Rs])
        dmx_ = rep([pmax + float(r.g_tot["typ"][0]) for r in Rs])
        dmn_ = rep([pmin + float(r.g_tot["typ"][0]) for r in Rs])
        mg = rep([float(np.min(r.marg0[:, 0])) - pmax if r.n else math.nan for r in Rs])
        gr.banda(figc, xs, nfb, nfw, cor, 1, col, alpha=0.12)
        figc.add_trace(
            go.Scatter(
                x=xs,
                y=nft,
                mode="lines",
                line=dict(color=cor, width=2.2),
                name=nome,
                showlegend=j == 0,
                legendgroup=nome,
                hovertemplate="NF %{y:.2f} dB<extra>" + nome + "</extra>",
            ),
            row=1,
            col=col,
        )
        figc.add_trace(
            go.Scatter(
                x=xs,
                y=snr,
                mode="lines",
                line=dict(color=cor, width=2.2),
                showlegend=False,
                legendgroup=nome,
                hovertemplate="SNR %{y:.1f} dB<extra>" + nome + "</extra>",
            ),
            row=2,
            col=col,
        )
        figc.add_trace(
            go.Scatter(
                x=xs,
                y=dmx_,
                mode="lines",
                line=dict(color=cor, width=2.2),
                showlegend=False,
                legendgroup=nome,
                hovertemplate=T("strong %{y:.1f} dBm<extra>", "forte %{y:.1f} dBm<extra>") + nome + "</extra>",
            ),
            row=3,
            col=col,
        )
        figc.add_trace(
            go.Scatter(
                x=xs,
                y=dmn_,
                mode="lines",
                line=dict(color=cor, width=2.2, dash="dash"),
                showlegend=False,
                legendgroup=nome,
                hovertemplate=T("weak %{y:.1f} dBm<extra>", "fraco %{y:.1f} dBm<extra>") + nome + "</extra>",
            ),
            row=3,
            col=col,
        )
        figc.add_trace(
            go.Scatter(
                x=xs,
                y=mg,
                mode="lines",
                line=dict(color=cor, width=2.2),
                showlegend=False,
                legendgroup=nome,
                hovertemplate=T("margin %{y:.1f} dB<extra>", "margem %{y:.1f} dB<extra>") + nome + "</extra>",
            ),
            row=4,
            col=col,
        )
        r0 = Rs[0]
        i_c = int(np.argmin(r0.marg0[:, 0])) if r0.n else 0
        dmn, dmx = (float(v) for v in det_gama(g, f))
        ok = [
            s
            for s, r in zip(sts, Rs)
            if (float(np.min(r.marg0[:, 0])) - pmax >= 0) and pmax + float(r.g_tot["max"][0]) <= dmx
        ]
        tab.append(
            {
                T("Chain", "Cadeia"): nome,
                "Freq. (GHz)": f"{f:g}",
                T(
                    "G at 0 dB typ. [min.; max.] (dB)", "G a 0 dB típ. [mín.; máx.] (dB)"
                ): f"{r0.g_tot['typ'][0]:.1f} [{r0.g_tot['min'][0]:.1f}; {r0.g_tot['max'][0]:.1f}]",
                T(
                    "NF at 0 dB typ. [best; worst] (dB)", "NF a 0 dB típ. [melhor; pior] (dB)"
                ): f"{r0.nf_tot['typ'][0]:.2f} [{r0.nf_tot['melhor'][0]:.2f}; {r0.nf_tot['pior'][0]:.2f}]",
                T(
                    "SNR of the weak signal at 0 dB (dB)", "SNR do sinal fraco a 0 dB (dB)"
                ): f"{pmin - ktb - r0.nf_tot['typ'][0]:.1f}",
                T(
                    "Input IP1dB at 0 dB typ. [worst] (dBm)", "IP1dB entrada a 0 dB típ. [pior] (dBm)"
                ): f"{r0.ip1['typ'][0]:+.1f} [{r0.ip1['pior'][0]:+.1f}]"
                if math.isfinite(r0.ip1["typ"][0])
                else "linear",
                T(
                    "Critical stage with the strong signal at 0 dB (margin, dB)",
                    "Andar crítico com o sinal forte a 0 dB (margem, dB)",
                ): f"{r0.andares[i_c].nome} ({float(r0.marg0[i_c, 0]) - pmax:+.1f})" if r0.n else "—",
                T(
                    "Min. attenuation for the strong signal (dB, each)",
                    "Atenuação mín. para o sinal forte (dB, cada)",
                ): f"{min(ok):g}" if ok else T("none works", "nenhuma serve"),
            }
        )
    for j, f in enumerate(fs):
        dmn, dmx = (float(v) for v in det_gama(g, f))
        figc.add_hrect(y0=dmn, y1=dmx, fillcolor=gr.DET_FILL, line_width=0, layer="below", row=3, col=j + 1)
        gr.linhas_det(figc, dmn, dmx, row=3, col=j + 1)
        figc.add_hline(y=0, line=dict(color="#222", width=1.5, dash="dash"), row=4, col=j + 1)
        figc.add_hline(y=g.snr_min, line=dict(color="#999", dash="dot"), row=2, col=j + 1)
for rr, t in (
    (1, "NF total (dB)"),
    (2, T("Weak-signal SNR (dB)", "SNR sinal fraco (dB)")),
    (3, T("Detector (dBm)", "Detetor (dBm)")),
    (4, T("P1dB margin (dB)", "Margem P1dB (dB)")),
):
    figc.update_yaxes(title_text=t, row=rr, col=1)
figc.update_xaxes(title_text=T("State of the attenuators (dB, each)", "Estado dos atenuadores (dB, cada)"), row=4)
gr.layout(figc, 1050, legenda_topo=True)
st.plotly_chart(figc, width="stretch")
st.caption(
    T(
        "Strong signal = maximum Pin, weak = minimum Pin (sidebar). Row 3: solid = strong, dashed = weak. "
        "Row 4: margin to P1dB of the tightest stage with the strong signal (worst case).",
        "Sinal forte = Pin máximo, fraco = Pin mínimo (barra lateral). Linha 3: cheio = forte, tracejado = "
        "fraco. Linha 4: margem até ao P1dB do andar mais apertado com o sinal forte (pior caso).",
    )
)
st.markdown(T("**Summary**", "**Resumo**"))
st.dataframe(pd.DataFrame(tab), width="stretch", hide_index=True)

with st.expander(
    T(
        f"Stages of “{etiqueta(g.rx_preset)}” (attenuators at {att_sel:g} dB)",
        f"Andares de «{etiqueta(g.rx_preset)}» (atenuadores a {att_sel:g} dB)",
    )
):
    for j, f in enumerate(fs):
        st.markdown(f"*{f:g} GHz*")
        rows_t = []
        for i, a in enumerate(r2.andares):
            rows_t.append(
                {
                    "Pos.": i + 1,
                    T("Stage", "Andar"): a.nome,
                    T("Part", "Peça"): cp.nome_bloco(a.peca),
                    T(
                        "G typ. [min.; max.] (dB)", "G típ. [mín.; máx.] (dB)"
                    ): f"{a.G['typ'][j]:.2f} [{a.G['min'][j]:.2f}; {a.G['max'][j]:.2f}]",
                    T(
                        "NF typ. [min.; max.] (dB)", "NF típ. [mín.; máx.] (dB)"
                    ): f"{a.NF['typ'][j]:.2f} [{a.NF['min'][j]:.2f}; {a.NF['max'][j]:.2f}]",
                    T(
                        "OP1dB typ. [min.] (dBm)", "OP1dB típ. [mín.] (dBm)"
                    ): f"{a.OP1['typ'][j]:+.1f} [{a.OP1['min'][j]:+.1f}]" if a.OP1 else "—",
                    T("Min. IP1dB (dBm)", "IP1dB mín. (dBm)"): f"{a.IP1['min'][j]:+.1f}"
                    if math.isfinite(a.IP1["min"][j])
                    else "linear",
                    T("Cumulative NF typ. (dB)", "NF acumulada típ. (dB)"): f"{r2.nf_cum['typ'][i, j]:.2f}",
                    T("Cumulative gain typ. (dB)", "Ganho acumulado típ. (dB)"): f"{r2.cum['typ'][i, j]:.2f}",
                }
            )
        st.dataframe(pd.DataFrame(rows_t), width="stretch", hide_index=True)
    for a in r2.avisos:
        st.caption("⚠ " + a)
