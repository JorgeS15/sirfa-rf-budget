"""Separador «Resposta RX (AGC)» — estado dos atenuadores e do LNA com bypass em função da potência na antena."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

import rx_chain as rc
import sirfa_model as m

DEFAULT_CFG = "2 LNA (LNA 2 com bypass) → 2 ATT"
FREQ_COLORS = ["#1f4e9c", "#c0392b"]
DET_FILL = "rgba(46, 139, 87, 0.10)"
BYP_FILL = "rgba(230, 126, 34, 0.10)"


def _rgba(hex_color: str, a: float) -> str:
    h = hex_color.lstrip("#")
    return f"rgba({int(h[0:2], 16)}, {int(h[2:4], 16)}, {int(h[4:6], 16)}, {a})"


def _runs(xs, flags):
    """Intervalos contínuos de x onde flag é verdadeiro."""
    out, start = [], None
    for x, f in zip(xs, flags):
        if f and start is None:
            start = x
        if not f and start is not None:
            out.append((start, prev))
            start = None
        prev = x
    if start is not None:
        out.append((start, prev))
    return out


def _fmt_runs(runs) -> str:
    if not runs:
        return "nenhum"
    txt = [f"{a:+.1f} a {b:+.1f}" if b > a else f"{a:+.1f}" for a, b in runs]
    return ", ".join(txt[:4]) + (f" … ({len(runs)} troços)" if len(runs) > 4 else "")


def render(P: dict, res: dict, corners: list[str]) -> None:
    ss = st.session_state
    if "rx_cfgs" not in ss:
        ss["rx_cfgs"] = rc.load_configs()
        ss["rx_cfg_ver"] = 0
    cfgs: dict = ss["rx_cfgs"]

    st.subheader("Resposta RX com AGC — em função da potência na antena")
    st.write("Para cada potência na antena RX, o AGC escolhe o estado dos atenuadores (um só controlo, igual "
             "em todos) e, se a cadeia tiver um «HMC8410 com bypass», se esse LNA fica ligado ou em bypass. "
             "Objetivo: o sinal no detetor num alvo ajustável (ver «Alvo no detetor»). A cadeia vem das configurações guardadas "
             "no separador «Cadeia RX (ruído)» (versão guardada). Valores típicos dos datasheets, com mínimo e "
             "máximo como banda.")

    c1, c2, c3 = st.columns([3, 2, 2])
    cfg = ss.get("rx_cfg_active") or next(iter(cfgs))
    if cfg not in cfgs:
        cfg = next(iter(cfgs))
    c1.markdown(f"**Cadeia RX:** {cfg}")
    c1.caption("Muda na barra lateral (global). Usa a versão guardada; edita no separador «Cadeia RX (ruído)».")
    pin_rng = c2.slider("Potência na antena RX (dBm)", -100.0, 10.0, (-60.0, -20.0), 0.5, key="agc_rx_pin")
    byp_default = 1 if P[corners[0]].get("rx_bypass", 0) >= 0.5 else 0
    path = c3.radio("Caminho do filtro RX", ["Passa-banda", "Bypass"], index=byp_default, horizontal=True,
                    key="agc_rx_path")
    rows = rc.clean_rows(cfgs[cfg])
    has_att, has_byp = rc.has_attenuator(rows), rc.has_lna_bypass(rows)
    n_att = sum(1 for r in rows if r["Bloco"] == "HMC425A (atenuador)")
    lna_nome = next((r.get("Etiqueta") or "LNA 2" for r in rows if r["Bloco"] in rc._BYPASS_BLOCOS),
                    "LNA 2")

    d1, d2, d3, d4 = st.columns([1.3, 2.2, 2, 2])
    agc_on = d1.toggle("AGC ativo", value=True, key="agc_rx_on")
    if agc_on:
        regra_lbl = d2.radio(
            f"Regra para o {lna_nome} (com bypass)", [f"{lna_nome} a amplificar enquanto houver margem", "Menor NF"],
            key="agc_rx_regra", disabled=not has_byp,
            help="«LNA ligado enquanto houver margem»: o LNA só passa a bypass quando a margem até ao P1dB "
                 "(pior caso) fica abaixo do mínimo pedido — uma única comutação. «Menor NF»: escolhe a "
                 "combinação de menor NF; pode comutar mais do que uma vez ao longo de Pin.")
        regra = "nf" if regra_lbl == "Menor NF" else "prioridade"
        backoff = d3.slider("Margem mínima até ao P1dB (dB)", 0.0, 15.0, 0.0, 0.5, key="agc_rx_backoff",
                            help="0 dB = só se exige que nenhum andar passe o P1dB no pior caso (P1dB mín. "
                                 "do datasheet, ganhos máx.). Valores maiores afastam o ponto de operação "
                                 "da compressão (escolha tua; o datasheet não impõe nenhum).")
        manual = None
    else:
        regra, backoff = "prioridade", 0.0
        st_att = d2.select_slider("Estado dos atenuadores (dB, cada)", options=rc.ATT_STATES, value=0.0,
                                  disabled=not has_att, key="agc_rx_att_man")
        lna_b = d3.toggle(f"{lna_nome} em bypass (não amplifica)", value=False, disabled=not has_byp, key="agc_rx_lna_man")
        manual = (st_att if has_att else 0.0, bool(lna_b) and has_byp)
    tol = 0.5
    d4.caption(f"Tolerância ao alvo ±{tol:g} dB. {n_att} atenuador(es) com o mesmo estado → passo de "
               f"{0.5 * max(n_att, 1):g} dB na atenuação total.")

    if not rows:
        st.warning("A configuração não tem blocos.")
        return

    pins = np.round(np.arange(pin_rng[0], pin_rng[1] + 0.25, 0.5), 2).tolist()
    pairs = [(corners[0], corners[1]), (corners[2], corners[3])]
    freqs = [P[a]["freq"] for a, _ in pairs]

    # ------------------------------------------------------------- alvo do detetor
    Q, CANDS, JAN, COV = [], [], [], []
    for (cmax, _), f in zip(pairs, freqs):
        q = dict(P[cmax])
        q["rx_bypass"] = 1.0 if path == "Bypass" else 0.0
        cands = rc.precompute_states(rows, f, q)
        Q.append(q)
        CANDS.append(cands)
        JAN.append(rc.target_window(cands, pins, q["det_min"], q["det_max"], tol=tol, backoff=backoff))
    # cobertura numa grelha comum (para o melhor alvo quando não há janela)
    g_lo = max(q_["det_min"] for q_ in Q)
    g_hi = min(q_["det_max"] for q_ in Q)
    for q_, c_ in zip(Q, CANDS):
        COV.append(rc.target_coverage(c_, pins, g_lo + tol, g_hi - tol, tol=tol, backoff=backoff)
                   if g_hi - g_lo >= 2 * tol else None)
    st.markdown("**Alvo no detetor**")
    COMUM = rc.intersect_windows(*JAN)
    a1, a2, a3 = st.columns([2.4, 1.3, 1.3])
    alvo_modo = a1.radio(
        "Como escolher o alvo",
        ["Igual em todas as frequências — topo da janela comum", "Topo da janela (por frequência)",
         "Centro da janela (por frequência)", "Meio da gama do AD8318", "Manual"],
        key="agc_rx_alvo_modo",
        help="Janela sem saturação = alvos para os quais, em todo o intervalo de Pin escolhido, existe sempre "
             f"um estado que põe o detetor a ±{tol:g} dB do alvo sem compressão: o detetor fica plano e os "
             "atenuadores nunca ficam presos em 0 ou 31,5 dB. Janela comum = interseção das janelas das "
             "frequências (o mesmo alvo serve em todas). O topo é o alvo mais alto possível: menos atenuação "
             "(menor NF) e sinal mais acima da fuga pelo switch e do ruído.")

    def _topo(jan):
        if not jan:
            return None
        lo, hi = max(jan, key=lambda ab: ab[1] - ab[0])
        t = math.floor(hi * 2 + 1e-9) / 2
        return t if t >= lo - 1e-9 else round((lo + hi) / 2, 2)

    def _centro(jan):
        if not jan:
            return None
        lo, hi = max(jan, key=lambda ab: ab[1] - ab[0])
        return math.floor(((lo + hi) / 2) * 2) / 2

    igual_manual = False
    if alvo_modo == "Manual":
        igual_manual = a1.checkbox("Mesmo alvo em todas as frequências", value=True, key="agc_rx_alvo_igual")
    t_comum = _topo(COMUM)
    best_comum = rc.best_target(COV) if all(c is not None for c in COV) and COV else None
    targets, sem_janela = [], []
    for k, (q, jan, col_w, f) in enumerate(zip(Q, JAN, (a2, a3), freqs)):
        mid = (q["det_min"] + q["det_max"]) / 2
        if alvo_modo.startswith("Igual"):
            if t_comum is None:
                sem_janela.append(f)
                t = best_comum[0] if best_comum else mid
            else:
                t = t_comum
        elif alvo_modo.startswith("Topo") or alvo_modo.startswith("Centro"):
            t = (_topo if alvo_modo.startswith("Topo") else _centro)(jan)
            if t is None:
                sem_janela.append(f)
                tk, nk = rc.target_coverage(CANDS[k], pins, q["det_min"] + tol, q["det_max"] - tol, tol=tol,
                                            backoff=backoff)
                t = float(tk[np.flatnonzero(nk == nk.max())[-1]])
        elif alvo_modo == "Manual":
            dflt = t_comum if t_comum is not None else (_topo(jan) or mid)
            if igual_manual and k > 0:
                t = targets[0]
            else:
                lbl = "Alvo (dBm)" if igual_manual else f"Alvo a {f:g} GHz (dBm)"
                t = col_w.number_input(lbl, -80.0, 20.0, float(dflt), 0.5, key=f"agc_rx_alvo_{k}_{igual_manual}")
        else:
            t = mid
        targets.append(t)
        jtxt = ("; ".join(f"{a_:+.1f} a {b_:+.1f}" for a_, b_ in jan) + " dBm") if jan else "nenhuma"
        if alvo_modo != "Manual" or (igual_manual and k > 0):
            col_w.metric(f"Alvo a {f:g} GHz", f"{t:+.1f} dBm")
        col_w.caption(f"Janela sem saturação: {jtxt}")
        if not (q["det_min"] <= t <= q["det_max"]):
            col_w.warning(f"Alvo fora da gama do AD8318 a {f:g} GHz ({q['det_min']:g} a {q['det_max']:+g} dBm).")
    ctxt = ("; ".join(f"{a_:+.1f} a {b_:+.1f}" for a_, b_ in COMUM) + " dBm") if COMUM else "nenhuma"
    a1.caption(f"Janela comum às frequências: {ctxt}")
    if sem_janela:
        st.warning("Sem janela " + ("comum" if alvo_modo.startswith("Igual") else
                                    "a " + ", ".join(f"{f:g} GHz" for f in sem_janela))
                   + f": não há nenhum alvo que deixe o detetor plano, sem compressão, em toda a gama de Pin (motivo abaixo). "
                   f"Usado o alvo que "
                   f"acerta no maior número de pontos de Pin (de {len(pins)} por frequência); nos restantes o "
                   "detetor sai do alvo. Para mexer no alvo à mão, escolhe «Manual».")
    if any(not j for j in JAN):
        motivos, ha_comp = [], False
        for q_, c_, j_, f_ in zip(Q, CANDS, JAN, freqs):
            if j_:
                continue
            d = rc.diagnose(c_, pins, q_["det_min"], q_["det_max"], backoff=backoff)
            partes = []
            if d["compressão"]:
                ha_comp = True
                partes.append(f"com Pin ≥ {min(d['compressão']):+.1f} dBm o {d['andar']} passa o P1dB (pior caso"
                              + (f", margem mínima {backoff:g} dB" if backoff > 0 else "")
                              + ") e os atenuadores, por estarem depois dele, não o protegem")
            if d["fraco"]:
                partes.append(f"com Pin ≤ {max(d['fraco']):+.1f} dBm o sinal não chega ao mínimo do AD8318 "
                              f"({q_['det_min']:g} dBm) nem com os atenuadores a 0 dB")
            if d["forte"]:
                partes.append(f"com Pin ≥ {min(d['forte']):+.1f} dBm o sinal passa o máximo do AD8318 mesmo com "
                              "a atenuação máxima")
            if not partes:
                partes.append("não há um alvo único que sirva a todos os Pin dentro da tolerância")
            motivos.append(f"**{f_:g} GHz:** " + "; ".join(partes) + ".")
        st.info("Porque não há janela — " + " ".join(motivos)
                + (" O modelo é linear: nos gráficos o detetor continua plano nesses pontos, mas na realidade o "
                   "amplificador estaria comprimido (linha «Margem P1dB» abaixo de 0, zona vermelha)." if ha_comp else "")
                + " Estreita a gama de Pin, muda a configuração (ex.: atenuador antes do amplificador que comprime, "
                  "ou bypass) ou ajusta a margem mínima.")

    fig = make_subplots(rows=5, cols=2, shared_xaxes=True, vertical_spacing=0.045, horizontal_spacing=0.07,
                        subplot_titles=[f"{f:g} GHz" for f in freqs] + [""] * 8)
    resumo, avisos_all = [], []
    for col, ((cmax, _), f, colr) in enumerate(zip(pairs, freqs, FREQ_COLORS), start=1):
        q, cands, target, jan = Q[col - 1], CANDS[col - 1], targets[col - 1], JAN[col - 1]
        R = rc.agc_vs_pin(cands, pins, target, q["det_min"], q["det_max"], tol=tol, manual=manual,
                          regra=regra, backoff=backoff)
        leak = res[cmax].leak_sw_det                 # TX no caso máx. → fuga mais alta (pior caso)
        leak_lo = res[pairs[col - 1][1]].leak_sw_det
        x = [r["pin"] for r in R]
        att = [r["att"] for r in R]
        byp = [r["lna_bypass"] for r in R]
        dt = [r["det"]["typ"] for r in R]
        dmin = [r["det"]["min"] for r in R]
        dmax = [r["det"]["max"] for r in R]
        tot = [m.psum_db(r["det"]["typ"], r["ruido"]["typ"], leak) for r in R]
        nft = [r["nf"]["typ"] for r in R]
        nfb = [r["nf"]["melhor"] for r in R]
        nfw = [r["nf"]["pior"] for r in R]
        snt = [r["snr"]["typ"] for r in R]
        snw = [r["snr"]["pior"] for r in R]
        s2l = [r["det"]["typ"] - leak for r in R]
        s2l_w = [r["det"]["min"] - leak for r in R]
        mg = [r["margem"] for r in R]
        est = [r["estado"] for r in R]
        crit = [r["critico"] for r in R]
        cod = [r["codigo"] for r in R]
        show = col == 1

        # zonas com o LNA em bypass
        for a, b_ in _runs(x, byp):
            for rr in range(1, 6):
                fig.add_vrect(x0=a - 0.25, x1=b_ + 0.25, fillcolor=BYP_FILL, line_width=0, layer="below",
                              row=rr, col=col)
            fig.add_annotation(x=(a + b_) / 2, y=1.0, yref="y domain", text=f"{lna_nome} em bypass",
                               showarrow=False, font=dict(size=10, color="#d35400"), yanchor="bottom",
                               row=1, col=col)
        # problemas
        bad = [not e.startswith("OK") for e in est]
        for a, b_ in _runs(x, bad):
            for rr in (2, 5):
                fig.add_vrect(x0=a - 0.25, x1=b_ + 0.25, fillcolor="rgba(200,0,0,0.08)", line_width=0,
                              layer="below", row=rr, col=col)

        # 1. estado dos atenuadores
        fig.add_trace(go.Scatter(
            x=x, y=att, mode="lines", line=dict(color=colr, width=2.5, shape="hv"),
            name="estado de cada atenuador", legendgroup="att", showlegend=show,
            customdata=np.stack([cod, [r["att_total"] for r in R], [f"{lna_nome} em BYPASS (não amplifica)" if b else f"{lna_nome} a amplificar" for b in byp]],
                                axis=1),
            hovertemplate="Pin %{x:.1f} dBm<br>estado %{y:.1f} dB (código %{customdata[0]}, "
                          "total %{customdata[1]} dB)<br>%{customdata[2]}<extra></extra>"),
            row=1, col=col)
        # 2. detetor
        fig.add_hrect(y0=q["det_min"], y1=q["det_max"], fillcolor=DET_FILL, line_width=0, layer="below",
                      row=2, col=col)
        fig.add_trace(go.Scatter(x=x, y=dmax, mode="lines", line=dict(width=0), showlegend=False,
                                 hoverinfo="skip"), row=2, col=col)
        fig.add_trace(go.Scatter(x=x, y=dmin, mode="lines", line=dict(width=0), fill="tonexty",
                                 fillcolor=_rgba(colr, 0.15), showlegend=False, hoverinfo="skip"), row=2, col=col)
        fig.add_trace(go.Scatter(
            x=x, y=dt, mode="lines", line=dict(color=colr, width=2.5), name="sinal no detetor (típ.; banda = sem realimentação)",
            legendgroup="det", showlegend=show, customdata=np.stack([dmin, dmax, est], axis=1),
            hovertemplate="sinal %{y:.1f} dBm (mín. %{customdata[0]:.1f}, máx. %{customdata[1]:.1f})"
                          "<br>%{customdata[2]}<extra></extra>"), row=2, col=col)
        fig.add_trace(go.Scatter(x=x, y=tot, mode="lines", line=dict(color="#555", width=1.5, dash="dash"),
                                 name="total: sinal ⊕ ruído ⊕ fuga", legendgroup="tot", showlegend=show,
                                 hovertemplate="total %{y:.1f} dBm<extra></extra>"), row=2, col=col)
        fig.add_trace(go.Scatter(x=x, y=[r["ruido"]["typ"] for r in R], mode="lines",
                                 line=dict(color="#999", width=1.5, dash="dot"), name="ruído no detetor (típ.)",
                                 legendgroup="nz", showlegend=show,
                                 hovertemplate="ruído %{y:.1f} dBm<extra></extra>"), row=2, col=col)
        fig.add_hline(y=leak, line=dict(color="#e67e22", dash="dashdot", width=1.5), row=2, col=col,
                      annotation_text=f"fuga {leak:+.1f} (TX máx.; mín. {leak_lo:+.1f})", annotation_position="bottom right",
                      annotation_font_size=9)
        for a_, b_ in jan:
            fig.add_hrect(y0=a_, y1=b_, fillcolor="rgba(31, 78, 156, 0.07)", line=dict(color="rgba(31,78,156,0.35)",
                          width=1, dash="dot"), layer="below", row=2, col=col)
        fig.add_hline(y=target, line=dict(color="#2e8b57", width=1), row=2, col=col,
                      annotation_text=f"alvo {target:+.1f}", annotation_position="top left", annotation_font_size=9)
        # 3. NF
        fig.add_trace(go.Scatter(x=x, y=nfw, mode="lines", line=dict(width=0), showlegend=False,
                                 hoverinfo="skip"), row=3, col=col)
        fig.add_trace(go.Scatter(x=x, y=nfb, mode="lines", line=dict(width=0), fill="tonexty",
                                 fillcolor=_rgba(colr, 0.15), showlegend=False, hoverinfo="skip"), row=3, col=col)
        fig.add_trace(go.Scatter(x=x, y=nft, mode="lines", line=dict(color=colr, width=2.2), name="NF (típ.)",
                                 legendgroup="nf", showlegend=show, customdata=np.stack([nfb, nfw], axis=1),
                                 hovertemplate="NF %{y:.2f} dB (melhor %{customdata[0]:.2f}, pior "
                                               "%{customdata[1]:.2f})<extra></extra>"), row=3, col=col)
        # 4. SNR
        fig.add_trace(go.Scatter(x=x, y=snt, mode="lines", line=dict(color=colr, width=2.2), name="SNR (típ.)",
                                 legendgroup="snr", showlegend=show, customdata=snw,
                                 hovertemplate="SNR %{y:.1f} dB (pior %{customdata:.1f})<extra></extra>"),
                      row=4, col=col)
        fig.add_trace(go.Scatter(x=x, y=s2l, mode="lines", line=dict(color="#e67e22", width=1.8, dash="dot"),
                                 name="sinal − fuga (típ.)", legendgroup="s2l", showlegend=show, customdata=s2l_w,
                                 hovertemplate="sinal − fuga %{y:.1f} dB (pior %{customdata:.1f})<extra></extra>"),
                      row=4, col=col)
        fig.add_hline(y=q.get("snr_min", 10.0), line=dict(color="#999", dash="dot"), row=4, col=col)
        # 5. margem
        fig.add_trace(go.Scatter(x=x, y=mg, mode="lines", line=dict(color=colr, width=2.2),
                                 name="margem até ao P1dB (pior caso)", legendgroup="mg", showlegend=show,
                                 customdata=crit, hovertemplate="margem %{y:.1f} dB (%{customdata})<extra></extra>"),
                      row=5, col=col)
        fig.add_hline(y=0, line=dict(color="#222", width=1.5, dash="dash"), row=5, col=col)
        if backoff > 0:
            fig.add_hline(y=backoff, line=dict(color="#888", width=1, dash="dot"), row=5, col=col)

        # eixos estáticos (não mudam com o AGC/manual)
        all_g = [c["g"][k] for c in cands for k in ("min", "max")]
        fig.update_yaxes(range=[-1, 32.5], row=1, col=col)
        lo_d = min(q["det_min"] - 10, pin_rng[0] + min(all_g)) if not agc_on else q["det_min"] - 25
        hi_d = max(q["det_max"] + 6, pin_rng[1] + max(all_g)) if not agc_on else q["det_max"] + 6
        fig.update_yaxes(range=[max(lo_d, q["det_min"] - 40), min(hi_d, q["det_max"] + 40)], row=2, col=col)
        nf_hi = max(c["nf"]["pior"] for c in cands)
        fig.update_yaxes(range=[0, min(nf_hi, 40) * 1.05 + 0.5], row=3, col=col)
        ktb = cands[0]["ktb"]
        sn_lo = pin_rng[0] - ktb - min(nf_hi, 40)
        sn_hi = pin_rng[1] - ktb
        fig.update_yaxes(range=[min(sn_lo, s2l and min(s2l), 0) - 3, max(sn_hi, max(s2l)) + 3], row=4, col=col)
        m_lo = min(c["marg0"] for c in cands if math.isfinite(c["marg0"])) - pin_rng[1] \
            if any(math.isfinite(c["marg0"]) for c in cands) else -5
        m_hi = max(c["marg0"] for c in cands if math.isfinite(c["marg0"])) - pin_rng[0] \
            if any(math.isfinite(c["marg0"]) for c in cands) else 5
        fig.update_yaxes(range=[max(min(m_lo, -2), -40) - 2, min(m_hi, 80) + 2], row=5, col=col)

        # resumo
        sw_pts = [b["pin"] for a, b in zip(R, R[1:]) if a["lna_bypass"] != b["lna_bypass"]]
        ok_pins = [r["pin"] for r in R if r["estado"] == "OK"]
        probs = sorted({e for e in est if e != "OK"})
        resumo.append({
            "Freq. (GHz)": f"{f:g}",
            "Alvo no detetor (dBm)": f"{target:+.1f}",
            "Pin com detetor na gama e sem compressão (dBm)": _fmt_runs(_runs(x, [e.startswith("OK") for e in est])),
            "Pin onde o LNA comuta para bypass (dBm)": (", ".join(f"{v:+.1f}" for v in sw_pts) if sw_pts
                                                      else ("sem comutação" if has_byp else "—")),
            "Estado dos ATT (dB, cada)": f"{min(att):g} a {max(att):g}",
            "NF típ. (dB)": f"{min(nft):.2f} a {max(nft):.2f}",
            "SNR típ. mínima (dB)": f"{min(snt):.1f}",
            "Sinal − fuga mín. típ. [pior] (dB)": f"{min(s2l):.1f} [{min(s2l_w):.1f}]",
            "Margem P1dB mín. (dB)": f"{min(mg):.1f}",
            "Problemas": "; ".join(f"{p_} ({sum(1 for e in est if e == p_)} pontos)" for p_ in probs) or "—",
        })
        an = rc.analyse(rows, f, 0.0, q, {"max": 0.0, "min": 0.0})
        avisos_all += [f"{f:g} GHz — {a}" for a in an["avisos"]]

    for rr, t in ((1, "ATT (dB, cada)"), (2, "Detetor (dBm)"), (3, "NF (dB)"), (4, "SNR (dB)"),
                  (5, "Margem P1dB (dB)")):
        fig.update_yaxes(title_text=t, row=rr, col=1)
    fig.update_xaxes(title_text="Potência na antena RX (dBm)", row=5)
    fig.update_xaxes(gridcolor="#eee", range=[pin_rng[0] - 0.5, pin_rng[1] + 0.5])
    fig.update_yaxes(gridcolor="#eee")
    fig.update_layout(height=1250, plot_bgcolor="white", hovermode="x unified",
                      margin=dict(l=60, r=20, t=90, b=60),
                      legend=dict(orientation="h", y=1.04, x=0.5, xanchor="center", yanchor="bottom"))
    st.plotly_chart(fig, width="stretch")
    st.caption("Zona laranja = LNA com bypass em bypass (não amplifica); sem zona laranja, está a amplificar; faixa azul pontilhada (linha 2) = janela de alvos sem saturação; zona vermelha clara (linhas 2 e 5) = pontos com problema (compressão ou detetor fora da gama). "
               "Linha 2: sinal no detetor (típ.); a banda é onde ficaria com os mesmos estados se os ganhos fossem os "
               "mín./máx. dos datasheets — um AGC em malha fechada mede o detetor e corrige isso mudando o estado. "
               "Tracejado = total com ruído e fuga pelo switch RX/TX; alvo e gama do AD8318 (verde). A fuga usa o TX "
               "no caso máx. dos pressupostos (a mais alta). Linha 4: SNR (pior caso no hover); laranja pontilhado = "
               "sinal − fuga (pior caso no hover); cinzento = SNR mínima dos pressupostos. Linha 5: margem até ao P1dB do andar mais apertado (pior caso: P1dB mín., ganhos "
               "máx.); abaixo de 0 há compressão.")

    st.markdown("**Resumo**")
    st.dataframe(pd.DataFrame(resumo), width="stretch", hide_index=True)
    st.caption("O AGC decide com os valores típicos (detetor no alvo) e com o pior caso para a compressão. "
               "Sem histerese: a comutação do LNA aparece num só ponto de Pin. A fuga pelo switch RX/TX é a do "
               "modelo principal, com o TX no ponto de operação dos pressupostos.")
    for a in sorted(set(avisos_all)):
        st.caption("⚠ " + a)
