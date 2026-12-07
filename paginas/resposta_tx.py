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

c = st.columns([1.3, 1.6, 1.3, 1.4, 1.2])
agc_on = c[0].toggle("AGC TX (saída constante)", value=False, key="rtx_agc",
                     help="Em cada frequência escolhe o nível do ADF4372 e o código do atenuador TX que deixam a "
                          "saída da cadeia (antena) mais perto do alvo. Na prática o firmware mede o detetor TX.")
comparar = c[1].checkbox("Comparar auto, filtros e bypass", value=False, key="rtx_cmp")
ver_banda = c[2].checkbox("Banda mín./máx.", value=True, key="rtx_banda")
ver_mm = c[3].checkbox("Incerteza por desadaptação", value=False, key="rtx_mm",
                       help="Pior caso entre andares adjacentes com return loss conhecido.")
fixar = c[4].toggle("Fixar escala", value=False, key="rtx_fixar",
                   help="Congela os eixos Y dos gráficos com os valores atuais, para comparar parâmetros "
                        "(nível, atenuação, filtro, AGC…) na mesma escala. Os limites podem ser ajustados.")
caminhos = ["auto", "filtros", "bypass"] if comparar else [g.caminho_tx]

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
        r = estado.analisar(tx, F, cd.Estado(att=g.att_tx, caminho=p, f_comut=g.f_comut, nivel_adf=g.nivel_adf, adf_suave=g.adf_suave))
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


def _auto(arrs, passo=5.0):
    v = np.concatenate([np.ravel(np.asarray(a, float)) for a in arrs if a is not None])
    v = v[np.isfinite(v)]
    return [float(passo * np.floor((v.min() - 1) / passo)), float(passo * np.ceil((v.max() + 1) / passo))]


_ESC = {"out": [R[p][k]["out"] for p in caminhos for k in ("typ", "min", "max")]
        + ([np.full(2, alvo)] if agc_on else []),
        "det": [R[p][k]["det"] for p in caminhos for k in ("typ", "min", "max")] + list(det_gama(g, F))
        if tem_det else None,
        "amp": [R[caminhos[0]][k]["amp"] for k in ("typ", "max")]
        + [grelhas[caminhos[0]]["op1"][k] for k in ("typ", "min")]
        if R[caminhos[0]]["typ"]["amp"] is not None and grelhas[caminhos[0]]["op1"] is not None else None}
escala = {}
if fixar:
    e = st.columns(6)
    for i, (nome, rot) in enumerate((("out", "Saída"), ("det", "Detetor"), ("amp", "Amplificador"))):
        if _ESC[nome] is None:
            continue
        for lim, j in (("lo", 0), ("hi", 1)):
            if f"rtx_y_{nome}_{lim}" not in st.session_state:
                st.session_state[f"rtx_y_{nome}_{lim}"] = _auto(_ESC[nome])[j]
        lo = e[2 * i].number_input(f"{rot}: Y mín. (dBm)", step=1.0, key=f"rtx_y_{nome}_lo")
        hi = e[2 * i + 1].number_input(f"{rot}: Y máx. (dBm)", step=1.0, key=f"rtx_y_{nome}_hi")
        escala[nome] = [lo, hi] if hi > lo else None
else:
    for k in [k for k in st.session_state if str(k).startswith("rtx_y_")]:
        del st.session_state[k]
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
                     nome=f"{p}: banda mín./máx.", mostrar=row == 1, grupo=f"b{p}", extra=(R[p]["typ"][key],))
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
    gr.gama_det(fig, F, dmn, dmx, row=2, col=1)
if agc_on:
    fig.add_hline(y=alvo, line=dict(color="#2e8b57", dash="dash"), annotation_text=f"alvo {alvo:+g} dBm",
                  row=1, col=1)
if "filtros" in caminhos and cd.tem(tx, "Filtro comutado") and F[-1] > cp.LFCN6_CORTE:
    fig.add_vrect(x0=cp.LFCN6_CORTE, x1=F[-1], fillcolor="rgba(120,120,120,0.08)", line_width=0, layer="below",
                  annotation_text="caminho «filtros»: acima da banda passante do LFCN-6000D+ (6 GHz)",
                  annotation_font_size=10, row=1, col=1)
if "auto" in caminhos and cd.tem(tx, "Filtro comutado") and F[0] < g.f_comut < F[-1]:
    fig.add_vline(x=g.f_comut, line=dict(color=gr.COR_CAM["auto"], dash="dot"),
                  annotation_text=f"comutação {g.f_comut:g} GHz (auto)", annotation_font_size=10, row=1, col=1)
fig.update_xaxes(title_text="Frequência (GHz)", dtick=0.5, row=2 if tem_det else 1, col=1)
fig.update_yaxes(title_text="dBm")
if escala.get("out"):
    fig.update_yaxes(range=escala["out"], autorange=False, row=1, col=1)
if tem_det and escala.get("det"):
    fig.update_yaxes(range=escala["det"], autorange=False, row=2, col=1)
gr.layout(fig, 720 if tem_det else 480)
st.plotly_chart(fig, width="stretch")
st.caption("Banda: cada componente no limite da especificação (ADF4372 ±1 dB, precisão do HMC425A, perdas "
           "máximas, ganho mínimo, acoplamento 20–22 dB), todos ao mesmo tempo (pior caso aritmético). Típico: "
           "curvas dos datasheets e parâmetros S. A gama do AD8318 entre f1 e f2 é interpolada [assunção].")
if agc_on and modo == "fechada":
    st.caption("Malha fechada: o firmware corrige até a leitura do detetor TX chegar ao alvo convertido com o "
               "acoplamento **típico**. Nos casos mín./máx. o acoplamento real (20–22 dB) difere do típico, e a "
               "saída na antena herda essa diferença. A exatidão do próprio AD8318 não está incluída.")

if not agc_on:
    with st.expander("De onde vem a largura da banda mín./máx.? (contribuição de cada bloco)"):
        r_ = R[caminhos[0]]["_res"]
        sel = [4.0, 5.0, 6.0, 7.0, 8.0]
        idx = [int(np.argmin(np.abs(F - s))) for s in sel]
        linhas = [{"Bloco": "ADF4372 (fonte)", **{f"{s:g} GHz: típ.−mín. (dB)": r_.fonte["typ"][i] - r_.fonte["min"][i]
                                                  for s, i in zip(sel, idx)}}]
        for a in r_.andares:
            linhas.append({"Bloco": a.nome, **{f"{s:g} GHz: típ.−mín. (dB)": a.G["typ"][i] - a.G["min"][i]
                                              for s, i in zip(sel, idx)}})
        tab_c = pd.DataFrame(linhas)
        tot = {"Bloco": "Total (saída)", **{f"{s:g} GHz: típ.−mín. (dB)": R[caminhos[0]]["typ"]["out"][i]
                                            - R[caminhos[0]]["min"]["out"][i] for s, i in zip(sel, idx)}}
        tab_c = pd.concat([tab_c[(tab_c.iloc[:, 1:].abs() > 0.005).any(axis=1)], pd.DataFrame([tot])])
        st.dataframe(tab_c.style.format(precision=2), width="stretch", hide_index=True)
        st.caption("A banda inferior soma, em todos os blocos ao mesmo tempo, a diferença entre o típico e o "
                   "limite do datasheet (perda máxima, ganho mínimo, nível −1 dB do ADF4372). É o pior caso "
                   "garantido, não o valor esperado de uma placa: na prática os desvios não se somam todos no "
                   "mesmo sentido.")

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
    r_ = estado.analisar(tx, F, cd.Estado(caminho=p0, f_comut=g.f_comut))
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
    if escala.get("amp"):
        fa.update_yaxes(range=escala["amp"], autorange=False)
    gr.layout(fa, 360)
    st.plotly_chart(fa, width="stretch")
    st.caption("Modelo linear: acima do P1dB a saída real fica abaixo da curva calculada.")

# mapa por interface e tabela
p0 = caminhos[0]
r0 = estado.analisar(tx, F, cd.Estado(att=g.att_tx, caminho=p0, f_comut=g.f_comut, nivel_adf=g.nivel_adf, adf_suave=g.adf_suave))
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
