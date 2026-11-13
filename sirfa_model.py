"""
Modelo do balanço de potência SIRFA — cadeia RF8AUX.

Reproduz a folha "Balanco_Potencia_RF8AUX.xlsx" (docs/):
  - folha "Pressupostos": parâmetros editáveis por caso (F1/F2 × máx./mín.)
  - folha "Orçamento":    potência nas interfaces 1–20 do diagrama de blocos

Os valores por omissão vêm dessa folha. Nada aqui é inventado: os campos
"A definir" da folha continuam a 0 dB até o projeto os fechar.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import pandas as pd

CORNERS = ["F1 máx.", "F1 mín.", "F2 máx.", "F2 mín."]
OPTIONAL_PARAMS = {"iso_txrx", "rx_in", "p1db_rx", "psat_rx"}
# Nome atual → nome na folha Excel do projeto (para a importação)
LEGACY_LABELS = {"Filtro passa-banda RX — perda de inserção":
                 "Filtro passa-baixo RX — perda de inserção (ramo usado)"}
MIN_CORNERS = {"F1 mín.", "F2 mín."}

# ---------------------------------------------------------------------------
# Pressupostos (valores da folha "Pressupostos" do Excel do projeto)
# id, secção, parâmetro (texto igual ao da coluna A do Excel), unidade,
# [F1 máx., F1 mín., F2 máx., F2 mín.], fonte/nota
# ---------------------------------------------------------------------------
PARAMS = [
    ("p_set", "Sintetizador e configuração", "Potência definida no ADF4372, por saída RF8AUXP/N", "dBm",
     [-1, -4, -1, -4], "ADF4372: níveis −4 / −1 dBm sem indutor shunt"),
    ("desvio", "Sintetizador e configuração", "Desvio da potência com a frequência (face ao nominal)", "dB",
     [1, 1, -2.5, -2.5], "ADF4372 Fig. 13: +1 dB a 4 GHz, −2,5 dB a 8 GHz"),
    ("soma_dif", "Sintetizador e configuração", "Soma das duas saídas diferenciais (2 × P por saída)", "dB",
     [3.01, 3.01, 3.01, 3.01], "10·log(2); não é ganho do balun"),
    ("att_tx", "Sintetizador e configuração", "Atenuação TX programada (HMC425A)", "dB",
     [0, 31.5, 0, 31.5], "HMC425A: 0 a 31,5 dB em passos de 0,5 dB"),
    ("att_rx", "Sintetizador e configuração", "Atenuação RX programada (HMC425A)", "dB",
     [0, 31.5, 0, 31.5], "HMC425A: 0 a 31,5 dB"),
    ("p_set_rx", "Sintetizador e configuração", "Cenário RX: potência definida no ADF4372", "dBm",
     [-1, -1, -1, -1], "No cenário RX o TX está no ponto de operação"),
    ("att_tx_rx", "Sintetizador e configuração", "Cenário RX: atenuação TX", "dB",
     [0, 0, 0, 0], "No cenário RX o TX está no ponto de operação"),
    ("disp", "Sintetizador e configuração", "Dispersão da potência a frequência fixa", "dB",
     [1, -1, 1, -1], "ADF4372: RF Output Power Variation ±1 dB"),
    ("balun", "Componentes", "Balun NCR2-113+ — perda de inserção", "dB",
     [-0.76, -3.3, -0.99, -3.3], "NCR2-113+: típ. + 0,60 dB de referência; máx. 2,7 + 0,6 dB"),
    ("att_il", "Componentes", "HMC425A — perda de inserção (estado de referência)", "dB",
     [-3.5, -4, -4.5, -4.7], "HMC425A: 3,5/4,0 (2,2–6 GHz); 4,5/4,7 (6–8 GHz)"),
    ("biastee", "Componentes", "Bias-tee (cada)", "dB",
     [0, 0, 0, 0], "A definir — componentes discretos"),
    ("g_tx", "Componentes", "HMC8410 TX — ganho", "dB",
     [19.4, 15.5, 17.1, 15.5], "HMC8410: Fig. 9; mín. 15,5 dB (tabela 3–8 GHz)"),
    ("sw", "Componentes", "ADRF5019 — perda de inserção", "dB",
     [-0.6, -0.85, -0.85, -1.1], "ADRF5019: Fig. 9, −40 °C a +105 °C"),
    ("lpf_tx", "Componentes", "Filtro passa-baixo TX — perda de inserção (ramo usado)", "dB",
     [-0.22, -2.3, -0.77, -2.3], "LFCW-8700+ (substituto no ramo de 6 GHz)"),
    ("cpl_main", "Componentes", "FPC06152 — perda na linha principal", "dB",
     [-0.3, -0.3, -0.3, -0.3], "Página do distribuidor (sem datasheet)"),
    ("cpl", "Componentes", "FPC06152 — acoplamento", "dB",
     [-20, -22, -20, -22], "21 ± 1 dB, página do distribuidor"),
    ("esd_tx", "Componentes", "Proteção ESD TX", "dB", [0, 0, 0, 0], "A definir"),
    ("esd_rx", "Componentes", "Proteção ESD RX", "dB", [0, 0, 0, 0], "A definir"),
    ("prot_rx", "Componentes", "Proteção de entrada RX (pad / limitador)", "dB",
     [0, 0, 0, 0], "A definir — pad de 10–20 dB em estudo"),
    ("g_rx", "Componentes", "HMC8410 RX — ganho", "dB", [19.4, 15.5, 17.1, 15.5], "Igual ao TX"),
    ("div", "Componentes", "Divisor resistivo RX (PDR06390) — perda", "dB", [-6, -6, -6, -6],
     "PDR06390 (Knowles/DLI), divisor resistivo: 6 dB indicado pelo Jorge. Datasheet: curva típica "
     "≈ 5,7 dB (4 GHz) e 5,9 dB (8 GHz); «excess insertion loss» 1,0 dB típ. (simulação, final TBD)"),
    ("lpf_rx", "Componentes", "Filtro passa-banda RX — perda de inserção", "dB",
     [-0.22, -2.3, -0.77, -2.3], "Peça a definir (passa-banda com bypass). Valores do LFCW-8700+ como substituto. "
     "Em bypass a perda passa a 0 dB"),
    ("freq", "Ligação TX → TAG → RX", "Frequência", "GHz", [4, 4, 8, 8], ""),
    ("g_ant_tx", "Ligação TX → TAG → RX", "Ganho da antena TX", "dBi", [9, 3, 9, 3],
     "Estimativa (antena planar de banda larga)"),
    ("g_ant_rx", "Ligação TX → TAG → RX", "Ganho da antena RX", "dBi", [9, 3, 9, 3],
     "Estimativa (antena planar de banda larga)"),
    ("rcs", "Ligação TX → TAG → RX", "RCS da tag σ", "dBsm", [-25, -55, -25, -55],
     "UCR 2016, Fig. 5 (CST, tag Ø20 mm, 4–10 GHz): ≈ −25 a −30 dBsm fora das ressonâncias, "
     "−50 a −55 dBsm no fundo delas. Mín. = fundo da ressonância (a folha Excel usa −45)"),
    ("dist", "Ligação TX → TAG → RX", "Distância leitor–tag", "m", [0.05, 0.2, 0.05, 0.2],
     "Estimativa; artigo DWFP mediu a 10 cm"),
    ("d_ant", "Ligação TX → TAG → RX", "Maior dimensão da antena", "m", [0.03] * 4,
     "Estimativa, para verificar o campo distante"),
    ("iso_txrx", "Ligação TX → TAG → RX", "Isolamento direto TX → RX entre antenas", "dB",
     [float("nan")] * 4,
     "A medir — sem dados no projeto. Vazio = fuga direta não considerada. "
     "Inclui os ganhos das antenas (porto a porto)"),
    ("p1db", "Limites", "HMC8410 — P1dB mínimo (saída)", "dBm", [18] * 4, "HMC8410: mín. 18 dBm (3–8 GHz)"),
    ("psat", "Limites", "HMC8410 — PSAT típico", "dBm", [24, 24, 23, 23], "HMC8410: Fig. 22"),
    ("p1db_rx", "Limites", "Amplificador RX — P1dB (saída)", "dBm", [18] * 4,
     "HMC8410: mín. 18 dBm (3–8 GHz). Vazio = igual ao do TX"),
    ("psat_rx", "Limites", "Amplificador RX — PSAT típico", "dBm", [24, 24, 23, 23],
     "HMC8410: Fig. 22. Vazio = igual ao do TX"),
    ("det_max", "Limites", "AD8318 — entrada máxima", "dBm", [-2, -2, 3, 3],
     "AD8318: −2 dBm a 3,6 GHz; +3 dBm a 8 GHz"),
    ("nf_lna", "Ruído e fugas", "HMC8410 RX — figura de ruído", "dB", [1.4] * 4,
     "filtros-rf.md: NF 1,4 dB em 3–8 GHz (datasheet do HMC8410)"),
    ("bp_lo", "Ruído e fugas", "Filtro passa-banda RX — início da banda", "GHz", [4.35] * 4,
     "Hipótese: banda do varrimento (filtros-rf.md: 4,35–8 GHz). Peça a definir"),
    ("bp_hi", "Ruído e fugas", "Filtro passa-banda RX — fim da banda", "GHz", [8.0] * 4,
     "Hipótese: banda do varrimento (filtros-rf.md: 4,35–8 GHz). Peça a definir"),
    ("bw_bypass", "Ruído e fugas", "Banda de ruído em bypass", "GHz", [10.0] * 4,
     "Hipótese: limitada pelo HMC8410, especificado de 0,01 a 10 GHz (alternativas-adi-ate-10ghz.md)"),
    ("iso_sw", "Ruído e fugas", "ADRF5019 — isolamento do porto desligado", "dB", [45.0] * 4,
     "Datasheet ADRF5019, tabela 1: 50 dB até 3 GHz, 45 dB até 8 GHz, 35 dB até 10 GHz. "
     "Fuga da amostra TX (interface 20) para o detetor durante a medição RX"),
    ("snr_min", "Limites", "SNR mínima no detetor", "dB", [10.0] * 4,
     "UCR 2016: 10 dB é «muito pessimista», 20 dB recomendado; DWFP 2024: 100 % de deteção "
     "de clones até SNR de 10 dB"),
    ("det_min", "Limites", "AD8318 — entrada mínima", "dBm", [-60, -60, -55, -55],
     "AD8318: −60 dBm a 3,6 GHz; −55 dBm a 8 GHz"),
]

# Interfaces do diagrama de blocos: (nº, descrição, nome curto do bloco a jusante)
TX_INTERFACES = [
    (1, "ADF4372 RF8AUXP + RF8AUXN → Balun (soma das duas saídas)", "ADF4372"),
    (2, "Balun → Atenuador TX", "Balun"),
    (3, "Atenuador TX → Amplificador TX", "Atenuador"),
    (4, "Amplificador TX → Switch filtro TX 1", "HMC8410"),
    (5, "Switch TX 1 → Filtro passa-baixo TX (6 / 10 GHz)", "Switch 1"),
    (6, "Filtro passa-baixo TX → Switch TX 2", "Filtro PB"),
    (7, "Switch TX 2 → Acoplador", "Switch 2"),
    (8, "Acoplador → ESD", "Acoplador"),
    (9, "ESD → Antena TX", "ESD"),
]
RX_INTERFACES = [
    (10, "Antena RX → ESD", "Antena"),
    (11, "ESD → Proteção de entrada", "ESD"),
    (12, "Proteção → Amplificador RX", "Proteção"),
    (13, "Amplificador RX → Divisor", "HMC8410"),
    (14, "Divisor → Switch filtro RX 1", "Divisor"),
    (15, "Switch RX 1 → Filtro RX (passa-banda / bypass)", "Switch 1"),
    (16, "Filtro RX → Switch RX 2", "Filtro RX"),
    (17, "Switch RX 2 → Atenuador RX", "Switch 2"),
    (18, "Atenuador RX → Switch RX/TX", "Atenuador"),
    (19, "Switch RX/TX → Detetor", "Switch det."),
]


def validate_params(df: pd.DataFrame) -> list[str]:
    """Erros que impedem o cálculo (valores vazios ou fora do domínio)."""
    problems = []
    for _, r in df.iterrows():
        if r["id"] in OPTIONAL_PARAMS or r["id"] == "rx_bypass":
            continue
        for c in CORNERS:
            v = r[c]
            if v is None or pd.isna(v):
                problems.append(f"«{r['Parâmetro']}» ({c}) está vazio")
    p = params_to_dict(df)
    for c in CORNERS:
        q = p[c]
        for pid, nome in (("freq", "Frequência"), ("dist", "Distância leitor–tag"),
                          ("d_ant", "Maior dimensão da antena"), ("bw_bypass", "Banda de ruído em bypass")):
            if pid in q and not q[pid] > 0:
                problems.append(f"«{nome}» ({c}) tem de ser maior do que 0")
        if "bp_lo" in q and not (0 < q["bp_lo"] < q["bp_hi"]):
            problems.append(f"Banda do passa-banda RX ({c}): o início tem de ser > 0 e menor do que o fim")
        for pid, nome in (("att_tx", "Atenuação TX programada"), ("att_rx", "Atenuação RX programada"),
                          ("att_tx_rx", "Cenário RX: atenuação TX")):
            if pid in q and not (0 <= q[pid] <= 31.5):
                problems.append(f"«{nome}» ({c}) tem de estar entre 0 e 31,5 dB (HMC425A)")
    return problems


def default_params() -> pd.DataFrame:
    rows = []
    for pid, sec, label, unit, vals, note in PARAMS:
        rows.append({"id": pid, "Secção": sec, "Parâmetro": label, "Unidade": unit,
                     **dict(zip(CORNERS, vals)), "Fonte / nota": note})
    return pd.DataFrame(rows)


def params_to_dict(df: pd.DataFrame) -> dict[str, dict[str, float]]:
    """{corner: {id: valor}}"""
    out: dict[str, dict[str, float]] = {c: {} for c in CORNERS}
    for _, r in df.iterrows():
        for c in CORNERS:
            v = r[c]
            if v is None or pd.isna(v):
                # Parâmetros opcionais ficam NaN («não considerado»); os restantes valem 0
                out[c][r["id"]] = float("nan") if r["id"] in OPTIONAL_PARAMS else 0.0
            else:
                out[c][r["id"]] = float(v)
    for c in CORNERS:
        for k_rx, k_tx in (("p1db_rx", "p1db"), ("psat_rx", "psat")):
            if k_rx not in out[c]:          # linha inexistente (sessões/folhas antigas) → igual ao TX
                out[c][k_rx] = out[c].get(k_tx, float("nan"))
        # Ponto de operação nominal do TX no cenário RX (antes de qualquer ajuste/AGC):
        # é a ele que se refere a potência na antena RX quando é definida diretamente.
        out[c]["p_set_rx_nom"] = out[c].get("p_set_rx", -1.0)
        out[c]["att_tx_rx_nom"] = out[c].get("att_tx_rx", 0.0)
        out[c].setdefault("rx_in", float("nan"))
    return out


# ---------------------------------------------------------------------------
# Cálculos (mesmas fórmulas da folha)
# ---------------------------------------------------------------------------
def att_error(att_db: float, corner: str) -> float:
    """HMC425A: ±(0,5 + 5 % do estado) dB; só o caso mín. soma o erro (como na folha).
    A atenuação é relativa ao estado de referência, por isso a 0 dB não há erro
    (a perda de inserção desse estado já está na linha «perda de inserção»)."""
    if corner not in MIN_CORNERS or att_db <= 0:
        return 0.0
    return 0.5 + 0.05 * att_db


def wavelength_m(freq_ghz: float) -> float:
    return 0.299792458 / freq_ghz


def link_loss_db(g_tx: float, g_rx: float, freq_ghz: float, rcs_dbsm: float, dist_m: float) -> float:
    """Equação do radar bi-estática: Pr/Pt = Gt·Gr·λ²·σ / ((4π)³·R⁴)."""
    lam = wavelength_m(freq_ghz)
    return (g_tx + g_rx + 20 * math.log10(lam) + rcs_dbsm
            - 30 * math.log10(4 * math.pi) - 40 * math.log10(dist_m))


def far_field_limit_m(d_ant_m: float, freq_ghz: float) -> float:
    """Início do campo distante: o maior de 2D²/λ (Fraunhofer) e λ.
    Com antenas menores do que λ, o critério 2D²/λ sozinho é otimista."""
    lam = wavelength_m(freq_ghz)
    return max(2 * d_ant_m ** 2 / lam, lam)


def eff_coupling_db(link_db: float, iso_db: float) -> float:
    """Acoplamento total antena TX → antena RX = retorno da tag ⊕ fuga direta.
    Soma de potências (fases desconhecidas): valor médio. Com fases alinhadas o total
    pode ser até 6 dB acima do maior termo; em oposição pode anular-se."""
    if iso_db is None or math.isnan(iso_db):
        return link_db
    return 10 * math.log10(10 ** (link_db / 10) + 10 ** (-iso_db / 10))


def psum_db(*vals: float) -> float:
    """Soma de potências em dB(m), ignorando termos NaN/−inf."""
    tot = sum(10 ** (v / 10) for v in vals if v is not None and not math.isnan(v) and v > -400)
    return 10 * math.log10(tot) if tot > 0 else float("-inf")


def friis(stages: list[tuple[float, float]]) -> tuple[float, float]:
    """stages = [(ganho dB, NF dB)] → (ganho total dB, NF total dB)."""
    f_tot, g_acc = 1.0, 1.0
    for i, (g_db, nf_db) in enumerate(stages):
        f = 10 ** (nf_db / 10)
        f_tot = f if i == 0 else f_tot + (f - 1) / g_acc
        g_acc *= 10 ** (g_db / 10)
    return 10 * math.log10(g_acc), 10 * math.log10(f_tot)


def rx_noise_bw_ghz(p: dict[str, float]) -> float:
    if p.get("rx_bypass", 0.0) >= 0.5:
        return p.get("bw_bypass", 10.0)
    return max(p.get("bp_hi", 8.0) - p.get("bp_lo", 4.35), 1e-6)


def rx_noise_det(p: dict[str, float], filt_il: float, att_total: float) -> tuple[float, float]:
    """Ruído à entrada do detetor (dBm) e NF antena→detetor (dB), pela fórmula de Friis.
    Antena a T0 = 290 K (−174 dBm/Hz). Passivos com NF = perda."""
    passive = lambda g: (g, -g if g < 0 else 0.0)
    stages = [passive(p["esd_rx"]), passive(p["prot_rx"]), passive(p["biastee"]),
              (p["g_rx"], p.get("nf_lna", 1.4)), passive(p["biastee"]), passive(p["div"]),
              passive(p["sw"]), passive(filt_il), passive(p["sw"]),
              passive(att_total), passive(p["sw"])]
    g, nf = friis(stages)
    bw_hz = rx_noise_bw_ghz(p) * 1e9
    return -174 + 10 * math.log10(bw_hz) + nf + g, nf


def coupling_at(p: dict[str, float], dist_m: float) -> float:
    """Acoplamento efetivo para os pressupostos de um caso, a outra distância."""
    link = link_loss_db(p["g_ant_tx"], p["g_ant_rx"], p["freq"], p["rcs"], dist_m)
    return eff_coupling_db(link, p.get("iso_txrx", float("nan")))


@dataclass
class CornerResult:
    interfaces: dict          # nº → dBm (19 = com atenuação RX programada)
    p18_att0: float
    p19_att0: float
    p20: float
    tx_sample_det: float
    p_tx_rx_scenario: float
    link: float               # só o retorno da tag (equação do radar)
    coupling: float           # tag ⊕ fuga direta (o que chega à antena RX)
    tag_to_leak: float        # retorno da tag − fuga (dB); NaN se a fuga não for considerada
    err_tx: float
    err_rx: float
    # Detetor: ruído e fuga pelo switch RX/TX (dBm à entrada do detetor)
    noise_det: float          # com a atenuação RX programada
    noise_det_att0: float     # com o atenuador RX a 0 dB
    leak_sw_det: float        # amostra TX pelo isolamento do switch RX/TX (não passa pelo atenuador)
    total_det: float          # sinal ⊕ ruído ⊕ fuga, atenuação programada
    total_det_att0: float
    snr: float                # sinal − ruído, atenuação programada
    snr_att0: float
    sig_to_leak: float        # sinal − fuga pelo switch, atenuação programada
    sig_to_leak_att0: float
    nf_rx: float              # figura de ruído antena → detetor (dB), atenuador RX a 0 dB
    noise_bw_ghz: float
    wavelength: float
    far_field: float
    far_field_ok: bool


def compute_corner(p: dict[str, float], corner: str) -> CornerResult:
    err_tx = att_error(p["att_tx"], corner)
    err_rx = att_error(p["att_rx"], corner)
    P = {}
    P[1] = p["p_set"] + p["desvio"] + p["disp"] + p["soma_dif"]
    P[2] = P[1] + p["balun"]
    P[3] = P[2] + p["att_il"] - p["att_tx"] - err_tx + p["biastee"]
    P[4] = P[3] + p["g_tx"] + p["biastee"]
    P[5] = P[4] + p["sw"]
    P[6] = P[5] + p["lpf_tx"]
    P[7] = P[6] + p["sw"]
    P[8] = P[7] + p["cpl_main"]
    P[9] = P[8] + p["esd_tx"]

    # Cenário RX: TX no ponto de operação
    err_tx_rx = att_error(p["att_tx_rx"], corner)
    p_tx_rx = (p["p_set_rx"] + p["desvio"] + p["disp"] + p["soma_dif"] + p["balun"] + p["att_il"]
               - p["att_tx_rx"] - err_tx_rx + 2 * p["biastee"] + p["g_tx"] + 2 * p["sw"] + p["lpf_tx"]
               + p["cpl_main"] + p["esd_tx"])
    link = link_loss_db(p["g_ant_tx"], p["g_ant_rx"], p["freq"], p["rcs"], p["dist"])

    iso = p.get("iso_txrx", float("nan"))
    coupling = eff_coupling_db(link, iso)
    tag_to_leak = link + iso if not math.isnan(iso) else float("nan")
    rx_in = p.get("rx_in", float("nan"))
    if rx_in is not None and not math.isnan(rx_in):
        # Potência na antena RX definida diretamente (no ponto de operação nominal do TX);
        # mudanças de TX (ajuste/AGC) deslocam-na na mesma quantidade.
        a_nom = p.get("att_tx_rx_nom", 0.0)
        p_tx_nom = p_tx_rx + (p.get("p_set_rx_nom", p["p_set_rx"]) - p["p_set_rx"]) \
            - (a_nom + att_error(a_nom, corner)) + (p["att_tx_rx"] + err_tx_rx)
        P[10] = rx_in + (p_tx_rx - p_tx_nom)
    else:
        P[10] = p_tx_rx + coupling
    P[11] = P[10] + p["esd_rx"]
    P[12] = P[11] + p["prot_rx"] + p["biastee"]
    P[13] = P[12] + p["g_rx"] + p["biastee"]
    P[14] = P[13] + p["div"]
    P[15] = P[14] + p["sw"]
    filt_il = 0.0 if p.get("rx_bypass", 0.0) >= 0.5 else p["lpf_rx"]
    P[16] = P[15] + filt_il
    P[17] = P[16] + p["sw"]
    P[18] = P[17] + p["att_il"] - p["att_rx"] - err_rx
    p18_0 = P[17] + p["att_il"]
    P[19] = P[18] + p["sw"]
    p19_0 = p18_0 + p["sw"]
    p20 = P[7] + p["cpl"]
    sample = p20 + p["sw"]

    # Ruído no detetor (Friis) e fuga da amostra TX pelo switch RX/TX
    att_prog = p["att_il"] - p["att_rx"] - err_rx
    noise, _ = rx_noise_det(p, filt_il, att_prog)
    noise0, nf_rx = rx_noise_det(p, filt_il, p["att_il"])      # NF mostrada: atenuador RX a 0 dB
    p20_rx = p_tx_rx - p["esd_tx"] - p["cpl_main"] + p["cpl"]     # amostra TX no cenário RX
    leak_sw = p20_rx - p.get("iso_sw", 45.0)
    tot = psum_db(P[19], noise, leak_sw)
    tot0 = psum_db(p19_0, noise0, leak_sw)

    ff = far_field_limit_m(p["d_ant"], p["freq"])
    return CornerResult(P, p18_0, p19_0, p20, sample, p_tx_rx, link, coupling, tag_to_leak,
                        err_tx, err_rx,
                        noise, noise0, leak_sw, tot, tot0, P[19] - noise, p19_0 - noise0,
                        P[19] - leak_sw, p19_0 - leak_sw, nf_rx, rx_noise_bw_ghz(p),
                        wavelength_m(p["freq"]), ff, p["dist"] >= ff)


def compute_all(df_params: pd.DataFrame, overrides: dict | None = None) -> dict[str, CornerResult]:
    """overrides: {id: valor} aplicado a todos os casos, ou {id: {caso: valor}}."""
    pd_ = params_to_dict(df_params)
    for pid, v in (overrides or {}).items():
        for c in CORNERS:
            pd_[c][pid] = v[c] if isinstance(v, dict) else float(v)
    return {c: compute_corner(pd_[c], c) for c in CORNERS}


ADF_LEVELS_DBM = [-4.0, -1.0]   # níveis RF8AUX sem indutor shunt (decisão do projeto)
ATT_STEPS_DB = [i * 0.5 for i in range(64)]   # HMC425A: 0 a 31,5 dB em passos de 0,5 dB


def budget_table(res: dict[str, CornerResult]) -> pd.DataFrame:
    """Tabela igual à folha "Orçamento"."""
    rows = []
    def add(n, label, key):
        rows.append({"Nº": n, "Interface": label, **{c: key(res[c]) for c in CORNERS}})
    for n, label, _ in TX_INTERFACES:
        add(str(n), label, lambda r, n=n: r.interfaces[n])
    add("—", "Cenário RX: potência na antena TX (ponto de operação)", lambda r: r.p_tx_rx_scenario)
    add("—", "Ar: perda TX → TAG → RX (dB)", lambda r: r.link)
    add("—", "Fuga direta TX → RX (dB, −isolamento)",
        lambda r: r.link - r.tag_to_leak if not math.isnan(r.tag_to_leak) else float("nan"))
    add("—", "Ar: acoplamento total na antena RX (tag ⊕ fuga, dB)", lambda r: r.coupling)
    for n, label, _ in RX_INTERFACES:
        add(str(n), label, lambda r, n=n: r.interfaces[n])
        if n == 18:
            add("", "   idem, com atenuador RX a 0 dB", lambda r: r.p18_att0)
        if n == 19:
            add("", "   idem, com atenuador RX a 0 dB", lambda r: r.p19_att0)
    add("", "Ruído à entrada do detetor (dBm)", lambda r: r.noise_det)
    add("", "Fuga da amostra TX pelo switch RX/TX (dBm)", lambda r: r.leak_sw_det)
    add("", "Total no detetor: sinal ⊕ ruído ⊕ fuga (dBm)", lambda r: r.total_det)
    add("", "SNR no detetor (dB)", lambda r: r.snr)
    add("", "Sinal − fuga pelo switch (dB)", lambda r: r.sig_to_leak)
    add("20", "Acoplador (porto acoplado) → Switch RX/TX", lambda r: r.p20)
    add("", "Amostra TX à entrada do detetor (20 → detetor)", lambda r: r.tx_sample_det)
    return pd.DataFrame(rows)


def summary(res: dict[str, CornerResult], p: dict[str, dict[str, float]]) -> pd.DataFrame:
    """Resumo da folha: gama exigida no detetor vs gama do AD8318 (por frequência)."""
    rows = []
    for fmax, fmin in (("F1 máx.", "F1 mín."), ("F2 máx.", "F2 mín.")):
        need = res[fmax].interfaces[19] - res[fmin].p19_att0
        have = p[fmax]["det_max"] - p[fmin]["det_min"]
        rows.append({
            "Frequência (GHz)": p[fmax]["freq"],
            "Gama exigida no detetor (dB)": need,
            "Gama do AD8318 (dB)": have,
            "Excesso a absorver (dB)": need - have,
            # Derivados diretos dos mesmos números:
            "Atenuação mín. para não saturar (dB)": max(0.0, res[fmax].interfaces[19] - p[fmax]["det_max"]),
            "Margem acima do mínimo, atenuador a 0 (dB)": res[fmin].p19_att0 - p[fmin]["det_min"],
        })
    return pd.DataFrame(rows)


def checks(res: dict[str, CornerResult], p: dict[str, dict[str, float]]) -> pd.DataFrame:
    rows = []
    for c in CORNERS:
        r, q = res[c], p[c]
        tag = f"{q['freq']:g} GHz {c.split()[1]}"
        for n, name, k1, k2 in ((4, "HMC8410 TX (saída, interface 4)", "p1db", "psat"),
                                (13, f"{q.get('amp_rx_nome', 'HMC8410')} RX (saída, interface 13)",
                                 "p1db_rx", "psat_rx")):
            v = r.interfaces[n]
            psat_ok = not math.isnan(q[k2])
            st = "Acima do PSAT" if psat_ok and v > q[k2] else "Acima do P1dB" if v > q[k1] else "OK"
            lim = f"P1dB {q[k1]:g}" + (f" / PSAT {q[k2]:g}" if psat_ok else "") + " dBm"
            rows.append({"Caso": tag, "Verificação": name, "Valor (dBm)": v, "Limite": lim, "Estado": st})
        for v, name in ((r.interfaces[19], "Detetor (19), atenuador RX programado"),
                        (r.p19_att0, "Detetor (19), atenuador RX a 0 dB"),
                        (r.tx_sample_det, "Detetor, amostra TX (20)")):
            st = ("Acima da gama" if v > q["det_max"] else
                  "Abaixo da gama" if v < q["det_min"] else "OK")
            rows.append({"Caso": tag, "Verificação": name, "Valor (dBm)": v,
                         "Limite": f"{q['det_min']:g} a {q['det_max']:g} dBm", "Estado": st})
        for v, v0, name in ((r.snr, r.snr_att0, "SNR no detetor"),
                            (r.sig_to_leak, r.sig_to_leak_att0, "Sinal face à fuga pelo switch RX/TX")):
            rows.append({"Caso": tag, "Verificação": name, "Valor (dBm)": float("nan"),
                         "Limite": f"{v:+.1f} dB (atenuador a 0: {v0:+.1f} dB); mínimo {q['snr_min']:g} dB",
                         "Estado": "OK" if v >= q["snr_min"] else "Abaixo do mínimo"})
        if not math.isnan(r.tag_to_leak):
            rows.append({"Caso": tag, "Verificação": "Retorno da tag face à fuga direta",
                         "Valor (dBm)": float("nan"),
                         "Limite": f"tag − fuga = {r.tag_to_leak:+.1f} dB",
                         "Estado": "OK" if r.tag_to_leak >= 0 else "Fuga domina"})
        rows.append({"Caso": tag, "Verificação": "Campo distante (R ≥ máx(2D²/λ, λ))",
                     "Valor (dBm)": float("nan"),
                     "Limite": f"R = {q['dist']*1000:.0f} mm, limite = {r.far_field*1000:.0f} mm",
                     "Estado": "OK" if r.far_field_ok else "Campo próximo"})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Importação do Excel do projeto
# ---------------------------------------------------------------------------
def import_from_excel(file, base: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Lê a folha "Pressupostos" (colunas A e C–F) e atualiza os parâmetros
    cujo texto na coluna A coincide. Devolve (df, parâmetros não encontrados)."""
    import openpyxl

    wb = openpyxl.load_workbook(file, data_only=True)
    ws = wb["Pressupostos"]
    found = {}
    for row in ws.iter_rows(min_row=1, max_col=6, values_only=True):
        label = row[0]
        if isinstance(label, str):
            vals = row[2:6]
            if all(isinstance(v, (int, float)) for v in vals):
                found[label.strip()] = [float(v) for v in vals]
    df = base.copy()
    missing = []
    for i, r in df.iterrows():
        label = r["Parâmetro"]
        if label not in found and label in LEGACY_LABELS and LEGACY_LABELS[label] in found:
            label = LEGACY_LABELS[label]
        if label in found:
            for c, v in zip(CORNERS, found[label]):
                df.at[i, c] = v
        else:
            missing.append(r["Parâmetro"])
    return df, missing


# ---------------------------------------------------------------------------
# Controlo automático (AGC) — escolha do ajuste TX/RX por caso
# ---------------------------------------------------------------------------
# Em dB tudo se soma: com o nível do ADF4372 L, a atenuação TX a_t e a RX a_r,
#   P13 = B + L − a_t − e(a_t)
#   P19 = A + L − a_t − e(a_t) − a_r − e(a_r)
# onde A e B são as interfaces 19 e 13 calculadas com L = 0 e atenuadores a 0.
# Isto permite testar todas as combinações (2 × 64 × 64) de uma vez.

def agc_bases(df_params: pd.DataFrame, pad_db: float = 0.0,
              overrides: dict | None = None) -> dict[str, dict]:
    """Bases do AGC por caso, com nível do ADF = 0 e atenuadores a 0:
    A = sinal no detetor, B = saída do HMC8410 RX, N0 = ruído no detetor,
    Lk0 = fuga pelo switch, kTB = ruído térmico na banda (piso de um atenuador)."""
    pd_ = params_to_dict(df_params)
    out = {}
    for c in CORNERS:
        q = dict(pd_[c], p_set_rx=0.0, att_tx_rx=0.0, att_rx=0.0, prot_rx=pd_[c]["prot_rx"] - pad_db)
        for k, v in (overrides or {}).items():
            q[k] = v[c] if isinstance(v, dict) else v
        r = compute_corner(q, c)
        out[c] = {"A": r.interfaces[19], "B": r.interfaces[13], "N0": r.noise_det_att0,
                  "Lk0": r.leak_sw_det, "kTB": -174 + 10 * math.log10(r.noise_bw_ghz * 1e9)}
    return out


def agc_choose(base: dict, corner: str, det_min: float, det_max: float, p1db: float,
               target: float, snr_min: float = 10.0, allow_tx: bool = True,
               fixed_level: float = -1.0, fixed_att_tx: float = 0.0, shift: float = 0.0) -> dict:
    """Escolhe (nível, atenuação TX, atenuação RX) para um caso.

    No detetor somam-se o sinal, o ruído (que também passa pelo atenuador RX, até ao piso
    kTB) e a fuga da amostra TX pelo switch RX/TX (que NÃO passa pelo atenuador RX).
    Prioridades:
      1. total no detetor dentro da gama do AD8318;
      2. saída do HMC8410 RX abaixo do P1dB mínimo;
      3. SNR e sinal/fuga acima do mínimo;
      4. total no detetor o mais perto possível do alvo (passos de 0,5 dB);
      5. em empate, a maior potência de TX e a menor atenuação RX.
    `shift` desloca o sinal (ex.: outra distância), sem mexer no ruído nem na fuga.
    """
    import numpy as np

    A, B = base["A"] + shift, base["B"] + shift
    N0, Lk0, kTB = base["N0"], base["Lk0"], base["kTB"]
    atts = np.array(ATT_STEPS_DB)
    err = np.array([att_error(a, corner) for a in atts])
    if allow_tx:
        lv = np.repeat(ADF_LEVELS_DBM, len(atts))
        at = np.tile(atts, len(ADF_LEVELS_DBM))
        et = np.tile(err, len(ADF_LEVELS_DBM))
    else:
        i = ATT_STEPS_DB.index(fixed_att_tx)
        lv, at, et = np.array([fixed_level]), np.array([fixed_att_tx]), np.array([err[i]])
    tx = lv - at - et
    TX, AR = np.meshgrid(tx, atts, indexing="ij")
    _, ER = np.meshgrid(tx, err, indexing="ij")
    p13 = B + TX
    sig = A + TX - AR - ER
    g = 10 ** (-(AR + ER) / 10)
    noise = 10 * np.log10(10 ** (N0 / 10) * g + 10 ** (kTB / 10) * (1 - g))
    leak = Lk0 + TX
    total = 10 * np.log10(10 ** (sig / 10) + 10 ** (noise / 10) + 10 ** (leak / 10))
    snr = sig - noise
    s2l = sig - leak

    viol_det = np.maximum(det_min - total, 0) + np.maximum(total - det_max, 0)
    viol_amp = np.maximum(p13 - p1db, 0)
    viol_q = np.maximum(snr_min - snr, 0) + np.maximum(snr_min - s2l, 0)
    dist = np.round(np.abs(total - target) / 0.5)
    keys = (AR.ravel(), -TX.ravel(), dist.ravel(), np.round(viol_q.ravel(), 2),
            np.round(viol_amp.ravel(), 3), np.round(viol_det.ravel(), 3))
    k = np.lexsort(keys)[0]
    i, j = np.unravel_index(k, sig.shape)
    res = {
        "nivel": float(lv[i]), "att_tx": float(at[i]), "att_rx": float(atts[j]),
        "p13": float(p13[i, j]), "p19": float(total[i, j]), "sinal": float(sig[i, j]),
        "ruido": float(noise[i, j]), "fuga": float(leak[i, j]),
        "snr": float(snr[i, j]), "s2l": float(s2l[i, j]),
        "det_ok": bool(viol_det[i, j] == 0), "amp_ok": bool(viol_amp[i, j] == 0),
        "q_ok": bool(viol_q[i, j] == 0),
    }
    if not res["det_ok"]:
        res["estado"] = ("abaixo da gama mesmo sem atenuação" if res["p19"] < det_min
                         else "saturação mesmo com atenuação máxima")
    elif not res["amp_ok"]:
        res["estado"] = ("amplificador RX acima do P1dB mesmo com TX mínimo" if allow_tx
                         else "amplificador RX acima do P1dB (TX fixo — baixar o TX manual)")
    elif not res["q_ok"]:
        res["estado"] = ("SNR abaixo do mínimo" if res["snr"] < snr_min
                         else "sinal − fuga pelo switch abaixo do mínimo")
    else:
        res["estado"] = "OK"
    return res
