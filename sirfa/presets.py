"""Presets das cadeias TX e RX e o seu armazenamento (presets.json, ao lado da app)."""

from __future__ import annotations

import copy
import json
import math
import os
import sys

from sirfa import componentes as cp

AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Na página do GitHub (Python no browser) o ficheiro fica no IndexedDB do browser: ver web/index.html.
NO_BROWSER = sys.platform == "emscripten"
FICHEIRO = "/presets/presets.json" if NO_BROWSER else os.path.join(AQUI, "presets.json")
FICHEIRO_ANTIGO = os.path.join(AQUI, "configs_rx.json")
# Na Streamlit Community Cloud o repositório fica em /mount/src/<repo> e o disco é apagado a cada reinício
# ou atualização: o presets.json gravado lá é temporário.
NA_CLOUD = AQUI.replace("\\", "/").startswith("/mount/src") or bool(os.environ.get("SIRFA_CLOUD"))
# 6: ADF4371 e PGB1010402, as peças da placa (os exemplos guardados com versões anteriores são substituídos)
VERSAO = 6
COLUNAS = ["Bloco", "Etiqueta", "G (dB)", "NF (dB)", "OP1dB (dBm)"]


def b(bloco: str, etiqueta: str = "", g=None, nf=None, op1=None) -> dict:
    return {"Bloco": bloco, "Etiqueta": etiqueta, "G (dB)": g, "NF (dB)": nf, "OP1dB (dBm)": op1}


ESD = b("PGB1010402", "ESD")
PB8 = b("LFCW-8000+", "Filtro PB 8 GHz")
FRX = b("Filtro comutado", "Filtro RX")

# Esquema da placa RF: amplificador TX = PMA3-14LN+ (sem bias-tees: VDD pelo RF-OUT),
# passa-baixo de 8 GHz fixo e filtro comutado LFCN-6000D+ | bypass, nas duas cadeias.
# Acoplador: FPC06076 (versão SMT soldável; decisão do Jorge, 4/12/2026), com um AD8318 na porta acoplada e
# outro na porta isolada.
TX_PRINCIPAL = "TX principal"
TX_PRESETS = {
    TX_PRINCIPAL: [
        b("ADF4371", "ADF4371"),
        b("NCR2-113+", "Balun"),
        b("HMC425A", "ATT TX"),
        b("PMA3-14LN+", "Amplificador TX"),
        PB8,
        b("Filtro comutado", "Filtro TX"),
        b("FPC06076", "Acoplador"),
        b("PGB1010402", "ESD TX"),
    ],
}

# RX: amplificador sempre o PMA3-14LN+ e o divisor PDR06390 sempre logo a seguir ao 1.º LNA
# (a 2.ª saída do divisor, RX_OUT, é só monitorização). Decisões do Jorge, 13/11/2026.
RX_PRESETS = {
    "LNA → divisor → ATT → ATT": [
        ESD,
        b("PMA3-14LN+", "LNA"),
        b("PDR06390", "Divisor"),
        b("HMC425A", "ATT 1"),
        b("HMC425A", "ATT 2"),
        PB8,
        FRX,
    ],
    "LNA → divisor → LNA → ATT → ATT": [
        ESD,
        b("PMA3-14LN+", "LNA 1"),
        b("PDR06390", "Divisor"),
        b("PMA3-14LN+", "LNA 2"),
        b("HMC425A", "ATT 1"),
        b("HMC425A", "ATT 2"),
        PB8,
        FRX,
    ],
    "LNA → divisor → ATT → LNA → ATT": [
        ESD,
        b("PMA3-14LN+", "LNA 1"),
        b("PDR06390", "Divisor"),
        b("HMC425A", "ATT 1"),
        b("PMA3-14LN+", "LNA 2"),
        b("HMC425A", "ATT 2"),
        PB8,
        FRX,
    ],
}
TX_ATIVO = TX_PRINCIPAL
RX_ATIVO = next(iter(RX_PRESETS))
# Nomes dos exemplos de versões anteriores: não são recarregados do presets.json
_RETIRADOS = (
    "v29 — ",
    "LNA → ATT → ATT",
    "LNA → ATT → LNA → ATT",
    "1× PMA3-14LN+",
    "PMA3-14LN+ → ",
    "2× PMA3-14LN+",
    "Passa-alto antes do LNA",
)

# Conversão dos nomes de blocos das versões anteriores (configs_rx.json)
_ANTIGOS = {
    "Proteção ESD RX (pressupostos)": "Proteção ESD",
    "Proteção de entrada RX (pressupostos)": "Proteção de entrada",
    "Bias-tee (pressupostos)": "Bias-tee",
    "HMC8410 (LNA)": "HMC8410",
    "PMA3-14LN+ (LNA)": "PMA3-14LN+",
    "HMC8410 com bypass (2× ADRF5019)": "HMC8410 com bypass",
    "PMA3-14LN+ com bypass (2× ADRF5019)": "PMA3-14LN+ com bypass",
    "HMC425A (atenuador)": "HMC425A",
    "ADRF5019 — RF1": "ADRF5019 RF1",
    "PDR06390 (divisor resistivo)": "PDR06390",
    "FPC06152 — linha principal": "FPC06152",
    "Genérico": "Genérico",
}


def converter_antigo(linhas: list[dict], retirar_switch_detetor: bool = True) -> list[dict]:
    """Converte uma cadeia das versões anteriores. O trio «switch → filtro RX → switch» passa a
    «Filtro comutado»; o «Switch det.» final (switch RX/TX, que não existe no v29) é retirado."""
    out, i = [], 0
    while i < len(linhas):
        r = linhas[i]
        nb = r.get("Bloco")
        if (
            nb == "ADRF5019 — filtro/bypass"
            and i + 2 < len(linhas)
            and linhas[i + 1].get("Bloco", "").startswith("Filtro RX")
        ):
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


# Blocos que mudaram de nome: as cadeias guardadas com o nome anterior passam para o atual
_RENOMEADOS = {"ADF4372": "ADF4371"}


def renomear(linhas: list[dict]) -> list[dict]:
    return [
        dict(r, **{k: _RENOMEADOS.get(r.get(k), r.get(k)) for k in ("Bloco", "Etiqueta") if k in r}) for r in linhas
    ]


def limpar(linhas: list[dict], permitidos: list[str]) -> list[dict]:
    out = []
    for r in renomear(linhas):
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


def _valido(linhas: list[dict], lado: str) -> bool:
    """Só blocos permitidos nesse lado (ex.: uma cadeia RX antiga com HMC8410 é posta de parte inteira,
    em vez de lhe tirar os amplificadores sem avisar)."""
    perm = cp.PECAS_TX if lado == "tx" else cp.PECAS_RX
    return all(r.get("Bloco") in perm for r in renomear(linhas) if r.get("Bloco"))


def padrao() -> dict:
    return {"tx": copy.deepcopy(TX_PRESETS), "rx": copy.deepcopy(RX_PRESETS)}


def carregar() -> dict:
    """Presets guardados + exemplos em falta. Importa uma vez o configs_rx.json antigo, se existir."""
    dados = padrao()
    try:
        with open(FICHEIRO, encoding="utf-8") as fh:
            g = json.load(fh)
        antigo = int(g.get("_versao", 1) or 1) < VERSAO
        for lado in ("tx", "rx"):
            for k, v in (g.get(lado) or {}).items():
                if antigo and k in dados[lado]:
                    continue  # exemplo de uma versão anterior: fica o exemplo atual
                if isinstance(v, list) and not k.startswith(_RETIRADOS) and _valido(v, lado):
                    dados[lado][k] = limpar(v, cp.PECAS_TX if lado == "tx" else cp.PECAS_RX)
    except (OSError, ValueError):
        try:
            with open(FICHEIRO_ANTIGO, encoding="utf-8") as fh:
                g = json.load(fh)
            for k, v in g.items():
                if isinstance(v, list) and k not in dados["rx"]:
                    c = converter_antigo(v)
                    if _valido(c, "rx"):
                        dados["rx"][f"{k} (versão anterior)"] = c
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
