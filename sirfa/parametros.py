"""Parâmetros globais da análise (barra lateral) com valores por omissão e a sua origem."""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields

import numpy as np

from sirfa import presets as ps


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
    att_tx: float = 0.0
    caminho_tx: str = "filtros"
    adf_suave: bool = True
    # RX
    caminho_rx: str = "filtros"
    sinal_modo: str = "gama"          # "gama" ou "radar"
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
    iso_ant: float = 0.0              # 0 = acoplamento direto não considerado
    contraste_min: float = 10.0       # mergulho mínimo que tem de chegar ao detetor
    # Detetor AD8318 (gama de entrada) nas duas frequências
    det1_min: float = -60.0
    det1_max: float = -2.0
    det2_min: float = -55.0
    det2_max: float = 3.0
    # AGC RX
    alvo_modo: str = "comum_topo"     # comum_topo / topo / centro / meio / manual
    alvo_manual: float = -45.0
    tol: float = 0.5
    margem_p1db: float = 0.0
    regra_bypass: str = "prioridade"  # prioridade / nf
    # Ruído
    bp_lo: float = 4.35
    bp_hi: float = 8.0
    bw_bypass: float = 10.0
    snr_min: float = 10.0
    # Visualização
    mostrar_valores: bool = True


META = {
    "f1": ("Frequência 1", "GHz", "Extremo inferior da banda do varrimento (filtros-rf.md)."),
    "f2": ("Frequência 2", "GHz", "Extremo superior da banda do varrimento."),
    "nivel_adf": ("Nível ADF4372 por saída", "dBm", "Decisão do projeto: −4 / −1 dBm sem indutor shunt."),
    "att_tx": ("Atenuação TX", "dB", "HMC425A, 0–31,5 dB em passos de 0,5 dB."),
    "caminho_tx": ("Caminho do filtro TX", "", "Filtro comutado: filtros (HFCN-3800+ + LFCW-8700+) ou bypass."),
    "adf_suave": ("ADF4372 suavizado", "", "Fig. 13 suavizada a 250 MHz (a ondulação de ~±0,7 dB pode ser da medição)."),
    "caminho_rx": ("Caminho do filtro RX", "", "Filtro comutado RX: filtros ou bypass."),
    "sinal_modo": ("Origem do sinal RX", "", "Gama definida (Pin mín./máx.) ou equação do radar."),
    "pin_min": ("Pin mínimo na antena RX", "dBm", "Hipótese de trabalho do Jorge (−60 dBm)."),
    "pin_max": ("Pin máximo na antena RX", "dBm", "Hipótese de trabalho do Jorge (−20 dBm)."),
    "dist_mm": ("Distância leitor–tag", "mm", "Suporte mecânico; o artigo DWFP mediu a 10 cm."),
    "dist_tol_mm": ("Tolerância da distância", "mm", "Hipótese."),
    "g_ant_max": ("Ganho das antenas (caso máx.)", "dBi", "Estimativa (antena planar de banda larga)."),
    "g_ant_min": ("Ganho das antenas (caso mín.)", "dBi", "Estimativa."),
    "rcs_max": ("RCS da tag (caso máx.)", "dBsm", "UCR 2016, Fig. 5: ≈ −25 dBsm fora das ressonâncias."),
    "rcs_min": ("RCS da tag (caso mín.)", "dBsm", "UCR 2016, Fig. 5: −50 a −55 dBsm no fundo das ressonâncias."),
    "d_ant_mm": ("Maior dimensão da antena", "mm", "Estimativa, para o limite de campo distante."),
    "iso_ant": ("Isolamento antena TX → antena RX", "dB", "A medir; 0 = acoplamento direto não considerado."),
    "contraste_min": ("Mergulho mínimo visível no detetor", "dB", "Hipótese de trabalho: abaixo disto a "
                      "ressonância confunde-se com a ondulação da cadeia. A rever com medições."),
    "det1_min": ("AD8318 — entrada mín. (f1)", "dBm", "Datasheet: −60 dBm a 3,6 GHz (±1 dB)."),
    "det1_max": ("AD8318 — entrada máx. (f1)", "dBm", "Datasheet: −2 dBm a 3,6 GHz."),
    "det2_min": ("AD8318 — entrada mín. (f2)", "dBm", "Datasheet: −55 dBm a 8 GHz (±3 dB)."),
    "det2_max": ("AD8318 — entrada máx. (f2)", "dBm", "Datasheet: +3 dBm a 8 GHz."),
    "tol": ("Tolerância do AGC ao alvo", "dB", "Meio passo da atenuação total (2 ATT com o mesmo código → 1 dB)."),
    "margem_p1db": ("Margem mínima até ao P1dB", "dB", "Escolha do Jorge; 0 = só não passar o P1dB (pior caso)."),
    "bp_lo": ("Banda de ruído RX — início", "GHz", "Banda do varrimento (filtros-rf.md: 4,35–8 GHz)."),
    "bp_hi": ("Banda de ruído RX — fim", "GHz", "Banda do varrimento."),
    "bw_bypass": ("Banda de ruído em bypass", "GHz", "Limitada pelos amplificadores (até ~10 GHz)."),
    "snr_min": ("SNR mínima no detetor", "dB", "UCR 2016 (10 dB «muito pessimista», 20 dB recomendado); "
                "DWFP 2024 (100 % de deteção até 10 dB)."),
}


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
