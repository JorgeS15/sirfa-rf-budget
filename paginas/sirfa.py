"""
SIRFA — Balanço de potência da cadeia RF8AUX (ADF4372, 4–8 GHz).

Reproduz e torna interativa a folha docs/Balanco_Potencia_RF8AUX.xlsx.
Executar com:  python -m streamlit run app.py
"""

from __future__ import annotations

import io
import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

import sirfa_model as m
import tx_freq as txf
import rx_chain_ui as rxui
import rx_agc_ui as rxagc
import rx_chain as rc

COLOR_F1 = "#1f4e9c"   # azul, como no gráfico do projeto
COLOR_F2 = "#c0392b"   # vermelho
FILL_F1 = "rgba(31,78,156,0.10)"
FILL_F2 = "rgba(192,57,43,0.10)"
DET_FILL = "rgba(46,139,87,0.18)"


# ---------------------------------------------------------------------------
# Estado
# ---------------------------------------------------------------------------
if "params" not in st.session_state:
    st.session_state["params"] = m.default_params()
    st.session_state["pver"] = 0


def reset_params(df: pd.DataFrame) -> None:
    st.session_state["params"] = df
    st.session_state["pver"] += 1


# ---------------------------------------------------------------------------
# Barra lateral
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("SIRFA")
    st.caption("Cadeia RF8AUX · ADF4372 → HMC8410 → TAG → HMC8410 → AD8318")

    st.subheader("Sinal na antena RX")
    rx_in_mode = st.radio(
        "Origem", ["Gama definida", "Equação do radar"], index=0,
        help="Gama definida: a potência que chega ao conector da antena RX é dada diretamente "
             "(caso máx. e caso mín.), com o TX no ponto de operação dos pressupostos. Se o TX for "
             "alterado (separador «Ajuste TX → RX»), o sinal acompanha a diferença. Equação do radar: "
             "calculada a partir da distância, antenas e RCS dos pressupostos.")
    rx_gama = rx_in_mode == "Gama definida"
    if rx_gama:
        gc = st.columns(2)
        rx_in_max = gc[0].number_input("Máx. (dBm)", -120.0, 10.0, -20.0, 1.0)
        rx_in_min = gc[1].number_input("Mín. (dBm)", -120.0, 10.0, -60.0, 1.0)
        if rx_in_min > rx_in_max:
            st.warning("O mínimo é maior do que o máximo — foram trocados.")
            rx_in_max, rx_in_min = rx_in_min, rx_in_max

    st.divider()
    st.subheader("Atenuador RX")
    rx_att_mode = st.radio(
        "Atenuação RX usada nas contas",
        ["Envolvente (máx. com 0 dB, mín. com 31,5 dB)", "Automático (AGC, alvo a meio da gama do AD8318)",
         "0 dB", "Valor programado (pressupostos)"],
        index=0,
        help="Envolvente: mostra toda a excursão possível em cada ponto — a linha máx. com o sinal mais "
             "forte e o atenuador a 0 dB, a linha mín. com o sinal mais fraco e o atenuador no máximo "
             "(31,5 dB + erro de precisão). É a mesma convenção do TX. Automático: em cada caso escolhe a atenuação RX (passos de 0,5 dB) que põe o total no "
             "detetor (sinal ⊕ ruído ⊕ fuga pelo switch) o mais perto do meio da gama do AD8318, com o "
             "TX fixo no ponto de operação dos pressupostos. Aplica-se a todos os separadores, exceto "
             "onde o atenuador tem controlo próprio («Ajuste TX → RX» e «Ligação pelo ar»).")
    rx_att_auto = rx_att_mode.startswith("Automático")
    rx_att_env = rx_att_mode.startswith("Envolvente")
    rx_att0 = rx_att_mode == "0 dB"
    show_labels = st.checkbox("Mostrar valores nos pontos", value=True)

    st.divider()
    st.subheader("Amplificador RX")
    amp_rx_sel = st.radio(
        "Amplificador da cadeia RX", list(rc.AMP_RX), index=list(rc.AMP_RX.values()).index("PMA3-14LN+"),
        key="amp_rx_global",
        help="Aplica-se a toda a cadeia RX: gráficos, balanço, verificações e AGC (ganho, NF e P1dB da "
             "linha «Amplificador RX» dos pressupostos) e aos blocos «HMC8410» das configurações dos "
             "separadores «Cadeia RX (ruído)» e «Resposta RX (AGC)». O TX continua com o HMC8410.")
    amp_rx_nome = rc.AMP_RX[amp_rx_sel]
    rx_cfg_global = rxui.sidebar_selector()

    st.divider()
    st.subheader("Filtro RX")
    rx_filter = st.radio(
        "Caminho entre os switches de filtro RX", ["Passa-banda", "Bypass"], index=0,
        help="Passa-banda: a banda de ruído é a do filtro (linhas «Filtro passa-banda RX» dos "
             "pressupostos) e entra a perda do filtro. Bypass: perda 0 dB e banda de ruído = «Banda "
             "de ruído em bypass».")
    rx_bypass = rx_filter == "Bypass"

    st.divider()
    st.subheader("Distância leitor–tag")
    dist_mode = st.radio(
        "Modo", ["Fixa (suporte mecânico)", "Variável (pressupostos)"], index=0,
        help="Fixa: a tag fica sempre à mesma distância, como nos artigos medidos "
             "(DWFP 2024: 10 cm; Amorim 2019: 17 cm). O caso máx. usa d − tolerância e o "
             "caso mín. d + tolerância. Variável: usa as distâncias da linha «Distância "
             "leitor–tag» dos pressupostos.")
    dist_fixed = dist_mode.startswith("Fixa")
    if dist_fixed:
        d_fix = st.number_input("Distância (mm)", 1.0, 500.0, 100.0, 1.0,
                                help="100 mm = distância do DWFP 2024, o artigo medido mais "
                                     "parecido com o SIRFA (3,5–7 GHz, tag de anéis de 25 mm).")
        d_tol = st.number_input("Tolerância ± (mm)", 0.0, 50.0, 5.0, 0.5,
                                help="Hipótese: folga do suporte mecânico. Ajusta ao teu desenho.")
        if d_tol >= d_fix:
            st.warning(f"A tolerância tem de ser menor do que a distância. Usada: "
                       f"{max(d_fix - 1.0, 0.0):g} mm.")
            d_tol = max(d_fix - 1.0, 0.0)

    st.divider()
    st.subheader("Pressupostos")
    up = st.file_uploader("Importar Excel do projeto (.xlsx)", type=["xlsx"],
                          help="Lê a folha «Pressupostos» (colunas C–F) e atualiza os "
                               "parâmetros com o mesmo nome na coluna A.")
    if up is not None and st.session_state.get("last_upload") != (up.name, up.size):
        try:
            df_imp, missing = m.import_from_excel(up, m.default_params())
            st.session_state["last_upload"] = (up.name, up.size)
            bad = m.validate_params(df_imp)
            if bad:
                st.session_state["import_msg"] = None
                st.error("Ficheiro não aplicado: " + "; ".join(bad[:5]))
            else:
                reset_params(df_imp)
                st.session_state["import_msg"] = (
                    f"Importado de {up.name}."
                    + (f" Parâmetros que não existem na folha mantêm os valores da ferramenta: "
                       f"{', '.join(missing)}." if missing else "")
                    + " Atenção: a RCS mínima passa a ser a da folha."
                )
        except Exception as e:  # noqa: BLE001
            st.error(f"Não foi possível ler o ficheiro: {e}")
    if msg := st.session_state.get("import_msg"):
        st.success(msg)
    if st.button("Repor valores do projeto"):
        reset_params(m.default_params())
        st.session_state.pop("import_msg", None)
        st.rerun()

params_store: pd.DataFrame = st.session_state["params"]   # o que se edita nos Pressupostos
params_df = params_store.copy()                            # o que entra nas contas
if dist_fixed:
    i_d = params_df.index[params_df["id"] == "dist"][0]
    params_df[m.CORNERS] = params_df[m.CORNERS].astype(float)
    for c in m.CORNERS:
        params_df.at[i_d, c] = (d_fix - d_tol if c in ("F1 máx.", "F2 máx.") else d_fix + d_tol) / 1000
params_df = pd.concat([params_df, pd.DataFrame([{
    "id": "rx_bypass", "Secção": "Ruído e fugas", "Parâmetro": "Filtro RX em bypass (1 = sim)",
    "Unidade": "—", **{c: 1.0 if rx_bypass else 0.0 for c in m.CORNERS},
    "Fonte / nota": "Escolha na barra lateral"}])], ignore_index=True)
if rx_gama:
    params_df = pd.concat([params_df, pd.DataFrame([{
        "id": "rx_in", "Secção": "Ligação", "Parâmetro": "Sinal na antena RX (gama definida)",
        "Unidade": "dBm", **{c: rx_in_max if c in ("F1 máx.", "F2 máx.") else rx_in_min for c in m.CORNERS},
        "Fonte / nota": "Escolha na barra lateral"}])], ignore_index=True)

if amp_rx_nome != "HMC8410":
    params_df[m.CORNERS] = params_df[m.CORNERS].astype(float)
    _fq = {c: float(params_df.loc[params_df["id"] == "freq", c].iloc[0]) for c in m.CORNERS}
    _vals = {c: rc.amp_rx_main_params(amp_rx_nome, _fq[c], c in ("F1 mín.", "F2 mín.")) for c in m.CORNERS}
    for pid, lbl in (("g_rx", "Amplificador RX — ganho"), ("nf_lna", "Amplificador RX — figura de ruído"),
                     ("p1db_rx", "Amplificador RX — P1dB (saída)"), ("psat_rx", "Amplificador RX — PSAT típico")):
        if not (params_df["id"] == pid).any():
            params_df = pd.concat([params_df, pd.DataFrame([{"id": pid, "Secção": "Limites", "Parâmetro": lbl,
                                                             "Unidade": "dB"}])], ignore_index=True)
        i_ = params_df.index[params_df["id"] == pid][0]
        for c in m.CORNERS:
            params_df.at[i_, c] = _vals[c][pid]
        params_df.at[i_, "Fonte / nota"] = f"{amp_rx_nome} (escolha na barra lateral): {rc.AMP_FONTE[amp_rx_nome]}"

rx_att_choice: dict[str, dict] = {}
if rx_att_env:
    i_a = params_df.index[params_df["id"] == "att_rx"][0]
    params_df[m.CORNERS] = params_df[m.CORNERS].astype(float)
    for c in m.CORNERS:
        params_df.at[i_a, c] = 0.0 if c in ("F1 máx.", "F2 máx.") else max(m.ATT_STEPS_DB)
elif rx_att_auto:
    _P0 = m.params_to_dict(params_df)
    _b0 = m.agc_bases(params_df)
    i_a = params_df.index[params_df["id"] == "att_rx"][0]
    params_df[m.CORNERS] = params_df[m.CORNERS].astype(float)
    for c in m.CORNERS:
        q = _P0[c]
        tgt = (q["det_min"] + q["det_max"]) / 2
        rx_att_choice[c] = m.agc_choose(_b0[c], c, q["det_min"], q["det_max"], q["p1db_rx"], tgt,
                                        q["snr_min"], allow_tx=False, fixed_level=q["p_set_rx"],
                                        fixed_att_tx=q["att_tx_rx"])
        params_df.at[i_a, c] = rx_att_choice[c]["att_rx"]
RX_IF = [(n, lab, amp_rx_nome if n == 13 else sh) for n, lab, sh in m.RX_INTERFACES]
P = m.params_to_dict(params_df)
for _c in m.CORNERS:
    P[_c]["amp_rx_nome"] = amp_rx_nome
    P[_c]["amp_rx"] = amp_rx_nome
res = m.compute_all(params_df)

f1 = P["F1 máx."]["freq"]
f2 = P["F2 máx."]["freq"]


def corner_label(c: str) -> str:
    return f"{P[c]['freq']:g} GHz {c.split()[1]}"


# ---------------------------------------------------------------------------
# Cabeçalho
# ---------------------------------------------------------------------------
st.title("SIRFA — Balanço de potência da cadeia RF8AUX")
st.caption(
    "TX máx.: ADF4372 a −1 dBm/saída, atenuador 0 dB · TX mín.: −4 dBm, atenuador 31,5 dB · "
    "RX: TX no ponto de operação, ligação pela equação do radar. "
    "Valores por omissão: folha docs/Balanco_Potencia_RF8AUX.xlsx, com duas diferenças — RCS mínima a "
    "−55 dBsm (fundo da ressonância, UCR 2016 Fig. 5; a folha usa −45) e parâmetros de ruído e fugas "
    "acrescentados (ver Pressupostos)."
)
if rx_gama:
    st.info(f"Sinal na antena RX definido diretamente: {rx_in_max:+g} dBm (caso máx.) a {rx_in_min:+g} dBm "
            "(caso mín.), com o TX no ponto de operação dos pressupostos. A distância e a RCS só entram no "
            "separador «Ligação pelo ar». Para calcular pelo radar, muda a origem na barra lateral.")
elif dist_fixed:
    st.info(f"Distância fixa: {d_fix:g} ± {d_tol:g} mm (caso máx. a {d_fix - d_tol:g} mm, caso mín. a "
            f"{d_fix + d_tol:g} mm). Para usar as distâncias dos pressupostos, muda o modo na barra lateral.")

chk = m.checks(res, P)
summ = m.summary(res, P)
n_bad = int((chk["Estado"] != "OK").sum())

c = st.columns(4)
c[0].metric(f"Potência na antena TX ({f1:g} GHz)",
            f"{res['F1 mín.'].interfaces[9]:+.1f} a {res['F1 máx.'].interfaces[9]:+.1f} dBm")
c[1].metric(f"Potência na antena TX ({f2:g} GHz)",
            f"{res['F2 mín.'].interfaces[9]:+.1f} a {res['F2 máx.'].interfaces[9]:+.1f} dBm")
c[2].metric("Excesso de gama no detetor",
            " / ".join(f"{v:+.1f}" for v in summ["Excesso a absorver (dB)"]) + " dB",
            help=f"{f1:g} GHz / {f2:g} GHz — gama exigida menos a gama do AD8318")
c[3].metric("Verificações fora do limite", f"{n_bad} de {len(chk)}")

tab_graf, tab_freq, tab_rxagc, tab_rxc, tab_tx, tab_orc, tab_ver, tab_ar, tab_par = st.tabs(
    ["Gráfico", "Resposta TX (4–8 GHz)", "Resposta RX (AGC)", "Cadeia RX (ruído)", "Ajuste TX → RX", "Balanço", "Verificações", "Ligação pelo ar",
     "Pressupostos"]
)


# ---------------------------------------------------------------------------
# Gráfico 2×2
# ---------------------------------------------------------------------------
def add_chain(fig, row, col, interfaces, cmax, cmin, color, fill, rx: bool,
              res_=None, att0=None, legend_cell=(1, 1)):
    env = rx_att_env and res_ is None          # envolvente só no gráfico principal
    res_ = res if res_ is None else res_
    att0 = rx_att0 if att0 is None else att0
    ns = [n for n, _, _ in interfaces]
    names = [b for _, _, b in interfaces]
    x = [f"{n}<br>{b}" for n, b in zip(ns, names)]

    def vals(cr):
        out = [res_[cr].interfaces[n] for n in ns]
        if rx and att0:
            out[ns.index(18)] = res_[cr].p18_att0
            out[ns.index(19)] = res_[cr].p19_att0
        return out

    vmax, vmin = vals(cmax), vals(cmin)
    mode = "lines+markers+text" if show_labels else "lines+markers"
    fig.add_trace(go.Scatter(x=x, y=vmin, mode=mode, line=dict(color=color, dash="dash", width=2),
                             marker=dict(size=6), name="mínimo", legendgroup="min",
                             showlegend=(row, col) == legend_cell,
                             text=[f"{v:+.1f}" for v in vmin], textposition="bottom center",
                             textfont=dict(size=10, color=color),
                             hovertemplate="%{x}<br>mín.: %{y:.2f} dBm<extra></extra>"),
                  row=row, col=col)
    fig.add_trace(go.Scatter(x=x, y=vmax, mode=mode, line=dict(color=color, width=3),
                             marker=dict(size=8), fill="tonexty", fillcolor=fill,
                             name="máximo", legendgroup="max", showlegend=(row, col) == legend_cell,
                             text=[f"{v:+.1f}" for v in vmax], textposition="top center",
                             textfont=dict(size=10, color=color),
                             hovertemplate="%{x}<br>máx.: %{y:.2f} dBm<extra></extra>"),
                  row=row, col=col)

    # Limites do amplificador (HMC8410 no TX; o escolhido no RX)
    q = P[cmax]
    amp_n = 4 if not rx else 13
    amp_x = x[ns.index(amp_n)]
    k_p1, k_ps = ("p1db_rx", "psat_rx") if rx else ("p1db", "psat")
    lims = [(q[k_p1], f"P1dB {'mín. ' if not rx or amp_rx_nome == 'HMC8410' else 'típ. '}{q[k_p1]:g}", "dot")]
    if not math.isnan(q[k_ps]):
        lims.append((q[k_ps], f"PSAT ≈ {q[k_ps]:g}", "dot"))
    for yv, lab, dash in lims:
        fig.add_trace(go.Scatter(x=[x[max(ns.index(amp_n) - 1, 0)], amp_x], y=[yv, yv], mode="lines+text",
                                 line=dict(color="#555", dash=dash, width=2), text=[lab, ""],
                                 textposition="top left", textfont=dict(size=9, color="#555"),
                                 showlegend=False, hoverinfo="skip"), row=row, col=col)
    # Pontos fora do limite a vermelho
    for v, n in zip(vmax + vmin, ns + ns):
        bad = (n == amp_n and v > q[k_p1])
        if rx and n == 19:
            # Na envolvente os extremos do detetor não são pontos de operação (o AGC escolhe a
            # atenuação dentro da excursão), por isso não se assinalam.
            bad = (v > q["det_max"] or v < q["det_min"]) and not env
        if bad:
            fig.add_trace(go.Scatter(x=[x[ns.index(n)]], y=[v], mode="markers",
                                     marker=dict(size=16, color="rgba(0,0,0,0)",
                                                 line=dict(color="#d00", width=2.5)),
                                     showlegend=False, hoverinfo="skip"), row=row, col=col)
    if rx:
        # Ruído e fuga pelo switch no detetor (caso mín.), sobre o último troço
        rmin_ = res_[cmin]
        nz = rmin_.noise_det_att0 if att0 else rmin_.noise_det
        xs = x[-2:]
        for yv, nm_, dash_, colr, grp in ((nz, "ruído no detetor (caso mín.)", "dot", "#777", "nz"),
                                          (rmin_.leak_sw_det, "fuga pelo switch RX/TX (caso mín.)",
                                           "dashdot", "#e67e22", "lk")):
            fig.add_trace(go.Scatter(x=xs, y=[yv, yv], mode="lines+text",
                                     line=dict(color=colr, dash=dash_, width=2),
                                     text=["", f"{yv:+.1f}"], textposition="bottom right",
                                     textfont=dict(size=9, color=colr),
                                     name=nm_, legendgroup=grp, showlegend=(row, col) == (2, 1),
                                     hovertemplate=nm_ + ": %{y:.1f} dBm<extra></extra>"),
                          row=row, col=col)
        fig.add_hrect(y0=q["det_min"], y1=q["det_max"], fillcolor=DET_FILL, line_width=0, layer="below",
                      annotation_text=f"gama AD8318 {q['det_min']:g} a {q['det_max']:+g}",
                      annotation_position="bottom right", annotation_font_size=10,
                      row=row, col=col)


def build_figure() -> go.Figure:
    if rx_att0:
        att_txt = ("atenuador RX a 0 dB",) * 2
    elif rx_att_env:
        att_txt = ("envolvente: máx. com atenuador a 0 dB · mín. com 31,5 dB",) * 2
    elif rx_att_auto:
        att_txt = tuple(f"AGC RX: máx. {P[a]['att_rx']:g} dB · mín. {P[b]['att_rx']:g} dB"
                        for a, b in (("F1 máx.", "F1 mín."), ("F2 máx.", "F2 mín.")))
    else:
        att_txt = tuple(f"atenuador RX programado: máx. {P[a]['att_rx']:g} dB · mín. {P[b]['att_rx']:g} dB"
                        for a, b in (("F1 máx.", "F1 mín."), ("F2 máx.", "F2 mín.")))
    fig = make_subplots(
        rows=2, cols=2, vertical_spacing=0.14, horizontal_spacing=0.06,
        subplot_titles=(f"TX a {f1:g} GHz", f"TX a {f2:g} GHz",
                        f"RX a {f1:g} GHz ({att_txt[0]})", f"RX a {f2:g} GHz ({att_txt[1]})"),
    )
    add_chain(fig, 1, 1, m.TX_INTERFACES, "F1 máx.", "F1 mín.", COLOR_F1, FILL_F1, False)
    add_chain(fig, 1, 2, m.TX_INTERFACES, "F2 máx.", "F2 mín.", COLOR_F2, FILL_F2, False)
    add_chain(fig, 2, 1, RX_IF, "F1 máx.", "F1 mín.", COLOR_F1, FILL_F1, True)
    add_chain(fig, 2, 2, RX_IF, "F2 máx.", "F2 mín.", COLOR_F2, FILL_F2, True)
    fig.update_yaxes(title_text="Potência (dBm)", gridcolor="#e5e5e5", zeroline=True,
                     zerolinecolor="#bbb")
    fig.update_xaxes(tickfont=dict(size=10), showgrid=True, gridcolor="#f0f0f0")
    fig.update_layout(height=900, plot_bgcolor="white", margin=dict(l=50, r=20, t=60, b=40),
                      legend=dict(orientation="h", y=-0.06, x=0.5, xanchor="center"),
                      hovermode="closest")
    return fig


with tab_graf:
    fig = build_figure()
    st.plotly_chart(fig, width="stretch")
    st.caption("Círculo vermelho = saída do HMC8410 acima do P1dB mínimo, ou sinal à entrada do detetor "
               "fora da gama do AD8318. Linhas cinzenta e laranja junto ao detetor = ruído e fuga da "
               "amostra TX pelo switch RX/TX, no caso mín. Passa o rato pelos pontos para ver o valor exato; o ícone "
               "de câmara no canto do gráfico guarda-o em PNG.")


# ---------------------------------------------------------------------------
# Resposta TX em frequência (4–8 GHz, 10 MHz) — dados dos datasheets
# ---------------------------------------------------------------------------
with tab_freq:
    st.subheader("Resposta em frequência da cadeia TX (4–8 GHz, passos de 10 MHz)")
    st.write("Da saída do ADF4372 à saída do acoplador direcional, com as curvas de cada componente "
             "tiradas dos datasheets e parâmetros S da pasta Componentes. Bias-tees a 0 dB.")
    fq_agc = st.toggle("Controlo automático (AGC) — potência de saída constante", value=False, key="fq_agc",
                       help="Em cada frequência o firmware escolhe o nível do ADF4372 e o código do "
                            "HMC425A que deixam a saída do acoplador mais perto do alvo.")
    fc = st.columns([1, 2, 2])
    fq_lvl = fc[0].radio("Nível ADF4372 (por saída)", txf.ADF_LEVELS, index=1, key="fq_lvl",
                         format_func=lambda v: f"{v:+g} dBm", disabled=fq_agc)
    fq_att = fc[1].select_slider("Atenuação TX — HMC425A (dB)", options=txf.ATT_STATES, value=0.0,
                                 key="fq_att", disabled=fq_agc)
    fq_path = fc[2].radio("Caminho entre os switches TX",
                          ["Filtros (HFCN-3800+ + LFCW-8700+)", "Bypass", "Comparar os dois"],
                          index=2, key="fq_path")
    oc = st.columns(4)
    show_band = oc[0].checkbox("Banda mín./máx. (especificações)", value=True, key="fq_band")
    show_mm = oc[1].checkbox("Incerteza por desadaptação", value=False, key="fq_mm",
                             help="Pior caso entre andares adjacentes, a partir dos return loss "
                                  "conhecidos (o par ADF4372–balun fica de fora por falta de dados).")
    show_cpl = oc[2].checkbox("Porto acoplado", value=True, key="fq_cpl")
    adf_smooth = oc[3].checkbox("ADF4372 suavizado (250 MHz)", value=True, key="fq_smooth",
                                help="A Fig. 13 tem uma ondulação de ~±0,7 dB que pode ser resíduo da "
                                     "medição (cabo/placa). Desligado = curva tal como digitalizada.")

    paths = {"Filtros (HFCN-3800+ + LFCW-8700+)": ["filtros"], "Bypass": ["bypass"],
             "Comparar os dois": ["filtros", "bypass"]}[fq_path]
    PATH_NAME = {"filtros": "filtros", "bypass": "bypass"}
    PATH_COLOR = {"filtros": "#1f4e9c", "bypass": "#c0392b"}
    PATH_FILL = {"filtros": "rgba(31,78,156,0.13)", "bypass": "rgba(192,57,43,0.13)"}
    fx = txf.F
    LIM = txf.global_limits()
    if fq_agc:
        flat_max = min(txf.agc_max_flat(p, adf_smooth) for p in paths)
        ac = st.columns([2, 2, 2])
        fq_target = ac[0].slider("Alvo na saída do acoplador (dBm)", float(np.floor(LIM["P8"][0])),
                                 float(np.ceil(LIM["P8"][1])), float(np.floor(flat_max * 2) / 2), 0.5,
                                 key="fq_target",
                                 help=f"Maior alvo plano alcançável em toda a banda (típico, caminhos "
                                      f"mostrados): {flat_max:+.1f} dBm.")
        fq_mode = ac[1].radio("Modo", ["Malha fechada (mede o porto acoplado)",
                                       "Tabela fixa (calibrada no típico)"], key="fq_mode",
                              help="Malha fechada: corrige com a medida do próprio exemplar. Tabela fixa: "
                                   "códigos calculados uma vez com a resposta típica e aplicados a qualquer "
                                   "exemplar — a banda mín./máx. mostra o erro que sobra.")
        fq_p4lim = ac[2].checkbox(f"Limitar a saída do HMC8410 a {txf.SPEC['amp_p1db_min']:g} dBm "
                                  f"(P1dB mín.)", value=True, key="fq_p4lim")
        mode_k = "fechada" if fq_mode.startswith("Malha") else "tabela"
        res_f = {p: {k: txf.agc_level(fq_target, p, k, mode_k,
                                      txf.SPEC["amp_p1db_min"] if fq_p4lim else None, adf_smooth)
                     for k in ("tip", "max", "min")} for p in paths}
        st.caption(f"Alvo plano máximo alcançável (típico): {flat_max:+.1f} dBm. Acima disso, nas "
                   "frequências onde a cadeia não chega, o AGC fica no máximo (nível −1 dBm, 0 dB).")
    else:
        res_f = {p: {k: txf.compute(fq_lvl, fq_att, p, k, adf_smooth) for k in ("tip", "max", "min")}
                 for p in paths}

    # Indicadores
    for p in paths:
        d, dmin, dmax = res_f[p]["tip"], res_f[p]["min"], res_f[p]["max"]
        margin = (d["amp_op1db"] - d["P4"]).min()
        i_m = int((d["amp_op1db"] - d["P4"]).idxmin())
        st.markdown(f"**Caminho: {PATH_NAME[p]}**")
        mc = st.columns(4)
        mc[0].metric("Saída do acoplador, típ. (dBm)", f"{d.P8.min():+.1f} a {d.P8.max():+.1f}")
        mc[1].metric("Variação na banda, típ. (dB p-p)", f"{d.P8.max() - d.P8.min():.1f}")
        mc[2].metric("Saída, banda mín./máx. (dBm)", f"{dmin.P8.min():+.1f} a {dmax.P8.max():+.1f}")
        if fq_agc:
            mc[3].metric("Erro máx. ao alvo: típ. / mín. / máx. (dB)",
                         f"{abs(d.erro_alvo).max():.1f} / {abs(dmin.erro_alvo).max():.1f} / "
                         f"{abs(dmax.erro_alvo).max():.1f}")
        else:
            mc[3].metric("Margem ao P1dB típ. do HMC8410 (dB)", f"{margin:+.1f}",
                         f"a {fx[i_m]:.2f} GHz" if margin >= 0 else f"comprime a {fx[i_m]:.2f} GHz",
                         delta_color="off" if margin >= 0 else "inverse")

    # Gráfico principal: saída + porto acoplado
    rows_ = 2 if show_cpl else 1
    fig_f = make_subplots(rows=rows_, cols=1, shared_xaxes=True, vertical_spacing=0.08,
                          row_heights=[0.62, 0.38] if show_cpl else [1.0],
                          subplot_titles=("Saída do acoplador (linha principal), interface 8",
                                          "Porto acoplado (amostra para o detetor)")[:rows_])
    for p in paths:
        d, dmin, dmax = res_f[p]["tip"], res_f[p]["min"], res_f[p]["max"]
        col_, fill_ = PATH_COLOR[p], PATH_FILL[p]
        for r_, key in ((1, "P8"), (2, "P_acoplado")):
            if r_ > rows_:
                continue
            if show_band:
                fig_f.add_trace(go.Scatter(x=fx, y=dmax[key], mode="lines", line=dict(width=0),
                                           showlegend=False, hoverinfo="skip"), row=r_, col=1)
                fig_f.add_trace(go.Scatter(x=fx, y=dmin[key], mode="lines", line=dict(width=0),
                                           fill="tonexty", fillcolor=fill_,
                                           name=f"{PATH_NAME[p]}: banda mín./máx.",
                                           legendgroup=f"b{p}", showlegend=r_ == 1,
                                           customdata=dmax[key],
                                           hovertemplate=f"{PATH_NAME[p]} mín. %{{y:.2f}} / máx. "
                                                         "%{customdata:.2f} dBm<extra></extra>"),
                                row=r_, col=1)
            fig_f.add_trace(go.Scatter(x=fx, y=d[key], mode="lines", line=dict(color=col_, width=2.5),
                                       name=f"{PATH_NAME[p]}: típico", legendgroup=f"t{p}",
                                       showlegend=r_ == 1,
                                       hovertemplate=f"{PATH_NAME[p]} típ.: %{{y:.2f}} dBm<extra></extra>"),
                            row=r_, col=1)
            if show_mm and r_ == 1:
                up, dn = txf.mismatch_bound(p)
                for yv, nm_ in ((d[key] + up, "+"), (d[key] + dn, "−")):
                    fig_f.add_trace(go.Scatter(x=fx, y=yv, mode="lines",
                                               line=dict(color=col_, width=1, dash="dot"),
                                               name=f"{PATH_NAME[p]}: desadaptação (pior caso)",
                                               legendgroup=f"m{p}", showlegend=nm_ == "+",
                                               hovertemplate=f"desadaptação {nm_}: %{{y:.2f}} dBm"
                                                             "<extra></extra>"), row=1, col=1)
    if "filtros" in paths:
        ext = fx[txf.hpf_extrapolated()]
        if len(ext):
            fig_f.add_vrect(x0=ext[0], x1=ext[-1], fillcolor="rgba(120,120,120,0.10)", line_width=0,
                            layer="below", annotation_text="HFCN-3800+ sem dados típicos (> 6,4 GHz)",
                            annotation_position="top left", annotation_font_size=10, row=1, col=1)
    fig_f.update_xaxes(title_text="Frequência (GHz)", row=rows_, col=1, dtick=0.5, gridcolor="#eee",
                       hoverformat=".2f", showspikes=True, spikemode="across", spikethickness=1,
                       spikecolor="#999", spikedash="dot")
    fig_f.update_xaxes(gridcolor="#eee", dtick=0.5, showticklabels=True)
    fig_f.update_yaxes(title_text="dBm", gridcolor="#eee")
    # Eixos estáticos: todo o intervalo possível (níveis, atenuação, caminhos, casos mín./máx.)
    yr = lambda lo, hi: [5 * np.floor((lo - 2) / 5), 5 * np.ceil((hi + 2) / 5)]
    fig_f.update_yaxes(range=yr(*LIM["P8"]), row=1, col=1)
    if show_cpl:
        fig_f.update_yaxes(range=yr(*LIM["P_acoplado"]), row=2, col=1)
    if fq_agc:
        fig_f.add_hline(y=fq_target, line=dict(color="#2e8b57", dash="dash", width=1.5),
                        annotation_text=f"alvo {fq_target:+g} dBm", annotation_position="top left",
                        row=1, col=1)
    fig_f.update_layout(height=760 if show_cpl else 520, plot_bgcolor="white", hovermode="x unified",
                        margin=dict(l=50, r=20, t=50, b=40),
                        legend=dict(orientation="h", y=-0.12, x=0.5, xanchor="center"))
    st.plotly_chart(fig_f, width="stretch")
    st.caption("Banda mín./máx.: cada componente no limite da especificação do datasheet (ADF4372 ±1 dB, "
               "precisão do HMC425A ±(0,5 + 5 %), perdas máximas, ganho mínimo do HMC8410, acoplamento "
               "20–22 dB). Típico: curvas dos datasheets e parâmetros S. A desadaptação não entra no típico.")

    # Sinais de controlo do AGC em função da frequência
    if fq_agc:
        st.markdown("**Sinais de controlo calculados pelo AGC**")
        fig_k2 = make_subplots(specs=[[{"secondary_y": True}]])
        for p in paths:
            col_ = PATH_COLOR[p]
            for k, dash, nm in (("tip", None, "típico"), ("min", "dot", "caso mín."), ("max", "dash", "caso máx.")):
                if k != "tip" and (mode_k == "tabela" or not show_band):
                    continue          # na tabela fixa os códigos são os do típico
                dd = res_f[p][k]
                cust = np.stack([dd["codigo"].map(lambda v: format(int(v), "06b")), dd["nivel"]], axis=-1)
                fig_k2.add_trace(go.Scatter(
                    x=fx, y=dd["att"], mode="lines", line=dict(color=col_, width=2 if k == "tip" else 1.3,
                                                               dash=dash, shape="hv"),
                    name=f"{PATH_NAME[p]}: atenuação ({nm})", customdata=cust,
                    hovertemplate=f"{PATH_NAME[p]} {nm}: %{{y:.1f}} dB · código %{{customdata[0]}} · "
                                  "ADF %{customdata[1]} dBm<extra></extra>"), secondary_y=False)
            dd = res_f[p]["tip"]
            fig_k2.add_trace(go.Scatter(x=fx, y=dd["nivel"], mode="lines",
                                        line=dict(color=col_, width=1, shape="hv"), opacity=0.5,
                                        name=f"{PATH_NAME[p]}: nível ADF4372 (típico)",
                                        hovertemplate="ADF %{y:+g} dBm<extra></extra>"), secondary_y=True)
        fig_k2.update_yaxes(title_text="Atenuação HMC425A (dB)", range=[-1, 32.5], dtick=4,
                            gridcolor="#eee", secondary_y=False)
        fig_k2.update_yaxes(title_text="Nível ADF4372 (dBm)", range=[-4.5, -0.5], tickvals=[-4, -1],
                            showgrid=False, secondary_y=True)
        fig_k2.update_xaxes(title_text="Frequência (GHz)", dtick=0.5, gridcolor="#eee", hoverformat=".2f")
        fig_k2.update_layout(height=400, plot_bgcolor="white", hovermode="x unified",
                             margin=dict(l=50, r=50, t=20, b=40),
                             legend=dict(orientation="h", y=-0.25, x=0.5, xanchor="center"))
        st.plotly_chart(fig_k2, width="stretch")
        st.caption("Código = atenuação / 0,5 dB (6 bits). Na tabela fixa os códigos são os do típico para "
                   "qualquer exemplar; em malha fechada cada exemplar tem os seus (linhas pontilhada e "
                   "tracejada). O passo de 0,5 dB limita a planura a cerca de ±0,25 dB.")

    # Saída do HMC8410 vs limites
    st.markdown("**Saída do HMC8410 (interface 4) face aos limites de compressão**")
    fig_a = go.Figure()
    for p in paths[:1]:
        d, dmax = res_f[p]["tip"], res_f[p]["max"]
        fig_a.add_trace(go.Scatter(x=fx, y=d["P4"], mode="lines", line=dict(color="#1f4e9c", width=2.5),
                                   name="saída típica", hovertemplate="típ.: %{y:.2f} dBm<extra></extra>"))
        if show_band:
            fig_a.add_trace(go.Scatter(x=fx, y=dmax["P4"], mode="lines",
                                       line=dict(color="#1f4e9c", width=1.5, dash="dash"),
                                       name="saída no caso máx.",
                                       hovertemplate="máx.: %{y:.2f} dBm<extra></extra>"))
        fig_a.add_trace(go.Scatter(x=fx, y=d["amp_op1db"], mode="lines", line=dict(color="#e67e22", width=2),
                                   name="OP1dB típico (CSV do fabricante)",
                                   hovertemplate="OP1dB típ.: %{y:.1f} dBm<extra></extra>"))
    fig_a.add_hline(y=txf.SPEC["amp_p1db_min"], line=dict(color="#c0392b", dash="dot"),
                    annotation_text=f"P1dB mín. {txf.SPEC['amp_p1db_min']:g} dBm (3–8 GHz)")
    fig_a.add_hline(y=txf.SPEC["amp_psat"], line=dict(color="#777", dash="dot"),
                    annotation_text=f"PSAT típ. {txf.SPEC['amp_psat']:g} dBm")
    fig_a.update_xaxes(title_text="Frequência (GHz)", dtick=0.5, gridcolor="#eee", hoverformat=".2f")
    fig_a.update_yaxes(title_text="dBm", gridcolor="#eee",
                       range=[5 * np.floor((LIM["P4"][0] - 2) / 5),
                              5 * np.ceil((max(LIM["P4"][1], txf.SPEC["amp_psat"]) + 2) / 5)])
    fig_a.update_layout(height=380, plot_bgcolor="white", hovermode="x unified",
                        margin=dict(l=50, r=20, t=20, b=40),
                        legend=dict(orientation="h", y=-0.25, x=0.5, xanchor="center"))
    st.plotly_chart(fig_a, width="stretch")
    st.caption("O modelo é linear: acima do P1dB a saída real fica abaixo da curva calculada (o HMC8410 "
               "comprime), por isso valores acima da linha laranja indicam compressão, não o nível real.")

    # Mapa por interface
    p0 = paths[0]
    st.markdown(f"**Potência em cada interface (caminho: {PATH_NAME[p0]}, típico)**")
    d0 = res_f[p0]["tip"]
    z = np.vstack([d0[f"P{n}"].values for n, _, _ in txf.INTERFACES])
    ylab = [f"{n} · {lab}" for n, _, lab in txf.INTERFACES]
    fig_h = go.Figure(go.Heatmap(x=fx, y=ylab, z=z, colorscale="Viridis",
                                 zmin=LIM["P1_8"][0], zmax=LIM["P1_8"][1],
                                 colorbar=dict(title="dBm"),
                                 hovertemplate="%{y}<br>%{x:.2f} GHz: %{z:.2f} dBm<extra></extra>"))
    fig_h.update_yaxes(autorange="reversed")
    fig_h.update_xaxes(title_text="Frequência (GHz)", dtick=0.5)
    fig_h.update_layout(height=380, margin=dict(l=50, r=20, t=20, b=40))
    st.plotly_chart(fig_h, width="stretch")

    # Tabela em frequências chave
    st.markdown("**Valores típicos em frequências de referência (dBm)**")
    sel = [4.0, 4.5, 5.0, 5.5, 6.0, 6.5, 7.0, 7.5, 8.0]
    rows_t = []
    for n, desc, _ in txf.INTERFACES:
        row = {"Nº": str(n), "Interface": desc}
        for p in paths:
            dd = res_f[p]["tip"].set_index("f_GHz")
            for fsel in sel:
                row[f"{fsel:.1f} GHz" + (f" ({PATH_NAME[p]})" if len(paths) > 1 else "")] = dd.loc[fsel, f"P{n}"]
        rows_t.append(row)
    row = {"Nº": "", "Interface": "Porto acoplado"}
    for p in paths:
        dd = res_f[p]["tip"].set_index("f_GHz")
        for fsel in sel:
            row[f"{fsel:.1f} GHz" + (f" ({PATH_NAME[p]})" if len(paths) > 1 else "")] = dd.loc[fsel, "P_acoplado"]
    rows_t.append(row)
    tab_t = pd.DataFrame(rows_t)
    st.dataframe(tab_t.style.format(precision=2), width="stretch", hide_index=True)

    # Exportação
    exp = []
    for p in paths:
        for k in ("tip", "min", "max"):
            dd = res_f[p][k].copy()
            dd.insert(0, "caso", k); dd.insert(0, "caminho", PATH_NAME[p])
            exp.append(dd)
    exp_df = pd.concat(exp, ignore_index=True)
    st.download_button("Exportar a resposta completa (CSV, 401 pontos por caso)",
                       exp_df.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
                       f"SIRFA_resposta_TX_{fq_lvl:+g}dBm_att{fq_att:g}dB.csv", "text/csv")

    with st.expander("Fontes dos dados de cada componente"):
        st.dataframe(pd.DataFrame(txf.FONTES, columns=["Componente", "Fonte", "Como foi usado", "Tipo"]),
                     width="stretch", hide_index=True)
        st.caption("A extração (digitalização dos gráficos e leitura das tabelas e ficheiros S) está em "
                   "dados_tx/gerar_curvas.py e dados_tx/digitalizar.py.")


# ---------------------------------------------------------------------------
# Cadeia RX configurável — NF (Friis) e P1dB em cascata
# ---------------------------------------------------------------------------
with tab_rxagc:
    rxagc.render(P, res, m.CORNERS)

with tab_rxc:
    rxui.render(P, res, m.CORNERS, corner_label)


# ---------------------------------------------------------------------------
# Ajuste TX → RX — ponto de operação do TX ajustável
# ---------------------------------------------------------------------------
def tx_overrides(level: float, att_tx: float, att_rx: float, pad: float) -> dict:
    return {
        "p_set_rx": level,
        "att_tx_rx": att_tx,
        "att_rx": att_rx,
        "prot_rx": {c: P[c]["prot_rx"] - pad for c in m.CORNERS},
    }


def window_text(ok: list[tuple[float, float]]) -> str:
    """Agrupa pontos (nível, atenuação) admissíveis em intervalos por nível."""
    if not ok:
        return "nenhum ajuste de TX serve"
    parts = []
    for lvl in m.ADF_LEVELS_DBM:
        atts = sorted(a for l, a in ok if l == lvl)
        if not atts:
            continue
        runs, start, prev = [], atts[0], atts[0]
        for a in atts[1:]:
            if a - prev > 0.5 + 1e-9:
                runs.append((start, prev)); start = a
            prev = a
        runs.append((start, prev))
        parts.append(f"{lvl:+g} dBm: " + ", ".join(
            f"{a:g} dB" if a == b else f"{a:g}–{b:g} dB" for a, b in runs))
    return " · ".join(parts)


with tab_tx:
    st.subheader("Ponto de operação do TX e efeito na receção")
    st.write(
        "Ajusta a potência de TX dentro dos limites do hardware e vê o que chega ao "
        "amplificador RX e ao detetor, nos casos máx. e mín. de cada frequência. "
        "Os restantes pressupostos (componentes, antenas, RCS, distância) vêm do separador "
        "«Pressupostos»."
    )
    auto = st.toggle("Controlo automático (AGC)", value=False,
                     help="Simula o firmware a ajustar os atenuadores (e, se permitido, o TX) a partir "
                          "da leitura do detetor: cada caso recebe o seu próprio ajuste.")
    if auto:
        ac = st.columns([2, 3])
        agc_tx = ac[0].checkbox("O AGC também ajusta o TX (nível e atenuação)", value=True,
                                help="Desligado: o TX fica no valor manual e o AGC só mexe na atenuação RX.")
        agc_target = ac[1].slider("Alvo na gama do AD8318 (%)", 0, 100, 50, 5,
                                  help="Posição pretendida para a entrada do detetor: 0 % = entrada "
                                       "mínima, 100 % = entrada máxima. 50 % = meio da gama.")
        st.caption("Prioridades do AGC, por ordem: 1) total no detetor (sinal ⊕ ruído ⊕ fuga pelo switch) "
                   "dentro da gama; 2) HMC8410 RX abaixo do P1dB mínimo; 3) SNR e sinal − fuga acima do "
                   "mínimo; 4) total no detetor o mais perto possível do alvo; 5) em empate, a maior "
                   "potência de TX. O atenuador RX reduz o sinal e o ruído, mas não a fuga pelo switch, "
                   "que está depois dele. O pad de entrada é hardware fixo e continua manual.")
    else:
        agc_tx, agc_target = True, 50
    lock_tx = auto and agc_tx
    cc = st.columns([1, 2, 2, 2])
    lvl = cc[0].radio("Nível ADF4372 (por saída)", m.ADF_LEVELS_DBM, index=1,
                      format_func=lambda v: f"{v:+g} dBm", disabled=lock_tx,
                      help="RF8AUX sem indutor shunt: só −4 e −1 dBm (+2/+5 dBm não disponíveis).")
    att_tx_sel = cc[1].select_slider("Atenuação TX — HMC425A (dB)", options=m.ATT_STEPS_DB, value=0.0,
                                     disabled=lock_tx, help="0 a 31,5 dB em passos de 0,5 dB. Nos casos mín. soma-se "
                                          "o erro de precisão (0,5 + 5 % do estado).")
    att_rx_sel = cc[2].select_slider("Atenuação RX — HMC425A (dB)", options=m.ATT_STEPS_DB, value=0.0,
                                     disabled=auto)
    pad_sel = cc[3].slider("Pad de entrada RX (dB)", 0.0, 20.0, 0.0, 0.5,
                           help="Proteção de entrada em estudo (pad de 10–20 dB). Soma-se ao valor "
                                "da linha «Proteção de entrada RX» dos pressupostos.")

    if auto:
        bases = m.agc_bases(params_df, pad_sel)
        choice = {}
        for c in m.CORNERS:
            q = P[c]
            tgt = q["det_min"] + agc_target / 100 * (q["det_max"] - q["det_min"])
            choice[c] = m.agc_choose(bases[c], c, q["det_min"], q["det_max"], q["p1db_rx"], tgt,
                                     q["snr_min"], allow_tx=agc_tx, fixed_level=lvl,
                                     fixed_att_tx=att_tx_sel)
        ov = {
            "p_set_rx": {c: choice[c]["nivel"] for c in m.CORNERS},
            "att_tx_rx": {c: choice[c]["att_tx"] for c in m.CORNERS},
            "att_rx": {c: choice[c]["att_rx"] for c in m.CORNERS},
            "prot_rx": {c: P[c]["prot_rx"] - pad_sel for c in m.CORNERS},
        }
        res_tx = m.compute_all(params_df, ov)

        st.markdown("**Ajuste escolhido pelo AGC em cada caso**")
        agc_df = pd.DataFrame([{
            "Caso": corner_label(c),
            "Estado": choice[c]["estado"],
            "Nível ADF4372 (dBm)": choice[c]["nivel"],
            "Atenuação TX (dB)": choice[c]["att_tx"],
            "Atenuação RX (dB)": choice[c]["att_rx"],
            "Código TX / RX (6 bits)": f"{format(int(round(choice[c]['att_tx'] / 0.5)), '06b')} / "
                                       f"{format(int(round(choice[c]['att_rx'] / 0.5)), '06b')}",
            "Potência na antena TX (dBm)": res_tx[c].p_tx_rx_scenario,
            f"Saída {amp_rx_nome} RX (dBm)": res_tx[c].interfaces[13],
            "Entrada do detetor, total (dBm)": res_tx[c].total_det,
            "SNR (dB)": res_tx[c].snr,
            "Sinal − fuga switch (dB)": res_tx[c].sig_to_leak,
            "Gama AD8318 (dBm)": f"{P[c]['det_min']:g} a {P[c]['det_max']:+g}",
        } for c in m.CORNERS])
        st.dataframe(
            agc_df.style.format(precision=1).map(
                lambda v: "" if v == "OK" else "background-color:#f8d0d0;color:#900;font-weight:600",
                subset=["Estado"]),
            width="stretch", hide_index=True)
    else:
        res_tx = m.compute_all(params_df, tx_overrides(lvl, att_tx_sel, att_rx_sel, pad_sel))

    # Métricas por frequência (intervalos ordenados: com AGC o caso «mín.» pode ter mais TX)
    def span(a: float, b: float) -> str:
        lo, hi = sorted((a, b))
        return f"{lo:+.1f} a {hi:+.1f}"

    for (cmax, cmin) in (("F1 máx.", "F1 mín."), ("F2 máx.", "F2 mín.")):
        q = P[cmax]
        rmax, rmin = res_tx[cmax], res_tx[cmin]
        sat = any(res_tx[c].total_det > P[c]["det_max"] for c in (cmax, cmin))
        low = any(res_tx[c].total_det < P[c]["det_min"] for c in (cmax, cmin))
        det_state = ("saturação e sinal abaixo da gama" if sat and low else
                     "saturação" if sat else "abaixo da gama" if low else "dentro da gama")
        amp_hi = max(rmax.interfaces[13], rmin.interfaces[13])
        amp_state = ("acima do PSAT" if not math.isnan(q["psat_rx"]) and amp_hi > q["psat_rx"] else
                     "acima do P1dB" if amp_hi > q["p1db_rx"] else "OK")
        st.markdown(f"**{q['freq']:g} GHz**")
        mc = st.columns(5)
        mc[0].metric("Antena TX (dBm)", span(rmin.p_tx_rx_scenario, rmax.p_tx_rx_scenario))
        mc[1].metric("Antena RX, 10 (dBm)", span(rmin.interfaces[10], rmax.interfaces[10]))
        mc[2].metric(f"{amp_rx_nome} RX, 13 (dBm)", span(rmin.interfaces[13], rmax.interfaces[13]),
                     None if amp_state == "OK" else amp_state, delta_color="inverse")
        mc[3].metric("Detetor, total (dBm)", span(rmin.total_det, rmax.total_det),
                     None if det_state == "dentro da gama" else det_state, delta_color="inverse",
                     help="Sinal ⊕ ruído ⊕ fuga da amostra TX pelo switch RX/TX.")
        worst = min(rmin.snr, rmax.snr, rmin.sig_to_leak, rmax.sig_to_leak)
        mc[4].metric("Pior SNR / sinal−fuga (dB)", f"{min(rmin.snr, rmax.snr):+.1f} / "
                     f"{min(rmin.sig_to_leak, rmax.sig_to_leak):+.1f}",
                     None if worst >= q["snr_min"] else f"abaixo de {q['snr_min']:g} dB",
                     delta_color="inverse")

    if not auto:
        # Varrimento de todos os ajustes de TX possíveis
        sweep = {}   # (nível, att) → res
        for l_ in m.ADF_LEVELS_DBM:
            for a_ in m.ATT_STEPS_DB:
                sweep[(l_, a_)] = m.compute_all(params_df, tx_overrides(l_, a_, att_rx_sel, pad_sel))

        def ok_points(cmax, cmin, need_amp: bool, need_q: bool = False):
            out = []
            for key, r in sweep.items():
                good = (r[cmax].total_det <= P[cmax]["det_max"]
                        and r[cmin].total_det >= P[cmin]["det_min"])
                if need_amp:
                    good = good and r[cmax].interfaces[13] <= P[cmax]["p1db_rx"]
                if need_q:
                    good = good and all(min(r[c].snr, r[c].sig_to_leak) >= P[c]["snr_min"]
                                        for c in (cmax, cmin))
                if good:
                    out.append(key)
            return out

        st.markdown("**Ajustes de TX que mantêm o detetor dentro da gama em ambos os casos** "
                    f"(com atenuação RX {att_rx_sel:g} dB e pad {pad_sel:g} dB)")
        rows = []
        for cmax, cmin in (("F1 máx.", "F1 mín."), ("F2 máx.", "F2 mín.")):
            rows.append({
                "Frequência": f"{P[cmax]['freq']:g} GHz",
                "Detetor dentro da gama": window_text(ok_points(cmax, cmin, False)),
                f"… e {amp_rx_nome} RX abaixo do P1dB": window_text(ok_points(cmax, cmin, True)),
            "… e SNR / sinal−fuga acima do mínimo": window_text(ok_points(cmax, cmin, True, True)),
            })
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
        st.caption("Se aparecer «nenhum ajuste de TX serve», a gama de potências entre os casos máx. e "
                   "mín. é maior do que a gama do AD8318: baixar o TX tira o caso máx. da saturação, mas "
                   "empurra o caso mín. para baixo da gama. Aí é preciso reduzir a dispersão (antenas, "
                   "RCS, distância) ou usar a atenuação RX de forma adaptativa.")

        # Gráfico: entrada do detetor e saída do amp RX em função da atenuação TX
        fig_s = make_subplots(rows=2, cols=2, shared_xaxes=True, vertical_spacing=0.10,
                              horizontal_spacing=0.07,
                              subplot_titles=(f"Entrada do detetor — {f1:g} GHz", f"Entrada do detetor — {f2:g} GHz",
                                              f"Saída do {amp_rx_nome} RX — {f1:g} GHz", f"Saída do {amp_rx_nome} RX — {f2:g} GHz"))
        for col, (cmax, cmin, color) in enumerate((("F1 máx.", "F1 mín.", COLOR_F1),
                                                    ("F2 máx.", "F2 mín.", COLOR_F2)), start=1):
            for row, getter in ((1, lambda r: r.total_det), (2, lambda r: r.interfaces[13])):
                for l_, width in ((-1.0, 3), (-4.0, 1.5)):
                    xs = m.ATT_STEPS_DB
                    for cr, dash, nm in ((cmax, None, "máx."), (cmin, "dash", "mín.")):
                        ys = [getter(sweep[(l_, a)][cr]) for a in xs]
                        fig_s.add_trace(go.Scatter(
                            x=xs, y=ys, mode="lines",
                            line=dict(color=color, dash=dash, width=width),
                            opacity=1.0 if l_ == lvl else 0.35,
                            name=f"ADF {l_:+g} dBm, caso {nm}",
                            legendgroup=f"{l_}{nm}", showlegend=(row, col) == (1, 1),
                            hovertemplate=f"ADF {l_:+g} dBm, {nm}<br>atenuação TX %{{x:g}} dB"
                                          "<br>%{y:.1f} dBm<extra></extra>"),
                            row=row, col=col)
                q = P[cmax]
                if row == 1:
                    fig_s.add_hrect(y0=q["det_min"], y1=q["det_max"], fillcolor=DET_FILL, line_width=0,
                                    layer="below", annotation_text="gama AD8318",
                                    annotation_position="top right", row=row, col=col)
                else:
                    fig_s.add_hline(y=q["p1db_rx"], line=dict(color="#555", dash="dot"),
                                    annotation_text=f"P1dB {q['p1db_rx']:g}", row=row, col=col)
                    if not math.isnan(q["psat_rx"]):
                        fig_s.add_hline(y=q["psat_rx"], line=dict(color="#999", dash="dot"),
                                        annotation_text=f"PSAT ≈ {q['psat_rx']:g}", row=row, col=col)
                fig_s.add_vline(x=att_tx_sel, line=dict(color="#333", width=1.5), row=row, col=col)
        fig_s.update_xaxes(title_text="Atenuação TX (dB)", row=2)
        fig_s.update_yaxes(title_text="dBm", gridcolor="#eee")
        fig_s.update_xaxes(gridcolor="#eee")
        fig_s.update_layout(height=800, plot_bgcolor="white", margin=dict(l=50, r=20, t=50, b=90),
                            legend=dict(orientation="h", y=-0.16, x=0.5, xanchor="center"))
        st.plotly_chart(fig_s, width="stretch")
        st.caption("Linha vertical = atenuação TX escolhida. Linhas fortes = nível do ADF4372 escolhido; "
                   "linhas esbatidas = o outro nível. Contínua = caso máx.; tracejada = caso mín.")

    elif rx_gama:
        st.info("O gráfico da zona útil com AGC em função da distância só existe com a origem do sinal "
                "RX = «Equação do radar» (barra lateral). Com a gama definida, a distância não entra nas contas.")
    else:
        st.markdown("**Zona útil com AGC em função da distância leitor–tag**")
        st.write("Para cada distância o AGC escolhe de novo o ajuste de cada caso (com os mesmos "
                 "critérios). Mostra até onde o controlo automático consegue manter o detetor dentro "
                 "da gama.")
        dc = st.columns([3, 2])
        d_lo, d_hi = dc[0].slider("Gama de distâncias (mm)", 1, 500, (5, 300), key="agc_dist")
        log_x = dc[1].radio("Escala da distância", ["Linear", "Logarítmica"], horizontal=True,
                            key="agc_scale") == "Logarítmica"
        R = (np.geomspace(d_lo, d_hi, 80) if log_x else np.linspace(d_lo, d_hi, 80)) / 1000.0

        @st.cache_data(show_spinner=False)
        def agc_vs_distance(params_json: str, pad: float, target_pct: int, allow_tx: bool,
                            lvl_: float, att_tx_: float, r_tuple: tuple) -> pd.DataFrame:
            dfp = pd.read_json(io.StringIO(params_json))
            Pp = m.params_to_dict(dfp)
            b = m.agc_bases(dfp, pad)
            rows = []
            for c in m.CORNERS:
                q = Pp[c]
                l0 = m.coupling_at(q, q["dist"])
                tgt = q["det_min"] + target_pct / 100 * (q["det_max"] - q["det_min"])
                for d in r_tuple:
                    dl = m.coupling_at(q, d) - l0
                    ch = m.agc_choose(b[c], c, q["det_min"], q["det_max"], q["p1db_rx"], tgt,
                                      q["snr_min"], allow_tx=allow_tx, fixed_level=lvl_,
                                      fixed_att_tx=att_tx_, shift=dl)
                    rows.append({"caso": c, "R_mm": d * 1000, **ch})
            return pd.DataFrame(rows)

        dfa = agc_vs_distance(params_df.to_json(), pad_sel, agc_target, agc_tx, lvl, att_tx_sel,
                              tuple(R))
        dfa["cod_tx"] = (dfa["att_tx"] / 0.5).round().astype(int)
        dfa["cod_rx"] = (dfa["att_rx"] / 0.5).round().astype(int)
        dfa["bin_tx"] = dfa["cod_tx"].map(lambda v: format(v, "06b"))
        dfa["bin_rx"] = dfa["cod_rx"].map(lambda v: format(v, "06b"))
        dfa["txt_att_tx"] = dfa["att_tx"].map(lambda v: f"{v:.1f}")
        dfa["txt_att_rx"] = dfa["att_rx"].map(lambda v: f"{v:.1f}")
        dfa["txt_nivel"] = dfa["nivel"].map(lambda v: f"{v:+.0f}")

        def x_axes(fig, rows):
            if log_x:
                fig.update_xaxes(type="log", range=[math.log10(d_lo), math.log10(d_hi)])
            else:
                fig.update_xaxes(type="linear", range=[d_lo, d_hi])
            fig.update_xaxes(gridcolor="#eee", showticklabels=True, ticksuffix=" mm", hoverformat=".0f",
                             showspikes=True, spikemode="across", spikethickness=1,
                             spikecolor="#999", spikedash="dot")
            fig.update_xaxes(title_text="Distância leitor–tag (mm)", row=rows)

        def near_field(fig, rows, col, cmax):
            ff = res[cmax].far_field * 1000
            if ff > d_lo:
                for rr in rows:
                    fig.add_vrect(x0=d_lo, x1=min(ff, d_hi), fillcolor="rgba(120,120,120,0.12)",
                                  line_width=0, layer="below", row=rr, col=col)
            return ff

        fig_d = make_subplots(rows=2, cols=2, vertical_spacing=0.13, horizontal_spacing=0.07,
                              subplot_titles=(f"Entrada do detetor com AGC — {f1:g} GHz",
                                              f"Entrada do detetor com AGC — {f2:g} GHz",
                                              f"Atenuação escolhida — {f1:g} GHz",
                                              f"Atenuação escolhida — {f2:g} GHz"))
        useful = []
        for col, (cmax, cmin, color) in enumerate((("F1 máx.", "F1 mín.", COLOR_F1),
                                                    ("F2 máx.", "F2 mín.", COLOR_F2)), start=1):
            for cr, dash, nm in ((cmax, None, "máx."), (cmin, "dash", "mín.")):
                d_ = dfa[dfa["caso"] == cr]
                fig_d.add_trace(go.Scatter(x=d_["R_mm"], y=d_["p19"], mode="lines",
                                           line=dict(color=color, dash=dash, width=2.5),
                                           name=f"caso {nm}", legendgroup=nm,
                                           showlegend=col == 1,
                                           customdata=np.stack([d_["estado"], d_["snr"].round(1)], axis=-1),
                                           hovertemplate=f"caso {nm}: %{{y:.1f}} dBm, SNR "
                                                         "%{customdata[1]} dB (%{customdata[0]})"
                                                         "<extra></extra>"),
                                row=1, col=col)
                if nm == "mín.":
                    fig_d.add_trace(go.Scatter(x=d_["R_mm"], y=d_["ruido"], mode="lines",
                                               line=dict(color="#777", dash="dot", width=1.5),
                                               name="ruído no detetor (caso mín.)", legendgroup="ruido",
                                               showlegend=col == 1,
                                               hovertemplate="ruído: %{y:.1f} dBm<extra></extra>"),
                                    row=1, col=col)
                    fig_d.add_trace(go.Scatter(x=d_["R_mm"], y=d_["fuga"], mode="lines",
                                               line=dict(color="#e67e22", dash="dashdot", width=1.5),
                                               name="fuga pelo switch RX/TX (caso mín.)",
                                               legendgroup="fugasw", showlegend=col == 1,
                                               hovertemplate="fuga switch: %{y:.1f} dBm<extra></extra>"),
                                    row=1, col=col)
                bad = d_[d_["estado"] != "OK"]
                fig_d.add_trace(go.Scatter(x=bad["R_mm"], y=bad["p19"], mode="markers",
                                           marker=dict(color="#d00", size=6, symbol="x"),
                                           name="fora dos limites", legendgroup="bad",
                                           showlegend=(col == 1 and nm == "máx."),
                                           hoverinfo="skip"), row=1, col=col)
                fig_d.add_trace(go.Scatter(x=d_["R_mm"], y=d_["att_rx"], mode="lines",
                                           line=dict(color=color, dash=dash, width=2, shape="hv"),
                                           name="atenuação RX", legendgroup="attrx",
                                           showlegend=(col == 1 and nm == "máx."),
                                           hovertemplate=f"atenuação RX, caso {nm}: %{{y:.1f}} dB"
                                                         "<extra></extra>"),
                                row=2, col=col)
                tx_red = (-1.0 - d_["nivel"]) + d_["att_tx"]
                fig_d.add_trace(go.Scatter(x=d_["R_mm"], y=tx_red, mode="lines",
                                           line=dict(color="#888", dash=dash, width=1.5, shape="hv"),
                                           name="redução TX (nível + atenuação)",
                                           legendgroup="txred",
                                           showlegend=(col == 1 and nm == "máx."),
                                           hovertemplate=f"redução TX, caso {nm}: %{{y:.1f}} dB"
                                                         "<extra></extra>"),
                                row=2, col=col)
            q = P[cmax]
            fig_d.add_hrect(y0=q["det_min"], y1=q["det_max"], fillcolor=DET_FILL, line_width=0,
                            layer="below", annotation_text="gama AD8318",
                            annotation_position="top left", row=1, col=col)
            ff = near_field(fig_d, (1, 2), col, cmax)
            okmax = dfa[(dfa["caso"] == cmax) & (dfa["estado"] == "OK")]["R_mm"]
            okmin = dfa[(dfa["caso"] == cmin) & (dfa["estado"] == "OK")]["R_mm"]
            rng = lambda s_: f"{s_.min():.0f} a {s_.max():.0f} mm" if len(s_) else "nenhuma"
            both = sorted(set(okmax.round(6)) & set(okmin.round(6)))
            useful.append({"Frequência": f"{q['freq']:g} GHz",
                           "Caso máx. OK": rng(okmax), "Caso mín. OK": rng(okmin),
                           "Ambos os casos OK": (f"{both[0]:.0f} a {both[-1]:.0f} mm" if both else "nenhuma"),
                           "Campo distante a partir de": f"{ff:.0f} mm"})
        x_axes(fig_d, 2)
        fig_d.update_yaxes(title_text="dBm", row=1, gridcolor="#eee")
        fig_d.update_yaxes(title_text="dB", row=2, gridcolor="#eee")
        fig_d.update_layout(height=820, plot_bgcolor="white", margin=dict(l=50, r=20, t=50, b=90),
                            hovermode="x unified",
                            legend=dict(orientation="h", y=-0.14, x=0.5, xanchor="center"))
        st.plotly_chart(fig_d, width="stretch")
        st.dataframe(pd.DataFrame(useful), width="stretch", hide_index=True)
        st.caption("Contínua = caso máx.; tracejada = caso mín. Cruzes vermelhas = distâncias em que o "
                   "AGC não consegue cumprir os limites. Zona cinzenta = campo próximo (equação do radar "
                   "não válida). «Redução TX» = dB abaixo de ADF −1 dBm com atenuador a 0. Para o caso "
                   "mín. assume-se o pior caso de antenas e RCS a cada distância.")

        # Sinais de controlo calculados pelo AGC
        st.markdown("**Sinais de controlo calculados pelo AGC**")
        st.write("O que o MCU teria de enviar a cada distância para manter a entrada do detetor no alvo: "
                 "o código de 6 bits de cada HMC425A (código = atenuação / 0,5 dB, de 0 a 63) e o nível "
                 "do ADF4372.")
        fig_k = make_subplots(rows=2, cols=2, vertical_spacing=0.13, horizontal_spacing=0.07,
                              subplot_titles=(f"HMC425A RX — {f1:g} GHz", f"HMC425A RX — {f2:g} GHz",
                                              f"HMC425A TX e nível ADF4372 — {f1:g} GHz",
                                              f"HMC425A TX e nível ADF4372 — {f2:g} GHz"))
        for col, (cmax, cmin, color) in enumerate((("F1 máx.", "F1 mín.", COLOR_F1),
                                                    ("F2 máx.", "F2 mín.", COLOR_F2)), start=1):
            for cr, dash, nm in ((cmax, None, "máx."), (cmin, "dash", "mín.")):
                d_ = dfa[dfa["caso"] == cr]
                fig_k.add_trace(go.Scatter(
                    x=d_["R_mm"], y=d_["cod_rx"], mode="lines",
                    line=dict(color=color, dash=dash, width=2, shape="hv"),
                    name=f"caso {nm}", legendgroup=nm, showlegend=col == 1,
                    customdata=np.stack([d_["bin_rx"], d_["txt_att_rx"]], axis=-1),
                    hovertemplate=f"RX, caso {nm}: código %{{y}} = %{{customdata[0]}} "
                                  "(%{customdata[1]} dB)<extra></extra>"), row=1, col=col)
                fig_k.add_trace(go.Scatter(
                    x=d_["R_mm"], y=d_["cod_tx"], mode="lines",
                    line=dict(color=color, dash=dash, width=2, shape="hv"),
                    name=f"caso {nm}", legendgroup=nm, showlegend=False,
                    customdata=np.stack([d_["bin_tx"], d_["txt_att_tx"], d_["txt_nivel"]], axis=-1),
                    hovertemplate=f"TX, caso {nm}: código %{{y}} = %{{customdata[0]}} "
                                  "(%{customdata[1]} dB), ADF %{customdata[2]} dBm"
                                  "<extra></extra>"), row=2, col=col)
                # Nível do ADF4372: marcar onde passa a −4 dBm
                low = d_[d_["nivel"] < -1]
                if len(low):
                    fig_k.add_trace(go.Scatter(
                        x=low["R_mm"], y=[66] * len(low), mode="markers",
                        marker=dict(color="#888", size=5, symbol="square"),
                        name="ADF4372 a −4 dBm", legendgroup="adf",
                        showlegend=(col == 1 and nm == "máx."), hoverinfo="skip"), row=2, col=col)
            near_field(fig_k, (1, 2), col, cmax)
        x_axes(fig_k, 2)
        fig_k.update_yaxes(title_text="código (0–63)", range=[-2, 68], gridcolor="#eee",
                           tickvals=[0, 16, 32, 48, 63])
        fig_k.update_layout(height=760, plot_bgcolor="white", margin=dict(l=50, r=20, t=50, b=90),
                            hovermode="x unified",
                            legend=dict(orientation="h", y=-0.14, x=0.5, xanchor="center"))
        st.plotly_chart(fig_k, width="stretch")
        st.caption("Os quadrados cinzentos no topo marcam as distâncias em que o AGC baixa o ADF4372 "
                   "para −4 dBm. O código é o valor binário de 6 bits que corresponde à atenuação (passo de "
                   "0,5 dB). A ordem dos pinos de controlo e a polaridade (bit ativo a 0 ou a 1) têm de ser "
                   "confirmadas no datasheet do HMC425A e no esquema antes de usar estes códigos no firmware.")

    # Cadeia RX no ponto escolhido
    st.markdown("**Cadeia RX no ponto de operação escolhido**")
    fig_c = make_subplots(rows=1, cols=2, horizontal_spacing=0.06,
                          subplot_titles=(f"RX a {f1:g} GHz", f"RX a {f2:g} GHz"))
    add_chain(fig_c, 1, 1, RX_IF, "F1 máx.", "F1 mín.", COLOR_F1, FILL_F1, True,
              res_=res_tx, att0=False)
    add_chain(fig_c, 1, 2, RX_IF, "F2 máx.", "F2 mín.", COLOR_F2, FILL_F2, True,
              res_=res_tx, att0=False)
    fig_c.update_yaxes(title_text="Potência (dBm)", gridcolor="#e5e5e5")
    fig_c.update_xaxes(tickfont=dict(size=10))
    fig_c.update_layout(height=480, plot_bgcolor="white", margin=dict(l=50, r=20, t=50, b=40),
                        legend=dict(orientation="h", y=-0.2, x=0.5, xanchor="center"))
    st.plotly_chart(fig_c, width="stretch")


# ---------------------------------------------------------------------------
# Balanço (tabela da folha «Orçamento» do Excel)
# ---------------------------------------------------------------------------
def style_budget(df: pd.DataFrame):
    def color(row):
        styles = [""] * len(row)
        for j, cn in enumerate(df.columns):
            if cn not in m.CORNERS:
                continue
            q = P[cn]
            v = row[cn]
            n = row["Nº"]
            bad = False
            label = row["Interface"]
            if label.startswith("SNR") or label.startswith("Sinal − fuga"):
                bad = v < q["snr_min"]
            elif label.startswith("Total no detetor"):
                bad = v > q["det_max"] or v < q["det_min"]
            elif n == "4":
                bad = v > q["p1db"]
            elif n == "13":
                bad = v > q["p1db_rx"]
            elif n == "19" or row["Interface"].startswith("Amostra TX") or (
                    n == "" and "idem" in row["Interface"] and row.name > 0
                    and df.iloc[row.name - 1]["Nº"] == "19"):
                bad = v > q["det_max"] or v < q["det_min"]
            if bad:
                styles[j] = "background-color:#f8d0d0;color:#900"
        return styles
    return df.style.apply(color, axis=1).format({c: "{:+.1f}" for c in m.CORNERS}, na_rep="—")


budget = m.budget_table(res)
# Linhas sem valores (ex.: fuga direta não considerada) não aparecem
budget = budget.dropna(how="all", subset=m.CORNERS).reset_index(drop=True)
with tab_orc:
    st.subheader("Potência por interface (dBm)")
    st.caption("Números = interfaces no diagrama de blocos (DiagramaBlocos_v25). As linhas 1–20 "
               "seguem a folha Excel; as linhas de fuga, ruído e SNR são acrescentos desta ferramenta. "
               "Fundo vermelho = acima do P1dB do HMC8410, fora da gama do AD8318, ou SNR / sinal − fuga "
               "abaixo do mínimo.")
    shown = budget.rename(columns={c: corner_label(c) for c in m.CORNERS})
    st.dataframe(style_budget(budget),
                 width="stretch", hide_index=True, height=920,
                 column_config={c: st.column_config.NumberColumn(corner_label(c)) for c in m.CORNERS})

    st.subheader("Resumo")
    st.dataframe(summ.style.format(precision=1), width="stretch", hide_index=True)
    st.caption("Resumo calculado como na folha Excel (só o sinal, sem ruído nem fugas). "
               "«Atenuação mín. para não saturar» = interface 19 no caso máx. − entrada máxima do "
               "AD8318. «Margem acima do mínimo» = interface 19 (atenuador a 0) no caso mín. − "
               "entrada mínima do AD8318; negativa significa sinal abaixo da gama do detetor.")

    # Exportação
    xbuf = io.BytesIO()
    with pd.ExcelWriter(xbuf, engine="openpyxl") as xw:
        params_df.drop(columns=["id"]).rename(
            columns={c: corner_label(c) for c in m.CORNERS}).to_excel(xw, sheet_name="Pressupostos", index=False)
        shown.to_excel(xw, sheet_name="Balanço", index=False)
        summ.to_excel(xw, sheet_name="Resumo", index=False)
        chk.to_excel(xw, sheet_name="Verificações", index=False)
    cc = st.columns(2)
    cc[0].download_button("Exportar para Excel", xbuf.getvalue(), "SIRFA_balanco_potencia.xlsx",
                          "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    cc[1].download_button("Exportar balanço (CSV)",
                          shown.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
                          "SIRFA_balanco.csv", "text/csv")


# ---------------------------------------------------------------------------
# Verificações
# ---------------------------------------------------------------------------
with tab_ver:
    st.subheader("Verificações por caso")

    def st_color(v):
        return "" if v == "OK" else "background-color:#f8d0d0;color:#900;font-weight:600"

    chk_show = chk.copy()
    chk_show["Valor (dBm)"] = [f"{v:+.1f}" if pd.notna(v) else "—" for v in chk["Valor (dBm)"]]
    st.dataframe(chk_show.style.map(st_color, subset=["Estado"]),
                 width="stretch", hide_index=True, height=700)


# ---------------------------------------------------------------------------
# Ligação pelo ar — explorador da distância
# ---------------------------------------------------------------------------
with tab_ar:
    st.subheader("Entrada do detetor em função da distância leitor–tag")
    st.write("Usa os pressupostos de cada caso (antenas, RCS, fuga direta, cadeia RX) e varia apenas a "
             "distância. A equação do radar só é válida em campo distante (R ≥ máx(2D²/λ, λ)); a zona "
             "sombreada a cinzento é campo próximo, onde a curva deixa de ser fiável.")
    if rx_gama:
        st.caption("Este separador usa sempre a equação do radar (independentemente da origem do sinal RX "
                   "escolhida na barra lateral), com a cadeia RX e o TX dos pressupostos.")
    cols = st.columns(3)
    r_min, r_max = cols[0].slider("Gama de distâncias (mm)", 1, 500, (5, 300))
    log_ar = st.radio("Escala da distância", ["Linear", "Logarítmica"], horizontal=True,
                      key="ar_scale") == "Logarítmica"
    att_rx_explore = cols[1].slider("Atenuação RX programada (dB)", 0.0, 31.5, 0.0, 0.5)
    pad_explore = cols[2].slider("Pad de entrada RX adicional (dB)", 0.0, 20.0, 0.0, 0.5,
                                 help="Simula a proteção de entrada (pad de 10–20 dB em estudo).")

    R = np.linspace(r_min, r_max, 300) / 1000.0
    fig2 = make_subplots(rows=1, cols=2, subplot_titles=(f"{f1:g} GHz", f"{f2:g} GHz"),
                         horizontal_spacing=0.07)
    for col, (cmax, cmin, color) in enumerate((("F1 máx.", "F1 mín.", COLOR_F1),
                                                ("F2 máx.", "F2 mín.", COLOR_F2)), start=1):
        for cr, dash, lab in ((cmax, None, "máximo"), (cmin, "dash", "mínimo")):
            q, r = P[cr], res[cr]
            err = m.att_error(att_rx_explore, cr) if att_rx_explore > 0 else 0.0
            # P19 com atenuador a 0, na distância de referência → deslocar só a perda do ar
            # ganho antena RX → detetor (atenuador a 0) + TX no cenário → só falta a perda do ar
            base = r.p19_att0 - r.interfaces[10] + r.p_tx_rx_scenario
            y = [base + m.coupling_at(q, d) - att_rx_explore - err - pad_explore for d in R]
            fig2.add_trace(go.Scatter(x=R * 1000, y=y, mode="lines", name=lab,
                                      line=dict(color=color, dash=dash, width=2.5),
                                      legendgroup=lab, showlegend=col == 1,
                                      hovertemplate="R = %{x:.0f} mm<br>%{y:.1f} dBm<extra></extra>"),
                           row=1, col=col)
        q = P[cmax]
        fig2.add_hrect(y0=q["det_min"], y1=q["det_max"], fillcolor=DET_FILL, line_width=0, layer="below",
                       annotation_text="gama AD8318", annotation_position="top left",
                       row=1, col=col)
        ff = res[cmax].far_field * 1000
        if ff > r_min:
            fig2.add_vrect(x0=r_min, x1=min(ff, r_max), fillcolor="rgba(120,120,120,0.15)",
                           line_width=0, layer="below", annotation_text=f"campo próximo (< {ff:.0f} mm)",
                           annotation_position="bottom left", row=1, col=col)
        for cr in (cmax, cmin):
            fig2.add_vline(x=P[cr]["dist"] * 1000, line=dict(color="#999", dash="dot", width=1),
                           row=1, col=col)
    fig2.update_xaxes(title_text="Distância leitor–tag (mm)", gridcolor="#eee", ticksuffix=" mm",
                      type="log" if log_ar else "linear",
                      range=[math.log10(r_min), math.log10(r_max)] if log_ar else [r_min, r_max])
    fig2.update_yaxes(title_text="Entrada do detetor (dBm)", gridcolor="#eee")
    fig2.update_layout(height=520, plot_bgcolor="white",
                       legend=dict(orientation="h", y=-0.18, x=0.5, xanchor="center"),
                       margin=dict(l=50, r=20, t=50, b=40))
    st.plotly_chart(fig2, width="stretch")
    st.caption("Linhas verticais pontilhadas = distâncias usadas nos cálculos (casos máx. e mín.). Sem fuga "
               "direta, em escala logarítmica as curvas ficam retas (40 dB por década, pela equação do radar). "
               "Este gráfico mostra só o sinal; o ruído e a fuga pelo switch estão no separador «Ajuste TX → RX».")

    st.markdown("**Valores calculados da ligação (pressupostos atuais)**")
    st.dataframe(pd.DataFrame({
        "Caso": [corner_label(c) for c in m.CORNERS],
        "λ (mm)": [res[c].wavelength * 1000 for c in m.CORNERS],
        "Perda TX→TAG→RX (dB)": [res[c].link for c in m.CORNERS],
        "Acoplamento total (dB)": [res[c].coupling for c in m.CORNERS],
        "Tag − fuga (dB)": [f"{res[c].tag_to_leak:+.1f}" if not math.isnan(res[c].tag_to_leak)
                            else "fuga não considerada" for c in m.CORNERS],
        "Limite campo distante (mm)": [res[c].far_field * 1000 for c in m.CORNERS],
        "Distância (mm)": [P[c]["dist"] * 1000 for c in m.CORNERS],
        "Campo": ["distante" if res[c].far_field_ok else "próximo" for c in m.CORNERS],
    }).style.format(precision=1, na_rep="—"), width="stretch", hide_index=True)

    # Contraste das ressonâncias com fuga direta
    st.markdown("**Contraste visível de uma ressonância**")
    st.write("A assinatura da tag são mergulhos no espectro. Tudo o que chega ao detetor sem passar pela "
             "tag — fuga direta entre antenas, fuga da amostra TX pelo switch RX/TX e ruído — põe um "
             "«chão» por baixo do qual o fundo da ressonância não desce. Esta tabela mostra quantos dB "
             "de mergulho chegam de facto ao detetor (atenuador RX a 0 dB).")
    cc2 = st.columns(3)
    rcs_off = cc2[2].number_input("RCS fora da ressonância (dBsm)", -60.0, 0.0, -25.0, 0.5,
                                  help="UCR 2016, Fig. 5: ≈ −25 a −30 dBsm fora das ressonâncias.")
    depth = cc2[0].slider("Profundidade da ressonância na RCS (dB)", 0.0, 40.0, 25.0, 0.5,
                          help="UCR 2016, Fig. 5: a RCS da tag de Ø20 mm passa de ≈ −25/−30 dBsm "
                               "para −50/−55 dBsm no fundo das ressonâncias (≈ 25 dB).")
    iso_explore = cc2[1].number_input("Isolamento TX → RX a testar (dB, 0 = usar pressupostos)",
                                      0.0, 120.0, 0.0, 1.0,
                                      help="Para explorar sem mexer nos pressupostos. Sem medidas no "
                                           "projeto, qualquer valor é uma hipótese.")
    rows_c = []
    for c in m.CORNERS:
        q = P[c]
        iso = iso_explore if iso_explore > 0 else q.get("iso_txrx", float("nan"))
        link_off = m.link_loss_db(q["g_ant_tx"], q["g_ant_rx"], q["freq"], rcs_off, q["dist"])
        g_det = res[c].p19_att0 - res[c].interfaces[10]     # antena RX → detetor (atenuador a 0)
        extra = (res[c].noise_det_att0, res[c].leak_sw_det)
        off = m.psum_db(g_det + m.eff_coupling_db(link_off, iso), *extra)
        on = m.psum_db(g_det + m.eff_coupling_db(link_off - depth, iso), *extra)
        has_iso = not math.isnan(iso)
        rows_c.append({"Caso": corner_label(c),
                       "Isolamento (dB)": f"{iso:.1f}" if has_iso else "não considerado",
                       "Retorno da tag fora da ressonância (dB)": f"{link_off:+.1f}",
                       "Retorno no fundo da ressonância (dB)": f"{link_off - depth:+.1f}",
                       "Fuga direta (dB)": f"{-iso:+.1f}" if has_iso else "—",
                       "Mergulho visível no detetor (dB)": f"{off - on:.1f}",
                       "Ruído + fuga switch no detetor (dBm)": f"{m.psum_db(*extra):+.1f}",
                       "Perdido (fugas e ruído) (dB)": f"{depth - (off - on):.1f}"})
    st.dataframe(pd.DataFrame(rows_c), width="stretch", hide_index=True)
    st.caption("Soma de potências (fases desconhecidas). Com fases em oposição o mergulho pode até "
               "inverter-se; com um VNA isto resolve-se subtraindo o fundo medido sem tag (como no DWFP) "
               "ou com time-gating (como no Amorim 2019), o que exige medir a fase. Um detetor de "
               "potência (AD8318) mede só a magnitude.")


# ---------------------------------------------------------------------------
# Pressupostos (editáveis)
# ---------------------------------------------------------------------------
with tab_par:
    st.subheader("Pressupostos e dados dos componentes")
    st.write(f"F1 = {f1:g} GHz, F2 = {f2:g} GHz (linha «Frequência»). Ganhos em dB, perdas com "
             "sinal negativo. «máx.» e «mín.» são os casos de maior e de menor potência. "
             "As alterações refletem-se logo em todos os separadores.")
    if dist_fixed:
        st.caption("A linha «Distância leitor–tag» está a ser substituída pelo modo de distância fixa "
                   "(barra lateral).")
    edited = st.data_editor(
        params_store,
        key=f"params_editor_{st.session_state['pver']}",
        width="stretch",
        hide_index=True,
        height=1150,
        disabled=["Secção", "Parâmetro", "Unidade"],
        column_config={
            "id": None,
            "Secção": st.column_config.TextColumn(width="medium"),
            "Parâmetro": st.column_config.TextColumn(width="large"),
            **{c: st.column_config.NumberColumn(c, format="%.3g", step=0.01) for c in m.CORNERS},
            "Fonte / nota": st.column_config.TextColumn(width="large"),
        },
    )
    if not edited.equals(params_store):
        bad = m.validate_params(edited)
        if bad:
            st.error("Alteração não aplicada — " + "; ".join(bad[:5]))
        else:
            st.session_state["params"] = edited
            st.rerun()

    st.caption("Calculados automaticamente (não editáveis): erro de precisão dos atenuadores "
               "HMC425A = 0,5 + 5 % do estado (só nos casos mín., como na folha; 0 dB no estado de referência), λ = c/f, perda "
               "da ligação pela equação do radar e início do campo distante = máx(2D²/λ, λ). "
               "«Isolamento direto TX → RX» vazio = fuga não considerada.")
    st.dataframe(pd.DataFrame({
        "Caso": [corner_label(c) for c in m.CORNERS],
        "Erro atenuador TX (dB)": [res[c].err_tx for c in m.CORNERS],
        "Erro atenuador RX (dB)": [res[c].err_rx for c in m.CORNERS],
    }).style.format(precision=3), width="stretch", hide_index=True)
