"""Página «Resposta TX»: cadeia TX de 4 a 8 GHz (passos de 10 MHz), com AGC opcional."""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from sirfa import agc, analise as an, cadeia as cd, componentes as cp
from sirfa.parametros import det_gama
from ui import estado, graficos as gr

g = estado.globais()
tx, _ = estado.cadeias(g)
F = cp.F_CURVAS
st.title("Resposta em frequência da cadeia TX")
st.caption(f"Cadeia: **{g.tx_preset}**. 4–8 GHz em passos de 10 MHz, com as curvas dos datasheets e parâmetros S. "
           "Nível do ADF4372, atenuação e filtro TX vêm da barra lateral (quando o AGC está desligado).")
if not tx or tx[0]["Bloco"] != "ADF4372":
    st.warning("A cadeia TX tem de começar no ADF4372.")
    st.stop()

c = st.columns([1.3, 1.6, 1.4, 1.4])
agc_on = c[0].toggle("AGC TX (saída constante)", value=False, key="rtx_agc",
                     help="Em cada frequência escolhe o nível do ADF4372 e o código do atenuador TX que deixam a "
                          "saída da cadeia (antena) mais perto do alvo. Na prática o firmware mede o detetor TX.")
comparar = c[1].checkbox("Comparar filtros e bypass", value=False, key="rtx_cmp")
ver_banda = c[2].checkbox("Banda mín./máx.", value=True, key="rtx_banda")
ver_mm = c[3].checkbox("Incerteza por desadaptação", value=False, key="rtx_mm",
                       help="Pior caso entre andares adjacentes com return loss conhecido.")
caminhos = ["filtros", "bypass"] if comparar else [g.caminho_tx]

grelhas = {p: estado.grelha_tx(p, g) for p in caminhos}
if agc_on:
    flat = min(float(np.min(grelhas[p]["out"]["typ"][grelhas[p]["combos"].index((max(cp.ADF_NIVEIS), 0.0))]))
               for p in caminhos)
    lo_all = min(float(np.min(grelhas[p]["out"]["min"])) for p in caminhos)
    hi_all = max(float(np.max(grelhas[p]["out"]["max"])) for p in caminhos)
    a = st.columns([2, 2, 2])
    alvo = a[0].slider("Alvo na saída TX (dBm)", float(np.floor(lo_all)), float(np.ceil(hi_all)),
                       float(np.floor(flat * 2) / 2), 0.5, key="rtx_alvo",
                       help=f"Maior alvo plano alcançável em toda a banda (típico): {flat:+.1f} dBm.")
    modo = a[1].radio("Modo", ["fechada", "tabela"], key="rtx_modo",
                      format_func=lambda v: "Malha fechada (mede o detetor TX)" if v == "fechada"
                      else "Tabela fixa (calibrada no típico)")
    op_min = None
    gr0 = grelhas[caminhos[0]]
    if gr0["op1"] is not None:
        op_min = float(np.min(gr0["op1"]["min"]))
    lim = a[2].checkbox(f"Limitar a saída do amplificador ao P1dB mínimo ({op_min:g} dBm)"
                        if op_min is not None else "Limitar o amplificador", value=op_min is not None,
                        key="rtx_lim", disabled=op_min is None)
    R = {p: agc.agc_tx(grelhas[p], alvo, modo, op_min if lim else None) for p in caminhos}
else:
    R = {}
    for p in caminhos:
        r = estado.analisar(tx, F, cd.Estado(att=g.att_tx, caminho=p, nivel_adf=g.nivel_adf, adf_suave=g.adf_suave))
        nv = r.niveis()
        ia = next((i for i, x in enumerate(r.andares) if x.tipo == "amp"), None)
        lat = r.laterais()
        R[p] = {k: {"out": nv[k][-1], "amp": nv[k][ia + 1] if ia is not None else None,
                    "det": lat[0]["P"][k] if lat else None} for k in ("typ", "min", "max")}
        R[p]["_res"] = r

# indicadores
for p in caminhos:
    d = R[p]
    st.markdown(f"**Caminho: {p}**")
    m = st.columns(4)
    m[0].metric("Saída TX, típ. (dBm)", f"{d['typ']['out'].min():+.1f} a {d['typ']['out'].max():+.1f}")
    m[1].metric("Variação na banda, típ. (dB p-p)", f"{d['typ']['out'].max() - d['typ']['out'].min():.1f}")
    m[2].metric("Saída, banda mín./máx. (dBm)", f"{d['min']['out'].min():+.1f} a {d['max']['out'].max():+.1f}")
    if agc_on:
        m[3].metric("Erro máx. ao alvo típ./mín./máx. (dB)",
                    " / ".join(f"{np.abs(d[k]['erro']).max():.1f}" for k in ("typ", "min", "max")))
    elif d["typ"]["amp"] is not None:
        r = d["_res"]
        ia = next(i for i, x in enumerate(r.andares) if x.tipo == "amp")
        marg = r.andares[ia].OP1["typ"] - d["typ"]["amp"]
        j = int(np.argmin(marg))
        m[3].metric("Margem ao P1dB típ. do amplificador (dB)", f"{marg[j]:+.1f}", f"a {F[j]:.2f} GHz",
                    delta_color="off")

# gráfico principal: saída + detetor TX
tem_det = all(R[p]["typ"]["det"] is not None for p in caminhos)
fig = make_subplots(rows=2 if tem_det else 1, cols=1, shared_xaxes=True, vertical_spacing=0.08,
                    row_heights=[0.6, 0.4] if tem_det else [1.0],
                    subplot_titles=("Saída da cadeia TX (antena)", "Detetor TX (porta acoplada)")[:2 if tem_det else 1])
for p in caminhos:
    cor = gr.COR_CAM[p]
    for row, key in ((1, "out"), (2, "det")):
        if row == 2 and not tem_det:
            continue
        if ver_banda:
            gr.banda(fig, F, R[p]["min"][key], R[p]["max"][key], cor, row, 1, alpha=0.13,
                     nome=f"{p}: banda mín./máx.", mostrar=row == 1, grupo=f"b{p}")
        fig.add_trace(go.Scatter(x=F, y=R[p]["typ"][key], mode="lines", line=dict(color=cor, width=2.5),
                                 name=f"{p}: típico", showlegend=row == 1, legendgroup=f"t{p}",
                                 hovertemplate=f"{p}: %{{y:.2f}} dBm<extra></extra>"), row=row, col=1)
        if ver_mm and row == 1 and "_res" in R[p]:
            up, dn = R[p]["_res"].mismatch
            for yv, s in ((R[p]["typ"]["out"] + up, "+"), (R[p]["typ"]["out"] + dn, "−")):
                fig.add_trace(go.Scatter(x=F, y=yv, mode="lines", line=dict(color=cor, width=1, dash="dot"),
                                         name=f"{p}: desadaptação", showlegend=s == "+", legendgroup=f"m{p}",
                                         hoverinfo="skip"), row=1, col=1)
if tem_det:
    dmn, dmx = det_gama(g, F)
    fig.add_trace(go.Scatter(x=F, y=dmx, mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip"),
                  row=2, col=1)
    fig.add_trace(go.Scatter(x=F, y=dmn, mode="lines", line=dict(width=0), fill="tonexty", fillcolor=gr.DET_FILL,
                             name="gama AD8318", hoverinfo="skip"), row=2, col=1)
if agc_on:
    fig.add_hline(y=alvo, line=dict(color="#2e8b57", dash="dash"), annotation_text=f"alvo {alvo:+g} dBm",
                  row=1, col=1)
ext = F[cp.curva("hpf_extrapolado", F) > 0.5]
if len(ext) and "filtros" in caminhos and cd.tem(tx, "Filtro comutado", "HFCN-3800+"):
    fig.add_vrect(x0=ext[0], x1=ext[-1], fillcolor="rgba(120,120,120,0.08)", line_width=0, layer="below",
                  annotation_text="HFCN-3800+ sem dados típicos", annotation_font_size=10, row=1, col=1)
fig.update_xaxes(title_text="Frequência (GHz)", dtick=0.5, row=2 if tem_det else 1, col=1)
fig.update_yaxes(title_text="dBm")
gr.layout(fig, 720 if tem_det else 480)
st.plotly_chart(fig, width="stretch")
st.caption("Banda: cada componente no limite da especificação (ADF4372 ±1 dB, precisão do HMC425A, perdas "
           "máximas, ganho mínimo, acoplamento 20–22 dB). Típico: curvas dos datasheets e parâmetros S. A gama "
           "do AD8318 entre f1 e f2 é interpolada [assunção].")

if agc_on:
    st.markdown("**Sinais de controlo calculados pelo AGC**")
    fk = make_subplots(specs=[[{"secondary_y": True}]])
    for p in caminhos:
        cor = gr.COR_CAM[p]
        for k, dash in (("typ", None), ("min", "dot"), ("max", "dash")):
            if k != "typ" and (modo == "tabela" or not ver_banda):
                continue
            d = R[p][k]
            cod = [format(int(v), "06b") for v in d["codigo"]]
            fk.add_trace(go.Scatter(x=F, y=d["att"], mode="lines", line=dict(color=cor, dash=dash, shape="hv",
                                                                            width=2 if k == "typ" else 1.2),
                                    name=f"{p}: atenuação ({k})", customdata=np.stack([cod, d["nivel"]], -1),
                                    hovertemplate="%{y:.1f} dB · código %{customdata[0]} · ADF %{customdata[1]} dBm"
                                                  "<extra></extra>"), secondary_y=False)
        fk.add_trace(go.Scatter(x=F, y=R[p]["typ"]["nivel"], mode="lines", line=dict(color=cor, width=1, shape="hv"),
                                opacity=0.5, name=f"{p}: nível ADF4372"), secondary_y=True)
    fk.update_yaxes(title_text="Atenuação (dB)", range=[-1, 32.5], secondary_y=False)
    fk.update_yaxes(title_text="Nível ADF4372 (dBm)", range=[-4.5, -0.5], tickvals=cp.ADF_NIVEIS,
                    showgrid=False, secondary_y=True)
    fk.update_xaxes(title_text="Frequência (GHz)", dtick=0.5)
    gr.layout(fk, 380)
    st.plotly_chart(fk, width="stretch")

if R[caminhos[0]]["typ"]["amp"] is not None:
    st.markdown("**Saída do amplificador TX face ao P1dB**")
    fa = go.Figure()
    p0 = caminhos[0]
    fa.add_trace(go.Scatter(x=F, y=R[p0]["typ"]["amp"], mode="lines", line=dict(color="#1f4e9c", width=2.5),
                            name="saída típica"))
    if ver_banda:
        fa.add_trace(go.Scatter(x=F, y=R[p0]["max"]["amp"], mode="lines",
                                line=dict(color="#1f4e9c", width=1.5, dash="dash"), name="saída no caso máx."))
    r_ = estado.analisar(tx, F, cd.Estado(caminho=p0))
    amp = next(x for x in r_.andares if x.tipo == "amp")
    fa.add_trace(go.Scatter(x=F, y=amp.OP1["typ"], mode="lines", line=dict(color="#e67e22", width=2),
                            name="P1dB típico"))
    fa.add_trace(go.Scatter(x=F, y=amp.OP1["min"], mode="lines", line=dict(color="#c0392b", width=1.5, dash="dot"),
                            name="P1dB mínimo"))
    if amp.psat is not None:
        fa.add_trace(go.Scatter(x=F, y=amp.psat, mode="lines", line=dict(color="#777", width=1, dash="dot"),
                                name="PSAT típ."))
    fa.update_xaxes(title_text="Frequência (GHz)", dtick=0.5)
    fa.update_yaxes(title_text="dBm")
    gr.layout(fa, 360)
    st.plotly_chart(fa, width="stretch")
    st.caption("Modelo linear: acima do P1dB a saída real fica abaixo da curva calculada.")

# mapa por interface e tabela
p0 = caminhos[0]
r0 = estado.analisar(tx, F, cd.Estado(att=g.att_tx, caminho=p0, nivel_adf=g.nivel_adf, adf_suave=g.adf_suave))
nos = an.nos_por_linha(r0, tx, None, 1, "ADF4372")
if not agc_on:
    st.markdown(f"**Potência em cada interface (caminho {p0}, típico)**")
    z = np.vstack([d["P"]["typ"] for d in nos])
    fh = go.Figure(go.Heatmap(x=F, y=[f"{d['n']} · {d['nome']}" for d in nos], z=z, colorscale="Viridis",
                              colorbar=dict(title="dBm"),
                              hovertemplate="%{y}<br>%{x:.2f} GHz: %{z:.2f} dBm<extra></extra>"))
    fh.update_yaxes(autorange="reversed")
    fh.update_xaxes(title_text="Frequência (GHz)", dtick=0.5)
    fh.update_layout(height=60 + 34 * len(nos), margin=dict(l=50, r=20, t=20, b=40))
    st.plotly_chart(fh, width="stretch")
    sel = [4.0, 4.5, 5.0, 5.5, 6.0, 6.5, 7.0, 7.5, 8.0]
    idx = [int(np.argmin(np.abs(F - s))) for s in sel]
    tab = pd.DataFrame([{"Nº": str(d["n"]), "Interface": d["nome"], **{f"{s:.1f} GHz": d["P"]["typ"][i]
                                                                        for s, i in zip(sel, idx)}} for d in nos])
    st.dataframe(tab.style.format(precision=2), width="stretch", hide_index=True)

exp = []
for p in caminhos:
    for k in ("typ", "min", "max"):
        d = {"caminho": p, "caso": k, "f_GHz": F, "saida_dBm": R[p][k]["out"]}
        if R[p][k].get("det") is not None:
            d["detetor_TX_dBm"] = R[p][k]["det"]
        if agc_on:
            d.update(nivel_ADF_dBm=R[p][k]["nivel"], att_dB=R[p][k]["att"], codigo=R[p][k]["codigo"])
        exp.append(pd.DataFrame(d))
st.download_button("Exportar a resposta (CSV)", pd.concat(exp).to_csv(index=False, sep=";", decimal=",")
                   .encode("utf-8-sig"), "SIRFA_resposta_TX.csv", "text/csv")
