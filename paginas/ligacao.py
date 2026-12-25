"""Página «Ligação pelo ar»: equação do radar TX → TAG → RX, campo distante e contraste das ressonâncias."""

import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from sirfa import analise as an, cadeia as cd, componentes as cp, ligacao as lg
from sirfa.idioma import T
from sirfa.parametros import det_gama
from ui import estado, graficos as gr

g = estado.globais()
_, rx = estado.cadeias(g)
fs = [g.f1, g.f2]
r_tx = estado.tx_ponto(g)
pt = an.potencia_antena_tx(r_tx)
KTB = [cd.ktb_dbm(an.banda_ruido(g, f)) for f in fs]  # no caminho «auto» B depende da frequência
b_txt = " / ".join(f"{an.banda_ruido(g, f):g}" for f in fs)
iso = g.iso_ant if g.iso_ant > 0 else None

st.title(T("Over-the-air link", "Ligação pelo ar"))
st.caption(
    T(
        "Radar equation (bistatic, identical antennas): Pr = Pt + Gt + Gr + 20·log₁₀λ + σ − 30·log₁₀(4π) − "
        "40·log₁₀R. Only valid in the far field, R ≥ max(2D²/λ, λ). The TX power comes from the operating "
        f"point in the sidebar (ADF {g.nivel_adf:g} dBm, TX ATT {g.att_tx:g} dB, TX filter in {g.caminho_tx}"
        "). Max. case = max. TX, max. antennas and RCS, RX chain at max. gain; min. case = the opposite.",
        "Equação do radar (bi-estática, antenas iguais): Pr = Pt + Gt + Gr + 20·log₁₀λ + σ − 30·log₁₀(4π) − "
        "40·log₁₀R. Válida só em campo distante, R ≥ máx(2D²/λ, λ). A potência TX vem do ponto de operação "
        f"da barra lateral (ADF {g.nivel_adf:g} dBm, ATT TX {g.att_tx:g} dB, filtro TX em {g.caminho_tx}). "
        "Caso máx. = TX máx., antenas e RCS máx., cadeia RX com ganho máx.; caso mín. = o oposto.",
    )
)
if g.sinal_modo != "radar":
    st.info(
        T(
            "The origin of the RX signal in the sidebar is set to “defined range”: the other pages use Pin "
            f"{g.pin_min:g} to {g.pin_max:g} dBm. This page always uses the radar equation.",
            "A origem do sinal RX na barra lateral está em «gama definida»: as outras páginas usam Pin "
            f"{g.pin_min:g} a {g.pin_max:g} dBm. Esta página usa sempre a equação do radar.",
        )
    )

c = st.columns([2, 1.2, 1.4, 1.4])
r_min, r_max = c[0].slider(T("Distances (mm)", "Distâncias (mm)"), 1, 500, (5, 300), key="lg_r")
log_ar = c[1].radio(T("Scale", "Escala"), ["Linear", "Log."], horizontal=True, key="lg_esc") == "Log."
grand = c[2].radio(
    T("Quantity", "Grandeza"),
    [T("Detector input", "Entrada do detetor"), T("Pin at the RX antenna", "Pin na antena RX")],
    key="lg_grand",
)
att_rx = c[3].select_slider(
    T("RX attenuators (dB, each)", "Atenuadores RX (dB, cada)"),
    options=cp.ATT_ESTADOS,
    value=0.0,
    key="lg_att",
    disabled=not cd.tem(rx, "HMC425A"),
)
lnab = False
if cd.tem(rx, *cp.GRUPOS_LNA):
    lnab = st.radio(
        T("Bypassable LNA", "LNA com bypass"),
        [T("Amplifying", "A amplificar"), T("In bypass", "Em bypass")],
        horizontal=True,
        key="lg_lnab",
    ) == T("In bypass", "Em bypass")
r_rx = estado.analisar(
    rx, fs, cd.Estado(att=att_rx, caminho=g.caminho_rx, f_comut=g.f_comut, lna_bypass=lnab, erro_att_tipico=False)
)
det = grand == T("Detector input", "Entrada do detetor")

CASOS = (
    (T("max.", "máx."), "max", g.g_ant_max, g.rcs_max, None),
    (T("min.", "mín."), "min", g.g_ant_min, g.rcs_min, "dash"),
)
R = np.geomspace(r_min, r_max, 300) if log_ar else np.linspace(r_min, r_max, 300)
fig = make_subplots(rows=1, cols=2, subplot_titles=[f"{f:g} GHz" for f in fs], horizontal_spacing=0.07)
d_ant = g.d_ant_mm / 1000
for j, f in enumerate(fs):
    cor = gr.COR_F[j]
    for lab, k, gant, rcs, dash in CASOS:
        y = lg.pin_rx(pt[k][j], gant, f, rcs, R / 1000, iso)
        if det:
            y = y + r_rx.g_tot[k][j]
        fig.add_trace(
            go.Scatter(
                x=R,
                y=y,
                mode="lines",
                line=dict(color=cor, dash=dash, width=2.5),
                name=T(f"{f:g} GHz — {lab} case", f"{f:g} GHz — caso {lab}"),
                legendgroup=f"{j}{k}",
                hovertemplate="R = %{x:.0f} mm<br>%{y:.1f} dBm<extra>" + lab + "</extra>",
            ),
            row=1,
            col=j + 1,
        )
    if det:
        dmn, dmx = (float(v) for v in det_gama(g, f))
        fig.add_hrect(
            y0=dmn,
            y1=dmx,
            fillcolor=gr.DET_FILL,
            line_width=0,
            layer="below",
            annotation_text=T("AD8318 range", "gama AD8318"),
            annotation_position="top left",
            row=1,
            col=j + 1,
        )
        gr.linhas_det(fig, dmn, dmx, row=1, col=j + 1)
        n_det = KTB[j] + float(r_rx.nf_tot["typ"][j]) + float(r_rx.g_tot["typ"][j])
        fig.add_hline(
            y=n_det,
            line=dict(color="#777", dash="dot"),
            annotation_text=T(f"noise {n_det:.1f} dBm", f"ruído {n_det:.1f} dBm"),
            annotation_position="bottom right",
            row=1,
            col=j + 1,
        )
    ff = float(lg.campo_distante_m(d_ant, f)) * 1000
    if ff > r_min:
        fig.add_vrect(
            x0=r_min,
            x1=min(ff, r_max),
            fillcolor="rgba(120,120,120,0.15)",
            line_width=0,
            layer="below",
            annotation_text=T(f"near field (< {ff:.0f} mm)", f"campo próximo (< {ff:.0f} mm)"),
            annotation_position="bottom left",
            row=1,
            col=j + 1,
        )
    for d in (g.dist_mm - g.dist_tol_mm, g.dist_mm + g.dist_tol_mm):
        fig.add_vline(x=d, line=dict(color="#999", dash="dot", width=1), row=1, col=j + 1)
fig.update_xaxes(
    title_text=T("Reader–tag distance (mm)", "Distância leitor–tag (mm)"), type="log" if log_ar else "linear"
)
fig.update_yaxes(
    title_text=(T("Detector input", "Entrada do detetor") if det else T("Pin at the RX antenna", "Pin na antena RX"))
    + " (dBm)",
    row=1,
    col=1,
)
gr.layout(fig, 500)
fig.update_layout(hovermode="closest")
st.plotly_chart(fig, width="stretch")
st.caption(
    T(
        "Dotted vertical lines: nominal distance ± tolerance (sidebar). Without direct coupling, the curve "
        "falls 40 dB per decade of distance. ",
        "Linhas verticais pontilhadas: distância nominal ± tolerância (barra lateral). Sem acoplamento "
        "direto, a curva cai 40 dB por década de distância. ",
    )
    + (
        T(
            f"Isolation between antennas of {g.iso_ant:g} dB added in power.",
            f"Isolamento entre antenas de {g.iso_ant:g} dB somado em potência.",
        )
        if iso
        else T(
            "Direct coupling between antennas not considered (isolation = 0 in the sidebar).",
            "Acoplamento direto entre antenas não considerado (isolamento = 0 na barra lateral).",
        )
    )
)

# ---------------------------------------------------------------- tabela da ligação
st.markdown(T("**Link at the calculation distances**", "**Ligação nas distâncias de cálculo**"))
rows = []
for j, f in enumerate(fs):
    ff = float(lg.campo_distante_m(d_ant, f))
    for lab, k, gant, rcs, _ in CASOS:
        dist = (max(g.dist_mm - g.dist_tol_mm, 1.0) if k == "max" else g.dist_mm + g.dist_tol_mm) / 1000
        perda = float(lg.perda_radar_db(gant, gant, f, rcs, dist))
        pin = float(lg.pin_rx(pt[k][j], gant, f, rcs, dist, iso))
        rows.append(
            {
                "Freq. (GHz)": f"{f:g}",
                T("Case", "Caso"): lab,
                "λ (mm)": f"{float(lg.comprimento_onda_m(f)) * 1000:.1f}",
                T("TX P at the antenna (dBm)", "P TX na antena (dBm)"): f"{pt[k][j]:+.1f}",
                T("Antenna G (dBi)", "G antenas (dBi)"): f"{gant:g}",
                "RCS (dBsm)": f"{rcs:g}",
                T("Distance (mm)", "Distância (mm)"): f"{dist * 1000:g}",
                T("TX→TAG→RX loss (dB)", "Perda TX→TAG→RX (dB)"): f"{perda:.1f}",
                T("RX antenna Pin (dBm)", "Pin antena RX (dBm)"): f"{pin:+.1f}",
                T(
                    f"Detector, ATT {att_rx:g} dB (dBm)", f"Detetor, ATT {att_rx:g} dB (dBm)"
                ): f"{pin + r_rx.g_tot[k][j]:+.1f}",
                T("Far field from (mm)", "Campo distante a partir de (mm)"): f"{ff * 1000:.1f}",
                T("Field", "Campo"): T("far", "distante") if dist >= ff else T("near", "próximo"),
            }
        )
st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

# ---------------------------------------------------------------- contraste
st.markdown(T("**Visible contrast of a resonance**", "**Contraste visível de uma ressonância**"))
st.write(
    T(
        "The signature of the tag is a set of dips in the spectrum. Whatever reaches the detector without "
        "going through the tag — direct coupling between antennas and noise — sets a floor below which the "
        "bottom of the resonance does not go. The table shows how many dB of the dip reach the detector "
        "(nominal distance, typical values).",
        "A assinatura da tag são mergulhos no espectro. O que chega ao detetor sem passar pela tag — "
        "acoplamento direto entre antenas e ruído — põe um «chão» por baixo do qual o fundo da ressonância não "
        "desce. A tabela mostra quantos dB de mergulho chegam ao detetor (distância nominal, valores típicos).",
    )
)
cc = st.columns(3)
rcs_off = cc[0].number_input(
    T("RCS off resonance (dBsm)", "RCS fora da ressonância (dBsm)"),
    -60.0,
    0.0,
    float(g.rcs_max),
    0.5,
    key="lg_rcs",
    help=T(
        "UCR 2016, Fig. 5: ≈ −25 to −30 dBsm off the resonances.",
        "UCR 2016, Fig. 5: ≈ −25 a −30 dBsm fora das ressonâncias.",
    ),
)
prof = cc[1].slider(
    T("Depth of the resonance in the RCS (dB)", "Profundidade da ressonância na RCS (dB)"),
    0.0,
    40.0,
    float(g.rcs_max - g.rcs_min),
    0.5,
    key="lg_prof",
    help=T(
        "UCR 2016, Fig. 5: ≈ 25 dB (from −25/−30 to −50/−55 dBsm).",
        "UCR 2016, Fig. 5: ≈ 25 dB (de −25/−30 para −50/−55 dBsm).",
    ),
)
iso_t = cc[2].number_input(
    T("Isolation to test (dB, 0 = the sidebar one)", "Isolamento a testar (dB, 0 = o da barra lateral)"),
    0.0,
    120.0,
    0.0,
    1.0,
    key="lg_iso",
    help=T(
        "With no measurements in the project, any value is a hypothesis.",
        "Sem medidas no projeto, qualquer valor é uma hipótese.",
    ),
)
iso_c = iso_t if iso_t > 0 else iso
gant = (g.g_ant_max + g.g_ant_min) / 2
rows_c = []
for j, f in enumerate(fs):
    gr_t, nf_t = float(r_rx.g_tot["typ"][j]), float(r_rx.nf_tot["typ"][j])
    ruido = KTB[j] + nf_t + gr_t
    p_t = float(pt["typ"][j])
    tag_off = p_t + float(lg.perda_radar_db(gant, gant, f, rcs_off, g.dist_mm / 1000))
    tag_on = tag_off - prof
    fuga = p_t - iso_c if iso_c else -math.inf
    off = float(lg.psum_db(tag_off + gr_t, fuga + gr_t, ruido))
    on = float(lg.psum_db(tag_on + gr_t, fuga + gr_t, ruido))
    rows_c.append(
        {
            "Freq. (GHz)": f"{f:g}",
            T("Antenna G (dBi)", "G antenas (dBi)"): f"{gant:g}",
            T("Isolation (dB)", "Isolamento (dB)"): f"{iso_c:g}" if iso_c else T("not considered", "não considerado"),
            T("Tag off resonance, RX antenna (dBm)", "Tag fora da ressonância, antena RX (dBm)"): f"{tag_off:+.1f}",
            T("Tag at the bottom, RX antenna (dBm)", "Tag no fundo, antena RX (dBm)"): f"{tag_on:+.1f}",
            T("Direct coupling, RX antenna (dBm)", "Acoplamento direto, antena RX (dBm)"): f"{fuga:+.1f}"
            if iso_c
            else "—",
            T("Noise at the detector (dBm)", "Ruído no detetor (dBm)"): f"{ruido:+.1f}",
            T("Visible dip at the detector (dB)", "Mergulho visível no detetor (dB)"): f"{off - on:.1f}",
            T("Lost (dB)", "Perdido (dB)"): f"{prof - (off - on):.1f}",
        }
    )
st.dataframe(pd.DataFrame(rows_c), width="stretch", hide_index=True)
st.caption(
    T(
        f"Noise = kT₀B + NF + G (B = {b_txt} GHz at f1 / f2, RX chain with the attenuators chosen above). "
        "Antenna G = mean of the max./min. cases. Power sum (unknown phases): with opposite phases the dip "
        "may even invert. A power detector (AD8318) measures only the magnitude; subtracting the background "
        "measured without a tag (as in DWFP) or time-gating (Amorim 2019) require phase.",
        f"Ruído = kT₀B + NF + G (B = {b_txt} GHz a f1 / f2, cadeia RX com os atenuadores escolhidos acima). G "
        "antenas = média dos casos máx./mín. Soma de potências (fases desconhecidas): com fases em oposição "
        "o mergulho pode até inverter-se. Um detetor de potência (AD8318) mede só a magnitude; subtrair o "
        "fundo medido sem tag (como no DWFP) ou time-gating (Amorim 2019) exigem fase.",
    )
)
