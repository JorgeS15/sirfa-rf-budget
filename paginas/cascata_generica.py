"""
RF Budget Analyzer — análise de cadeias de receção RF/IF em cascata.

Calcula, estágio a estágio:
  - ganho acumulado e potência de sinal
  - figura de ruído em cascata (Friis)
  - IIP3 / OIP3 em cascata
  - P1dB de entrada / saída em cascata (aproximação)
  - potência de ruído, SNR, margem de compressão
  - sensibilidade e SFDR da cadeia completa

Executar com:  streamlit run app.py
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------
K_BOLTZMANN = 1.380649e-23  # J/K
T0 = 290.0                  # K, temperatura de referência para NF

STAGE_COLUMNS = ["Estágio", "Gain_dB", "NF_dB", "IIP3_dBm", "OP1dB_dBm"]

EXAMPLE_STAGES = pd.DataFrame(
    [
        ["Filtro pré-seleção", -1.5, 1.5, np.nan, np.nan],
        ["LNA", 18.0, 1.2, 0.0, 18.0],
        ["Filtro imagem", -2.0, 2.0, np.nan, np.nan],
        ["Misturador", -7.0, 8.0, 15.0, 10.0],
        ["Amplificador IF", 20.0, 4.0, 10.0, 20.0],
        ["Filtro IF", -3.0, 3.0, np.nan, np.nan],
        ["Amplificador IF 2", 15.0, 5.0, 12.0, 22.0],
    ],
    columns=STAGE_COLUMNS,
)


# ---------------------------------------------------------------------------
# Conversões
# ---------------------------------------------------------------------------
def db_to_linear(db: float) -> float:
    return 10.0 ** (db / 10.0)


def linear_to_db(lin: float) -> float:
    return 10.0 * math.log10(lin) if lin > 0 else -np.inf


def dbm_to_mw(dbm: float) -> float:
    return 10.0 ** (dbm / 10.0)


def mw_to_dbm(mw: float) -> float:
    return 10.0 * math.log10(mw) if mw > 0 else -np.inf


def valid_number(x) -> bool:
    try:
        return x is not None and not pd.isna(x) and math.isfinite(float(x))
    except (TypeError, ValueError):
        return False


# ---------------------------------------------------------------------------
# Cálculo do budget
# ---------------------------------------------------------------------------
def calculate_budget(
    stages: pd.DataFrame,
    pin_dbm: float,
    bandwidth_hz: float,
    temperature_k: float,
    snr_min_db: float,
) -> tuple[pd.DataFrame, dict]:
    df = stages.copy().reset_index(drop=True)

    # Limpeza: Gain e NF obrigatórios; estágios passivos sem NF → NF = -Gain
    df["Gain_dB"] = pd.to_numeric(df["Gain_dB"], errors="coerce").fillna(0.0)
    df["NF_dB"] = pd.to_numeric(df["NF_dB"], errors="coerce")
    passive_no_nf = df["NF_dB"].isna() & (df["Gain_dB"] < 0)
    df.loc[passive_no_nf, "NF_dB"] = -df.loc[passive_no_nf, "Gain_dB"]
    df["NF_dB"] = df["NF_dB"].fillna(0.0)
    df["IIP3_dBm"] = pd.to_numeric(df["IIP3_dBm"], errors="coerce")
    df["OP1dB_dBm"] = pd.to_numeric(df["OP1dB_dBm"], errors="coerce")

    # --- Ganho acumulado e potência de sinal --------------------------------
    df["Gain_cum_dB"] = df["Gain_dB"].cumsum()
    df["Pout_dBm"] = pin_dbm + df["Gain_cum_dB"]

    # --- Figura de ruído em cascata (Friis) ---------------------------------
    nf_cum = []
    f_total = 0.0
    g_prev = 1.0
    for i, stage in df.iterrows():
        f_i = db_to_linear(float(stage["NF_dB"]))
        f_total = f_i if i == 0 else f_total + (f_i - 1.0) / g_prev
        nf_cum.append(linear_to_db(f_total))
        g_prev *= db_to_linear(float(stage["Gain_dB"]))
    df["NF_cum_dB"] = nf_cum

    # --- IIP3 / OIP3 em cascata ---------------------------------------------
    # 1/IIP3_tot = Σ (G_antes_i / IIP3_i)   (em mW, ganho linear)
    iip3_cumulative: list[float] = []
    oip3_cumulative: list[float] = []
    inv_iip3_total = 0.0
    iip3_known_count = 0
    preceding_gain_linear = 1.0

    for idx, (_, stage) in enumerate(df.iterrows()):
        iip3 = stage["IIP3_dBm"]

        if valid_number(iip3):
            iip3_mw = dbm_to_mw(float(iip3))
            inv_iip3_total += preceding_gain_linear / iip3_mw
            iip3_known_count += 1

        if inv_iip3_total > 0:
            total_iip3_mw = 1.0 / inv_iip3_total
            stage_iip3_dbm = mw_to_dbm(total_iip3_mw)
            iip3_cumulative.append(stage_iip3_dbm)

            current_gain_db = float(df.loc[idx, "Gain_cum_dB"])
            oip3_cumulative.append(stage_iip3_dbm + current_gain_db)
        else:
            iip3_cumulative.append(np.nan)
            oip3_cumulative.append(np.nan)

        preceding_gain_linear *= db_to_linear(float(stage["Gain_dB"]))

    df["IIP3_cum_dBm"] = iip3_cumulative
    df["OIP3_cum_dBm"] = oip3_cumulative

    # --- P1dB em cascata (aproximação, mesma forma que o IP3) ---------------
    # IP1dB do estágio = OP1dB - (G - 1)
    ip1_cumulative: list[float] = []
    op1_cumulative: list[float] = []
    inv_ip1_total = 0.0
    preceding_gain_linear = 1.0
    for idx, (_, stage) in enumerate(df.iterrows()):
        op1 = stage["OP1dB_dBm"]
        if valid_number(op1):
            ip1_stage_dbm = float(op1) - (float(stage["Gain_dB"]) - 1.0)
            inv_ip1_total += preceding_gain_linear / dbm_to_mw(ip1_stage_dbm)
        if inv_ip1_total > 0:
            ip1_dbm = mw_to_dbm(1.0 / inv_ip1_total)
            ip1_cumulative.append(ip1_dbm)
            op1_cumulative.append(ip1_dbm + float(df.loc[idx, "Gain_cum_dB"]) - 1.0)
        else:
            ip1_cumulative.append(np.nan)
            op1_cumulative.append(np.nan)
        preceding_gain_linear *= db_to_linear(float(stage["Gain_dB"]))

    df["IP1dB_cum_dBm"] = ip1_cumulative
    df["OP1dB_cum_dBm"] = op1_cumulative

    # Margem de compressão por estágio (OP1dB do próprio estágio - Pout)
    df["Margem_P1dB_dB"] = df["OP1dB_dBm"] - df["Pout_dBm"]

    # --- Ruído e SNR --------------------------------------------------------
    ktb_dbm = mw_to_dbm(K_BOLTZMANN * temperature_k * bandwidth_hz * 1e3)
    # Ruído de entrada referido à fonte + ruído acrescentado (NF definida a T0)
    noise_in_mw = K_BOLTZMANN * temperature_k * bandwidth_hz * 1e3
    kt0b_mw = K_BOLTZMANN * T0 * bandwidth_hz * 1e3
    noise_out = []
    for _, stage in df.iterrows():
        f_lin = db_to_linear(float(stage["NF_cum_dB"]))
        n_in_ref = noise_in_mw + (f_lin - 1.0) * kt0b_mw
        noise_out.append(mw_to_dbm(n_in_ref) + float(stage["Gain_cum_dB"]))
    df["Noise_out_dBm"] = noise_out
    df["SNR_dB"] = df["Pout_dBm"] - df["Noise_out_dBm"]

    # --- Resultados globais -------------------------------------------------
    last = df.iloc[-1]
    nf_total = float(last["NF_cum_dB"])
    f_total_lin = db_to_linear(nf_total)
    noise_floor_in_dbm = mw_to_dbm(noise_in_mw + (f_total_lin - 1.0) * kt0b_mw)
    sensitivity_dbm = noise_floor_in_dbm + snr_min_db
    iip3_total = float(last["IIP3_cum_dBm"]) if valid_number(last["IIP3_cum_dBm"]) else np.nan
    sfdr_db = (2.0 / 3.0) * (iip3_total - noise_floor_in_dbm) if valid_number(iip3_total) else np.nan

    summary = {
        "Ganho total (dB)": float(last["Gain_cum_dB"]),
        "NF total (dB)": nf_total,
        "Temperatura equivalente de ruído (K)": T0 * (f_total_lin - 1.0),
        "kTB (dBm)": ktb_dbm,
        "Ruído de entrada equivalente (dBm)": noise_floor_in_dbm,
        "Sensibilidade (dBm)": sensitivity_dbm,
        "Potência de saída (dBm)": float(last["Pout_dBm"]),
        "SNR de saída (dB)": float(last["SNR_dB"]),
        "IIP3 total (dBm)": iip3_total,
        "OIP3 total (dBm)": float(last["OIP3_cum_dBm"]) if valid_number(last["OIP3_cum_dBm"]) else np.nan,
        "IP1dB total (dBm)": float(last["IP1dB_cum_dBm"]) if valid_number(last["IP1dB_cum_dBm"]) else np.nan,
        "OP1dB total (dBm)": float(last["OP1dB_cum_dBm"]) if valid_number(last["OP1dB_cum_dBm"]) else np.nan,
        "SFDR (dB)": sfdr_db,
        "Estágios com IIP3 definido": iip3_known_count,
    }
    return df, summary


# ---------------------------------------------------------------------------
# Gráficos
# ---------------------------------------------------------------------------
def line_chart(df: pd.DataFrame, series: dict[str, str], title: str, y_title: str) -> go.Figure:
    fig = go.Figure()
    for col, label in series.items():
        fig.add_trace(
            go.Scatter(x=df["Estágio"], y=df[col], mode="lines+markers", name=label)
        )
    fig.update_layout(
        title=title,
        yaxis_title=y_title,
        xaxis_title="Estágio",
        hovermode="x unified",
        margin=dict(l=40, r=20, t=50, b=40),
        legend=dict(orientation="h", y=-0.25),
    )
    return fig


def margin_chart(df: pd.DataFrame, warn_db: float) -> go.Figure:
    data = df.dropna(subset=["Margem_P1dB_dB"])
    colors = ["#d62728" if m < warn_db else "#2ca02c" for m in data["Margem_P1dB_dB"]]
    fig = go.Figure(
        go.Bar(x=data["Estágio"], y=data["Margem_P1dB_dB"], marker_color=colors, name="Margem")
    )
    fig.add_hline(y=warn_db, line_dash="dash", annotation_text=f"Limite {warn_db:.0f} dB")
    fig.update_layout(
        title="Margem até à compressão (OP1dB − Pout)",
        yaxis_title="dB",
        margin=dict(l=40, r=20, t=50, b=40),
    )
    return fig


def fmt(v: float, unit: str = "") -> str:
    return "—" if not valid_number(v) else f"{v:.2f} {unit}".strip()


# ---------------------------------------------------------------------------
# Interface
# ---------------------------------------------------------------------------
def main() -> None:
    st.title("Cascata genérica (NF / IP3 / P1dB)")
    st.caption("Análise em cascata de ganho, ruído e linearidade para cadeias RF/IF.")

    # --- Parâmetros do sistema ---------------------------------------------
    with st.sidebar:
        st.header("Parâmetros do sistema")
        pin_dbm = st.number_input("Potência de entrada (dBm)", value=-90.0, step=1.0)
        bw_khz = st.number_input("Largura de banda (kHz)", value=200.0, min_value=0.001, step=10.0)
        temp_k = st.number_input("Temperatura da fonte (K)", value=290.0, min_value=1.0, step=10.0)
        snr_min = st.number_input("SNR mínima exigida (dB)", value=10.0, step=0.5)
        warn_margin = st.number_input("Margem mínima até P1dB (dB)", value=10.0, step=1.0)
        st.divider()
        if st.button("Repor exemplo"):
            st.session_state["stages"] = EXAMPLE_STAGES.copy()
            st.session_state["editor_version"] = st.session_state.get("editor_version", 0) + 1

    if "stages" not in st.session_state:
        st.session_state["stages"] = EXAMPLE_STAGES.copy()
    editor_key = f"editor_{st.session_state.get('editor_version', 0)}"

    # --- Edição dos estágios -------------------------------------------------
    st.subheader("Estágios da cadeia")
    st.write(
        "Edita, acrescenta ou remove linhas. Deixa IIP3/OP1dB vazios para estágios "
        "passivos (considerados lineares). Se a NF estiver vazia num estágio com "
        "perdas, assume-se NF = perda."
    )
    edited = st.data_editor(
        st.session_state["stages"],
        key=editor_key,
        num_rows="dynamic",
        width="stretch",
        column_config={
            "Estágio": st.column_config.TextColumn("Estágio", required=True),
            "Gain_dB": st.column_config.NumberColumn("Ganho (dB)", format="%.2f", required=True),
            "NF_dB": st.column_config.NumberColumn("NF (dB)", format="%.2f", min_value=0.0),
            "IIP3_dBm": st.column_config.NumberColumn("IIP3 (dBm)", format="%.2f"),
            "OP1dB_dBm": st.column_config.NumberColumn("OP1dB (dBm)", format="%.2f"),
        },
    )

    stages = edited.dropna(subset=["Estágio"]).copy()
    stages = stages[stages["Estágio"].astype(str).str.strip() != ""]
    if stages.empty:
        st.warning("Acrescenta pelo menos um estágio.")
        return

    df, summary = calculate_budget(stages, pin_dbm, bw_khz * 1e3, temp_k, snr_min)

    # --- Resumo -------------------------------------------------------------
    st.subheader("Resumo da cadeia")
    c = st.columns(4)
    c[0].metric("Ganho total", fmt(summary["Ganho total (dB)"], "dB"))
    c[1].metric("NF total", fmt(summary["NF total (dB)"], "dB"))
    c[2].metric("Sensibilidade", fmt(summary["Sensibilidade (dBm)"], "dBm"))
    c[3].metric("SNR de saída", fmt(summary["SNR de saída (dB)"], "dB"))
    c = st.columns(4)
    c[0].metric("IIP3 total", fmt(summary["IIP3 total (dBm)"], "dBm"))
    c[1].metric("OIP3 total", fmt(summary["OIP3 total (dBm)"], "dBm"))
    c[2].metric("IP1dB total", fmt(summary["IP1dB total (dBm)"], "dBm"))
    c[3].metric("SFDR", fmt(summary["SFDR (dB)"], "dB"))

    low_margin = df[df["Margem_P1dB_dB"] < warn_margin]
    if not low_margin.empty:
        st.error(
            "Margem de compressão abaixo do limite em: "
            + ", ".join(f"{r['Estágio']} ({r['Margem_P1dB_dB']:.1f} dB)" for _, r in low_margin.iterrows())
        )
    if summary["SNR de saída (dB)"] < snr_min:
        st.warning(
            f"SNR de saída ({summary['SNR de saída (dB)']:.1f} dB) abaixo da SNR mínima ({snr_min:.1f} dB)."
        )

    # --- Gráficos -------------------------------------------------------------
    st.subheader("Gráficos")
    tab1, tab2, tab3, tab4 = st.tabs(["Sinal e ruído", "Figura de ruído", "Linearidade", "Compressão"])
    with tab1:
        st.plotly_chart(
            line_chart(
                df,
                {"Pout_dBm": "Sinal (dBm)", "Noise_out_dBm": "Ruído (dBm)"},
                "Potência de sinal e de ruído ao longo da cadeia",
                "dBm",
            ),
            width="stretch",
        )
        st.plotly_chart(
            line_chart(df, {"Gain_cum_dB": "Ganho acumulado", "SNR_dB": "SNR"}, "Ganho acumulado e SNR", "dB"),
            width="stretch",
        )
    with tab2:
        st.plotly_chart(
            line_chart(df, {"NF_dB": "NF do estágio", "NF_cum_dB": "NF acumulada"}, "Figura de ruído (Friis)", "dB"),
            width="stretch",
        )
    with tab3:
        st.plotly_chart(
            line_chart(
                df,
                {
                    "IIP3_cum_dBm": "IIP3 acumulado",
                    "OIP3_cum_dBm": "OIP3 acumulado",
                    "IP1dB_cum_dBm": "IP1dB acumulado",
                    "OP1dB_cum_dBm": "OP1dB acumulado",
                },
                "Linearidade em cascata",
                "dBm",
            ),
            width="stretch",
        )
    with tab4:
        if df["Margem_P1dB_dB"].notna().any():
            st.plotly_chart(margin_chart(df, warn_margin), width="stretch")
        else:
            st.info("Nenhum estágio tem OP1dB definido.")

    # --- Tabela de resultados ---------------------------------------------------
    st.subheader("Resultados por estágio")
    display = df.rename(
        columns={
            "Gain_dB": "Ganho (dB)",
            "NF_dB": "NF (dB)",
            "IIP3_dBm": "IIP3 (dBm)",
            "OP1dB_dBm": "OP1dB (dBm)",
            "Gain_cum_dB": "Ganho acum. (dB)",
            "Pout_dBm": "Pout (dBm)",
            "NF_cum_dB": "NF acum. (dB)",
            "IIP3_cum_dBm": "IIP3 acum. (dBm)",
            "OIP3_cum_dBm": "OIP3 acum. (dBm)",
            "IP1dB_cum_dBm": "IP1dB acum. (dBm)",
            "OP1dB_cum_dBm": "OP1dB acum. (dBm)",
            "Margem_P1dB_dB": "Margem P1dB (dB)",
            "Noise_out_dBm": "Ruído saída (dBm)",
            "SNR_dB": "SNR (dB)",
        }
    )
    st.dataframe(display.style.format(precision=2, na_rep="—"), width="stretch", hide_index=True)

    with st.expander("Resumo completo"):
        st.table(pd.DataFrame({"Parâmetro": list(summary), "Valor": [fmt(v) for v in summary.values()]}))

    # --- Exportação -------------------------------------------------------------
    st.subheader("Exportar")
    col_a, col_b = st.columns(2)
    col_a.download_button(
        "Resultados por estágio (CSV)",
        data=df.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
        file_name="rf_budget_estagios.csv",
        mime="text/csv",
    )
    summary_df = pd.DataFrame({"Parametro": list(summary), "Valor": list(summary.values())})
    col_b.download_button(
        "Resumo da cadeia (CSV)",
        data=summary_df.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
        file_name="rf_budget_resumo.csv",
        mime="text/csv",
    )

    st.caption(
        "Notas: NF definida a T0 = 290 K; impedâncias casadas assumidas; o P1dB em cascata "
        "é uma aproximação. Para resultados de projeto, usar os valores dos datasheets à "
        "frequência de trabalho."
    )


main()
