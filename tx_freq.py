"""
Resposta em frequência da cadeia TX do SIRFA, 4–8 GHz em passos de 10 MHz.

Cadeia (diagrama v25, interfaces 1–8):
  ADF4372 RF8AUX (2 saídas) → balun NCR2-113+ → HMC425A → [bias-tee] → HMC8410 → [bias-tee]
  → ADRF5019 → { HFCN-3800+ + LFCW-8700+  |  bypass } → ADRF5019 → FPC06152 (saída / porto acoplado)

Os dados de cada componente estão em dados_tx/curvas_tx.csv e dados_tx/hmc425a_erro.csv,
gerados por dados_tx/gerar_curvas.py a partir da pasta Componentes/.
Modelo escalar: somam-se ganhos e perdas em dB (como na folha Excel). A desadaptação entre
andares não entra no valor típico; é mostrada à parte como banda de incerteza (pior caso).
"""

from __future__ import annotations

import os

import numpy as np
import pandas as pd

AQUI = os.path.dirname(os.path.abspath(__file__))
_CURVAS = pd.read_csv(os.path.join(AQUI, "dados_tx", "curvas_tx.csv"))
_ERRO = pd.read_csv(os.path.join(AQUI, "dados_tx", "hmc425a_erro.csv"))
F = _CURVAS["f_GHz"].values

ADF_LEVELS = [-4.0, -1.0]
ATT_STATES = [i * 0.5 for i in range(64)]
SOMA_DIF = 10 * np.log10(2)        # 3,01 dB: soma das duas saídas diferenciais

# Especificações (datasheets da pasta Componentes) usadas na banda mín./máx.
SPEC = {
    "adf_disp": 1.0,              # ADF4372: RF Output Power Variation ±1 dB (a frequência fixa)
    "balun_il_max": 2.7 + 0.60,   # NCR2-113+: máx. 2,7 dB, referido aos 0,60 dB de meio de banda (como na folha)
    "att_il_max_lo": 4.0,         # HMC425A: máx. 4,0 dB (2,2–6 GHz)
    "att_il_max_hi": 4.7,         # HMC425A: máx. 4,7 dB (6–8 GHz)
    "amp_g_min": 15.5,            # HMC8410: ganho mín. 15,5 dB (3–8 GHz)
    "amp_p1db_min": 18.0,         # HMC8410: P1dB mín. 18 dBm (3–8 GHz)
    "amp_psat": 23.6,             # HMC8410: PSAT típ. 23,6 dBm (3–8 GHz)
    "sw_il_max": 0.8,             # ADRF5019: IL 0,8 dB (100 MHz–8 GHz, tabela 1)
    "hpf_il_max_45_9": 1.5,       # HFCN-3800+: máx. 1,5 dB (4,5–9 GHz)
    "hpf_il_max_425_10": 2.0,     # HFCN-3800+: máx. 2,0 dB (4,25–10 GHz)
    "lpf_il_max": 2.3,            # LFCW-8700+: máx. 2,3 dB (DC–8,7 GHz)
    "cpl_il_max": 0.3,            # FPC06152: perda máx. 0,3 dB (4–8 GHz)
    "cpl_c_min": 20.0, "cpl_c_max": 22.0,   # FPC06152: acoplamento 20–22 dB
    "att_rl": 15.0,               # HMC425A: return loss típ. 15 dB (todos os estados)
    "cpl_rl": 15.0,               # FPC06152: return loss mín. 15 dB
}

INTERFACES = [
    (1, "ADF4372 → balun", "ADF4372"),
    (2, "Balun → HMC425A", "Balun"),
    (3, "HMC425A → HMC8410", "HMC425A"),
    (4, "HMC8410 → switch 1", "HMC8410"),
    (5, "Switch 1 → filtros / bypass", "Switch 1"),
    (6, "Filtros / bypass → switch 2", "Filtros"),
    (7, "Switch 2 → acoplador", "Switch 2"),
    (8, "Acoplador → saída (linha principal)", "Acoplador"),
]

FONTES = [
    ("ADF4372", "Fig. 13 (de-embedded) digitalizada", "Forma da curva com a frequência. O nível absoluto vem do "
     "nível escolhido (−4/−1 dBm por saída): a Fig. 13 foi medida no nível máximo com indutores. "
     "Normalizada a +1 dB a 4 GHz, como na folha Excel.", "digitalizado"),
    ("NCR2-113+", "Tabela «Typical Performance Data»", "Perda = tabela + 0,60 dB (a tabela é referida ao "
     "meio de banda). 8 pontos entre 3,5 e 8,76 GHz, interpolados.", "tabela"),
    ("HMC425A", "Figs. «Insertion Loss» e «Bit Error vs. Frequency» digitalizadas", "Perda a +25 °C. Erro "
     "de atenuação interpolado entre os estados medidos (0,5–31,5 dB); o do bit de 0,5 dB não se lê "
     "(fica atrás das outras curvas) e assume-se 0.", "digitalizado"),
    ("HMC8410", "HMC8410LP2FE.csv (fabricante)", "Ganho, OP1dB, NF, S11, S22 em passos de 200 MHz. O .s2p "
     "inclui a placa de avaliação (referido aos SMA) e não foi usado para o ganho.", "dados do fabricante"),
    ("ADRF5019", "Ficheiros .s3p a 25 °C", "Perda RFC→RF1 (filtros) e RFC→RF2 (bypass), isolamento, return "
     "loss. Passo de 80 MHz, interpolado.", "parâmetros S"),
    ("HFCN-3800+", "Tabela «Typical Performance Data»", "Só há dados típicos até 6,4 GHz; acima mantém-se "
     "0,59 dB (zona marcada no gráfico). Especificação: máx. 1,5 dB em 4,5–9 GHz.", "tabela (parcial)"),
    ("LFCW-8700+", "Tabela «Typical Performance Data»", "Pontos a 3, 6, 8,7 e 10,1 GHz, interpolados.",
     "tabela (poucos pontos)"),
    ("FPC06152", "Tabela de especificações + gráfico «Coupling» digitalizado", "Perda na linha principal = "
     "0,3 dB (máximo; a curva típica não se distingue de 0 dB no gráfico). Acoplamento típico digitalizado.",
     "especificação + digitalizado"),
    ("Bias-tees", "—", "0 dB (decisão do Jorge, componentes a definir).", "hipótese"),
]


def _db2g(rl_db):
    return 10 ** (-np.asarray(rl_db, float) / 20)


def att_error(state: float) -> np.ndarray:
    """Atenuação a mais (dB) face ao estado nominal do HMC425A, vs frequência.
    No datasheet, «Bit Error» = atenuação normalizada − nominal com sinal tal que um erro
    positivo significa MENOS atenuação (ex.: estado 31,5 dB a 10 GHz → −28,5 dB normalizado,
    erro ≈ +2 dB). Por isso a atenuação a mais = −erro. Interpolado entre os estados medidos."""
    states = np.array([float(c) for c in _ERRO.columns[1:]])
    vals = _ERRO.iloc[:, 1:].values            # (n_f, n_states)
    return -np.array([np.interp(state, states, row) for row in vals])


def compute(level_dbm: float, att_db: float, path: str = "filtros", corner: str = "tip",
            adf_smooth: bool = True) -> pd.DataFrame:
    """Potência (dBm) nas interfaces 1–8 e no porto acoplado, para cada frequência.

    path   : "filtros" (HFCN-3800+ + LFCW-8700+) ou "bypass"
    corner : "tip" (valores típicos), "max" ou "min" (limites das especificações)
    """
    c = _CURVAS
    adf = c["adf_fig13_suave_dBm"] if adf_smooth else c["adf_fig13_dBm"]
    desvio = adf - adf.iloc[0] + 1.0                         # +1 dB a 4 GHz (convenção da folha)

    disp = {"tip": 0.0, "max": SPEC["adf_disp"], "min": -SPEC["adf_disp"]}[corner]
    p1 = level_dbm + desvio + SOMA_DIF + disp

    balun = c["balun_il_dB"] if corner != "min" else np.full(len(F), SPEC["balun_il_max"])
    p2 = p1 - balun

    if corner == "min":
        att_il = np.where(F < 6.0, SPEC["att_il_max_lo"], SPEC["att_il_max_hi"])
    else:
        att_il = c["att_il_dB"].values
    err_lim = 0.5 + 0.05 * att_db if att_db > 0 else 0.0
    err = {"tip": att_error(att_db), "max": -err_lim, "min": +err_lim}[corner]
    p3 = p2 - att_il - att_db - err                          # bias-tee = 0 dB

    g = c["amp_g_dB"].values if corner != "min" else np.full(len(F), SPEC["amp_g_min"])
    p4 = p3 + g                                              # bias-tee = 0 dB

    sw_col = "sw_rf1_il_dB" if path == "filtros" else "sw_rf2_il_dB"
    sw = c[sw_col].values if corner != "min" else np.full(len(F), SPEC["sw_il_max"])
    p5 = p4 - sw
    if path == "filtros":
        if corner == "min":
            hpf = np.where(F >= 4.5, SPEC["hpf_il_max_45_9"],
                           np.where(F >= 4.25, SPEC["hpf_il_max_425_10"], c["hpf_il_dB"].values))
            lpf = np.full(len(F), SPEC["lpf_il_max"])
        else:
            hpf, lpf = c["hpf_il_dB"].values, c["lpf_il_dB"].values
        filt = hpf + lpf
    else:
        filt = np.zeros(len(F))
    p6 = p5 - filt
    p7 = p6 - sw
    p8 = p7 - SPEC["cpl_il_max"]
    cpl = {"tip": c["cpl_coupling_dB"].values, "max": -SPEC["cpl_c_min"], "min": -SPEC["cpl_c_max"]}[corner]
    pc = p7 + cpl

    return pd.DataFrame({"f_GHz": F, "P1": p1, "P2": p2, "P3": p3, "P4": p4, "P5": p5, "P6": p6,
                         "P7": p7, "P8": p8, "P_acoplado": pc, "filtros_dB": filt,
                         "amp_op1db": c["amp_op1db_dBm"].values})


def mismatch_bound(path: str = "filtros") -> tuple[np.ndarray, np.ndarray]:
    """Incerteza de pior caso por desadaptação entre andares adjacentes (dB, +/−).
    Usa os return loss conhecidos; o par ADF4372–balun fica de fora (sem dados)."""
    c = _CURVAS
    pairs = [
        (c["balun_rl_dB"], SPEC["att_rl"]),
        (SPEC["att_rl"], -c["amp_s11_dB"]),
        (-c["amp_s22_dB"], c["sw_rfc_rl_dB"]),
        (c["sw_rfc_rl_dB"], SPEC["cpl_rl"]),
    ]
    if path == "filtros":
        pairs += [(c["sw_rf1_rl_dB"], c["hpf_rl_dB"]), (c["hpf_rl_dB"], c["lpf_rl_dB"]),
                  (c["lpf_rl_dB"], c["sw_rf1_rl_dB"])]
    else:
        pairs += [(c["sw_rf2_rl_dB"], c["sw_rf2_rl_dB"])]
    up = np.zeros(len(F)); dn = np.zeros(len(F))
    for a, b in pairs:
        gg = _db2g(a) * _db2g(b)
        up += 20 * np.log10(1 + gg)
        dn += 20 * np.log10(1 - gg)
    return up, dn


def hpf_extrapolated() -> np.ndarray:
    return _CURVAS["hpf_extrapolado"].values.astype(bool)


# ---------------------------------------------------------------------------
# Limites globais (eixos estáticos) e AGC de nivelamento da saída
# ---------------------------------------------------------------------------
from functools import lru_cache


@lru_cache(maxsize=None)
def _att_err_matrix() -> np.ndarray:
    """Atenuação a mais do HMC425A (típica) para todos os estados: (n_estados, n_f)."""
    return np.array([att_error(s) for s in ATT_STATES])


@lru_cache(maxsize=None)
def global_limits() -> dict:
    """Mínimo e máximo possíveis de cada grandeza, em todas as combinações de nível,
    atenuação, caminho e caso (mín./máx.). Serve para fixar os eixos dos gráficos."""
    lo = {k: np.inf for k in ("P8", "P_acoplado", "P4", "P1_8")}
    hi = {k: -np.inf for k in lo}
    for path in ("filtros", "bypass"):
        for level, att, corner in ((max(ADF_LEVELS), 0.0, "max"), (min(ADF_LEVELS), 31.5, "min"),
                                   (max(ADF_LEVELS), 0.0, "tip"), (min(ADF_LEVELS), 31.5, "tip")):
            d = compute(level, att, path, corner)
            for k in ("P8", "P_acoplado", "P4"):
                lo[k] = min(lo[k], d[k].min()); hi[k] = max(hi[k], d[k].max())
            allp = d[[f"P{n}" for n in range(1, 9)]].values
            lo["P1_8"] = min(lo["P1_8"], allp.min()); hi["P1_8"] = max(hi["P1_8"], allp.max())
    return {k: (float(lo[k]), float(hi[k])) for k in lo}


def agc_level(target_dbm: float, path: str = "filtros", corner: str = "tip", mode: str = "fechada",
              p4_limit: float | None = None, adf_smooth: bool = True) -> pd.DataFrame:
    """AGC de nivelamento: em cada frequência escolhe o nível do ADF4372 e o estado do HMC425A
    que deixam a saída do acoplador (interface 8) mais perto do alvo.

    mode = "fechada": a escolha é feita com a resposta do próprio caso (o firmware mede o porto
           acoplado e corrige — compensa as variações de cada exemplar).
    mode = "tabela" : os códigos são calculados uma vez com a resposta típica e aplicados ao caso
           (calibração de fábrica sem realimentação).
    p4_limit: se dado, a saída do HMC8410 não pode passar este valor (dBm).
    Qualquer escolha a ≤ 0,3 dB do alvo conta como «no alvo»; entre essas escolhe o nível −1 dBm e
    a menor atenuação (evita comutar o ADF4372 entre −4 e −1 dBm sem necessidade).
    """
    states = np.array(ATT_STATES)

    def grids(cn):
        d0 = compute(0.0, 0.0, path, cn, adf_smooth)          # nível 0, atenuador a 0
        if cn == "tip":
            extra = _att_err_matrix()                          # (n_s, n_f)
        else:
            lim = np.where(states > 0, 0.5 + 0.05 * states, 0.0)[:, None] * np.ones((1, len(F)))
            extra = -lim if cn == "max" else lim
        att_tot = states[:, None] + extra                      # (n_s, n_f)
        return d0, att_tot

    d_sel, att_sel = grids("tip" if mode == "tabela" else corner)
    best = []
    for j in range(len(F)):
        cand = []
        for lv in ADF_LEVELS:
            p8 = d_sel["P8"].values[j] + lv - att_sel[:, j]
            p4 = d_sel["P4"].values[j] + lv - att_sel[:, j]
            ok = np.ones(len(states), bool) if p4_limit is None else p4 <= p4_limit
            for i in np.where(ok)[0]:
                # erro ≤ 0,3 dB conta como «no alvo» (passo do atenuador + erro de estado); entre
                # esses prefere −1 dBm e a menor atenuação → menos comutações do ADF4372
                e = abs(p8[i] - target_dbm)
                cand.append((0.0 if e <= 0.3 else round(e, 3), -lv, states[i], lv, i))
        if not cand:   # nenhum respeita o limite do HMC8410: atenuação máxima no nível mínimo
            cand = [(0, 0, states[-1], min(ADF_LEVELS), len(states) - 1)]
        cand.sort()
        best.append((cand[0][3], cand[0][4]))

    d_c, att_c = grids(corner)
    lv = np.array([b[0] for b in best]); idx = np.array([b[1] for b in best])
    a_nom = states[idx]
    a_tot = att_c[idx, np.arange(len(F))]
    out = pd.DataFrame({"f_GHz": F, "nivel": lv, "att": a_nom, "codigo": (a_nom / 0.5).astype(int)})
    for k in ("P1", "P2"):
        out[k] = d_c[k].values + lv
    for k in ("P3", "P4", "P5", "P6", "P7", "P8", "P_acoplado"):
        out[k] = d_c[k].values + lv - a_tot
    out["erro_alvo"] = out["P8"] - target_dbm
    out["amp_op1db"] = d_c["amp_op1db"].values
    return out


def agc_max_flat(path: str, adf_smooth: bool = True) -> float:
    """Maior alvo plano alcançável em toda a banda (típico): mínimo da saída a potência máxima."""
    d = compute(max(ADF_LEVELS), 0.0, path, "tip", adf_smooth)
    return float(d["P8"].min())
