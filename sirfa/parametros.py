"""Parâmetros globais da análise (barra lateral) com valores por omissão e a sua origem."""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields

import numpy as np

from sirfa import presets as ps
from sirfa.idioma import T, caminho, texto


@dataclass
class Globais:
    # Cadeias
    tx_preset: str = ps.TX_ATIVO
    rx_preset: str = ps.RX_ATIVO
    # Frequências de análise
    f1: float = 4.0
    f2: float = 8.0
    # TX — ponto de operação
    nivel_adf: float = -1.0
    att_tx: float = 6.5
    caminho_tx: str = "auto"
    adf_suave: bool = True
    rl_ant_tx: float = 10.0  # return loss da antena TX (porta isolada do acoplador)
    # Filtro comutado (TX e RX): no caminho «auto», LFCN-6000D+ até f_comut e bypass acima
    f_comut: float = 6.0
    # RX
    caminho_rx: str = "auto"
    sinal_modo: str = "gama"  # "gama" ou "radar"
    pin_min: float = -60.0
    pin_max: float = -20.0
    # Ligação pelo ar (modo radar)
    dist_mm: float = 100.0
    dist_tol_mm: float = 5.0
    g_ant_max: float = 9.0
    g_ant_min: float = 3.0
    rcs_max: float = -25.0
    rcs_min: float = -55.0
    d_ant_mm: float = 30.0
    iso_ant: float = 0.0  # 0 = acoplamento direto não considerado
    # Detetor AD8318 (gama de entrada) nas duas frequências
    det1_min: float = -60.0
    det1_max: float = -2.0
    det2_min: float = -55.0
    det2_max: float = 3.0
    # AGC RX
    alvo_modo: str = "comum_topo"  # comum_topo / topo / centro / meio / manual
    alvo_manual: float = -45.0
    tol: float = 0.5
    margem_p1db: float = 0.0
    regra_bypass: str = "prioridade"  # prioridade / nf
    # Ruído
    bp_lo: float = 0.05
    bp_hi: float = 6.0
    bw_bypass: float = 9.0
    snr_min: float = 10.0
    # Visualização
    mostrar_valores: bool = True


META = {
    "f1": (
        ("Frequency 1", "Frequência 1"),
        "GHz",
        ("Lower end of the sweep band (filtros-rf.md).", "Extremo inferior da banda do varrimento (filtros-rf.md)."),
    ),
    "f2": (
        ("Frequency 2", "Frequência 2"),
        "GHz",
        ("Upper end of the sweep band.", "Extremo superior da banda do varrimento."),
    ),
    "nivel_adf": (
        ("ADF4371 level per output", "Nível ADF4371 por saída"),
        "dBm",
        (
            "Project decision: −4 / −1 dBm without shunt inductor.",
            "Decisão do projeto: −4 / −1 dBm sem indutor shunt.",
        ),
    ),
    "att_tx": (
        ("TX attenuation", "Atenuação TX"),
        "dB",
        (
            "HMC425A, 0–31.5 dB in 0.5 dB steps. Default: 6.5 dB, the smallest fixed attenuation the firmware "
            "accepts, which keeps the amplifier below its P1dB at 8 GHz (19.8 dBm) with every part at its maximum.",
            "HMC425A, 0–31,5 dB em passos de 0,5 dB. Por omissão: 6,5 dB, a menor atenuação fixa que o firmware "
            "aceita, que mantém o amplificador abaixo do P1dB a 8 GHz (19,8 dBm) com todas as peças no máximo.",
        ),
    ),
    "caminho_tx": (
        ("TX filter path", "Caminho do filtro TX"),
        "",
        (
            "Switched filter: auto (filter up to the switching frequency, "
            "bypass above), filters (LFCN-6000D+, 6 GHz low-pass, across the "
            "whole band) or bypass.",
            "Filtro comutado: auto (filtro até à frequência de comutação, "
            "bypass acima), filtros (LFCN-6000D+, passa-baixo 6 GHz, em toda "
            "a banda) ou bypass.",
        ),
    ),
    "f_comut": (
        ("Filter switching frequency", "Frequência de comutação do filtro"),
        "GHz",
        (
            "“auto” path: LFCN-6000D+ up to this value, bypass "
            "above. Datasheets: the LFCN-6000D+ only has a "
            "specified loss up to 6 GHz (≤ 1.2 dB); the fixed "
            "LFCW-8000+ only guarantees rejection from 11 GHz (≥ "
            "20 dB; ≥ 30 dB in 12–15.5 GHz), so the 2nd harmonic "
            "is only covered without the LFCN-6000D+ for f ≥ 5.5 "
            "GHz. Valid range 5.5–6 GHz; 6 GHz gives ≥ 30 dB to "
            "the 2nd harmonic in bypass.",
            "Caminho «auto»: LFCN-6000D+ até este valor, bypass "
            "acima. Datasheets: o LFCN-6000D+ só tem perda "
            "especificada até 6 GHz (≤ 1,2 dB); o LFCW-8000+ "
            "fixo só garante rejeição a partir de 11 GHz (≥ 20 "
            "dB; ≥ 30 dB em 12–15,5 GHz), por isso a 2.ª "
            "harmónica só fica coberta sem o LFCN-6000D+ para f "
            "≥ 5,5 GHz. Gama válida 5,5–6 GHz; 6 GHz dá ≥ 30 dB "
            "à 2.ª harmónica no bypass.",
        ),
    ),
    "rl_ant_tx": (
        ("TX antenna return loss", "Return loss da antena TX"),
        "dB",
        (
            "ADJUSTABLE ASSUMPTION: the antennas have not been chosen "
            "yet. Used only in the level of the isolated port of the "
            "coupler (2nd AD8318). 10 dB ≈ VSWR 1.9.",
            "PRESSUPOSTO AJUSTÁVEL: as antenas ainda não estão "
            "escolhidas. Usado só no nível da porta isolada do acoplador "
            "(2.º AD8318). 10 dB ≈ VSWR 1,9.",
        ),
    ),
    "adf_suave": (
        ("Smoothed ADF4371", "ADF4371 suavizado"),
        "",
        (
            "Fig. 13 smoothed over 250 MHz (the ripple of ~±0.7 dB may come from the measurement).",
            "Fig. 13 suavizada a 250 MHz (a ondulação de ~±0,7 dB pode ser da medição).",
        ),
    ),
    "caminho_rx": (
        ("RX filter path", "Caminho do filtro RX"),
        "",
        (
            "RX switched filter: auto, filters or bypass (as in TX).",
            "Filtro comutado RX: auto, filtros ou bypass (como no TX).",
        ),
    ),
    "sinal_modo": (
        ("Origin of the RX signal", "Origem do sinal RX"),
        "",
        ("Defined range (min./max. Pin) or radar equation.", "Gama definida (Pin mín./máx.) ou equação do radar."),
    ),
    "pin_min": (
        ("Minimum Pin at the RX antenna", "Pin mínimo na antena RX"),
        "dBm",
        ("Jorge's working hypothesis (−60 dBm).", "Hipótese de trabalho do Jorge (−60 dBm)."),
    ),
    "pin_max": (
        ("Maximum Pin at the RX antenna", "Pin máximo na antena RX"),
        "dBm",
        ("Jorge's working hypothesis (−20 dBm).", "Hipótese de trabalho do Jorge (−20 dBm)."),
    ),
    "dist_mm": (
        ("Reader–tag distance", "Distância leitor–tag"),
        "mm",
        ("Mechanical support; the DWFP paper measured at 10 cm.", "Suporte mecânico; o artigo DWFP mediu a 10 cm."),
    ),
    "dist_tol_mm": (("Distance tolerance", "Tolerância da distância"), "mm", ("Hypothesis.", "Hipótese.")),
    "g_ant_max": (
        ("Antenna gain (max. case)", "Ganho das antenas (caso máx.)"),
        "dBi",
        ("Estimate (wideband planar antenna).", "Estimativa (antena planar de banda larga)."),
    ),
    "g_ant_min": (("Antenna gain (min. case)", "Ganho das antenas (caso mín.)"), "dBi", ("Estimate.", "Estimativa.")),
    "rcs_max": (
        ("Tag RCS (max. case)", "RCS da tag (caso máx.)"),
        "dBsm",
        ("UCR 2016, Fig. 5: ≈ −25 dBsm off the resonances.", "UCR 2016, Fig. 5: ≈ −25 dBsm fora das ressonâncias."),
    ),
    "rcs_min": (
        ("Tag RCS (min. case)", "RCS da tag (caso mín.)"),
        "dBsm",
        (
            "UCR 2016, Fig. 5: −50 to −55 dBsm at the bottom of the resonances.",
            "UCR 2016, Fig. 5: −50 a −55 dBsm no fundo das ressonâncias.",
        ),
    ),
    "d_ant_mm": (
        ("Largest antenna dimension", "Maior dimensão da antena"),
        "mm",
        ("Estimate, for the far-field limit.", "Estimativa, para o limite de campo distante."),
    ),
    "iso_ant": (
        ("TX antenna → RX antenna isolation", "Isolamento antena TX → antena RX"),
        "dB",
        ("To be measured; 0 = direct coupling not considered.", "A medir; 0 = acoplamento direto não considerado."),
    ),
    "det1_min": (
        ("AD8318 — min. input (f1)", "AD8318 — entrada mín. (f1)"),
        "dBm",
        ("Datasheet: −60 dBm at 3.6 GHz (±1 dB).", "Datasheet: −60 dBm a 3,6 GHz (±1 dB)."),
    ),
    "det1_max": (
        ("AD8318 — max. input (f1)", "AD8318 — entrada máx. (f1)"),
        "dBm",
        ("Datasheet: −2 dBm at 3.6 GHz.", "Datasheet: −2 dBm a 3,6 GHz."),
    ),
    "det2_min": (
        ("AD8318 — min. input (f2)", "AD8318 — entrada mín. (f2)"),
        "dBm",
        ("Datasheet: −55 dBm at 8 GHz (±3 dB).", "Datasheet: −55 dBm a 8 GHz (±3 dB)."),
    ),
    "det2_max": (
        ("AD8318 — max. input (f2)", "AD8318 — entrada máx. (f2)"),
        "dBm",
        ("Datasheet: +3 dBm at 8 GHz.", "Datasheet: +3 dBm a 8 GHz."),
    ),
    "tol": (
        ("AGC tolerance to the target", "Tolerância do AGC ao alvo"),
        "dB",
        (
            "Half a step of the total attenuation (2 ATT with the same code → 1 dB).",
            "Meio passo da atenuação total (2 ATT com o mesmo código → 1 dB).",
        ),
    ),
    "margem_p1db": (
        ("Minimum margin to P1dB", "Margem mínima até ao P1dB"),
        "dB",
        (
            "Jorge's choice; 0 = just do not exceed P1dB (worst case).",
            "Escolha do Jorge; 0 = só não passar o P1dB (pior caso).",
        ),
    ),
    "bp_lo": (
        ("RX noise bandwidth — start", "Banda de ruído RX — início"),
        "GHz",
        (
            "Only low-pass filters (no high-pass) → the band "
            "starts at the lower limit of the PMA3-14LN+ (0.05 GHz) "
            "[assumption].",
            "Só passa-baixos (sem passa-alto) → a banda "
            "começa no limite inferior do PMA3-14LN+ (0,05 GHz) "
            "[assunção].",
        ),
    ),
    "bp_hi": (
        ("RX noise bandwidth — end", "Banda de ruído RX — fim"),
        "GHz",
        (
            "“filters” path: LFCN-6000D+, 6 GHz low-pass "
            "[assumption: noise bandwidth up to the cut-off]. In the “auto” "
            "path it applies below the switching frequency; above it the "
            "bypass bandwidth is used.",
            "Caminho «filtros»: LFCN-6000D+, passa-baixo de 6 GHz "
            "[assunção: banda de ruído até ao corte]. No caminho «auto» "
            "vale abaixo da frequência de comutação; acima usa-se a banda em "
            "bypass.",
        ),
    ),
    "bw_bypass": (
        ("Noise bandwidth in bypass", "Banda de ruído em bypass"),
        "GHz",
        (
            "Limited by the fixed LFCW-8000+: 3.3 dB of loss at 9 GHz, "
            "27 dB at 10 GHz (S2P, cascatas-filtros-opcoes) → 9 GHz "
            "[assumption].",
            "Limitada pelo LFCW-8000+ fixo: 3,3 dB de perda a 9 GHz, 27 "
            "dB a 10 GHz (S2P, cascatas-filtros-opcoes) → 9 GHz "
            "[assunção].",
        ),
    ),
    "snr_min": (
        ("Minimum SNR at the detector", "SNR mínima no detetor"),
        "dB",
        (
            "UCR 2016 (10 dB “very pessimistic”, 20 dB recommended); DWFP 2024 (100 % detection down to 10 dB).",
            "UCR 2016 (10 dB «muito pessimista», 20 dB recomendado); DWFP 2024 (100 % de deteção até 10 dB).",
        ),
    ),
}


def meta() -> dict[str, tuple[str, str, str]]:
    """Nome, unidade e origem de cada parâmetro global, na língua escolhida."""
    return {k: tuple(texto(v) for v in vs) for k, vs in META.items()}


_VALORES_EN = {
    "gama": "range",
    "comum_topo": "common_top",
    "topo": "top",
    "centro": "centre",
    "meio": "middle",
    "prioridade": "priority",
    "nf": "NF",
}


def valor_texto(k: str, v):
    """Valor de um parâmetro global como se mostra nas tabelas."""
    if k.startswith("caminho"):
        return caminho(v)
    return T(_VALORES_EN.get(v, v), v) if isinstance(v, str) else v


def det_gama(g: Globais, f) -> tuple[np.ndarray, np.ndarray]:
    """Gama do AD8318 em f: valores das duas frequências, interpolados linearmente entre elas [assunção]."""
    f = np.asarray(f, float)
    xs = [g.f1, g.f2] if g.f2 > g.f1 else [g.f1, g.f1 + 1e-6]
    return np.interp(f, xs, [g.det1_min, g.det2_min]), np.interp(f, xs, [g.det1_max, g.det2_max])


def de_dict(d: dict) -> Globais:
    nomes = {x.name for x in fields(Globais)}
    return Globais(**{k: v for k, v in d.items() if k in nomes})


def para_dict(g: Globais) -> dict:
    return asdict(g)
