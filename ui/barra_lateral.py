"""Barra lateral: TODOS os parâmetros globais da análise."""

from __future__ import annotations

import streamlit as st

from sirfa import VERSAO, componentes as cp
from sirfa.parametros import META, Globais
from ui import estado

D = Globais()


def _h(campo: str) -> str:
    lab, un, fonte = META.get(campo, ("", "", ""))
    return fonte


def render() -> Globais:
    ss = st.session_state
    p = estado.presets()
    for lado in ("tx", "rx"):
        pend = ss.pop(f"pend_{lado}_preset", None)
        if pend:
            ss[f"g_{lado}_preset"] = pend
        nomes = list(p[lado])
        if ss.get(f"g_{lado}_preset") not in nomes:
            ss[f"g_{lado}_preset"] = getattr(D, f"{lado}_preset") if getattr(D, f"{lado}_preset") in nomes else nomes[0]

    sb = st.sidebar
    sb.markdown("### Parâmetros globais")
    sb.caption("Valem para todas as páginas.")

    with sb.expander("Cadeias", expanded=True):
        tx_preset = st.selectbox("Cadeia TX", list(p["tx"]), key="g_tx_preset")
        rx_preset = st.selectbox("Cadeia RX", list(p["rx"]), key="g_rx_preset")
        st.caption("Editar, criar e guardar na página «Diagrama de blocos».")

    with sb.expander("Frequências de análise", expanded=False):
        c = st.columns(2)
        f1 = c[0].number_input("f1 (GHz)", 0.5, 20.0, D.f1, 0.05, key="g_f1", help=_h("f1"))
        f2 = c[1].number_input("f2 (GHz)", 0.5, 20.0, D.f2, 0.05, key="g_f2", help=_h("f2"))
        if f2 <= f1:
            st.warning("f2 tem de ser maior do que f1.")

    with sb.expander("TX — ponto de operação", expanded=True):
        nivel = st.radio("Nível ADF4372 (por saída)", cp.ADF_NIVEIS, index=cp.ADF_NIVEIS.index(D.nivel_adf),
                         format_func=lambda v: f"{v:+g} dBm", horizontal=True, key="g_nivel_adf",
                         help=_h("nivel_adf"))
        att_tx = st.select_slider("Atenuação TX (dB)", options=cp.ATT_ESTADOS, value=D.att_tx, key="g_att_tx",
                                  help=_h("att_tx"))
        cam_tx = st.radio("Filtro TX", ["auto", "filtros", "bypass"], horizontal=True, key="g_caminho_tx",
                          format_func=lambda v: {"auto": "Auto", "filtros": "Filtros", "bypass": "Bypass"}[v], help=_h("caminho_tx"))
        suave = st.checkbox("ADF4372 suavizado (250 MHz)", value=D.adf_suave, key="g_adf_suave", help=_h("adf_suave"))
        rl_ant = st.number_input("Return loss da antena TX (dB) — pressuposto", 0.0, 60.0, D.rl_ant_tx, 0.5, key="g_rl_ant_tx",
                                 help=_h("rl_ant_tx"))

    with sb.expander("RX — sinal na antena e filtro", expanded=True):
        cam_rx = st.radio("Filtro RX", ["auto", "filtros", "bypass"], horizontal=True, key="g_caminho_rx",
                          format_func=lambda v: {"auto": "Auto", "filtros": "Filtros", "bypass": "Bypass"}[v], help=_h("caminho_rx"))
        f_comut = st.number_input("Comutação do filtro, TX e RX (GHz)", 0.5, 20.0, D.f_comut, 0.05, key="g_f_comut",
                                  disabled="auto" not in (cam_tx, cam_rx), help=_h("f_comut"))
        modo = st.radio("Origem do sinal na antena RX", ["gama", "radar"], key="g_sinal_modo",
                        format_func=lambda v: "Gama definida" if v == "gama" else "Equação do radar",
                        help="Gama definida: Pin mínimo e máximo escritos aqui. Equação do radar: calculado a "
                             "partir do TX no ponto de operação, das antenas, da RCS e da distância.")
        if modo == "gama":
            pmin, pmax = st.slider("Pin na antena RX (dBm)", -100.0, 10.0, (D.pin_min, D.pin_max), 0.5,
                                   key="g_pin")
        else:
            pmin, pmax = ss.get("g_pin", (D.pin_min, D.pin_max))
            st.caption("Pin calculado com os parâmetros de «Ligação pelo ar».")

    with sb.expander("Ligação pelo ar (equação do radar)", expanded=modo == "radar"):
        c = st.columns(2)
        dist = c[0].number_input("Distância (mm)", 1.0, 1000.0, D.dist_mm, 1.0, key="g_dist_mm", help=_h("dist_mm"))
        tol_d = c[1].number_input("Tolerância ± (mm)", 0.0, 100.0, D.dist_tol_mm, 0.5, key="g_dist_tol_mm",
                                  help=_h("dist_tol_mm"))
        c = st.columns(2)
        gmax = c[0].number_input("G antenas máx. (dBi)", -10.0, 25.0, D.g_ant_max, 0.5, key="g_g_ant_max",
                                 help=_h("g_ant_max"))
        gmin = c[1].number_input("G antenas mín. (dBi)", -10.0, 25.0, D.g_ant_min, 0.5, key="g_g_ant_min",
                                 help=_h("g_ant_min"))
        c = st.columns(2)
        rmax = c[0].number_input("RCS máx. (dBsm)", -80.0, 0.0, D.rcs_max, 0.5, key="g_rcs_max", help=_h("rcs_max"))
        rmin = c[1].number_input("RCS mín. (dBsm)", -80.0, 0.0, D.rcs_min, 0.5, key="g_rcs_min", help=_h("rcs_min"))
        c = st.columns(2)
        dant = c[0].number_input("Antena, maior dimensão (mm)", 1.0, 200.0, D.d_ant_mm, 1.0, key="g_d_ant_mm",
                                 help=_h("d_ant_mm"))
        iso = c[1].number_input("Isolamento TX→RX (dB)", 0.0, 120.0, D.iso_ant, 1.0, key="g_iso_ant",
                                help=_h("iso_ant"))

    with sb.expander("Detetor AD8318 (gama de entrada)", expanded=False):
        c = st.columns(2)
        d1a = c[0].number_input("f1: mín. (dBm)", -80.0, 10.0, D.det1_min, 0.5, key="g_det1_min", help=_h("det1_min"))
        d1b = c[1].number_input("f1: máx. (dBm)", -80.0, 10.0, D.det1_max, 0.5, key="g_det1_max", help=_h("det1_max"))
        c = st.columns(2)
        d2a = c[0].number_input("f2: mín. (dBm)", -80.0, 10.0, D.det2_min, 0.5, key="g_det2_min", help=_h("det2_min"))
        d2b = c[1].number_input("f2: máx. (dBm)", -80.0, 10.0, D.det2_max, 0.5, key="g_det2_max", help=_h("det2_max"))
        st.caption("Entre f1 e f2 (resposta TX) interpola-se linearmente [assunção].")

    with sb.expander("AGC RX", expanded=False):
        modos = {"comum_topo": "Igual nas duas frequências — topo da janela comum",
                 "topo": "Topo da janela (por frequência)", "centro": "Centro da janela (por frequência)",
                 "meio": "Meio da gama do AD8318", "manual": "Manual (igual nas duas)"}
        alvo_modo = st.radio("Alvo no detetor", list(modos), format_func=modos.get, key="g_alvo_modo",
                             help="Janela = alvos para os quais, em toda a gama de Pin, há sempre um estado que "
                                  "põe o detetor a ±tolerância do alvo sem compressão (detetor plano, atenuadores "
                                  "sem saturar). O topo dá menos atenuação e menor NF.")
        alvo_man = st.number_input("Alvo manual (dBm)", -80.0, 10.0, D.alvo_manual, 0.5, key="g_alvo_manual",
                                   disabled=alvo_modo != "manual")
        tol = st.number_input("Tolerância ao alvo (± dB)", 0.1, 3.0, D.tol, 0.05, key="g_tol", help=_h("tol"))
        marg = st.slider("Margem mínima até ao P1dB (dB)", 0.0, 15.0, D.margem_p1db, 0.5, key="g_margem_p1db",
                         help=_h("margem_p1db"))
        regra = st.radio("LNA com bypass", ["prioridade", "nf"], key="g_regra_bypass",
                         format_func=lambda v: "A amplificar enquanto houver margem" if v == "prioridade"
                         else "Menor NF")

    with sb.expander("Ruído", expanded=False):
        c = st.columns(2)
        bpl = c[0].number_input("Banda: início (GHz)", 0.0, 20.0, D.bp_lo, 0.05, key="g_bp_lo", help=_h("bp_lo"))
        bph = c[1].number_input("Banda: fim (GHz)", 0.1, 20.0, D.bp_hi, 0.05, key="g_bp_hi", help=_h("bp_hi"))
        c = st.columns(2)
        bwb = c[0].number_input("Banda em bypass (GHz)", 0.1, 40.0, D.bw_bypass, 0.5, key="g_bw_bypass",
                                help=_h("bw_bypass"))
        snr = c[1].number_input("SNR mínima (dB)", 0.0, 60.0, D.snr_min, 1.0, key="g_snr_min", help=_h("snr_min"))

    with sb.expander("Visualização", expanded=False):
        mostrar = st.checkbox("Mostrar valores nos pontos", value=D.mostrar_valores, key="g_mostrar_valores")

    if sb.button("Repor valores por omissão", width="stretch"):
        for k in [k for k in ss if k.startswith("g_")]:
            del ss[k]
        st.rerun()

    g = Globais(tx_preset=tx_preset, rx_preset=rx_preset, f1=f1, f2=f2, nivel_adf=nivel, att_tx=att_tx,
                caminho_tx=cam_tx, adf_suave=suave, rl_ant_tx=rl_ant, f_comut=f_comut, caminho_rx=cam_rx, sinal_modo=modo, pin_min=pmin, pin_max=pmax,
                dist_mm=dist, dist_tol_mm=tol_d, g_ant_max=gmax, g_ant_min=gmin, rcs_max=rmax, rcs_min=rmin,
                d_ant_mm=dant, iso_ant=iso, det1_min=d1a, det1_max=d1b, det2_min=d2a, det2_max=d2b,
                alvo_modo=alvo_modo, alvo_manual=alvo_man, tol=tol, margem_p1db=marg, regra_bypass=regra,
                bp_lo=bpl, bp_hi=bph, bw_bypass=bwb, snr_min=snr, mostrar_valores=mostrar)
    ss["globais"] = g
    sb.caption(f"SIRFA · versão {VERSAO} · [histórico de alterações]"
               "(https://github.com/JorgeS15/sirfa-rf-budget/blob/main/CHANGELOG.md)")
    return g
