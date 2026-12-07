"""Página «Balanço»: potência em cada interface das cadeias TX e RX, nas duas frequências."""

import io

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from sirfa import analise as an, cadeia as cd
from sirfa.parametros import det_gama
from ui import estado, graficos as gr

g = estado.globais()
tx, rx = estado.cadeias(g)
fs = [g.f1, g.f2]
st.title("Balanço de potência")
st.caption("Valor típico com a banda mínimo–máximo das especificações dos datasheets. Os números das "
           "interfaces são os do «Diagrama de blocos».")


def fmt_tri(P, j):
    return f"{P['typ'][j]:+.1f} [{P['min'][j]:+.1f}; {P['max'][j]:+.1f}]"


# ---------------------------------------------------------------- TX
st.subheader("TX")
if not tx or tx[0]["Bloco"] != "ADF4372":
    st.warning("A cadeia TX tem de começar no ADF4372 para haver um nível de entrada.")
    nos_tx = []
else:
    r_tx = estado.tx_ponto(g)
    nos_tx = an.nos_por_linha(r_tx, tx, None, 1, "ADF4372")
    lat = r_tx.laterais()
    st.caption(f"Ponto de operação (barra lateral): ADF4372 {g.nivel_adf:+g} dBm por saída, atenuação "
               f"{g.att_tx:g} dB, filtro TX em {g.caminho_tx}.")
    fig = make_subplots(rows=1, cols=2, subplot_titles=[f"{f:g} GHz" for f in fs], horizontal_spacing=0.06)
    x = [f"{d['n']}" for d in nos_tx]
    lab = [d["nome"] for d in nos_tx]
    for j, cor in enumerate(gr.COR_F):
        yt = [d["P"]["typ"][j] for d in nos_tx]
        gr.banda(fig, x, [d["P"]["min"][j] for d in nos_tx], [d["P"]["max"][j] for d in nos_tx], cor, 1, j + 1)
        fig.add_trace(go.Scatter(x=x, y=yt, mode="lines+markers" + ("+text" if g.mostrar_valores else ""),
                                 text=[f"{v:+.1f}" for v in yt], textposition="top center",
                                 textfont=dict(size=9, color=cor), line=dict(color=cor, width=2.5),
                                 customdata=lab, name="típico", showlegend=j == 0,
                                 hovertemplate="%{x} · %{customdata}<br>%{y:.1f} dBm<extra></extra>"),
                      row=1, col=j + 1)
        # limites dos amplificadores
        for i, a in enumerate(r_tx.andares):
            if a.OP1 is not None:
                xi = an.interface_do_andar(nos_tx, i)
                if xi is not None:
                    fig.add_trace(go.Scatter(x=[str(xi)], y=[a.OP1["min"][j]], mode="markers",
                                             marker=dict(symbol="line-ew", size=26, line=dict(color="#222", width=2)),
                                             showlegend=False, hovertemplate=f"{a.nome}: P1dB mín. "
                                             f"{a.OP1['min'][j]:.1f} dBm<extra></extra>"), row=1, col=j + 1)
        for L in lat:
            dmn, dmx = det_gama(g, fs[j])
            fig.add_trace(go.Scatter(x=[x[-1]], y=[L["P"]["typ"][j]], mode="markers", marker=dict(
                symbol="diamond", size=11, color="#7ea6e0", line=dict(color="#1f4e9c", width=1)),
                name="detetor TX (porta acoplada)", showlegend=j == 0,
                hovertemplate=f"detetor TX: %{{y:.1f}} dBm (gama AD8318 {float(dmn):g} a {float(dmx):+g})"
                              "<extra></extra>"), row=1, col=j + 1)
    fig.update_yaxes(title_text="Potência (dBm)", row=1, col=1)
    fig.update_xaxes(title_text="Interface")
    gr.layout(fig, 480)
    st.plotly_chart(fig, width="stretch")
    st.caption("Traço preto = P1dB mínimo do amplificador; losango = detetor TX na porta acoplada.")

tab_tx = pd.DataFrame([{"Nº": str(d["n"]), "Interface": d["nome"],
                        **{f"{f:g} GHz típ. [mín.; máx.] (dBm)": fmt_tri(d["P"], j) for j, f in enumerate(fs)}}
                       for d in nos_tx])
if nos_tx:
    for L in estado.tx_ponto(g).laterais():
        tab_tx.loc[len(tab_tx)] = ["—", f"{L['nome']} (de {L['andar']})"] + \
            [fmt_tri(L["P"], j) for j in range(len(fs))]
    for L in estado.tx_ponto(g).isoladas(rl_ant=g.rl_ant_tx):
        tab_tx.loc[len(tab_tx)] = ["—", f"{L['nome']} (de {L['andar']}; pressuposto: antena com RL {g.rl_ant_tx:g} dB)"] + \
            [fmt_tri(L["P"], j) for j in range(len(fs))]
        tab_tx.loc[len(tab_tx)] = ["—", "   ↳ só a onda refletida pela antena"] + \
            [fmt_tri(L["refletida"], j) for j in range(len(fs))]
        tab_tx.loc[len(tab_tx)] = ["—", "   ↳ só a fuga direta (isolamento)"] + \
            [fmt_tri(L["fuga"], j) for j in range(len(fs))]
    st.dataframe(tab_tx, width="stretch", hide_index=True)

# ---------------------------------------------------------------- RX
st.subheader("RX")
modo = st.radio("Atenuadores RX", ["AGC (ponto de operação)", "Envolvente: forte a 0 dB, fraco a 31,5 dB",
                                   "0 dB"], horizontal=True, key="bal_modo_rx",
                help="AGC: estados escolhidos pelo AGC RX para o sinal mais forte e o mais fraco. Envolvente: a "
                     "excursão possível em cada ponto (como no TX). 0 dB: atenuadores a 0.")
gamas = estado.gamas(g)
A = estado.agc_rx(g) if modo.startswith("AGC") else None
n0 = (nos_tx[-1]["n"] + 1) if nos_tx else len(tx) + 1
fig = make_subplots(rows=1, cols=2, subplot_titles=[f"{f:g} GHz" for f in fs], horizontal_spacing=0.06)
linhas_tab = {}
for j, (f, cor) in enumerate(zip(fs, gr.COR_F)):
    for sinal, dash in (("forte", None), ("fraco", "dash")):
        pin = gamas[j][1] if sinal == "forte" else gamas[j][0]
        if A is not None:
            rr = A["res"][j][-1] if sinal == "forte" else A["res"][j][0]
            att, byp = rr["att"], rr["lna_bypass"]
        elif modo.startswith("Envolvente"):
            att, byp = (0.0 if sinal == "forte" else 31.5), False
        else:
            att, byp = 0.0, False
        r = estado.analisar(rx, [f], cd.Estado(att=att, caminho=g.caminho_rx, f_comut=g.f_comut, lna_bypass=byp, erro_att_tipico=False))
        nos = an.nos_por_linha(r, rx, {"typ": pin, "min": pin, "max": pin}, n0, "antena RX")
        x = [str(d["n"]) for d in nos]
        yt = [float(d["P"]["typ"][0]) for d in nos]
        gr.banda(fig, x, [float(d["P"]["min"][0]) for d in nos], [float(d["P"]["max"][0]) for d in nos], cor, 1, j + 1,
                 alpha=0.10)
        lab = f"{sinal} (Pin {pin:+.1f} dBm, ATT {att:g} dB{', LNA em bypass' if byp else ''})"
        fig.add_trace(go.Scatter(x=x, y=yt, mode="lines+markers" + ("+text" if g.mostrar_valores else ""),
                                 text=[f"{v:+.1f}" for v in yt],
                                 textposition="top center" if sinal == "forte" else "bottom center",
                                 textfont=dict(size=9, color=cor), line=dict(color=cor, width=2.5, dash=dash),
                                 customdata=[d["nome"] for d in nos], name=lab,
                                 hovertemplate="%{x} · %{customdata}<br>%{y:.1f} dBm<extra>" + lab + "</extra>"),
                      row=1, col=j + 1)
        for d in nos:
            linhas_tab.setdefault(d["n"], {"Nº": str(d["n"]), "Interface": d["nome"]})[
                f"{f:g} GHz {sinal} (dBm)"] = fmt_tri(d["P"], 0)
    dmn, dmx = det_gama(g, f)
    fig.add_hrect(y0=float(dmn), y1=float(dmx), fillcolor=gr.DET_FILL, line_width=0, layer="below",
                  annotation_text=f"AD8318 {float(dmn):g} a {float(dmx):+g}", annotation_position="bottom right",
                  annotation_font_size=10, row=1, col=j + 1)
    gr.linhas_det(fig, dmn, dmx, row=1, col=j + 1)
fig.update_yaxes(title_text="Potência (dBm)", row=1, col=1)
fig.update_xaxes(title_text="Interface")
gr.layout(fig, 520)
st.plotly_chart(fig, width="stretch")
tab_rx = pd.DataFrame(list(linhas_tab.values()))
st.dataframe(tab_rx, width="stretch", hide_index=True)
st.caption(f"Sinal na antena RX: {'gama definida' if g.sinal_modo == 'gama' else 'equação do radar'} — "
           + "; ".join(f"{f:g} GHz de {a:+.1f} a {b:+.1f} dBm" for f, (a, b) in zip(fs, gamas)) + ".")

buf = io.BytesIO()
with pd.ExcelWriter(buf, engine="openpyxl") as xw:
    tab_tx.to_excel(xw, sheet_name="Balanço TX", index=False)
    tab_rx.to_excel(xw, sheet_name="Balanço RX", index=False)
st.download_button("Exportar balanço (Excel)", buf.getvalue(), "SIRFA_balanco.xlsx",
                   "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
