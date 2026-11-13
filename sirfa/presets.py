"""Presets das cadeias TX e RX e o seu armazenamento (presets.json, ao lado da app)."""

from __future__ import annotations

import copy
import json
import math
import os

from sirfa import componentes as cp

AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FICHEIRO = os.path.join(AQUI, "presets.json")
FICHEIRO_ANTIGO = os.path.join(AQUI, "configs_rx.json")
VERSAO = 1
COLUNAS = ["Bloco", "Etiqueta", "G (dB)", "NF (dB)", "OP1dB (dBm)"]


def b(bloco: str, etiqueta: str = "", g=None, nf=None, op1=None) -> dict:
    return {"Bloco": bloco, "Etiqueta": etiqueta, "G (dB)": g, "NF (dB)": nf, "OP1dB (dBm)": op1}


ESD = b("Proteção ESD", "ESD", 0.0)
BT = lambda n: b("Bias-tee", f"Bias-tee {n}", 0.0)   # noqa: E731

TX_PRESETS = {
    "v29 — ADF4372 → balun → ATT → HMC8410 → filtro comutado → acoplador": [
        b("ADF4372", "ADF4372"), b("NCR2-113+", "Balun"), b("HMC425A", "ATT TX"), BT("ent."),
        b("HMC8410", "Amplificador TX"), BT("saí."), b("Filtro comutado", "Filtro TX"),
        b("FPC06152", "Acoplador"), b("Proteção ESD", "ESD TX", 0.0)],
}

RX_PRESETS = {
    "v29 — 2× HMC8410 → divisor → ATT → filtro comutado": [
        ESD, BT("1 ent."), b("HMC8410", "LNA 1"), BT("1 saí."), BT("2 ent."), b("HMC8410", "LNA 2"),
        BT("2 saí."), b("PDR06390", "Divisor"), b("HMC425A", "ATT"), b("Filtro comutado", "Filtro RX")],
    "1× PMA3-14LN+ → ATT → ATT": [
        ESD, b("PMA3-14LN+", "LNA"), b("PDR06390", "Divisor"), b("HMC425A", "ATT 1"), b("HMC425A", "ATT 2"),
        b("Filtro comutado", "Filtro RX")],
    "PMA3-14LN+ → ATT → PMA3-14LN+ → ATT": [
        ESD, b("PMA3-14LN+", "LNA 1"), b("PDR06390", "Divisor"), b("HMC425A", "ATT 1"),
        b("PMA3-14LN+", "LNA 2"), b("HMC425A", "ATT 2"), b("Filtro comutado", "Filtro RX")],
    "2× PMA3-14LN+ com divisor no meio → 2 ATT": [
        ESD, b("PMA3-14LN+", "LNA 1"), b("PDR06390", "Divisor"), b("PMA3-14LN+", "LNA 2"),
        b("HMC425A", "ATT 1"), b("HMC425A", "ATT 2"), b("Filtro comutado", "Filtro RX")],
    "PMA3-14LN+ → 2 ATT, LNA 2 com bypass": [
        ESD, b("PMA3-14LN+", "LNA 1"), b("PMA3-14LN+ com bypass", "LNA 2"), b("PDR06390", "Divisor"),
        b("HMC425A", "ATT 1"), b("HMC425A", "ATT 2"), b("Filtro comutado", "Filtro RX")],
    "Passa-alto antes do LNA: HFCN → PMA → ATT → PMA → ATT → LFCW": [
        ESD, b("HFCN-3800+", "Passa-alto"), b("PMA3-14LN+", "LNA 1"), b("PDR06390", "Divisor"),
        b("HMC425A", "ATT 1"), b("PMA3-14LN+", "LNA 2"), b("HMC425A", "ATT 2"), b("LFCW-8700+", "Passa-baixo")],
}
TX_ATIVO = next(iter(TX_PRESETS))
RX_ATIVO = "v29 — 2× HMC8410 → divisor → ATT → filtro comutado"

# Conversão dos nomes de blocos das versões anteriores (configs_rx.json)
_ANTIGOS = {
    "Proteção ESD RX (pressupostos)": "Proteção ESD", "Proteção de entrada RX (pressupostos)": "Proteção de entrada",
    "Bias-tee (pressupostos)": "Bias-tee", "HMC8410 (LNA)": "HMC8410", "PMA3-14LN+ (LNA)": "PMA3-14LN+",
    "HMC8410 com bypass (2× ADRF5019)": "HMC8410 com bypass",
    "PMA3-14LN+ com bypass (2× ADRF5019)": "PMA3-14LN+ com bypass", "HMC425A (atenuador)": "HMC425A",
    "ADRF5019 — RF1": "ADRF5019 RF1", "PDR06390 (divisor resistivo)": "PDR06390",
    "FPC06152 — linha principal": "FPC06152", "Genérico": "Genérico",
}


def converter_antigo(linhas: list[dict], retirar_switch_detetor: bool = True) -> list[dict]:
    """Converte uma cadeia das versões anteriores. O trio «switch → filtro RX → switch» passa a
    «Filtro comutado»; o «Switch det.» final (switch RX/TX, que não existe no v29) é retirado."""
    out, i = [], 0
    while i < len(linhas):
        r = linhas[i]
        nb = r.get("Bloco")
        if nb == "ADRF5019 — filtro/bypass" and i + 2 < len(linhas) \
                and linhas[i + 1].get("Bloco", "").startswith("Filtro RX"):
            out.append(b("Filtro comutado", "Filtro RX"))
            i += 3
            continue
        if retirar_switch_detetor and nb == "ADRF5019 — RF1" and "det" in (r.get("Etiqueta") or "").lower():
            i += 1
            continue
        if nb in _ANTIGOS:
            nr = b(_ANTIGOS[nb], r.get("Etiqueta") or "", r.get("G (dB)"), r.get("NF (dB)"), r.get("OP1dB (dBm)"))
            if nr["Bloco"] in ("Proteção ESD", "Proteção de entrada", "Bias-tee") and nr["G (dB)"] is None:
                nr["G (dB)"] = 0.0
            out.append(nr)
        i += 1
    return out


def limpar(linhas: list[dict], permitidos: list[str]) -> list[dict]:
    out = []
    for r in linhas:
        bl = r.get("Bloco")
        if not bl or bl not in permitidos:
            continue
        rr = {"Bloco": bl, "Etiqueta": (r.get("Etiqueta") or "").strip()}
        for k in COLUNAS[2:]:
            v = r.get(k)
            try:
                v = None if v is None else float(v)
            except (TypeError, ValueError):
                v = None
            rr[k] = None if v is None or math.isnan(v) else v
        out.append(rr)
    return out


def padrao() -> dict:
    return {"tx": copy.deepcopy(TX_PRESETS), "rx": copy.deepcopy(RX_PRESETS)}


def carregar() -> dict:
    """Presets guardados + exemplos em falta. Importa uma vez o configs_rx.json antigo, se existir."""
    dados = padrao()
    try:
        with open(FICHEIRO, encoding="utf-8") as fh:
            g = json.load(fh)
        for lado in ("tx", "rx"):
            for k, v in (g.get(lado) or {}).items():
                if isinstance(v, list):
                    dados[lado][k] = limpar(v, cp.PECAS_TX if lado == "tx" else cp.PECAS_RX)
    except (OSError, ValueError):
        try:
            with open(FICHEIRO_ANTIGO, encoding="utf-8") as fh:
                g = json.load(fh)
            for k, v in g.items():
                if isinstance(v, list) and k not in dados["rx"]:
                    dados["rx"][f"{k} (versão anterior)"] = converter_antigo(v)
        except (OSError, ValueError):
            pass
    return dados


def guardar(dados: dict) -> str | None:
    try:
        with open(FICHEIRO, "w", encoding="utf-8") as fh:
            json.dump({"_versao": VERSAO, "tx": dados["tx"], "rx": dados["rx"]}, fh, ensure_ascii=False, indent=1)
        return None
    except OSError as e:
        return str(e)
