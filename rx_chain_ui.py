"""Separador «Cadeia RX (ruído)» — interface do módulo rx_chain."""

from __future__ import annotations

import json
import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

import rx_chain as rc

PALETTE = ["#1f4e9c", "#b7950b", "#16a085", "#8e44ad", "#c0392b", "#2c3e50", "#7f8c8d", "#d35400"]
FREQ_COLORS = ["#1f4e9c", "#c0392b"]
DET_FILL = "rgba(46, 139, 87, 0.10)"
STATES = [i * 0.5 for i in range(64)]


def _rgba(hex_color: str, a: float) -> str:
    h = hex_color.lstrip("#")
    return f"rgba({int(h[0:2], 16)}, {int(h[2:4], 16)}, {int(h[4:6], 16)}, {a})"


def _fmt(v: float, nd: int = 1, sign: bool = False) -> str:
    if v is None or (isinstance(v, float) and not math.isfinite(v)):
        return "—"
    return f"{v:+.{nd}f}" if sign else f"{v:.{nd}f}"


def _rows_from_editor(df: pd.DataFrame) -> list[dict]:
    d = df.copy()
    if "Pos." in d:
        d["Pos."] = pd.to_numeric(d["Pos."], errors="coerce")
        d["_o"] = range(len(d))
        d = d.sort_values(["Pos.", "_o"], na_position="last").drop(columns=["_o"])
    return rc.clean_rows(d.drop(columns=["Pos."], errors="ignore").to_dict("records"))


def _editor_df(rows: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(rows, columns=["Bloco", "Etiqueta", "G (dB)", "NF (dB)", "OP1dB (dBm)"])
    for k in ("G (dB)", "NF (dB)", "OP1dB (dBm)"):
        df[k] = pd.to_numeric(df[k], errors="coerce").astype(float)
    df["Etiqueta"] = df["Etiqueta"].fillna("")
    df.insert(0, "Pos.", range(1, len(df) + 1))
    return df


def render(P: dict, res: dict, corners: list[str], corner_label) -> None:
    ss = st.session_state
    if "rx_cfgs" not in ss:
        ss["rx_cfgs"] = rc.load_configs()
        ss["rx_cfg_ver"] = 0
    cfgs: dict = ss["rx_cfgs"]

    st.subheader("Cadeia RX configurável — níveis, figura de ruído e compressão")
    st.write("Monta a cadeia RX andar a andar, guarda várias configurações e compara-as. Os valores de cada "
             "componente vêm dos datasheets e ficheiros S da pasta Componentes (típico, com mínimo e máximo "
             "como banda onde o datasheet os dá). Usa as duas frequências dos gráficos (pressupostos) e o sinal "
             "na antena RX da barra lateral. As fórmulas e as fontes estão no fim do separador.")

    # ------------------------------------------------------------------ configurações
    active = ss["rx_cfg_active"]
    c1, c2 = st.columns([3, 2])
    c1.markdown(f"**Configuração ativa:** {active}")
    c1.caption("Escolhe a configuração na barra lateral (é global: vale também para «Resposta RX (AGC)»).")
    ver = ss["rx_cfg_ver"]
    with c2:
        new_name = st.text_input("Nome (para «Guardar como nova» / «Renomear»)", key="rx_cfg_newname",
                                 placeholder="ex.: 2 LNA — ATT a meio")

    st.caption("Edita a tabela: escolhe o bloco em cada linha, muda «Pos.» para reordenar e usa as linhas "
               "vazias no fim para acrescentar. As colunas G / NF / OP1dB só contam para o bloco «Genérico». "
               "As alterações entram logo nas contas; «Guardar» grava-as no ficheiro configs_rx.json.")
    ed = st.data_editor(
        _editor_df(cfgs[active]), key=f"rx_ed_{active}_{ver}", num_rows="dynamic", width="stretch",
        hide_index=True,
        column_config={
            "Pos.": st.column_config.NumberColumn("Pos.", min_value=0, step=1, width="small"),
            "Bloco": st.column_config.SelectboxColumn("Bloco", options=rc.TIPOS, required=True, width="large"),
            "Etiqueta": st.column_config.TextColumn("Etiqueta", width="medium"),
            "G (dB)": st.column_config.NumberColumn("G (dB)", help="Só para «Genérico» (perda = negativo)"),
            "NF (dB)": st.column_config.NumberColumn("NF (dB)", help="Só para «Genérico». Vazio = passivo (NF = perda)"),
            "OP1dB (dBm)": st.column_config.NumberColumn("OP1dB (dBm)", help="Só para «Genérico». Vazio = linear"),
        })
    rows = _rows_from_editor(ed)
    dirty = rows != rc.clean_rows(cfgs[active])

    b = st.columns(6)
    msg = None
    if b[0].button("Guardar", disabled=not dirty, key="rx_b_save"):
        cfgs[active] = rows
        msg = rc.save_configs(cfgs) or f"«{active}» guardada."
        ss["rx_cfg_ver"] += 1
    if b[1].button("Guardar como nova", key="rx_b_new"):
        nm = (new_name or "").strip()
        if not nm or nm in cfgs:
            msg = "Escreve um nome novo (que ainda não exista)."
        else:
            cfgs[nm] = rows
            msg = rc.save_configs(cfgs) or f"«{nm}» criada."
            ss["rx_cfg_pending"] = nm
            ss["rx_cfg_ver"] += 1
    if b[2].button("Renomear", key="rx_b_ren"):
        nm = (new_name or "").strip()
        if not nm or nm in cfgs:
            msg = "Escreve um nome novo (que ainda não exista)."
        else:
            cfgs[nm] = cfgs.pop(active)
            msg = rc.save_configs(cfgs) or f"Renomeada para «{nm}»."
            ss["rx_cfg_pending"] = nm
            ss["rx_cfg_ver"] += 1
    if b[3].button("Apagar", disabled=len(cfgs) <= 1, key="rx_b_del"):
        cfgs.pop(active)
        msg = rc.save_configs(cfgs) or f"«{active}» apagada."
        ss["rx_cfg_pending"] = next(iter(cfgs))
        ss["rx_cfg_ver"] += 1
    if b[4].button("Repor exemplos", key="rx_b_reset",
                   help="Volta às configurações de exemplo (apaga as tuas do ficheiro)."):
        ss["rx_cfgs"] = json.loads(json.dumps(rc.DEFAULT_CONFIGS))
        msg = rc.save_configs(ss["rx_cfgs"]) or "Exemplos repostos."
        ss["rx_cfg_pending"] = next(iter(ss["rx_cfgs"]))
        ss["rx_cfg_ver"] += 1
    b[5].download_button("Exportar (JSON)", json.dumps(cfgs, ensure_ascii=False, indent=1).encode("utf-8"),
                         "configs_rx.json", "application/json", key="rx_b_exp")
    if msg:
        ss["rx_cfg_msg"] = msg
        st.rerun()
    if m_ := ss.pop("rx_cfg_msg", None):
        st.success(m_)
    if dirty:
        st.caption("⚠ Há alterações por guardar nesta configuração (já entram nas contas abaixo).")
    up = st.file_uploader("Importar configurações (JSON)", type=["json"], key="rx_cfg_up")
    if up is not None and ss.get("rx_cfg_up_last") != (up.name, up.size):
        ss["rx_cfg_up_last"] = (up.name, up.size)
        try:
            data = json.load(up)
            new = {k: rc.clean_rows(v) for k, v in data.items() if isinstance(v, list)}
            if not new:
                raise ValueError("ficheiro sem configurações")
            cfgs.update(new)
            ss["rx_cfg_msg"] = rc.save_configs(cfgs) or f"Importadas: {', '.join(new)}."
            ss["rx_cfg_ver"] += 1
            st.rerun()
        except (ValueError, AttributeError) as e:
            st.error(f"Não foi possível ler: {e}")

    if not rows:
        st.warning("A configuração não tem blocos.")
        return

    # ------------------------------------------------------------------ dados comuns
    pairs = [(corners[0], corners[1]), (corners[2], corners[3])]
    freqs = [P[a]["freq"] for a, _ in pairs]
    pin = [{"max": res[a].interfaces[10], "min": res[b_].interfaces[10]} for a, b_ in pairs]
    leak = [{"max": res[a].leak_sw_det, "min": res[b_].leak_sw_det} for a, b_ in pairs]
    colors = FREQ_COLORS
    has_att = rc.has_attenuator(rows)
    has_byp = rc.has_lna_bypass(rows)

    st.divider()
    sc = st.columns([2, 1.2, 3])
    att_sel = sc[0].select_slider("Estado dos atenuadores (dB, cada) para a NF ao longo da cadeia e a tabela",
                                  options=STATES, value=0.0, disabled=not has_att, key="rx_att_sel")
    lnab = sc[1].radio("LNA com bypass", ["A amplificar", "Em bypass"], key="rx_lnab", disabled=not has_byp,
                       help="Só para blocos «HMC8410 com bypass». Aplica-se a todos os gráficos deste separador.") \
        == "Em bypass"
    sc[2].info(f"Sinal na antena RX (barra lateral): {freqs[0]:g} GHz de {pin[0]['min']:+.1f} a "
               f"{pin[0]['max']:+.1f} dBm · {freqs[1]:g} GHz de {pin[1]['min']:+.1f} a {pin[1]['max']:+.1f} dBm. "
               f"Filtro RX: {'bypass' if P[corners[0]].get('rx_bypass', 0) >= 0.5 else 'passa-banda'}.")

    # ------------------------------------------------------------------ A. níveis (envolvente)
    st.markdown(f"**Níveis ao longo da cadeia — «{active}»**")
    st.caption("Envolvente, como no gráfico principal: linha cheia = sinal mais forte com o atenuador a 0 dB; "
               "tracejada = sinal mais fraco com o atenuador a 31,5 dB. Linha = típico; zona sombreada = "
               "mínimo–máximo dos ganhos dos datasheets. Traço horizontal preto = P1dB mínimo de cada "
               "amplificador; círculo vermelho = o sinal mais forte passa o P1dB mínimo (pior caso).")
    figA = make_subplots(rows=1, cols=2, subplot_titles=[f"{f:g} GHz" for f in freqs], horizontal_spacing=0.06)
    for col, (f, pi, lk, colr) in enumerate(zip(freqs, pin, leak, colors), start=1):
        q = P[pairs[col - 1][0]]
        a_hi = rc.analyse(rows, f, 0.0, q, pi, lna_bypass=lnab)
        a_lo = rc.analyse(rows, f, 31.5 if has_att else 0.0, q, pi, lna_bypass=lnab)
        x = ["Antena"] + [f"{i + 1}<br>{s['nome']}" for i, s in enumerate(a_hi["stages"])]
        for an, sig, dash, lab in ((a_hi, "max", None, "forte · ATT 0 dB"), (a_lo, "min", "dash", "fraco · ATT máx.")):
            p0 = pi[sig]
            yt = [p0] + [p0 + v for v in an["cum"]["typ"]]
            ymn = [p0] + [p0 + v for v in an["cum"]["min"]]
            ymx = [p0] + [p0 + v for v in an["cum"]["max"]]
            figA.add_trace(go.Scatter(x=x, y=ymx, mode="lines", line=dict(width=0), showlegend=False,
                                      hoverinfo="skip"), row=1, col=col)
            figA.add_trace(go.Scatter(x=x, y=ymn, mode="lines", line=dict(width=0), fill="tonexty",
                                      fillcolor=_rgba(colr, 0.15), showlegend=False, hoverinfo="skip"),
                           row=1, col=col)
            figA.add_trace(go.Scatter(
                x=x, y=yt, mode="lines+markers+text", line=dict(color=colr, width=2.5, dash=dash),
                text=[f"{v:+.1f}" for v in yt], textposition="top center" if sig == "max" else "bottom center",
                textfont=dict(size=9, color=colr), name=lab, legendgroup=lab, showlegend=col == 1,
                customdata=np.stack([ymn, ymx], axis=1),
                hovertemplate="%{x}<br>típ. %{y:.1f} dBm<br>mín. %{customdata[0]:.1f} · máx. %{customdata[1]:.1f}"
                              "<extra>" + lab + "</extra>"), row=1, col=col)
        for i, s in enumerate(a_hi["stages"]):
            if s["OP1"] is not None:
                figA.add_trace(go.Scatter(x=[x[i + 1]], y=[s["OP1"]["min"]], mode="markers",
                                          marker=dict(symbol="line-ew", size=26, line=dict(color="#222", width=2)),
                                          showlegend=False,
                                          hovertemplate=f"{s['nome']}: OP1dB mín. {s['OP1']['min']:.1f} dBm"
                                                        "<extra></extra>"), row=1, col=col)
                if pi["max"] + a_hi["cum"]["max"][i] > s["OP1"]["min"]:
                    figA.add_trace(go.Scatter(x=[x[i + 1]], y=[pi["max"] + a_hi["cum"]["max"][i]], mode="markers",
                                              marker=dict(size=16, color="rgba(0,0,0,0)",
                                                          line=dict(color="#d00", width=2.5)),
                                              showlegend=False, hoverinfo="skip"), row=1, col=col)
        figA.add_hrect(y0=q["det_min"], y1=q["det_max"], fillcolor=DET_FILL, line_width=0, layer="below",
                       annotation_text=f"gama AD8318 {q['det_min']:g} a {q['det_max']:+g}",
                       annotation_position="bottom right", annotation_font_size=10, row=1, col=col)
        nz = a_lo["ruido_det"]["typ"]
        for yv, nm, dash_, cc in ((nz, "ruído no detetor (fraco, ATT máx.)", "dot", "#777"),
                                  (lk["max"], "fuga pelo switch RX/TX (TX caso máx.)", "dashdot", "#e67e22")):
            figA.add_trace(go.Scatter(x=x[-2:], y=[yv, yv], mode="lines+text", text=["", f"{yv:+.1f}"],
                                      textposition="bottom right", textfont=dict(size=9, color=cc),
                                      line=dict(color=cc, dash=dash_, width=2), name=nm, legendgroup=nm,
                                      showlegend=col == 1, hovertemplate=nm + ": %{y:.1f} dBm<extra></extra>"),
                           row=1, col=col)
    figA.update_yaxes(title_text="Potência (dBm)", gridcolor="#eee", zeroline=True, zerolinecolor="#bbb")
    figA.update_xaxes(tickfont=dict(size=10))
    figA.update_layout(height=560, plot_bgcolor="white", hovermode="x unified",
                       margin=dict(l=50, r=20, t=40, b=60),
                       legend=dict(orientation="h", y=-0.2, x=0.5, xanchor="center"))
    st.plotly_chart(figA, width="stretch")

    # ------------------------------------------------------------------ B. NF acumulada
    st.markdown(f"**Figura de ruído acumulada (antena → saída de cada andar), atenuador a {att_sel:g} dB**")
    st.caption("Fórmula de Friis aplicada a cada prefixo da cadeia. Linha = típico; banda = melhor caso "
               "(ganhos máx., NF mín.) a pior caso (ganhos mín., NF máx.).")
    figB = go.Figure()
    for f, pi, colr, (cmax, _) in zip(freqs, pin, colors, pairs):
        an = rc.analyse(rows, f, att_sel, P[cmax], pi, lna_bypass=lnab)
        x = [f"{i + 1}<br>{s['nome']}" for i, s in enumerate(an["stages"])]
        nb, nw, nt = an["nf_cum"]["melhor"], an["nf_cum"]["pior"], an["nf_cum"]["typ"]
        figB.add_trace(go.Scatter(x=x, y=nw, mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip"))
        figB.add_trace(go.Scatter(x=x, y=nb, mode="lines", line=dict(width=0), fill="tonexty",
                                  fillcolor=_rgba(colr, 0.15), showlegend=False, hoverinfo="skip"))
        figB.add_trace(go.Scatter(x=x, y=nt, mode="lines+markers+text", line=dict(color=colr, width=2.5),
                                  text=[f"{v:.2f}" for v in nt], textposition="top center",
                                  textfont=dict(size=9, color=colr), name=f"{f:g} GHz",
                                  customdata=np.stack([nb, nw, an["cum"]["typ"]], axis=1),
                                  hovertemplate="%{x}<br>NF típ. %{y:.2f} dB (melhor %{customdata[0]:.2f}, pior "
                                                "%{customdata[1]:.2f})<br>ganho acumulado %{customdata[2]:.1f} dB"
                                                f"<extra>{f:g} GHz</extra>"))
    figB.update_yaxes(title_text="NF acumulada (dB)", gridcolor="#eee", rangemode="tozero")
    figB.update_layout(height=420, plot_bgcolor="white", hovermode="x unified",
                       margin=dict(l=50, r=20, t=20, b=60),
                       legend=dict(orientation="h", y=-0.25, x=0.5, xanchor="center"))
    st.plotly_chart(figB, width="stretch")

    # ------------------------------------------------------------------ C. comparação vs estado
    st.markdown("**Comparação de configurações em função do estado do atenuador**")
    comp_names = st.multiselect("Configurações a comparar", list(cfgs), default=list(cfgs), key="rx_cmp")
    comp = {}
    for n in comp_names:
        comp[n] = rows if n == active else rc.clean_rows(cfgs[n])
    if active not in comp:
        comp = {active: rows, **comp}
    q_snr = P[corners[0]].get("snr_min", 10.0)
    figC = make_subplots(rows=4, cols=2, shared_xaxes=True, vertical_spacing=0.06, horizontal_spacing=0.07,
                         subplot_titles=[f"{freqs[0]:g} GHz", f"{freqs[1]:g} GHz"] + [""] * 6)
    sweep_rows = []
    for k, (n, rws) in enumerate(comp.items()):
        colr = PALETTE[k % len(PALETTE)]
        sts = STATES if rc.has_attenuator(rws) else [0.0]
        for col, (f, pi, lk, (cmax, cmin)) in enumerate(zip(freqs, pin, leak, pairs), start=1):
            q = P[cmax]
            A = [rc.analyse(rws, f, s, q, pi, lna_bypass=lnab) for s in sts]
            xs = sts if len(sts) > 1 else [0.0, 31.5]
            rep = (lambda v: v if len(sts) > 1 else v * 2)
            nft = rep([a["nf_tot"]["typ"] for a in A])
            nfb = rep([a["nf_tot"]["melhor"] for a in A])
            nfw = rep([a["nf_tot"]["pior"] for a in A])
            snt = rep([a["snr_sinal_min"]["typ"] for a in A])
            snw = rep([a["snr_sinal_min"]["pior"] for a in A])
            snb = rep([a["snr_sinal_min"]["melhor"] for a in A])
            dmx = rep([a["det"]["max"]["typ"] for a in A])
            dmn = rep([a["det"]["min"]["typ"] for a in A])
            s2l = rep([a["det"]["min"]["min"] - lk["max"] for a in A])
            mg = rep([a["critico"]["pior"] if a["critico"] else float("nan") for a in A])
            mgn = rep([a["critico"]["nome"] if a["critico"] else "—" for a in A])
            show = col == 1
            for r_, yb, yw, yt, txt in ((1, nfb, nfw, nft, "NF"), (2, snw, snb, snt, "SNR")):
                figC.add_trace(go.Scatter(x=xs, y=yw, mode="lines", line=dict(width=0), showlegend=False,
                                          hoverinfo="skip", legendgroup=n), row=r_, col=col)
                figC.add_trace(go.Scatter(x=xs, y=yb, mode="lines", line=dict(width=0), fill="tonexty",
                                          fillcolor=_rgba(colr, 0.12), showlegend=False, hoverinfo="skip",
                                          legendgroup=n), row=r_, col=col)
                figC.add_trace(go.Scatter(x=xs, y=yt, mode="lines", line=dict(color=colr, width=2.2), name=n,
                                          legendgroup=n, showlegend=show and r_ == 1,
                                          hovertemplate=f"{txt} típ. %{{y:.2f}} dB<extra>{n}</extra>"),
                               row=r_, col=col)
            figC.add_trace(go.Scatter(x=xs, y=s2l, mode="lines", line=dict(color=colr, width=1.5, dash="dot"),
                                      legendgroup=n, showlegend=False,
                                      hovertemplate="sinal fraco − fuga (pior) %{y:.1f} dB<extra>" + n + "</extra>"),
                           row=2, col=col)
            figC.add_trace(go.Scatter(x=xs, y=dmx, mode="lines", line=dict(color=colr, width=2.2), legendgroup=n,
                                      showlegend=False,
                                      hovertemplate="forte no detetor %{y:.1f} dBm<extra>" + n + "</extra>"),
                           row=3, col=col)
            figC.add_trace(go.Scatter(x=xs, y=dmn, mode="lines", line=dict(color=colr, width=2.2, dash="dash"),
                                      legendgroup=n, showlegend=False,
                                      hovertemplate="fraco no detetor %{y:.1f} dBm<extra>" + n + "</extra>"),
                           row=3, col=col)
            figC.add_trace(go.Scatter(x=xs, y=mg, mode="lines", line=dict(color=colr, width=2.2), legendgroup=n,
                                      showlegend=False, customdata=mgn,
                                      hovertemplate="margem %{y:.1f} dB (%{customdata})<extra>" + n + "</extra>"),
                           row=4, col=col)
            # resumo
            a0 = A[0]
            ok_states = [s for s, a in zip(sts, A)
                         if (a["critico"] is None or a["critico"]["pior"] >= 0)
                         and a["det"]["max"]["max"] <= q["det_max"]]
            sweep_rows.append({
                "Configuração": n, "Freq. (GHz)": f"{f:g}",
                "G a 0 dB típ. [mín.; máx.] (dB)":
                    f"{a0['g_tot']['typ']:.1f} [{a0['g_tot']['min']:.1f}; {a0['g_tot']['max']:.1f}]",
                "NF a 0 dB típ. [melhor; pior] (dB)":
                    f"{a0['nf_tot']['typ']:.2f} [{a0['nf_tot']['melhor']:.2f}; {a0['nf_tot']['pior']:.2f}]",
                "SNR sinal fraco a 0 dB típ. [pior] (dB)":
                    f"{a0['snr_sinal_min']['typ']:.1f} [{a0['snr_sinal_min']['pior']:.1f}]",
                "Sinal fraco − fuga a 0 dB, pior (dB)": f"{a0['det']['min']['min'] - lk['max']:.1f}",
                "IP1dB entrada a 0 dB típ. [pior] (dBm)":
                    f"{_fmt(a0['ip1']['typ'], sign=True)} [{_fmt(a0['ip1']['pior'], sign=True)}]",
                "Andar crítico a 0 dB (margem pior, dB)":
                    (f"{a0['critico']['nome']} ({a0['critico']['pior']:+.1f})" if a0["critico"] else "—"),
                "Atenuação mín. p/ sinal forte (dB)": (f"{min(ok_states):g}" if ok_states else "nenhuma serve"),
            })
        figC.add_hline(y=q_snr, line=dict(color="#999", dash="dot"), row=2, col=1)
        figC.add_hline(y=q_snr, line=dict(color="#999", dash="dot"), row=2, col=2)
    for col, (cmax, _) in enumerate(pairs, start=1):
        q = P[cmax]
        figC.add_hrect(y0=q["det_min"], y1=q["det_max"], fillcolor=DET_FILL, line_width=0, layer="below",
                       row=3, col=col)
        figC.add_hline(y=0, line=dict(color="#222", width=1.5, dash="dash"), row=4, col=col)
    for r_, t in ((1, "NF total (dB)"), (2, "SNR sinal fraco (dB)"), (3, "Detetor (dBm)"),
                  (4, "Margem P1dB (dB)")):
        figC.update_yaxes(title_text=t, row=r_, col=1)
    figC.update_xaxes(title_text="Estado do atenuador (dB)", row=4)
    figC.update_xaxes(gridcolor="#eee")
    figC.update_yaxes(gridcolor="#eee")
    figC.update_layout(height=1150, plot_bgcolor="white", hovermode="x unified",
                       margin=dict(l=60, r=20, t=90, b=60),
                       legend=dict(orientation="h", y=1.06, x=0.5, xanchor="center", yanchor="bottom"))
    st.plotly_chart(figC, width="stretch")
    st.caption("Linha 1: NF antena → detetor (linha típ., banda melhor–pior). Linha 2: SNR com o sinal mais fraco, em "
               "linha cheia com banda; pontilhado = sinal fraco − fuga pelo switch RX/TX (pior caso), que não "
               f"depende da NF; linha cinzenta = mínimo exigido ({q_snr:g} dB). Linha 3: sinal no detetor: cheio = mais "
               "forte, tracejado = mais fraco (típ.), zona verde = gama do AD8318. Linha 4: margem até ao P1dB do andar "
               "que comprime primeiro com o sinal mais forte (pior caso: ganhos máx., P1dB mín.); abaixo de 0 "
               "(linha preta tracejada) há compressão.")

    st.markdown("**Resumo**")
    st.dataframe(pd.DataFrame(sweep_rows), width="stretch", hide_index=True)
    st.caption("«Atenuação mín. p/ sinal forte» = menor estado em que, no pior caso, nenhum andar comprime e o "
               "sinal mais forte não passa o máximo do AD8318. Configurações sem atenuador só têm o estado 0.")

    # ------------------------------------------------------------------ tabela de andares
    with st.expander(f"Andares de «{active}» (atenuador a {att_sel:g} dB)"):
        for f, pi, (cmax, _) in zip(freqs, pin, pairs):
            an = rc.analyse(rows, f, att_sel, P[cmax], pi, lna_bypass=lnab)
            st.markdown(f"*{f:g} GHz*")
            tb = []
            for i, s in enumerate(an["stages"]):
                tb.append({"Pos.": i + 1, "Andar": s["nome"], "Bloco": s["bloco"],
                           "G típ. [mín.; máx.] (dB)": f"{s['G']['typ']:.2f} [{s['G']['min']:.2f}; {s['G']['max']:.2f}]",
                           "NF típ. [mín.; máx.] (dB)": f"{s['NF']['typ']:.2f} [{s['NF']['min']:.2f}; {s['NF']['max']:.2f}]",
                           "OP1dB típ. [mín.] (dBm)": (f"{s['OP1']['typ']:+.1f} [{s['OP1']['min']:+.1f}]"
                                                      if s["OP1"] else "—"),
                           "IP1dB típ. [mín.] (dBm)": (f"{_fmt(s['IP1']['typ'], sign=True)} "
                                                      f"[{_fmt(s['IP1']['min'], sign=True)}]"),
                           "NF acumulada típ. (dB)": f"{an['nf_cum']['typ'][i]:.2f}",
                           "Ganho acumulado típ. (dB)": f"{an['cum']['typ'][i]:.2f}"})
            st.dataframe(pd.DataFrame(tb), width="stretch", hide_index=True)
            st.caption(f"Banda de ruído B = {an['bw_ghz']:g} GHz → kT₀B = {an['ktb']:.1f} dBm · ruído no detetor "
                       f"típ. {an['ruido_det']['typ']:.1f} dBm [melhor {an['ruido_det']['melhor']:.1f}; pior "
                       f"{an['ruido_det']['pior']:.1f}] · IP1dB da cascata típ. {_fmt(an['ip1']['typ'], sign=True)} dBm, "
                       f"OP1dB típ. {_fmt(an['op1']['typ'], sign=True)} dBm.")
            for a in an["avisos"]:
                st.caption("⚠ " + a)

    # ------------------------------------------------------------------ fórmulas e fontes
    with st.expander("Fórmulas, pressupostos e fontes (para o relatório)"):
        st.markdown("**Ganho e níveis.** Andares adaptados a 50 Ω; o ganho de cada andar é |S21| em dB e os "
                    "ganhos somam-se em dB. A desadaptação entre andares não entra (hipótese).")
        st.latex(r"G_{tot} = \prod_{i=1}^{n} G_i \quad\Leftrightarrow\quad G_{tot,\mathrm{dB}} = \sum_i G_{i,\mathrm{dB}}")
        st.markdown("**Figura de ruído de um passivo** à temperatura de referência T₀ = 290 K: igual à perda.")
        st.latex(r"F_{\mathrm{pass}} = L = \frac{1}{G}, \qquad NF = 10\log_{10}F")
        st.markdown("**Fórmula de Friis** para a cascata (F e G lineares):")
        st.latex(r"F_{tot} = F_1 + \frac{F_2-1}{G_1} + \frac{F_3-1}{G_1G_2} + \dots + "
                 r"\frac{F_n-1}{G_1G_2\cdots G_{n-1}}")
        st.markdown("**Ruído e SNR à entrada do detetor** (fonte à temperatura T₀; B = banda de ruído):")
        st.latex(r"N_{det} = k\,T_0\,B\,F_{tot}\,G_{tot} \;\Rightarrow\; "
                 r"N_{det,\mathrm{dBm}} = 10\log_{10}\!\frac{kT_0}{1\,\mathrm{mW}} + 10\log_{10}B + NF_{tot} + G_{tot}")
        st.latex(r"SNR_{det} = P_{ant} - 10\log_{10}\!\frac{kT_0B}{1\,\mathrm{mW}} - NF_{tot}"
                 rf"\qquad (10\log_{{10}}(kT_0/1\,\mathrm{{mW}}) = {rc.KT0_DBM_HZ:.2f}\ \mathrm{{dBm/Hz}})")
        st.markdown("**Ponto de compressão de 1 dB.** Num andar ativo, à entrada e à saída:")
        st.latex(r"IP_{1dB} = OP_{1dB} - G + 1\ \mathrm{dB}")
        st.markdown("Cascata (aproximação habitual, em mW, análoga à do IP3), referida à entrada, e a forma "
                    "recursiva equivalente referida à saída:")
        st.latex(r"\frac{1}{IP_{1dB,tot}} = \sum_{i=1}^{n} \frac{G_1\cdots G_{i-1}}{IP_{1dB,i}}, \qquad "
                 r"\frac{1}{OP_{1dB,(k)}} = \frac{1}{OP_{1dB,k}} + \frac{1}{G_k\,OP_{1dB,(k-1)}}")
        st.markdown(
            "Esta fórmula é uma estimativa (soma as não-linearidades no pior sentido). Para decidir a ordem dos "
            "andares, o programa usa também a **margem direta de cada andar**: nível do sinal mais forte à saída "
            "do andar (ou à entrada, nos passivos) comparado com o seu P1dB do datasheet. O andar com menor margem "
            "é o que comprime primeiro.\n\n"
            "**Bandas.** NF: melhor = ganhos máx. e NF mín.; pior = ganhos mín. e NF máx. P1dB: pior = ganhos "
            "máx. antes do andar e P1dB mín. (com IP1dB = OP1dB mín. − G típ. + 1). Onde o datasheet só dá o "
            "típico, a banda colapsa no típico.\n\n"
            "**Não incluído:** ruído próprio do AD8318 (a análise termina à entrada do detetor), desadaptação "
            "entre andares, variação com a temperatura. A fuga pelo switch RX/TX é a do modelo principal "
            "(isolamento dos pressupostos), com o switch do detetor no fim da cadeia.\n\n"
            "**Referências das fórmulas:** H. T. Friis, «Noise Figures of Radio Receivers», *Proc. IRE*, vol. 32, "
            "n.º 7, 1944 (fórmula de Friis); D. M. Pozar, *Microwave Engineering* (capítulo sobre ruído e "
            "componentes não lineares: NF de passivos, cascata de NF, ponto de compressão de 1 dB). Confirma o "
            "capítulo e a página na edição que tiveres.")
        st.markdown("**Fontes de cada bloco**")
        st.dataframe(pd.DataFrame([{"Bloco": k, "Fonte e uso": v["fonte"]} for k, v in rc.BLOCOS.items()]),
                     width="stretch", hide_index=True)


def sidebar_selector() -> str:
    """Seletor global da configuração da cadeia RX (barra lateral). Devolve o nome ativo."""
    ss = st.session_state
    if "rx_cfgs" not in ss:
        ss["rx_cfgs"] = rc.load_configs()
        ss["rx_cfg_ver"] = 0
    pending_selection()
    names = list(ss["rx_cfgs"])
    if ss.get("rx_cfg_active") not in names:
        ss["rx_cfg_active"] = rc.DEFAULT_ACTIVE if rc.DEFAULT_ACTIVE in names else names[0]
    return st.selectbox(
        "Configuração da cadeia RX", names, key="rx_cfg_active",
        help="Global: usada nos separadores «Resposta RX (AGC)» e «Cadeia RX (ruído)». Edita, guarda e cria "
             "configurações no separador «Cadeia RX (ruído)».")


def pending_selection() -> None:
    """Aplica uma seleção pendente da configuração ativa (antes de o selectbox ser criado)."""
    ss = st.session_state
    if "rx_cfg_pending" in ss:
        ss["rx_cfg_active"] = ss.pop("rx_cfg_pending")
