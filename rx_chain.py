"""
Cadeia RX configurável do SIRFA — níveis, figura de ruído (Friis) e compressão (P1dB) em cascata.

Cada andar tem três valores: típico, mínimo e máximo (banda). Onde o datasheet só dá o típico,
a banda colapsa no típico. As fontes de cada número estão em BLOCOS[...]["fonte"].

Fórmulas (todas em grandezas lineares; dB só na apresentação):
  Ganho total ............ G = Π Gi                                   (Gi = |S21|², andares adaptados a 50 Ω)
  Passivo a T0 = 290 K ... F = L = 1/G                                 (NF = perda)
  Friis .................. F = F1 + (F2−1)/G1 + (F3−1)/(G1·G2) + …
  Ruído no detetor ....... N = k·T0·B·F·G
  SNR no detetor ......... SNR = Pant − 10·log10(k·T0·B / 1 mW) − NF  (o ganho cancela-se)
  Andar ativo ............ IP1 = OP1 − G + 1 dB                         (definição do ponto de 1 dB)
  P1dB da cascata ........ 1/IP1 = Σ (G1·…·G(i−1)) / IP1,i            (referido à entrada)
                           OP1 = IP1 · G / 1,26  ⇔  1/OP1,n = 1/OP1,(n) + 1/(Gn·OP1,(n−1)) (forma recursiva)
"""

from __future__ import annotations

import json
import math
import os

import numpy as np

import tx_freq as txf

AQUI = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(AQUI, "configs_rx.json")

K_BOLTZMANN = 1.380649e-23          # J/K (valor exato, SI 2019)
T0 = 290.0                          # K, temperatura de referência da figura de ruído (IEEE)
KT0_DBM_HZ = 10 * math.log10(K_BOLTZMANN * T0 * 1e3)   # ≈ −173,98 dBm/Hz
INF = float("inf")


def _curve(col: str, f: float) -> float:
    return float(np.interp(f, txf.F, txf._CURVAS[col].values))


def _in_curves(f: float) -> bool:
    return txf.F[0] - 1e-9 <= f <= txf.F[-1] + 1e-9


# ---------------------------------------------------------------------------
# Tipos de bloco
# ---------------------------------------------------------------------------
BLOCOS = {
    "HMC8410 (LNA)": {
        "tipo": "amp",
        "fonte": "HMC8410 Rev. G: típico = HMC8410LP2FE.csv (fabricante, por frequência); mín. de ganho e "
                 "de P1dB e máx. de NF = tabelas 1–3 (25 °C, 5 V, 65 mA). Ganho máx., NF mín. e P1dB máx. "
                 "não especificados → banda colapsa no típico.",
    },
    "PMA3-14LN+ (LNA)": {
        "tipo": "amp",
        "fonte": "PMA3-14LN+ (Mini-Circuits), tabela «Electrical Specifications» a +25 °C e +6 V (pontos a 2, 4, 8 "
                 "e 10 GHz; entre eles interpolação linear — [assunção]). Ganho: mín./típ./máx. da tabela. NF e "
                 "P1dB: só típicos → banda colapsa no típico (sem P1dB mínimo especificado, ao contrário do "
                 "HMC8410). Sem PSAT especificado.",
    },
    "PMA3-14LN+ com bypass (2× ADRF5019)": {
        "tipo": "amp_bypass",
        "fonte": "Como o bloco HMC8410 com bypass, mas com o PMA3-14LN+ no caminho amplificado.",
    },
    "HMC8410 com bypass (2× ADRF5019)": {
        "tipo": "amp_bypass",
        "fonte": "Expande-se em três andares: ADRF5019 à entrada, HMC8410 (ligado) ou caminho direto (bypass, "
                 "0 dB), ADRF5019 à saída. Ligado: RFC↔RF1 nos dois switches; bypass: RFC↔RF2 (.s3p a 25 °C). "
                 "O estado (ligado/bypass) é escolhido pelo AGC ou à mão. A fuga pelo caminho desligado "
                 "(isolamento ≥ 45 dB) não entra.",
    },
    "HMC425A (atenuador)": {
        "tipo": "att",
        "fonte": "HMC425A: perda típica = gráfico «Insertion Loss» digitalizado (+25 °C); perda máx. = tabela "
                 "(4,0 dB a 2,2–6 GHz; 4,7 dB a 6–8 GHz); erro = ±(0,5 + 5 % do estado), máximo da tabela, "
                 "nulo no estado 0 (referência). Compressão: só há P0,1dB de entrada (+23 dBm a VDD = 3 V, "
                 "+25 dBm a 5 V); usa-se +23 dBm como limite conservador.",
    },
    "ADRF5019 — filtro/bypass": {
        "tipo": "pas",
        "fonte": "ADRF5019: perda = ficheiros .s3p a 25 °C (RFC→RF1 com o filtro, RFC→RF2 em bypass, segue a "
                 "escolha da barra lateral). A tabela só dá típicos (0,8 dB até 8 GHz) → banda colapsa. "
                 "P1dB de entrada típ. +39 dBm (alimentação dupla, VSS = −2,5 V como nos .s3p).",
    },
    "ADRF5019 — RF1": {
        "tipo": "pas",
        "fonte": "ADRF5019: perda RFC→RF1 do .s3p a 25 °C; banda colapsa (só típicos na tabela). "
                 "P1dB de entrada típ. +39 dBm (alimentação dupla).",
    },
    "Filtro RX (HFCN-3800+ + LFCW-8700+)": {
        "tipo": "pas",
        "fonte": "Soma das perdas das tabelas «Typical Performance Data» (HFCN só tem dados até 6,4 GHz; "
                 "acima mantém-se 0,59 dB). Máx.: HFCN 1,5 dB (4,5–9 GHz) ou 2,0 dB (4,25–10 GHz) + LFCW "
                 "2,3 dB. Abaixo de 4,25 GHz o HFCN não tem máximo → usa-se o típico. Em bypass: 0 dB. "
                 "Sem especificação de compressão (só potência máxima: 7 W e 2,5 W) → linear.",
    },
    "FPC06152 — linha principal": {
        "tipo": "pas",
        "fonte": "FPC06152: perda na linha principal 0,3 dB máx. (4–8 GHz); sem típico na tabela e a curva "
                 "não se distingue de 0 dB → usa-se 0,3 dB (banda colapsa). Sem especificação de "
                 "compressão (25 W CW) → linear.",
    },
    "PDR06390 (divisor resistivo)": {
        "tipo": "pas",
        "fonte": "PDR06390 (Knowles/DLI), divisor resistivo DC–20 GHz. Típico = 6 dB (indicado pelo Jorge; "
                 "divisor resistivo ideal de 2 vias = 6,02 dB). Mín. = curva «Typical Measured Performance» "
                 "digitalizada (≈ 5,7 dB a 4 GHz, 5,9 dB a 8 GHz). Máx. = 6,02 + 1,0 dB («excess insertion "
                 "loss» 1,0 dB típ.; a tabela diz que é estimada por simulação, especificação final TBD). "
                 "Sem especificação de compressão → linear. NF = perda (passivo resistivo a T0).",
    },
    "FPC06152 — porta acoplada": {
        "tipo": "pas",
        "fonte": "FPC06152: acoplamento típico = gráfico «Coupling» digitalizado; banda 20–22 dB (tabela). "
                 "Linear.",
    },
    "Proteção ESD RX (pressupostos)": {"tipo": "pas", "fonte": "Linha «Proteção ESD RX» dos pressupostos."},
    "Proteção de entrada RX (pressupostos)": {"tipo": "pas",
                                              "fonte": "Linha «Proteção de entrada RX» dos pressupostos."},
    "Bias-tee (pressupostos)": {"tipo": "pas", "fonte": "Linha «Bias-tee (cada)» dos pressupostos."},
    "Genérico": {"tipo": "gen", "fonte": "Valores escritos na tabela (só típico; NF vazio = passivo, NF = perda)."},
}
TIPOS = list(BLOCOS)
_INTERNOS = {"ADRF5019 — RF2", "Caminho direto (bypass)"}   # só usados na expansão do bloco com bypass


_BYPASS_BLOCOS = {"HMC8410 com bypass (2× ADRF5019)": "HMC8410 (LNA)",
                  "PMA3-14LN+ com bypass (2× ADRF5019)": "PMA3-14LN+ (LNA)"}


def has_lna_bypass(rows: list[dict]) -> bool:
    return any(r["Bloco"] in _BYPASS_BLOCOS for r in rows)


def expand(rows: list[dict], lna_bypass: bool = False) -> list[dict]:
    """Substitui cada bloco «HMC8410 com bypass» pelos seus três andares."""
    out = []
    for r in rows:
        if r["Bloco"] not in _BYPASS_BLOCOS:
            out.append(r)
            continue
        nm = r.get("Etiqueta") or "LNA 2"
        sw = "ADRF5019 — RF2" if lna_bypass else "ADRF5019 — RF1"
        mid = ({"Bloco": "Caminho direto (bypass)", "Etiqueta": f"{nm} (bypass)"} if lna_bypass
               else {"Bloco": _BYPASS_BLOCOS[r["Bloco"]], "Etiqueta": nm})
        out += [{"Bloco": sw, "Etiqueta": f"SW {nm} ent."}, mid, {"Bloco": sw, "Etiqueta": f"SW {nm} saí."}]
    return out


# PDR06390: curva «Typical Measured Performance» (S21) digitalizada da pág. 1 do datasheet (300 dpi)
_PDR_F = [3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0]
_PDR_IL = [5.70, 5.68, 5.64, 5.68, 5.80, 5.89, 5.87]


# PMA3-14LN+ — tabela «Electrical Specifications» (+25 °C, +6 V)
_PMA_F = [2.0, 4.0, 8.0, 10.0]
_PMA = {"g_min": [20.0, 20.0, 20.3, 20.3], "g_typ": [22.6, 22.6, 23.1, 21.6], "g_max": [24.4, 24.3, 24.9, 24.9],
        "nf_typ": [1.0, 1.1, 1.2, 2.1], "op_typ": [22.9, 22.0, 19.8, 16.6]}

AMP_RX = {"HMC8410 (Analog Devices)": "HMC8410", "PMA3-14LN+ (Mini-Circuits)": "PMA3-14LN+"}
AMP_FONTE = {
    "HMC8410": "HMC8410 Rev. G, tabelas 1–3 e curvas típicas",
    "PMA3-14LN+": "PMA3-14LN+ Rev. B, tabela a +25 °C/+6 V (ganho mín./típ./máx.; NF e P1dB só típicos; "
                  "sem PSAT); entre 4 e 8 GHz interpolação linear",
}


def _pma_table(f: float) -> dict:
    return {k: float(np.interp(f, _PMA_F, v)) for k, v in _PMA.items()}


def amp_rx_main_params(nome: str, f: float, caso_min: bool) -> dict:
    """Valores do amplificador RX para as linhas do modelo principal (convenção: caso máx. = típico,
    caso mín. = mínimo do datasheet quando existe)."""
    if nome == "PMA3-14LN+":
        t = _pma_table(f)
        return {"g_rx": t["g_min"] if caso_min else t["g_typ"], "nf_lna": t["nf_typ"],
                "p1db_rx": t["op_typ"], "psat_rx": float("nan")}
    tb = _hmc8410_table(f)
    g = _curve("amp_g_dB", f) if _in_curves(f) else tb["g_typ"]
    return {"g_rx": tb["g_min"] if caso_min else g, "nf_lna": tb["nf_typ"], "p1db_rx": tb["op_min"],
            "psat_rx": float("nan")}


def _hmc8410_table(f: float) -> dict:
    """Tabelas 1–3 do datasheet do HMC8410 (Rev. G)."""
    if f <= 3.0:
        return {"g_typ": 19.5, "g_min": 17.5, "nf_typ": 1.1, "nf_max": 1.6, "op_typ": 21.0, "op_min": 19.0}
    if f <= 8.0:
        return {"g_typ": 18.0, "g_min": 15.5, "nf_typ": 1.4, "nf_max": 1.9, "op_typ": 21.0, "op_min": 18.0}
    return {"g_typ": 16.0, "g_min": 13.0, "nf_typ": 1.7, "nf_max": 2.2, "op_typ": 19.5, "op_min": 17.5}


def _passive(il_typ: float, il_max: float | None = None, il_min: float | None = None,
             ip1: float = INF) -> dict:
    il_max = il_typ if il_max is None else max(il_max, il_typ)
    il_min = il_typ if il_min is None else min(il_min, il_typ)
    g = {"typ": -il_typ, "min": -il_max, "max": -il_min}
    return {"G": g, "NF": {"typ": il_typ, "min": il_min, "max": il_max},
            "IP1": {"typ": ip1, "min": ip1, "max": ip1}, "OP1": None}


def stage(row: dict, f: float, att_state: float, p: dict) -> dict:
    """Parâmetros de um andar à frequência f (GHz), com o atenuador no estado att_state (dB)."""
    t = row["Bloco"]
    if p.get("amp_rx") == "PMA3-14LN+" and t == "HMC8410 (LNA)":
        t = "PMA3-14LN+ (LNA)"           # escolha global do amplificador RX
    avisos = []
    bypass = p.get("rx_bypass", 0.0) >= 0.5
    usa_curvas = t.startswith(("HMC", "ADRF", "Filtro", "FPC06152 — porta"))
    if usa_curvas and not _in_curves(f):
        if True:
            avisos.append(f"{f:g} GHz fora dos dados digitalizados (4–8 GHz): valor da extremidade")

    if t == "PMA3-14LN+ (LNA)":
        tb = _pma_table(f)
        if not 0.05 <= f <= 10.0:
            avisos.append("PMA3-14LN+ especificado de 0,05 a 10 GHz")
        g = {"typ": tb["g_typ"], "min": tb["g_min"], "max": tb["g_max"]}
        nf = {k: tb["nf_typ"] for k in ("typ", "min", "max")}
        op = {k: tb["op_typ"] for k in ("typ", "min", "max")}
        ip = {"typ": op["typ"] - g["typ"] + 1, "min": op["min"] - g["max"] + 1, "max": op["max"] - g["min"] + 1}
        out = {"G": g, "NF": nf, "IP1": ip, "OP1": op}
    elif t == "HMC8410 (LNA)":
        tb = _hmc8410_table(f)
        if _in_curves(f):
            g_t, nf_t, op_t = _curve("amp_g_dB", f), _curve("amp_nf_dB", f), _curve("amp_op1db_dBm", f)
        else:
            g_t, nf_t, op_t = tb["g_typ"], tb["nf_typ"], tb["op_typ"]
        g = {"typ": g_t, "min": min(tb["g_min"], g_t), "max": g_t}
        nf = {"typ": nf_t, "min": nf_t, "max": max(tb["nf_max"], nf_t)}
        op = {"typ": op_t, "min": min(tb["op_min"], op_t), "max": op_t}
        ip = {"typ": op["typ"] - g["typ"] + 1, "min": op["min"] - g["max"] + 1,
              "max": op["max"] - g["min"] + 1}
        out = {"G": g, "NF": nf, "IP1": ip, "OP1": op}
    elif t == "HMC425A (atenuador)":
        il_t = _curve("att_il_dB", f)
        il_m = 4.0 if f <= 6.0 else 4.7
        if not 2.2 <= f <= 8.0:
            avisos.append("HMC425A especificado só de 2,2 a 8 GHz")
        a = float(att_state)
        e = 0.0 if a <= 0 else 0.5 + 0.05 * a
        out = _passive(il_t + a, il_m + a + e, max(il_t + a - e, 0.0), ip1=23.0)
    elif t == "ADRF5019 — filtro/bypass":
        out = _passive(_curve("sw_rf2_il_dB" if bypass else "sw_rf1_il_dB", f), ip1=39.0)
    elif t == "ADRF5019 — RF2":
        out = _passive(_curve("sw_rf2_il_dB", f), ip1=39.0)
    elif t == "Caminho direto (bypass)":
        out = _passive(0.0)
    elif t == "ADRF5019 — RF1":
        out = _passive(_curve("sw_rf1_il_dB", f), ip1=39.0)
    elif t == "Filtro RX (HFCN-3800+ + LFCW-8700+)":
        if bypass:
            out = _passive(0.0)
        else:
            hpf, lpf = _curve("hpf_il_dB", f), _curve("lpf_il_dB", f)
            if _curve("hpf_extrapolado", f) > 0.5:
                avisos.append("HFCN-3800+ sem dados típicos acima de 6,4 GHz (mantido 0,59 dB)")
            if 4.5 <= f <= 9.0:
                hmax = 1.5
            elif 4.25 <= f <= 10.0:
                hmax = 2.0
            else:
                hmax = hpf
                avisos.append("HFCN-3800+ sem perda máxima especificada abaixo de 4,25 GHz")
            out = _passive(hpf + lpf, max(hmax, hpf) + max(2.3, lpf))
    elif t == "FPC06152 — linha principal":
        out = _passive(0.3)
    elif t == "PDR06390 (divisor resistivo)":
        curva = float(np.interp(f, _PDR_F, _PDR_IL))
        out = _passive(6.0, 6.02 + 1.0, min(curva, 6.0))
    elif t == "FPC06152 — porta acoplada":
        c = -_curve("cpl_coupling_dB", f)
        out = _passive(c, 22.0, 20.0)
    elif t == "Proteção ESD RX (pressupostos)":
        out = _passive(-p.get("esd_rx", 0.0))
    elif t == "Proteção de entrada RX (pressupostos)":
        out = _passive(-p.get("prot_rx", 0.0))
    elif t == "Bias-tee (pressupostos)":
        out = _passive(-p.get("biastee", 0.0))
    else:  # Genérico
        g_t = float(row.get("G (dB)") or 0.0)
        nf_v = row.get("NF (dB)")
        nf_t = (-g_t if g_t < 0 else 0.0) if nf_v is None or (isinstance(nf_v, float) and math.isnan(nf_v)) \
            else float(nf_v)
        op_v = row.get("OP1dB (dBm)")
        has_op = op_v is not None and not (isinstance(op_v, float) and math.isnan(op_v))
        op = {k: float(op_v) for k in ("typ", "min", "max")} if has_op else None
        ip = {k: (float(op_v) - g_t + 1 if has_op else INF) for k in ("typ", "min", "max")}
        out = {"G": {k: g_t for k in ("typ", "min", "max")}, "NF": {k: nf_t for k in ("typ", "min", "max")},
               "IP1": ip, "OP1": op}
    out["nome"] = row.get("Etiqueta") or t
    out["bloco"] = t
    out["avisos"] = avisos
    return out


# ---------------------------------------------------------------------------
# Cascata
# ---------------------------------------------------------------------------
def _lin(db: float) -> float:
    return 10 ** (db / 10)


def friis_prefix(gains_db: list[float], nfs_db: list[float]) -> list[float]:
    """NF acumulada (dB) da entrada até à saída de cada andar (fórmula de Friis)."""
    out, f_tot, g_acc = [], 0.0, 1.0
    for i, (g, nf) in enumerate(zip(gains_db, nfs_db)):
        f = _lin(nf)
        f_tot = f if i == 0 else f_tot + (f - 1) / g_acc
        g_acc *= _lin(g)
        out.append(10 * math.log10(f_tot))
    return out


def ip1_cascade(gains_db: list[float], ip1_dbm: list[float]) -> float:
    """P1dB de entrada da cascata (dBm): 1/IP1 = Σ (G1…G(i−1)) / IP1,i, em mW."""
    s, g_acc = 0.0, 1.0
    for g, ip in zip(gains_db, ip1_dbm):
        if math.isfinite(ip):
            s += g_acc / _lin(ip)
        g_acc *= _lin(g)
    return INF if s == 0 else -10 * math.log10(s)


# Conjuntos usados em cada banda: (ganhos, NF / IP1)
NF_SETS = {"typ": ("typ", "typ"), "melhor": ("max", "min"), "pior": ("min", "max")}
IP_SETS = {"typ": ("typ", "typ"), "melhor": ("min", "max"), "pior": ("max", "min")}


def analyse(rows: list[dict], f: float, att_state: float, p: dict, p_in: dict[str, float],
            lna_bypass: bool = False) -> dict:
    """Analisa a cadeia a uma frequência.

    p_in = {"max": sinal mais forte na antena (dBm), "min": sinal mais fraco (dBm)}.
    Devolve os andares, níveis por nó (típ./mín./máx.), NF acumulada (típ./melhor/pior),
    P1dB da cascata, margens de compressão com o sinal mais forte, ruído e SNR no detetor."""
    rows = expand(rows, lna_bypass)
    st_ = [stage(r, f, att_state, p) for r in rows]
    G = {k: [s["G"][k] for s in st_] for k in ("typ", "min", "max")}
    cum = {k: list(np.cumsum(G[k])) for k in G}
    nf_cum = {name: friis_prefix(G[gs], [s["NF"][ns] for s in st_]) for name, (gs, ns) in NF_SETS.items()}
    ip1 = {name: ip1_cascade(G[gs], [s["IP1"][ips] for s in st_]) for name, (gs, ips) in IP_SETS.items()}
    g_tot = {k: (cum[k][-1] if cum[k] else 0.0) for k in cum}
    op1 = {name: (ip1[name] + g_tot[IP_SETS[name][0]] - 1 if math.isfinite(ip1[name]) else INF)
           for name in ip1}

    # Margens de compressão com o sinal mais forte (pior caso: ganhos máx. e P1dB mín.)
    marg = []
    for i, s in enumerate(st_):
        if s["OP1"] is not None:
            p_out_t = p_in["max"] + cum["typ"][i]
            p_out_w = p_in["max"] + cum["max"][i]
            marg.append({"i": i, "nome": s["nome"], "ref": "saída", "typ": s["OP1"]["typ"] - p_out_t,
                         "pior": s["OP1"]["min"] - p_out_w, "nivel_pior": p_out_w, "lim": s["OP1"]["min"]})
        elif math.isfinite(s["IP1"]["min"]):
            before_t = cum["typ"][i - 1] if i else 0.0
            before_w = cum["max"][i - 1] if i else 0.0
            marg.append({"i": i, "nome": s["nome"], "ref": "entrada", "typ": s["IP1"]["typ"] - (p_in["max"] + before_t),
                         "pior": s["IP1"]["min"] - (p_in["max"] + before_w),
                         "nivel_pior": p_in["max"] + before_w, "lim": s["IP1"]["min"]})
    crit = min(marg, key=lambda d: d["pior"]) if marg else None

    bw_hz = _bw_ghz(p) * 1e9
    ktb = KT0_DBM_HZ + 10 * math.log10(bw_hz)
    nf_tot = {k: (v[-1] if v else 0.0) for k, v in nf_cum.items()}
    noise = {"typ": ktb + nf_tot["typ"] + g_tot["typ"],
             "melhor": ktb + nf_tot["melhor"] + g_tot["max"],
             "pior": ktb + nf_tot["pior"] + g_tot["min"]}
    snr_min_sig = {k: p_in["min"] - ktb - nf_tot[k] for k in nf_tot}
    det = {s_: {k: p_in[s_] + g_tot[k] for k in g_tot} for s_ in ("max", "min")}
    avisos = sorted({f"{s['nome']}: {a}" for s in st_ for a in s["avisos"]})
    return {"stages": st_, "G": G, "cum": cum, "nf_cum": nf_cum, "nf_tot": nf_tot, "g_tot": g_tot,
            "ip1": ip1, "op1": op1, "margens": marg, "critico": crit, "ktb": ktb, "bw_ghz": bw_hz / 1e9,
            "ruido_det": noise, "snr_sinal_min": snr_min_sig, "det": det, "avisos": avisos}


def _bw_ghz(p: dict) -> float:
    if p.get("rx_bypass", 0.0) >= 0.5:
        return p.get("bw_bypass", 10.0)
    return max(p.get("bp_hi", 8.0) - p.get("bp_lo", 4.35), 1e-6)


def has_attenuator(rows: list[dict]) -> bool:
    return any(r["Bloco"] == "HMC425A (atenuador)" for r in rows)


# ---------------------------------------------------------------------------
# Configurações guardadas
# ---------------------------------------------------------------------------
def _r(bloco: str, etiqueta: str = "") -> dict:
    return {"Bloco": bloco, "Etiqueta": etiqueta, "G (dB)": None, "NF (dB)": None, "OP1dB (dBm)": None}


_ENTRADA = [_r("Proteção ESD RX (pressupostos)", "ESD"), _r("Proteção de entrada RX (pressupostos)", "Proteção")]
_FILTRO = [_r("ADRF5019 — filtro/bypass", "Switch 1"), _r("Filtro RX (HFCN-3800+ + LFCW-8700+)", "Filtro RX"),
           _r("ADRF5019 — filtro/bypass", "Switch 2")]
_DET = [_r("ADRF5019 — RF1", "Switch det.")]

CONFIG_VERSION = 7
DEFAULT_ACTIVE = "LNA → ATT → LNA → ATT"
DEFAULT_CONFIGS = {
    "LNA → ATT → LNA → ATT": _ENTRADA + [_r("HMC8410 (LNA)", "LNA 1"),
                                        _r("PDR06390 (divisor resistivo)", "Divisor"),
                                        _r("HMC425A (atenuador)", "ATT 1"),
                                        _r("HMC8410 (LNA)", "LNA 2"),
                                        _r("HMC425A (atenuador)", "ATT 2")]
    + _FILTRO + _DET,
    "2 LNA com divisor no meio → 2 ATT": _ENTRADA + [_r("HMC8410 (LNA)", "LNA 1"),
                                                    _r("PDR06390 (divisor resistivo)", "Divisor"),
                                                    _r("HMC8410 (LNA)", "LNA 2"),
                                                    _r("HMC425A (atenuador)", "ATT 1"),
                                                    _r("HMC425A (atenuador)", "ATT 2")]
    + _FILTRO + _DET,
    "1 LNA → 2 ATT": _ENTRADA + [_r("HMC8410 (LNA)", "LNA 1"),
                                _r("PDR06390 (divisor resistivo)", "Divisor"),
                                _r("HMC425A (atenuador)", "ATT 1"),
                                _r("HMC425A (atenuador)", "ATT 2")]
    + _FILTRO + _DET,
    "2 LNA (LNA 2 com bypass) → 2 ATT": _ENTRADA + [_r("HMC8410 (LNA)", "LNA 1"),
                                                   _r("HMC8410 com bypass (2× ADRF5019)", "LNA 2"),
                                                   _r("HMC425A (atenuador)", "ATT 1"),
                                                   _r("HMC425A (atenuador)", "ATT 2"),
                                                   _r("PDR06390 (divisor resistivo)", "Divisor")]
    + _FILTRO + _DET,
    "Atual — 1 LNA, atenuador no fim": _ENTRADA + [_r("HMC8410 (LNA)", "LNA 1"),
                                                  _r("PDR06390 (divisor resistivo)", "Divisor")]
    + _FILTRO + [_r("HMC425A (atenuador)", "Atenuador")] + _DET,
    "2 LNA — atenuador no fim": _ENTRADA + [_r("HMC8410 (LNA)", "LNA 1"), _r("HMC8410 (LNA)", "LNA 2"),
                                           _r("PDR06390 (divisor resistivo)", "Divisor")]
    + _FILTRO + [_r("HMC425A (atenuador)", "Atenuador")] + _DET,
    "2 LNA — atenuador entre os LNA": _ENTRADA + [_r("HMC8410 (LNA)", "LNA 1"), _r("HMC425A (atenuador)", "Atenuador"),
                                                 _r("HMC8410 (LNA)", "LNA 2"),
                                                 _r("PDR06390 (divisor resistivo)", "Divisor")]
    + _FILTRO + _DET,
    "2 LNA — atenuador à entrada": _ENTRADA + [_r("HMC425A (atenuador)", "Atenuador"), _r("HMC8410 (LNA)", "LNA 1"),
                                              _r("HMC8410 (LNA)", "LNA 2"),
                                              _r("PDR06390 (divisor resistivo)", "Divisor")]
    + _FILTRO + _DET,
}


def load_configs() -> dict[str, list[dict]]:
    try:
        with open(CONFIG_FILE, encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict) and data:
            cfgs = {k: v for k, v in data.items() if isinstance(v, list)}
            ver = data.get("_versao", 1)
            if ver < 3:      # no RX o «acoplador» é afinal o divisor resistivo PDR06390
                for v in cfgs.values():
                    for r in v:
                        if r.get("Bloco") == "FPC06152 — linha principal" and \
                                (r.get("Etiqueta") or "").lower().startswith("acoplador"):
                            r["Bloco"], r["Etiqueta"] = "PDR06390 (divisor resistivo)", "Divisor"
            if ver < 6 and "1 LNA → 2 ATT" in cfgs:   # divisor passou para logo a seguir ao LNA
                blocos = [r.get("Bloco") for r in cfgs["1 LNA → 2 ATT"]]
                antigo = ["Proteção ESD RX (pressupostos)", "Proteção de entrada RX (pressupostos)", "HMC8410 (LNA)",
                          "HMC425A (atenuador)", "HMC425A (atenuador)", "PDR06390 (divisor resistivo)",
                          "ADRF5019 — filtro/bypass", "Filtro RX (HFCN-3800+ + LFCW-8700+)",
                          "ADRF5019 — filtro/bypass", "ADRF5019 — RF1"]
                if blocos == antigo:
                    cfgs["1 LNA → 2 ATT"] = json.loads(json.dumps(DEFAULT_CONFIGS["1 LNA → 2 ATT"]))
            if ver < CONFIG_VERSION:      # acrescenta exemplos novos, sem mexer nos teus
                for k, v in DEFAULT_CONFIGS.items():
                    cfgs.setdefault(k, json.loads(json.dumps(v)))
            if cfgs:
                return cfgs
    except (OSError, ValueError):
        pass
    return json.loads(json.dumps(DEFAULT_CONFIGS))


def save_configs(cfgs: dict[str, list[dict]]) -> str | None:
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as fh:
            json.dump({"_versao": CONFIG_VERSION, **cfgs}, fh, ensure_ascii=False, indent=1)
        return None
    except OSError as e:
        return str(e)


def clean_rows(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        b = r.get("Bloco")
        if not b or b not in BLOCOS or b in _INTERNOS:
            continue
        rr = {"Bloco": b, "Etiqueta": (r.get("Etiqueta") or "").strip()}
        for k in ("G (dB)", "NF (dB)", "OP1dB (dBm)"):
            v = r.get(k)
            rr[k] = None if v is None or (isinstance(v, float) and math.isnan(v)) else float(v)
        out.append(rr)
    return out


# ---------------------------------------------------------------------------
# AGC em função da potência na antena (os ganhos não dependem de Pin → pré-cálculo)
# ---------------------------------------------------------------------------
ATT_STATES = [i * 0.5 for i in range(64)]


def precompute_states(rows: list[dict], f: float, p: dict) -> list[dict]:
    """Analisa a cadeia uma vez por combinação (estado dos atenuadores, LNA com bypass ligado/bypass).

    Como tudo é linear em Pin, guarda-se o necessário para obter qualquer Pin por soma:
    nível no detetor = Pin + G; margem de compressão = margem(Pin = 0 dBm) − Pin; SNR = Pin − kT0B − NF."""
    lna_opts = [False, True] if has_lna_bypass(rows) else [False]
    att_opts = ATT_STATES if has_attenuator(rows) else [0.0]
    n_att = sum(1 for r in rows if r["Bloco"] == "HMC425A (atenuador)")
    out = []
    for byp in lna_opts:
        for a in att_opts:
            an = analyse(rows, f, a, p, {"max": 0.0, "min": 0.0}, lna_bypass=byp)
            cr = an["critico"]
            out.append({"att": a, "att_total": a * n_att, "lna_bypass": byp,
                        "g": an["g_tot"], "nf": an["nf_tot"], "ktb": an["ktb"],
                        "marg0": cr["pior"] if cr else INF, "marg0_typ": min((m["typ"] for m in an["margens"]),
                                                                            default=INF),
                        "critico": cr["nome"] if cr else "—"})
    return out


def agc_vs_pin(cands: list[dict], pins, target: float, det_min: float, det_max: float,
               tol: float = 0.5, manual: tuple[float, bool] | None = None, regra: str = "prioridade",
               backoff: float = 0.0) -> list[dict]:
    """Escolhe, para cada Pin, o estado dos atenuadores (um só controlo) e do LNA com bypass.

    Uma combinação «cumpre» se o detetor fica a ±tol do alvo (valores típicos) e a margem de compressão no
    pior caso é ≥ backoff. Entre as que cumprem:
      regra = "prioridade": LNA ligado sempre que possível; depois a menor atenuação (comutação única,
              o LNA passa a bypass quando a margem deixa de chegar);
      regra = "nf": a de menor NF típica; empate → menor atenuação total.
    Se nenhuma cumprir, a que viola menos (compressão, gama do detetor, distância ao alvo).
    manual = (estado, bypass) fixa os controlos (AGC desligado)."""
    res = []
    for pin in pins:
        best, best_key = None, None
        pool = cands if manual is None else [c for c in cands
                                             if c["att"] == manual[0] and c["lna_bypass"] == manual[1]] or cands[:1]
        for c in pool:
            det = pin + c["g"]["typ"]
            err = abs(det - target)
            marg = c["marg0"] - pin
            comp = marg < backoff
            out_rng = det > det_max or det < det_min
            feasible = (not comp) and err <= tol + 1e-9
            pref = (int(c["lna_bypass"]), c["att_total"]) if regra == "prioridade" \
                else (round(c["nf"]["typ"], 2), c["att_total"])
            key = (0 if feasible else 1, 1 if comp else 0, 1 if out_rng else 0,
                   0.0 if feasible else round(err, 3)) + pref
            if best_key is None or key < best_key:
                best, best_key = c, key
        c = best
        det = {k: pin + c["g"][k] for k in ("typ", "min", "max")}
        noise = {"typ": c["ktb"] + c["nf"]["typ"] + c["g"]["typ"],
                 "pior": c["ktb"] + c["nf"]["pior"] + c["g"]["min"]}
        marg = c["marg0"] - pin
        estado = "OK"
        if marg < 0:
            estado = "compressão (pior caso)"
        elif marg < backoff:
            estado = "margem de compressão abaixo do pedido"
        elif det["typ"] > det_max:
            estado = "acima da gama do detetor"
        elif det["typ"] < det_min:
            estado = "abaixo da gama do detetor"
        elif abs(det["typ"] - target) > tol + 1e-9:
            estado = "OK — fora do alvo, no limite de ganho/atenuação"
        res.append({"pin": pin, "att": c["att"], "att_total": c["att_total"], "lna_bypass": c["lna_bypass"],
                    "codigo": int(round(c["att"] / 0.5)), "det": det, "erro": det["typ"] - target,
                    "nf": c["nf"], "snr": {"typ": pin - c["ktb"] - c["nf"]["typ"],
                                           "pior": pin - c["ktb"] - c["nf"]["pior"]},
                    "ruido": noise, "margem": marg, "critico": c["critico"], "estado": estado})
    return res


def target_window(cands: list[dict], pins, det_min: float, det_max: float, tol: float = 0.5,
                  backoff: float = 0.0, step: float = 0.05) -> list[tuple[float, float]]:
    """Alvos do detetor (dBm) para os quais o AGC acerta (±tol) em TODOS os Pin, sem compressão.

    Para cada Pin, um alvo t serve se existe uma combinação c com margem de compressão ≥ backoff e
    |Pin + G_c − t| ≤ tol. A janela é a interseção, em todos os Pin, desses conjuntos (dentro da gama do
    AD8318). Com um alvo dentro da janela, o detetor fica plano e os atenuadores nunca saturam."""
    t = np.arange(det_min, det_max + step / 2, step)
    ok = np.ones_like(t, dtype=bool)
    g = np.array([c["g"]["typ"] for c in cands])
    m0 = np.array([c["marg0"] for c in cands])
    for pin in pins:
        sel = (m0 - pin) >= backoff
        if not sel.any():
            return []
        lv = pin + g[sel]
        hit = (np.abs(lv[:, None] - t[None, :]) <= tol + 1e-9).any(axis=0)
        ok &= hit
        if not ok.any():
            return []
    out, start = [], None
    for i, v in enumerate(ok):
        if v and start is None:
            start = t[i]
        if not v and start is not None:
            out.append((float(start), float(t[i - 1])))
            start = None
    if start is not None:
        out.append((float(start), float(t[-1])))
    return out


def intersect_windows(*wins: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Interseção de várias listas de intervalos."""
    cur = wins[0] if wins else []
    for w in wins[1:]:
        nxt = []
        for a, b in cur:
            for c, d in w:
                lo, hi = max(a, c), min(b, d)
                if lo <= hi + 1e-9:
                    nxt.append((lo, hi))
        cur = nxt
    return cur


def target_coverage(cands: list[dict], pins, det_min: float, det_max: float, tol: float = 0.5,
                    backoff: float = 0.0, step: float = 0.5):
    """Para cada alvo t (grelha de `step` dB na gama do AD8318), quantos Pin o AGC acerta (±tol, sem
    compressão). Serve para escolher o melhor alvo quando não há janela sem saturação."""
    t = np.arange(det_min, det_max + step / 2, step)
    n = np.zeros_like(t, dtype=int)
    g = np.array([c["g"]["typ"] for c in cands])
    m0 = np.array([c["marg0"] for c in cands])
    for pin in pins:
        sel = (m0 - pin) >= backoff
        if not sel.any():
            continue
        lv = pin + g[sel]
        n += (np.abs(lv[:, None] - t[None, :]) <= tol + 1e-9).any(axis=0)
    return t, n


def best_target(covs, pref_high: bool = True) -> tuple[float, int]:
    """Alvo comum que maximiza o total de Pin acertados (somado nas frequências); empate → o mais alto."""
    t = covs[0][0]
    tot = sum(c[1] for c in covs)
    best = np.flatnonzero(tot == tot.max())
    i = best[-1] if pref_high else best[0]
    return float(t[i]), int(tot[i])


def diagnose(cands: list[dict], pins, det_min: float, det_max: float, backoff: float = 0.0) -> dict:
    """Pin para os quais nenhuma combinação serve, por causa:
    «compressão» — todas as combinações têm margem até ao P1dB < backoff (o andar que comprime está
                   antes dos atenuadores, que não o protegem);
    «fraco»      — mesmo com o ganho máximo o sinal fica abaixo da gama do AD8318;
    «forte»      — mesmo com o ganho mínimo o sinal fica acima da gama do AD8318."""
    g = np.array([c["g"]["typ"] for c in cands])
    m0 = np.array([c["marg0"] for c in cands])
    out = {"compressão": [], "fraco": [], "forte": [], "andar": None}
    for pin in pins:
        sel = (m0 - pin) >= backoff
        if not sel.any():
            out["compressão"].append(pin)
            if out["andar"] is None:
                out["andar"] = max(cands, key=lambda c: c["marg0"])["critico"]
            continue
        if pin + g[sel].max() < det_min:
            out["fraco"].append(pin)
        elif pin + g[sel].min() > det_max:
            out["forte"].append(pin)
    return out
