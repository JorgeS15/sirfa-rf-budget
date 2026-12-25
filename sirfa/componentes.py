"""
Biblioteca única de componentes do SIRFA.

Cada peça é avaliada num vetor de frequências f (GHz) e devolve um «andar» com três valores por
grandeza — típico, mínimo e máximo — onde mínimo/máximo vêm das especificações do datasheet. Onde o
datasheet só dá o típico, a banda colapsa no típico. As fontes de cada número estão em PECAS[...].fonte
e aparecem na página «Fontes e fórmulas».

Convenções
  G   ganho (dB; perdas são negativas).        G.min = pior caso (menos ganho / mais perda)
  NF  figura de ruído (dB). Passivo a T0 = 290 K: NF = perda.
  IP1 ponto de compressão de 1 dB referido à entrada (dBm); +inf = linear (sem especificação).
  OP1 idem à saída (só amplificadores).
  rl_in / rl_out  return loss (dB, positivo) para a incerteza de desadaptação; None = desconhecido.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sirfa.idioma import T, texto

AQUI = os.path.dirname(os.path.abspath(__file__))
DADOS = os.path.join(AQUI, "dados")
_CURVAS = pd.read_csv(os.path.join(DADOS, "curvas_tx.csv"))
_ERRO = pd.read_csv(os.path.join(DADOS, "hmc425a_erro.csv"))
_FPC76 = pd.read_csv(os.path.join(DADOS, "fpc06076.csv"))  # do FPC06076_Data.s4p (gerar_fpc06076.py)
F_CURVAS = _CURVAS["f_GHz"].values  # 4,00 … 8,00 GHz, passo de 10 MHz
INF = float("inf")

ADF_NIVEIS = [-4.0, -1.0]  # dBm por saída RF8AUX (decisão do projeto, sem indutor shunt)
ATT_ESTADOS = [i * 0.5 for i in range(64)]  # HMC425A: 0 a 31,5 dB em passos de 0,5 dB
SOMA_DIF = 10 * np.log10(2)  # soma das duas saídas diferenciais RF8AUXP/N (+3,01 dB)


# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------
def curva(col: str, f) -> np.ndarray:
    """Coluna de curvas_tx.csv interpolada em f (fora de 4–8 GHz fica o valor da extremidade)."""
    return np.interp(np.asarray(f, float), F_CURVAS, _CURVAS[col].values)


def _arr(v, f) -> np.ndarray:
    return np.broadcast_to(np.asarray(v, float), np.shape(f)).astype(float).copy()


def _tri(typ, mn=None, mx=None, f=None) -> dict:
    t = _arr(typ, f)
    return {"typ": t, "min": t.copy() if mn is None else _arr(mn, f), "max": t.copy() if mx is None else _arr(mx, f)}


def _fora_curvas(f) -> bool:
    f = np.asarray(f, float)
    return bool(np.any(f < F_CURVAS[0] - 1e-9) or np.any(f > F_CURVAS[-1] + 1e-9))


@dataclass
class Andar:
    nome: str  # etiqueta (ex.: «LNA 1»)
    peca: str  # chave em PECAS
    tipo: str  # "amp", "att", "pas"
    G: dict
    NF: dict
    IP1: dict
    OP1: dict | None = None
    psat: np.ndarray | None = None
    rl_in: np.ndarray | None = None
    rl_out: np.ndarray | None = None
    lateral: dict | None = None  # saída lateral: {"nome", "G": tri} — nível = entrada do andar + G
    avisos: list = field(default_factory=list)
    # porta isolada de um acoplador: {"nome", "fwd": tri (entrada → isolada), "ref": tri (saída → isolada)}
    isolada: dict | None = None


def _passivo(
    nome,
    peca,
    f,
    il_typ,
    il_max=None,
    il_min=None,
    ip1=INF,
    rl_in=None,
    rl_out=None,
    avisos=None,
    tipo="pas",
    lateral=None,
) -> Andar:
    il_t = _arr(il_typ, f)
    il_M = il_t.copy() if il_max is None else np.maximum(_arr(il_max, f), il_t)
    il_m = il_t.copy() if il_min is None else np.minimum(_arr(il_min, f), il_t)
    G = {"typ": -il_t, "min": -il_M, "max": -il_m}
    NF = {"typ": il_t, "min": il_m, "max": il_M}
    ip = _tri(ip1, f=f)
    return Andar(nome, peca, tipo, G, NF, ip, None, None, rl_in, rl_out, lateral, avisos or [])


def _amp(nome, peca, f, g, nf, op, psat=None, rl_in=None, rl_out=None, avisos=None) -> Andar:
    ip = {"typ": op["typ"] - g["typ"] + 1, "min": op["min"] - g["max"] + 1, "max": op["max"] - g["min"] + 1}
    return Andar(nome, peca, "amp", g, nf, ip, op, psat, rl_in, rl_out, None, avisos or [])


# ---------------------------------------------------------------------------
# Dados tabelados
# ---------------------------------------------------------------------------
def _hmc8410_tabela(f) -> dict:
    """HMC8410 Rev. G, tabelas 1–3 (25 °C, 5 V, 65 mA)."""
    f = np.asarray(f, float)
    lo, hi = f <= 3.0, f > 8.0
    sel = lambda a, b, c: np.where(lo, a, np.where(hi, c, b))
    return {
        "g_typ": sel(19.5, 18.0, 16.0),
        "g_min": sel(17.5, 15.5, 13.0),
        "nf_typ": sel(1.1, 1.4, 1.7),
        "nf_max": sel(1.6, 1.9, 2.2),
        "op_typ": sel(21.0, 21.0, 19.5),
        "op_min": sel(19.0, 18.0, 17.5),
        "psat": sel(23.9, 23.6, 21.9),
    }


_PMA_F = [2.0, 4.0, 8.0, 10.0]
_PMA = {
    "g_min": [20.0, 20.0, 20.3, 20.3],
    "g_typ": [22.6, 22.6, 23.1, 21.6],
    "g_max": [24.4, 24.3, 24.9, 24.9],
    "nf_typ": [1.0, 1.1, 1.2, 2.1],
    "op_typ": [22.9, 22.0, 19.8, 16.6],
}
# LFCW-8000+ — datasheet Mini-Circuits (REV. OR): «Typical Performance Data at 25 °C» (IL e return loss);
# IL máx. 2,3 dB em DC–8 GHz.
_LF8_F = [1.0, 2.0, 3.0, 6.0, 8.0, 8.9, 9.1, 9.9, 10.15]
_LF8_IL = [0.05, 0.13, 0.19, 0.47, 1.04, 2.40, 3.66, 22.44, 32.16]
_LF8_RL = [22.39, 18.86, 18.06, 19.32, 29.32, 13.12, 8.51, 1.23, 0.98]
# LFCN-6000D+ — datasheet Mini-Circuits (REV. D): «Typical Performance Data at 25 °C» (IL e VSWR);
# IL máx. 1,2 dB em DC–6 GHz.
_LF6_F = [1.0, 3.0, 5.0, 6.0, 6.8, 8.0, 8.72, 10.0]
_LF6_IL = [0.10, 0.19, 0.57, 0.75, 2.80, 21.90, 44.10, 58.33]
_LF6_VSWR = [1.03, 1.07, 1.37, 1.24, 3.31, 15.96, 17.22, 19.76]
LFCN6_CORTE = 6.0  # GHz — fim da banda passante especificada do LFCN-6000D+


def fpc06076(col: str, f) -> np.ndarray:
    """Coluna de fpc06076.csv (S4P do fabricante, 3–9 GHz) interpolada em f."""
    return np.interp(np.asarray(f, float), _FPC76["f_GHz"].values, _FPC76[col].values)


def _rl_de_vswr(v):
    v = np.asarray(v, float)
    return -20 * np.log10((v - 1) / (v + 1))


# PGB1010402 — datasheet Littelfuse PGB1: só dá a capacidade (0,04 pF típ. a 250 MHz; a curva é plana até ~3 GHz).
_PGB1_C = 0.04e-12

# ESD106-B1-W0201 — datasheet Infineon v2.2, Figure 9 «Insertion loss, measured in a 50 Ω system»,
# digitalizada (página 10, 600 dpi; incerteza da leitura ≈ ±0,02 dB). Só típico.
_ESD106_F = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0]
_ESD106_IL = [0.04, 0.07, 0.11, 0.13, 0.16, 0.18, 0.21, 0.21, 0.23, 0.24]

_PDR_F = [3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0]
_PDR_IL = [5.70, 5.68, 5.64, 5.68, 5.80, 5.89, 5.87]


def erro_hmc425a(estado: float, f) -> np.ndarray:
    """Atenuação a mais (dB) do HMC425A face ao estado nominal, típica (Fig. «Bit Error» digitalizada).
    No datasheet, erro positivo = MENOS atenuação → atenuação a mais = −erro. Estado 0 = referência (0)."""
    if estado <= 0:
        return np.zeros(np.shape(f))
    estados = np.array([float(c) for c in _ERRO.columns[1:]])
    linhas = np.array([np.interp(estado, estados, row) for row in _ERRO.iloc[:, 1:].values])
    return -np.interp(np.asarray(f, float), F_CURVAS, linhas)


# ---------------------------------------------------------------------------
# Catálogo
# ---------------------------------------------------------------------------
@dataclass
class Peca:
    """Os textos são uma string (igual nas duas línguas) ou um par (inglês, português)."""

    _nome: str | tuple  # texto mostrado
    _curto: str | tuple  # texto curto para o diagrama
    tipo: str  # fonte / amp / att / pas / grupo / generico
    _fonte: str | tuple  # de onde vêm os números
    usa_g: bool = False  # o valor «G (dB)» da tabela conta (passivos genéricos)

    @property
    def nome(self) -> str:
        return texto(self._nome)

    @property
    def curto(self) -> str:
        return texto(self._curto)

    @property
    def fonte(self) -> str:
        return texto(self._fonte)


PECAS: dict[str, Peca] = {
    "ADF4371": Peca(
        ("ADF4371 (RF8AUX, 2 outputs)", "ADF4371 (RF8AUX, 2 saídas)"),
        "ADF4371",
        "fonte",
        (
            "Level per output chosen in the sidebar (−4 / −1 dBm, no shunt inductor). Shape against frequency: Fig. "
            "13 (de-embedded) digitised, normalised to +1 dB at 4 GHz (convention of the Excel sheet), smoothed over "
            "250 MHz if chosen. +3.01 dB from adding the two outputs in the balun. Band ±1 dB (“RF Output Power "
            "Variation”).",
            "Nível por saída escolhido na barra lateral (−4 / −1 dBm, sem indutor shunt). Forma com a frequência: "
            "Fig. 13 (de-embedded) digitalizada, normalizada a +1 dB a 4 GHz (convenção da folha Excel), suavizada a "
            "250 MHz se escolhido. +3,01 dB pela soma das duas saídas no balun. Banda ±1 dB («RF Output Power "
            "Variation»).",
        ),
    ),
    "NCR2-113+": Peca(
        "NCR2-113+ (balun 2:1)",
        "Balun NCR2-113+",
        "pas",
        (
            "“Typical Performance Data” table + 0.60 dB (the table is referred to mid-band). Worst case: 2.7 + 0.60 "
            "dB (max. of the specification table).",
            "Tabela «Typical Performance Data» + 0,60 dB (a tabela é referida ao meio de banda). Pior caso: 2,7 + "
            "0,60 dB (máx. da tabela de especificações).",
        ),
    ),
    "HMC425A": Peca(
        ("HMC425A (6-bit attenuator)", "HMC425A (atenuador 6 bits)"),
        "HMC425A",
        "att",
        (
            "Typical loss: “Insertion Loss” plot digitised (+25 °C). The typical includes the digitised attenuation "
            "error (“Bit Error” figure; 0.5 dB bit assumed 0). Band: max. loss 4.0 dB (2.2–6 GHz) / 4.7 dB (6–8 GHz) "
            "and accuracy ±(0.5 + 5 % of the state), zero in state 0. Compression: only the input P0.1dB is given "
            "(+23 dBm at 3 V), used as a conservative limit. Return loss 15 dB.",
            "Perda típica: gráfico «Insertion Loss» digitalizado (+25 °C). Típico inclui o erro de atenuação "
            "digitalizado (Fig. «Bit Error»; bit de 0,5 dB assumido 0). Banda: perda máx. 4,0 dB (2,2–6 GHz) / 4,7 "
            "dB (6–8 GHz) e precisão ±(0,5 + 5 % do estado), nula no estado 0. Compressão: só há P0,1dB de entrada "
            "(+23 dBm a 3 V), usado como limite conservador. Return loss 15 dB.",
        ),
    ),
    "HMC8410": Peca(
        "HMC8410 (LNA, Analog Devices)",
        "HMC8410",
        "amp",
        (
            "Typical: manufacturer's HMC8410LP2FE.csv (gain, NF, OP1dB, S11, S22). Min. gain, max. NF, min. P1dB and "
            "PSAT: tables 1–3 of the Rev. G datasheet (25 °C, 5 V, 65 mA). Max. gain and min. NF not specified → "
            "band at the typical.",
            "Típico: HMC8410LP2FE.csv do fabricante (ganho, NF, OP1dB, S11, S22). Ganho mín., NF máx., P1dB mín. e "
            "PSAT: tabelas 1–3 do datasheet Rev. G (25 °C, 5 V, 65 mA). Ganho máx. e NF mín. não especificados → "
            "banda no típico.",
        ),
    ),
    "PMA3-14LN+": Peca(
        "PMA3-14LN+ (LNA, Mini-Circuits)",
        "PMA3-14LN+",
        "amp",
        (
            "“Electrical Specifications” table (+25 °C, +6 V), points at 2, 4, 8 and 10 GHz; linear interpolation "
            "between them [assumption]. Min./typ./max. gain; NF and P1dB only typical (no minimum P1dB specified); "
            "no PSAT specified. The values were measured on the TB-PMA3-14LN+ board with the Fig. 1 circuit (note 1 "
            "of the table), which already includes the 900 nH bias inductors L1/L2 (Coilcraft 0402DF-901XJRU) and "
            "the 510 Ω R1: the bias is not a separate block, as long as the board uses the same inductors.",
            "Tabela «Electrical Specifications» (+25 °C, +6 V), pontos a 2, 4, 8 e 10 GHz; entre eles interpolação "
            "linear [assunção]. Ganho mín./típ./máx.; NF e P1dB só típicos (sem P1dB mínimo especificado); sem PSAT "
            "especificado. Os valores foram medidos na placa TB-PMA3-14LN+ com o circuito da Fig. 1 (nota 1 da "
            "tabela), que já inclui as bobinas de polarização L1/L2 de 900 nH (Coilcraft 0402DF-901XJRU) e o R1 de "
            "510 Ω: o bias não entra como bloco à parte, desde que a placa use as mesmas bobinas.",
        ),
    ),
    "ADRF5019 RF1": Peca(
        "ADRF5019 (switch, RFC↔RF1)",
        "ADRF5019",
        "pas",
        (
            ".s3p files at 25 °C (loss, return loss). Worst case: 0.8 dB (table 1, 100 MHz–8 GHz; it is a typical, "
            "used as the limit). Input P1dB +39 dBm (dual supply).",
            "Ficheiros .s3p a 25 °C (perda, return loss). Pior caso: 0,8 dB (tabela 1, 100 MHz–8 GHz; é um típico, "
            "usado como limite). P1dB de entrada +39 dBm (alimentação dupla).",
        ),
    ),
    "ADRF5019 RF2": Peca(
        "ADRF5019 (switch, RFC↔RF2)",
        "ADRF5019",
        "pas",
        ("As RFC↔RF1, with the RF2 path of the .s3p files.", "Como RFC↔RF1, com o caminho RF2 dos .s3p."),
    ),
    "HFCN-3800+": Peca(
        ("HFCN-3800+ (high-pass)", "HFCN-3800+ (passa-alto)"),
        "HFCN-3800+",
        "pas",
        (
            "“Typical Performance Data” table (only up to 6.4 GHz; 0.59 dB kept above). Max.: 1.5 dB (4.5–9 GHz) / "
            "2.0 dB (4.25–10 GHz); no maximum below 4.25 GHz. 3 dB cut-off at 3.8 GHz. Linear (7 W).",
            "Tabela «Typical Performance Data» (só até 6,4 GHz; acima mantém-se 0,59 dB). Máx.: 1,5 dB (4,5–9 GHz) / "
            "2,0 dB (4,25–10 GHz); abaixo de 4,25 GHz sem máximo. Corte 3 dB a 3,8 GHz. Linear (7 W).",
        ),
    ),
    "LFCW-8700+": Peca(
        ("LFCW-8700+ (low-pass)", "LFCW-8700+ (passa-baixo)"),
        "LFCW-8700+",
        "pas",
        (
            "“Typical Performance Data” table (3; 6; 8.7; 10.1 GHz, interpolated). Max. 2.3 dB (DC–8.7 GHz). Linear "
            "(2.5 W).",
            "Tabela «Typical Performance Data» (3; 6; 8,7; 10,1 GHz, interpolados). Máx. 2,3 dB (DC–8,7 GHz). Linear "
            "(2,5 W).",
        ),
    ),
    "LFCW-8000+": Peca(
        ("LFCW-8000+ (8 GHz low-pass)", "LFCW-8000+ (passa-baixo 8 GHz)"),
        "LFCW-8000+",
        "pas",
        (
            "Mini-Circuits LFCW-8000+ datasheet (REV. OR): typical from the “Typical Performance Data at 25 °C” "
            "table (linear interpolation in dB between points [assumption]); maximum 2.3 dB in DC–8 GHz (above 8 GHz "
            "only the typical); return loss from the same table.",
            "Datasheet Mini-Circuits LFCW-8000+ (REV. OR): típico da tabela «Typical Performance Data at 25 °C» "
            "(interpolação linear em dB entre pontos [assunção]); máximo 2,3 dB em DC–8 GHz (acima de 8 GHz só o "
            "típico); return loss da mesma tabela.",
        ),
    ),
    "LFCN-6000D+": Peca(
        ("LFCN-6000D+ (6 GHz low-pass)", "LFCN-6000D+ (passa-baixo 6 GHz)"),
        "LFCN-6000D+",
        "pas",
        (
            "Mini-Circuits LFCN-6000D+ datasheet (REV. D): typical from the “Typical Performance Data at 25 °C” "
            "table (linear interpolation in dB [assumption]); maximum 1.2 dB in DC–6 GHz (above 6 GHz only the "
            "typical: 2.8 dB at 6.8 GHz, 21.9 dB at 8 GHz); return loss from the VSWR in the table.",
            "Datasheet Mini-Circuits LFCN-6000D+ (REV. D): típico da tabela «Typical Performance Data at 25 °C» "
            "(interpolação linear em dB [assunção]); máximo 1,2 dB em DC–6 GHz (acima de 6 GHz só o típico: 2,8 dB a "
            "6,8 GHz, 21,9 dB a 8 GHz); return loss a partir do VSWR da tabela.",
        ),
    ),
    "FPC06152": Peca(
        ("FPC06152 (20 dB coupler)", "FPC06152 (acoplador 20 dB)"),
        ("FPC06152 coupler", "Acoplador FPC06152"),
        "pas",
        (
            "Main line: 0.3 dB max. (no typical → 0.3 dB). Coupled port (side output → detector): “Coupling” plot "
            "digitised, band 20–22 dB. Min. return loss 15 dB. Linear (25 W).",
            "Linha principal: 0,3 dB máx. (sem típico → 0,3 dB). Porta acoplada (saída lateral → detetor): gráfico "
            "«Coupling» digitalizado, banda 20–22 dB. Return loss mín. 15 dB. Linear (25 W).",
        ),
    ),
    "FPC06076": Peca(
        ("FPC06076 (20 dB coupler, SMT)", "FPC06076 (acoplador 20 dB, SMT)"),
        ("FPC06076 coupler", "Acoplador FPC06076"),
        "pas",
        (
            "Typical: Knowles FPC06076_Data.s4p (measured in 2015, 10 MHz–20 GHz; sirfa/dados/fpc06076.csv). Limits: "
            "datasheet (June 2024). Main line: typical 0.17–0.28 dB (S21), max. 0.3 dB. Coupled port: typical "
            "20.8–21.9 dB (S4P), band 20–22 dB. Isolated port (2nd AD8318): direct leakage from the input = S4P "
            "isolation (42–57 dB); worst case 40 dB = min. coupling 20 dB + min. directivity 20 dB. Wave reflected "
            "by the antenna: enters through the output and reaches the isolated port with the reverse coupling of "
            "the S4P (20.8–21.9 dB), band 20–22 dB [assumption: the datasheet only specifies the forward direction; "
            "the S4P shows the same value in both directions]. Min. return loss 15 dB (worst case; the S4P gives "
            "18–44 dB). The .s4p numbers the ports differently (coupled = 3, isolated = 4); the roles follow the "
            "measured values, which match the datasheet plots. Pins: datasheet configuration 1 (1 input, 2 output, 3 "
            "isolated, 4 coupled), the same as in the schematic.",
            "Típico: FPC06076_Data.s4p da Knowles (medida de 2015, 10 MHz–20 GHz; sirfa/dados/fpc06076.csv). "
            "Limites: datasheet (June 2024). Linha principal: típico 0,17–0,28 dB (S21), máx. 0,3 dB. Porta "
            "acoplada: típico 20,8–21,9 dB (S4P), banda 20–22 dB. Porta isolada (2.º AD8318): fuga direta da entrada "
            "= isolamento do S4P (42–57 dB); pior caso 40 dB = acoplamento mín. 20 dB + diretividade mín. 20 dB. "
            "Onda refletida pela antena: entra pela saída e chega à porta isolada com o acoplamento inverso do S4P "
            "(20,8–21,9 dB), banda 20–22 dB [assunção: o datasheet só especifica o sentido direto; o S4P mostra o "
            "mesmo valor nos dois sentidos]. Return loss mín. 15 dB (pior caso; o S4P dá 18–44 dB). O .s4p numera as "
            "portas de outra forma (acoplada = 3, isolada = 4); os papéis seguem os valores medidos, que batem com "
            "os gráficos do datasheet. Pinos: configuração 1 do datasheet (1 entrada, 2 saída, 3 isolada, 4 "
            "acoplada), a mesma do esquema.",
        ),
    ),
    "PDR06390": Peca(
        ("PDR06390 (resistive splitter)", "PDR06390 (divisor resistivo)"),
        ("PDR06390 splitter", "Divisor PDR06390"),
        "pas",
        (
            "Typical 6 dB (given by Jorge; ideal 6.02 dB). Min.: “Typical Measured Performance” curve digitised (≈ "
            "5.7–5.9 dB). Max.: 6.02 + 1.0 dB (“excess insertion loss”, estimated by simulation in the datasheet). "
            "Linear. The second output (RX_OUT) is only for monitoring and is not calculated.",
            "Típico 6 dB (indicado pelo Jorge; ideal 6,02 dB). Mín.: curva «Typical Measured Performance» "
            "digitalizada (≈ 5,7–5,9 dB). Máx.: 6,02 + 1,0 dB («excess insertion loss», estimada por simulação no "
            "datasheet). Linear. A segunda saída (RX_OUT) é só monitorização e não é calculada.",
        ),
    ),
    "Bias-tee": Peca(
        "Bias-tee",
        "Bias-tee",
        "generico",
        (
            "Loss written in the table (0 dB while the part is not chosen).",
            "Perda escrita na tabela (0 dB enquanto a peça não estiver escolhida).",
        ),
        usa_g=True,
    ),
    "PGB1010402": Peca(
        ("PGB1010402 (ESD protection, 0.04 pF)", "PGB1010402 (proteção ESD, 0,04 pF)"),
        "PGB1010402",
        "pas",
        (
            "Littelfuse PGB1 datasheet: only the typical capacitance, 0.04 pF at 250 MHz, with a flat curve up to "
            "about 3 GHz. Loss calculated for that capacitance across a 50 Ω line [assumption: the same value up to 8 "
            "GHz, no inductance]: 10·log(1 + (ωC·25 Ω)²), about 0.01 dB at 8 GHz. No maximum in the datasheet.",
            "Datasheet Littelfuse PGB1: só a capacidade típica, 0,04 pF a 250 MHz, com curva plana até cerca de 3 "
            "GHz. Perda calculada para essa capacidade em paralelo numa linha de 50 Ω [assunção: o mesmo valor até 8 "
            "GHz, sem indutância]: 10·log(1 + (ωC·25 Ω)²), cerca de 0,01 dB a 8 GHz. Sem máximo no datasheet.",
        ),
    ),
    "ESD106-B1-W0201": Peca(
        ("ESD106-B1-W0201 (ESD protection, 0.13 pF)", "ESD106-B1-W0201 (proteção ESD, 0,13 pF)"),
        "ESD106",
        "pas",
        (
            "Infineon datasheet v2.2: Figure 9 (insertion loss in a 50 Ω system) digitised: ≈ 0.13 dB at 4 GHz, 0.18 "
            "dB at 6 GHz, 0.21 dB at 8 GHz. Typical only (no maximum in the datasheet). C_L = 0.13 pF at 2.5 GHz. "
            "Linear (does not compress; clamping only above ±5.5 V).",
            "Datasheet Infineon v2.2: Figure 9 (perda de inserção num sistema de 50 Ω) digitalizada: ≈ 0,13 dB a 4 "
            "GHz, 0,18 dB a 6 GHz, 0,21 dB a 8 GHz. Só típico (sem máximo no datasheet). C_L = 0,13 pF a 2,5 GHz. "
            "Linear (não comprime; clamping só acima de ±5,5 V).",
        ),
    ),
    "Proteção ESD": Peca(
        ("ESD protection", "Proteção ESD"),
        "ESD",
        "generico",
        (
            "Loss written in the table (0 dB while the part is not chosen).",
            "Perda escrita na tabela (0 dB enquanto a peça não estiver escolhida).",
        ),
        usa_g=True,
    ),
    "Proteção de entrada": Peca(
        ("Input protection", "Proteção de entrada"),
        ("Protection", "Proteção"),
        "generico",
        ("Loss written in the table.", "Perda escrita na tabela."),
        usa_g=True,
    ),
    "Genérico": Peca(
        ("Generic", "Genérico"),
        ("Generic", "Genérico"),
        "generico",
        (
            "Values written in the table (typical only; empty NF = passive, NF = loss; empty OP1dB = linear).",
            "Valores escritos na tabela (só típico; NF vazio = passivo, NF = perda; OP1dB vazio = linear).",
        ),
        usa_g=True,
    ),
    # Grupos (expandem em vários andares)
    "Filtro comutado": Peca(
        (
            "Switched filter (2× ADRF5019: LFCN-6000D+ | bypass)",
            "Filtro comutado (2× ADRF5019: LFCN-6000D+ | bypass)",
        ),
        "Filtro comutado",
        "grupo",
        (
            "“Filters” path: ADRF5019 (RF1) → LFCN-6000D+ (6 GHz low-pass) → ADRF5019 (RF1). “bypass” "
            "path: ADRF5019 (RF2) → ADRF5019 (RF2). “auto” path: filters up to the switching frequency and bypass "
            "above it (per frequency). The path and the switching frequency are chosen in the sidebar (TX and RX "
            "separately).",
            "Caminho «filtros»: ADRF5019 (RF1) → LFCN-6000D+ (passa-baixo 6 GHz) → ADRF5019 (RF1). "
            "Caminho «bypass»: ADRF5019 (RF2) → ADRF5019 (RF2). Caminho «auto»: filtros até à frequência de "
            "comutação e bypass acima dela (por frequência). O caminho e a frequência de comutação escolhem-se na "
            "barra lateral (TX e RX à parte).",
        ),
    ),
    "HMC8410 com bypass": Peca(
        ("HMC8410 with bypass (2× ADRF5019)", "HMC8410 com bypass (2× ADRF5019)"),
        ("HMC8410 w/ bypass", "HMC8410 c/ bypass"),
        "grupo",
        (
            "ADRF5019 → HMC8410 (amplifying) or through path (bypass) → ADRF5019. The RX AGC decides.",
            "ADRF5019 → HMC8410 (a amplificar) ou caminho direto (bypass) → ADRF5019. O AGC RX decide.",
        ),
    ),
    "PMA3-14LN+ com bypass": Peca(
        ("PMA3-14LN+ with bypass (2× ADRF5019)", "PMA3-14LN+ com bypass (2× ADRF5019)"),
        ("PMA3-14LN+ w/ bypass", "PMA3-14LN+ c/ bypass"),
        "grupo",
        (
            "ADRF5019 → PMA3-14LN+ (amplifying) or through path (bypass) → ADRF5019. The RX AGC decides.",
            "ADRF5019 → PMA3-14LN+ (a amplificar) ou caminho direto (bypass) → ADRF5019. O AGC RX decide.",
        ),
    ),
}
# Avisos que só interessam onde o filtro está no caminho (ver cadeia._mesclar)
FORA_BANDA = ("outside the passband", "fora da banda passante")
# Nomes dos blocos em inglês. As chaves de PECAS (em português) são as que ficam nos presets guardados.
_BLOCOS_EN = {
    "Proteção ESD": "ESD protection",
    "Proteção de entrada": "Input protection",
    "Genérico": "Generic",
    "Filtro comutado": "Switched filter",
    "HMC8410 com bypass": "HMC8410 with bypass",
    "PMA3-14LN+ com bypass": "PMA3-14LN+ with bypass",
    "Caminho direto": "Through path",
}


def nome_bloco(chave: str) -> str:
    """Nome de um bloco como se mostra na língua escolhida."""
    return T(_BLOCOS_EN.get(chave, chave), chave)


def chave_bloco(nome: str) -> str:
    """Inverso de nome_bloco."""
    return next((k for k in PECAS if nome_bloco(k) == nome), nome)


PECAS_TX = list(PECAS)
# RX: amplificador sempre o PMA3-14LN+ (o HMC8410 fica só no TX)
PECAS_RX = [k for k in PECAS if k not in ("ADF4371", "HMC8410", "HMC8410 com bypass")]
GRUPOS_LNA = {"HMC8410 com bypass": "HMC8410", "PMA3-14LN+ com bypass": "PMA3-14LN+"}  # o 1.º só para cadeias antigas


def adf4371(f, nivel: float, suave: bool = True) -> dict:
    """Potência à saída do balun antes da perda (soma das duas saídas), típ./mín./máx. (dBm)."""
    col = "adf_fig13_suave_dBm" if suave else "adf_fig13_dBm"
    forma = curva(col, f) - _CURVAS[col].iloc[0] + 1.0
    p = nivel + forma + SOMA_DIF
    return {"typ": p, "min": p - 1.0, "max": p + 1.0}


def avaliar(
    peca: str,
    f,
    nome: str = "",
    att: float = 0.0,
    g_tabela=None,
    nf_tabela=None,
    op1_tabela=None,
    erro_tip: bool = True,
) -> Andar:
    """Andar de uma peça simples (não grupo) em f."""
    f = np.asarray(f, float)
    nome = nome or PECAS[peca].curto
    av = []
    if peca in (
        "HMC8410",
        "PMA3-14LN+",
        "HMC425A",
        "ADRF5019 RF1",
        "ADRF5019 RF2",
        "HFCN-3800+",
        "LFCW-8700+",
        "FPC06152",
        "FPC06076",
        "NCR2-113+",
    ) and _fora_curvas(f):
        av.append(
            T(
                f"{PECAS[peca].curto}: frequency outside 4–8 GHz (data from the band edges)",
                f"{PECAS[peca].curto}: frequência fora de 4–8 GHz (dados das extremidades)",
            )
        )

    if peca == "HMC8410":
        tb = _hmc8410_tabela(f)
        g_t = curva("amp_g_dB", f)
        g = {"typ": g_t, "min": np.minimum(tb["g_min"], g_t), "max": g_t}
        nf_t = curva("amp_nf_dB", f)
        nf = {"typ": nf_t, "min": nf_t, "max": np.maximum(tb["nf_max"], nf_t)}
        op_t = curva("amp_op1db_dBm", f)
        op = {"typ": op_t, "min": np.minimum(tb["op_min"], op_t), "max": op_t}
        return _amp(nome, peca, f, g, nf, op, tb["psat"], -curva("amp_s11_dB", f), -curva("amp_s22_dB", f), av)
    if peca == "PMA3-14LN+":
        t = {k: np.interp(f, _PMA_F, v) for k, v in _PMA.items()}
        g = {"typ": t["g_typ"], "min": t["g_min"], "max": t["g_max"]}
        nf = _tri(t["nf_typ"], f=f)
        op = _tri(t["op_typ"], f=f)
        if np.any(f > 10) or np.any(f < 0.05):
            av.append(T("PMA3-14LN+ specified from 0.05 to 10 GHz", "PMA3-14LN+ especificado de 0,05 a 10 GHz"))
        return _amp(nome, peca, f, g, nf, op, None, None, None, av)
    if peca == "HMC425A":
        il_t = curva("att_il_dB", f)
        il_M = np.where(f < 6.0, 4.0, 4.7)
        lim = 0.5 + 0.05 * att if att > 0 else 0.0
        if np.any(f < 2.2) or np.any(f > 8.0):
            av.append(T("HMC425A only specified from 2.2 to 8 GHz", "HMC425A especificado só de 2,2 a 8 GHz"))
        err = erro_hmc425a(att, f) if erro_tip else 0.0
        return _passivo(
            nome,
            peca,
            f,
            il_t + att + err,
            il_M + att + lim,
            np.maximum(il_t + att - lim, 0.0),
            ip1=23.0,
            rl_in=_arr(15.0, f),
            rl_out=_arr(15.0, f),
            avisos=av,
            tipo="att",
        )
    if peca in ("ADRF5019 RF1", "ADRF5019 RF2"):
        c = "sw_rf1" if peca.endswith("RF1") else "sw_rf2"
        il = curva(f"{c}_il_dB", f)
        return _passivo(
            nome,
            peca,
            f,
            il,
            np.maximum(0.8, il),
            ip1=39.0,
            rl_in=curva("sw_rfc_rl_dB", f),
            rl_out=curva(f"{c}_rl_dB", f),
            avisos=av,
        )
    if peca == "HFCN-3800+":
        il = curva("hpf_il_dB", f)
        mx = np.where((f >= 4.5) & (f <= 9.0), 1.5, np.where((f >= 4.25) & (f <= 10.0), 2.0, il))
        if np.any(curva("hpf_extrapolado", f) > 0.5):
            av.append(
                T(
                    "HFCN-3800+ without typical data above 6.4 GHz (0.59 dB kept)",
                    "HFCN-3800+ sem dados típicos acima de 6,4 GHz (mantido 0,59 dB)",
                )
            )
        if np.any(f < 4.25):
            av.append(
                T(
                    "HFCN-3800+ without a specified maximum loss below 4.25 GHz",
                    "HFCN-3800+ sem perda máxima especificada abaixo de 4,25 GHz",
                )
            )
        return _passivo(
            nome,
            peca,
            f,
            il,
            np.maximum(mx, il),
            rl_in=curva("hpf_rl_dB", f),
            rl_out=curva("hpf_rl_dB", f),
            avisos=av,
        )
    if peca == "LFCW-8700+":
        il = curva("lpf_il_dB", f)
        return _passivo(
            nome,
            peca,
            f,
            il,
            np.maximum(2.3, il),
            rl_in=curva("lpf_rl_dB", f),
            rl_out=curva("lpf_rl_dB", f),
            avisos=av,
        )
    if peca == "LFCW-8000+":
        il = np.interp(f, _LF8_F, _LF8_IL)
        mx = np.where(f <= 8.0, np.maximum(2.3, il), il)
        if np.any(f > 8.0):
            av.append(
                T(
                    "LFCW-8000+ above 8 GHz: outside the passband, no maximum specified",
                    "LFCW-8000+ acima de 8 GHz: fora da banda passante, sem máximo especificado",
                )
            )
        rl = np.interp(f, _LF8_F, _LF8_RL)
        return _passivo(nome, peca, f, il, mx, rl_in=rl, rl_out=rl, avisos=av)
    if peca == "LFCN-6000D+":
        il = np.interp(f, _LF6_F, _LF6_IL)
        mx = np.where(f <= LFCN6_CORTE, np.maximum(1.2, il), il)
        if np.any(f > LFCN6_CORTE):
            av.append(
                T(
                    "LFCN-6000D+ above 6 GHz: outside the passband (21.9 dB of loss at 8 GHz)",
                    "LFCN-6000D+ acima de 6 GHz: fora da banda passante (21,9 dB de perda a 8 GHz)",
                )
            )
        rl = _rl_de_vswr(np.interp(f, _LF6_F, _LF6_VSWR))
        return _passivo(nome, peca, f, il, mx, rl_in=rl, rl_out=rl, avisos=av)
    if peca == "FPC06152":
        lat = {
            "nome": T("Coupled port (TX detector)", "Porta acoplada (detetor TX)"),
            "G": {"typ": curva("cpl_coupling_dB", f), "min": _arr(-22.0, f), "max": _arr(-20.0, f)},
        }
        return _passivo(nome, peca, f, 0.3, rl_in=_arr(15.0, f), rl_out=_arr(15.0, f), avisos=av, lateral=lat)
    if peca == "FPC06076":
        if np.any(f < 3.0) or np.any(f > 9.0):
            av.append(
                T(
                    "FPC06076: S4P extracted only from 3 to 9 GHz (data from the band edges)",
                    "FPC06076: S4P extraído só de 3 a 9 GHz (dados das extremidades)",
                )
            )
        cpl = fpc06076("cpl", f)
        lat = {
            "nome": T("Coupled port (TX detector)", "Porta acoplada (detetor TX)"),
            "G": {"typ": cpl, "min": np.minimum(-22.0, cpl), "max": np.maximum(-20.0, cpl)},
        }
        fwd = fpc06076("iso_fwd", f)
        ref = fpc06076("cpl_rev", f)
        iso = {
            "nome": T("Isolated port (isolated TX detector)", "Porta isolada (detetor TX isolado)"),
            "fwd": {"typ": fwd, "min": fwd.copy(), "max": np.maximum(-40.0, fwd)},
            "ref": {"typ": ref, "min": np.minimum(-22.0, ref), "max": np.maximum(-20.0, ref)},
        }
        il = fpc06076("il", f)
        a = _passivo(
            nome, peca, f, il, np.maximum(0.3, il), rl_in=_arr(15.0, f), rl_out=_arr(15.0, f), avisos=av, lateral=lat
        )
        a.isolada = iso
        return a
    if peca == "NCR2-113+":
        il = curva("balun_il_dB", f)
        return _passivo(nome, peca, f, il, np.maximum(2.7 + 0.60, il), rl_out=curva("balun_rl_dB", f), avisos=av)
    if peca == "PGB1010402":
        b_norm = 2 * np.pi * f * 1e9 * _PGB1_C * 25.0
        return _passivo(nome, peca, f, 10 * np.log10(1 + b_norm**2), avisos=av)
    if peca == "ESD106-B1-W0201":
        if np.any(f > 10.0):
            av.append(
                T(
                    "ESD106-B1-W0201: loss digitised only up to 10 GHz",
                    "ESD106-B1-W0201: perda digitalizada só até 10 GHz",
                )
            )
        return _passivo(nome, peca, f, np.interp(f, _ESD106_F, _ESD106_IL), avisos=av)
    if peca == "PDR06390":
        return _passivo(nome, peca, f, 6.0, 6.02 + 1.0, np.minimum(np.interp(f, _PDR_F, _PDR_IL), 6.0), avisos=av)
    if peca == "Caminho direto":
        return _passivo(nome, peca, f, 0.0)
    # Genéricos (bias-tee, ESD, proteção, genérico)
    g = 0.0 if g_tabela is None or (isinstance(g_tabela, float) and np.isnan(g_tabela)) else float(g_tabela)
    nf_v = nf_tabela
    if nf_v is None or (isinstance(nf_v, float) and np.isnan(nf_v)):
        nf_v = -g if g < 0 else 0.0
    if op1_tabela is not None and not (isinstance(op1_tabela, float) and np.isnan(op1_tabela)) and g > 0:
        return _amp(nome, peca, f, _tri(g, f=f), _tri(nf_v, f=f), _tri(float(op1_tabela), f=f), None)
    ip = (
        INF
        if op1_tabela is None or (isinstance(op1_tabela, float) and np.isnan(op1_tabela))
        else float(op1_tabela) - g + 1
    )
    a = _passivo(nome, peca, f, -g, ip1=ip)
    a.NF = _tri(nf_v, f=f)
    if g > 0:
        a.tipo = "amp"
    return a
