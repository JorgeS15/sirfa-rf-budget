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
    avisos = []
    bypass = p.get("rx_bypass", 0.0) >= 0.5
    usa_curvas = t.startswith(("HMC", "ADRF", "Filtro", "FPC06152 — porta"))
    if usa_curvas and not _in_curves(f):
        if True:
            avisos.append(f"{f:g} GHz fora dos dados digitalizados (4–8 GHz): valor da extremidade")

    if t == "HMC8410 (LNA)":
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


def analyse(rows: list[dict], f: float, att_state: float, p: dict, p_in: dict[str, float]) -> dict:
    """Analisa a cadeia a uma frequência.

    p_in = {"max": sinal mais forte na antena (dBm), "min": sinal mais fraco (dBm)}.
    Devolve os andares, níveis por nó (típ./mín./máx.), NF acumulada (típ./melhor/pior),
    P1dB da cascata, margens de compressão com o sinal mais forte, ruído e SNR no detetor."""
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

DEFAULT_CONFIGS = {
    "Atual — 1 LNA, atenuador no fim": _ENTRADA + [_r("HMC8410 (LNA)", "LNA 1"),
                                                  _r("FPC06152 — linha principal", "Acoplador")]
    + _FILTRO + [_r("HMC425A (atenuador)", "Atenuador")] + _DET,
    "2 LNA — atenuador no fim": _ENTRADA + [_r("HMC8410 (LNA)", "LNA 1"), _r("HMC8410 (LNA)", "LNA 2"),
                                           _r("FPC06152 — linha principal", "Acoplador")]
    + _FILTRO + [_r("HMC425A (atenuador)", "Atenuador")] + _DET,
    "2 LNA — atenuador entre os LNA": _ENTRADA + [_r("HMC8410 (LNA)", "LNA 1"), _r("HMC425A (atenuador)", "Atenuador"),
                                                 _r("HMC8410 (LNA)", "LNA 2"),
                                                 _r("FPC06152 — linha principal", "Acoplador")]
    + _FILTRO + _DET,
    "2 LNA — atenuador à entrada": _ENTRADA + [_r("HMC425A (atenuador)", "Atenuador"), _r("HMC8410 (LNA)", "LNA 1"),
                                              _r("HMC8410 (LNA)", "LNA 2"),
                                              _r("FPC06152 — linha principal", "Acoplador")]
    + _FILTRO + _DET,
}


def load_configs() -> dict[str, list[dict]]:
    try:
        with open(CONFIG_FILE, encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict) and data:
            return {k: v for k, v in data.items() if isinstance(v, list)}
    except (OSError, ValueError):
        pass
    return json.loads(json.dumps(DEFAULT_CONFIGS))


def save_configs(cfgs: dict[str, list[dict]]) -> str | None:
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as fh:
            json.dump(cfgs, fh, ensure_ascii=False, indent=1)
        return None
    except OSError as e:
        return str(e)


def clean_rows(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        b = r.get("Bloco")
        if not b or b not in BLOCOS:
            continue
        rr = {"Bloco": b, "Etiqueta": (r.get("Etiqueta") or "").strip()}
        for k in ("G (dB)", "NF (dB)", "OP1dB (dBm)"):
            v = r.get(k)
            rr[k] = None if v is None or (isinstance(v, float) and math.isnan(v)) else float(v)
        out.append(rr)
    return out
