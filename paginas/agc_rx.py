"""Página «AGC RX»: estado dos atenuadores (e do LNA com bypass) em função da potência na antena."""

import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from sirfa import cadeia as cd, componentes as cp
from ui import estado, graficos as gr

g = estado.globais()
_, rx = estado.cadeias(g)
fs = [g.f1, g.f2]
st.title("AGC RX — em função da potência na antena")
tem_att, tem_byp = cd.tem(rx, "HMC425A"), cd.tem(rx, *cp.GRUPOS_LNA)
n_att = cd.n_atenuadores(rx)
st.caption(f"Cadeia: **{g.rx_preset}**. Para cada Pin, o AGC escolhe o estado dos atenuadores (um só controlo, "
           f"{n_att} atenuador(es) → passo de {0.5 * max(n_att, 1):g} dB na atenuação total)"
           + (" e se o LNA com bypass amplifica" if tem_byp else "") + ". Alvo, tolerância, margem e regra: barra "
           "lateral, secção «AGC RX».")

c = st.columns([1.2, 2, 2])
agc_on = c[0].toggle("AGC ativo", value=True, key="agcrx_on")
manual = None
if not agc_on:
    a_m = c[1].select_slider("Estado dos atenuadores (dB, cada)", options=cp.ATT_ESTADOS, value=0.0,
                             disabled=not tem_att, key="agcrx_att")
    b_m = c[2].toggle("LNA com bypass em bypass", value=False, disabled=not tem_byp, key="agcrx_byp")
    manual = (a_m if tem_att else 0.0, bool(b_m) and tem_byp)
A = estado.agc_rx(g, manual)

# ---------------------------------------------------------------- alvo e janelas
m = st.columns(3)
m[0].markdown(f"**Alvo:** {A['origem']['tipo']}")
for j, f in enumerate(fs):
    jan = A["janelas"][j]
    m[j + 1].metric(f"Alvo a {f:g} GHz", f"{A['alvos'][j]:+.1f} dBm")
    m[j + 1].caption("Janela sem saturação: " + ("; ".join(f"{a:+.1f} a {b:+.1f}" for a, b in jan) + " dBm"
                                                  if jan else "nenhuma"))
st.caption("Janela comum às frequências: " + ("; ".join(f"{a:+.1f} a {b:+.1f}" for a, b in A["comum"]) + " dBm"
                                             if A["comum"] else "nenhuma"))
if A["sem_janela"]:
    motivos = []
    for j, f in enumerate(fs):
        d = A["diag"][j]
        if not d:
            continue
        partes = []
        if d["compressão"]:
            partes.append(f"com Pin ≥ {min(d['compressão']):+.1f} dBm o {d['andar']} passa o P1dB (pior caso) e "
                          "nenhum estado dos atenuadores o protege")
        if d["fraco"]:
            partes.append(f"com Pin ≤ {max(d['fraco']):+.1f} dBm o sinal não chega ao mínimo do AD8318 nem com os "
                          "atenuadores a 0 dB")
        if d["forte"]:
            partes.append(f"com Pin ≥ {min(d['forte']):+.1f} dBm o sinal passa o máximo do AD8318 mesmo com a "
                          "atenuação máxima")
        motivos.append(f"**{f:g} GHz:** " + ("; ".join(partes) if partes else
                                            "não há um alvo único que sirva a todos os Pin") + ".")
    st.warning("Sem janela sem saturação — usado o alvo que acerta mais pontos de Pin. " + " ".join(motivos)
               + " Opções: estreitar a gama de Pin, mudar a cadeia ou a margem mínima.")

# ---------------------------------------------------------------- gráficos
fig = make_subplots(rows=5, cols=2, shared_xaxes=True, vertical_spacing=0.045, horizontal_spacing=0.07,
                    subplot_titles=[f"{f:g} GHz" for f in fs] + [""] * 8)
resumo = []
for j, (f, cor) in enumerate(zip(fs, gr.COR_F)):
    col = j + 1
    R = A["res"][j]
    dmn, dmx = A["dets"][j]
    alvo = A["alvos"][j]
    x = [r["pin"] for r in R]
    est = [r["estado"] for r in R]
    for a_, b_ in gr.runs(x, [r["lna_bypass"] for r in R]):
        for rr in range(1, 6):
            fig.add_vrect(x0=a_ - 0.25, x1=b_ + 0.25, fillcolor=gr.BYP_FILL, line_width=0, layer="below", row=rr,
                          col=col)
    for a_, b_ in gr.runs(x, [not e.startswith("OK") for e in est]):
        for rr in (2, 5):
            fig.add_vrect(x0=a_ - 0.25, x1=b_ + 0.25, fillcolor=gr.MAU_FILL, line_width=0, layer="below", row=rr,
                          col=col)
    fig.add_trace(go.Scatter(x=x, y=[r["att"] for r in R], mode="lines", line=dict(color=cor, width=2.5, shape="hv"),
                             name="estado de cada atenuador", showlegend=j == 0, legendgroup="att",
                             customdata=np.stack([[r["codigo"] for r in R], [r["att_total"] for r in R],
                                                  ["em bypass" if r["lna_bypass"] else "a amplificar" for r in R]], 1),
                             hovertemplate="Pin %{x:.1f} dBm<br>estado %{y:.1f} dB (código %{customdata[0]}, total "
                                           "%{customdata[1]} dB)" + ("<br>LNA com bypass: %{customdata[2]}" if tem_byp
                                                                      else "") + "<extra></extra>"), row=1, col=col)
    fig.add_hrect(y0=dmn, y1=dmx, fillcolor=gr.DET_FILL, line_width=0, layer="below", row=2, col=col)
    gr.linhas_det(fig, dmn, dmx, row=2, col=col)
    for a_, b_ in A["janelas"][j]:
        fig.add_hrect(y0=a_, y1=b_, fillcolor="rgba(31,78,156,0.07)", line=dict(color="rgba(31,78,156,0.35)",
                      width=1, dash="dot"), layer="below", row=2, col=col)
    gr.banda(fig, x, [r["det"]["min"] for r in R], [r["det"]["max"] for r in R], cor, 2, col)
    fig.add_trace(go.Scatter(x=x, y=[r["det"]["typ"] for r in R], mode="lines", line=dict(color=cor, width=2.5),
                             name="sinal no detetor (típ.)", showlegend=j == 0, legendgroup="det",
                             customdata=est, hovertemplate="%{y:.1f} dBm · %{customdata}<extra></extra>"),
                  row=2, col=col)
    fig.add_trace(go.Scatter(x=x, y=[r["ruido"]["typ"] for r in R], mode="lines",
                             line=dict(color="#999", width=1.5, dash="dot"), name="ruído no detetor (típ.)",
                             showlegend=j == 0, legendgroup="nz", hovertemplate="ruído %{y:.1f} dBm<extra></extra>"),
                  row=2, col=col)
    fig.add_hline(y=alvo, line=dict(color="#2e8b57", width=1), row=2, col=col, annotation_text=f"alvo {alvo:+.1f}",
                  annotation_position="top left", annotation_font_size=9)
    gr.banda(fig, x, [r["nf"]["melhor"] for r in R], [r["nf"]["pior"] for r in R], cor, 3, col)
    fig.add_trace(go.Scatter(x=x, y=[r["nf"]["typ"] for r in R], mode="lines", line=dict(color=cor, width=2.2),
                             name="NF (típ.)", showlegend=j == 0, legendgroup="nf",
                             hovertemplate="NF %{y:.2f} dB<extra></extra>"), row=3, col=col)
    fig.add_trace(go.Scatter(x=x, y=[r["snr"]["typ"] for r in R], mode="lines", line=dict(color=cor, width=2.2),
                             name="SNR (típ.)", showlegend=j == 0, legendgroup="snr",
                             customdata=[r["snr"]["pior"] for r in R],
                             hovertemplate="SNR %{y:.1f} dB (pior %{customdata:.1f})<extra></extra>"), row=4, col=col)
    fig.add_hline(y=g.snr_min, line=dict(color="#999", dash="dot"), row=4, col=col)
    fig.add_trace(go.Scatter(x=x, y=[r["margem"] for r in R], mode="lines", line=dict(color=cor, width=2.2),
                             name="margem até ao P1dB (pior caso)", showlegend=j == 0, legendgroup="mg",
                             customdata=[r["critico"] for r in R],
                             hovertemplate="margem %{y:.1f} dB (%{customdata})<extra></extra>"), row=5, col=col)
    fig.add_hline(y=0, line=dict(color="#222", width=1.5, dash="dash"), row=5, col=col)
    if g.margem_p1db > 0:
        fig.add_hline(y=g.margem_p1db, line=dict(color="#888", dash="dot"), row=5, col=col)
    # eixos estáticos
    cands = A["cands"][j]
    fig.update_yaxes(range=[-1, 32.5], row=1, col=col)
    fig.update_yaxes(range=[dmn - 25, dmx + 6], row=2, col=col)
    nf_hi = max(c_["nf"]["pior"] for c_ in cands)
    fig.update_yaxes(range=[0, min(nf_hi, 45) * 1.05 + 0.5], row=3, col=col)
    fin = [c_["marg0"] for c_ in cands if math.isfinite(c_["marg0"])]
    if fin:
        fig.update_yaxes(range=[max(min(fin) - x[-1], -40) - 2, min(max(fin) - x[0], 80) + 2], row=5, col=col)

    ok_runs = gr.runs(x, [e.startswith("OK") for e in est])
    sw = [b["pin"] for a_, b in zip(R, R[1:]) if a_["lna_bypass"] != b["lna_bypass"]]
    resumo.append({"Freq. (GHz)": f"{f:g}", "Alvo (dBm)": f"{alvo:+.1f}",
                   "Pin sem problemas (dBm)": ", ".join(f"{a_:+.1f} a {b_:+.1f}" for a_, b_ in ok_runs[:4]) or "nenhum",
                   "Comutação do LNA (Pin, dBm)": ", ".join(f"{v:+.1f}" for v in sw) or ("sem comutação" if tem_byp else "—"),
                   "ATT (dB, cada)": f"{min(r['att'] for r in R):g} a {max(r['att'] for r in R):g}",
                   "NF típ. (dB)": f"{min(r['nf']['typ'] for r in R):.2f} a {max(r['nf']['typ'] for r in R):.2f}",
                   "SNR típ. mín. (dB)": f"{min(r['snr']['typ'] for r in R):.1f}",
                   "Margem P1dB mín. (dB)": f"{min(r['margem'] for r in R):.1f}"})

for rr, t in ((1, "ATT (dB, cada)"), (2, "Detetor (dBm)"), (3, "NF (dB)"), (4, "SNR (dB)"), (5, "Margem P1dB (dB)")):
    fig.update_yaxes(title_text=t, row=rr, col=1)
fig.update_xaxes(title_text="Potência na antena RX (dBm)", row=5)
gr.layout(fig, 1200, legenda_topo=True)
st.plotly_chart(fig, width="stretch")
st.caption("Laranja = LNA com bypass em bypass. Vermelho claro (linhas 2 e 5) = compressão ou detetor fora da gama. "
           "Faixa azul pontilhada = janela de alvos sem saturação. A banda do detetor é onde ficaria o sinal com os "
           "mesmos estados se os ganhos fossem os mín./máx. — em malha fechada o AGC corrige isso. O modelo é "
           "linear: com compressão, o detetor real fica abaixo do calculado.")
st.markdown("**Resumo**")
st.dataframe(pd.DataFrame(resumo), width="stretch", hide_index=True)
