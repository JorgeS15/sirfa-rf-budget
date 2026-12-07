"""Página «Ligação pelo ar»: equação do radar TX → TAG → RX, campo distante e contraste das ressonâncias."""

import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from sirfa import analise as an, cadeia as cd, componentes as cp, ligacao as lg
from sirfa.parametros import det_gama
from ui import estado, graficos as gr

g = estado.globais()
_, rx = estado.cadeias(g)
fs = [g.f1, g.f2]
r_tx = estado.tx_ponto(g)
pt = an.potencia_antena_tx(r_tx)
KTB = [cd.ktb_dbm(an.banda_ruido(g, f)) for f in fs]     # no caminho «auto» B depende da frequência
b_txt = " / ".join(f"{an.banda_ruido(g, f):g}" for f in fs)
iso = g.iso_ant if g.iso_ant > 0 else None

st.title("Ligação pelo ar")
st.caption("Equação do radar (bi-estática, antenas iguais): Pr = Pt + Gt + Gr + 20·log₁₀λ + σ − 30·log₁₀(4π) − "
           "40·log₁₀R. Válida só em campo distante, R ≥ máx(2D²/λ, λ). A potência TX vem do ponto de operação "
           f"da barra lateral (ADF {g.nivel_adf:g} dBm, ATT TX {g.att_tx:g} dB, filtro TX em {g.caminho_tx}). "
           "Caso máx. = TX máx., antenas e RCS máx., cadeia RX com ganho máx.; caso mín. = o oposto.")
if g.sinal_modo != "radar":
    st.info("A origem do sinal RX na barra lateral está em «gama definida»: as outras páginas usam Pin "
            f"{g.pin_min:g} a {g.pin_max:g} dBm. Esta página usa sempre a equação do radar.")

c = st.columns([2, 1.2, 1.4, 1.4])
r_min, r_max = c[0].slider("Distâncias (mm)", 1, 500, (5, 300), key="lg_r")
log_ar = c[1].radio("Escala", ["Linear", "Log."], horizontal=True, key="lg_esc") == "Log."
grand = c[2].radio("Grandeza", ["Entrada do detetor", "Pin na antena RX"], key="lg_grand")
att_rx = c[3].select_slider("Atenuadores RX (dB, cada)", options=cp.ATT_ESTADOS, value=0.0, key="lg_att",
                            disabled=not cd.tem(rx, "HMC425A"))
lnab = False
if cd.tem(rx, *cp.GRUPOS_LNA):
    lnab = st.radio("LNA com bypass", ["A amplificar", "Em bypass"], horizontal=True, key="lg_lnab") == "Em bypass"
r_rx = estado.analisar(rx, fs, cd.Estado(att=att_rx, caminho=g.caminho_rx, f_comut=g.f_comut, lna_bypass=lnab, erro_att_tipico=False))
det = grand == "Entrada do detetor"

CASOS = (("máx.", "max", g.g_ant_max, g.rcs_max, None), ("mín.", "min", g.g_ant_min, g.rcs_min, "dash"))
R = np.geomspace(r_min, r_max, 300) if log_ar else np.linspace(r_min, r_max, 300)
fig = make_subplots(rows=1, cols=2, subplot_titles=[f"{f:g} GHz" for f in fs], horizontal_spacing=0.07)
d_ant = g.d_ant_mm / 1000
for j, f in enumerate(fs):
    cor = gr.COR_F[j]
    for lab, k, gant, rcs, dash in CASOS:
        y = lg.pin_rx(pt[k][j], gant, f, rcs, R / 1000, iso)
        if det:
            y = y + r_rx.g_tot[k][j]
        fig.add_trace(go.Scatter(x=R, y=y, mode="lines", line=dict(color=cor, dash=dash, width=2.5),
                                 name=f"{f:g} GHz — caso {lab}", legendgroup=f"{j}{k}",
                                 hovertemplate="R = %{x:.0f} mm<br>%{y:.1f} dBm<extra>" + lab + "</extra>"),
                      row=1, col=j + 1)
    if det:
        dmn, dmx = (float(v) for v in det_gama(g, f))
        fig.add_hrect(y0=dmn, y1=dmx, fillcolor=gr.DET_FILL, line_width=0, layer="below",
                      annotation_text="gama AD8318", annotation_position="top left", row=1, col=j + 1)
        gr.linhas_det(fig, dmn, dmx, row=1, col=j + 1)
        n_det = KTB[j] + float(r_rx.nf_tot["typ"][j]) + float(r_rx.g_tot["typ"][j])
        fig.add_hline(y=n_det, line=dict(color="#777", dash="dot"), annotation_text=f"ruído {n_det:.1f} dBm",
                      annotation_position="bottom right", row=1, col=j + 1)
    ff = float(lg.campo_distante_m(d_ant, f)) * 1000
    if ff > r_min:
        fig.add_vrect(x0=r_min, x1=min(ff, r_max), fillcolor="rgba(120,120,120,0.15)", line_width=0, layer="below",
                      annotation_text=f"campo próximo (< {ff:.0f} mm)", annotation_position="bottom left",
                      row=1, col=j + 1)
    for d in (g.dist_mm - g.dist_tol_mm, g.dist_mm + g.dist_tol_mm):
        fig.add_vline(x=d, line=dict(color="#999", dash="dot", width=1), row=1, col=j + 1)
fig.update_xaxes(title_text="Distância leitor–tag (mm)", type="log" if log_ar else "linear")
fig.update_yaxes(title_text=("Entrada do detetor" if det else "Pin na antena RX") + " (dBm)", row=1, col=1)
gr.layout(fig, 500)
fig.update_layout(hovermode="closest")
st.plotly_chart(fig, width="stretch")
st.caption("Linhas verticais pontilhadas: distância nominal ± tolerância (barra lateral). Sem acoplamento direto, "
           "a curva cai 40 dB por década de distância. "
           + ("Isolamento entre antenas de " f"{g.iso_ant:g} dB somado em potência." if iso else
              "Acoplamento direto entre antenas não considerado (isolamento = 0 na barra lateral)."))

# ---------------------------------------------------------------- tabela da ligação
st.markdown("**Ligação nas distâncias de cálculo**")
rows = []
for j, f in enumerate(fs):
    ff = float(lg.campo_distante_m(d_ant, f))
    for lab, k, gant, rcs, _ in CASOS:
        dist = (max(g.dist_mm - g.dist_tol_mm, 1.0) if k == "max" else g.dist_mm + g.dist_tol_mm) / 1000
        perda = float(lg.perda_radar_db(gant, gant, f, rcs, dist))
        pin = float(lg.pin_rx(pt[k][j], gant, f, rcs, dist, iso))
        rows.append({"Freq. (GHz)": f"{f:g}", "Caso": lab,
                     "λ (mm)": f"{float(lg.comprimento_onda_m(f)) * 1000:.1f}",
                     "P TX na antena (dBm)": f"{pt[k][j]:+.1f}", "G antenas (dBi)": f"{gant:g}",
                     "RCS (dBsm)": f"{rcs:g}", "Distância (mm)": f"{dist * 1000:g}",
                     "Perda TX→TAG→RX (dB)": f"{perda:.1f}", "Pin antena RX (dBm)": f"{pin:+.1f}",
                     f"Detetor, ATT {att_rx:g} dB (dBm)": f"{pin + r_rx.g_tot[k][j]:+.1f}",
                     "Campo distante a partir de (mm)": f"{ff * 1000:.1f}",
                     "Campo": "distante" if dist >= ff else "próximo"})
st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

# ---------------------------------------------------------------- contraste
st.markdown("**Contraste visível de uma ressonância**")
st.write("A assinatura da tag são mergulhos no espectro. O que chega ao detetor sem passar pela tag — "
         "acoplamento direto entre antenas e ruído — põe um «chão» por baixo do qual o fundo da ressonância "
         "não desce. A tabela mostra quantos dB de mergulho chegam ao detetor (distância nominal, valores típicos).")
cc = st.columns(3)
rcs_off = cc[0].number_input("RCS fora da ressonância (dBsm)", -60.0, 0.0, float(g.rcs_max), 0.5, key="lg_rcs",
                             help="UCR 2016, Fig. 5: ≈ −25 a −30 dBsm fora das ressonâncias.")
prof = cc[1].slider("Profundidade da ressonância na RCS (dB)", 0.0, 40.0, float(g.rcs_max - g.rcs_min), 0.5,
                    key="lg_prof", help="UCR 2016, Fig. 5: ≈ 25 dB (de −25/−30 para −50/−55 dBsm).")
iso_t = cc[2].number_input("Isolamento a testar (dB, 0 = o da barra lateral)", 0.0, 120.0, 0.0, 1.0, key="lg_iso",
                           help="Sem medidas no projeto, qualquer valor é uma hipótese.")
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
    rows_c.append({"Freq. (GHz)": f"{f:g}", "G antenas (dBi)": f"{gant:g}",
                   "Isolamento (dB)": f"{iso_c:g}" if iso_c else "não considerado",
                   "Tag fora da ressonância, antena RX (dBm)": f"{tag_off:+.1f}",
                   "Tag no fundo, antena RX (dBm)": f"{tag_on:+.1f}",
                   "Acoplamento direto, antena RX (dBm)": f"{fuga:+.1f}" if iso_c else "—",
                   "Ruído no detetor (dBm)": f"{ruido:+.1f}",
                   "Mergulho visível no detetor (dB)": f"{off - on:.1f}",
                   "Perdido (dB)": f"{prof - (off - on):.1f}"})
st.dataframe(pd.DataFrame(rows_c), width="stretch", hide_index=True)
st.caption(f"Ruído = kT₀B + NF + G (B = {b_txt} GHz a f1 / f2, cadeia RX com os atenuadores escolhidos acima). "
           "G antenas = média dos casos máx./mín. Soma de potências (fases desconhecidas): com fases em oposição "
           "o mergulho pode até inverter-se. Um detetor de potência (AD8318) mede só a magnitude; subtrair o fundo "
           "medido sem tag (como no DWFP) ou time-gating (Amorim 2019) exigem fase.")
