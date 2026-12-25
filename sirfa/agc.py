"""
Controlo automático de ganho (AGC).

RX: para cada potência na antena, escolhe o estado dos atenuadores (um só controlo, igual em todos)
    e, se houver, se o LNA com bypass amplifica ou fica em bypass. Objetivo: detetor no alvo.
TX: em cada frequência, escolhe o nível do ADF4371 e o estado do atenuador TX que deixam a saída da
    cadeia (antena) no alvo. O detetor TX lê a porta acoplada.
"""

from __future__ import annotations

import numpy as np

from sirfa import cadeia as cd, componentes as cp
from sirfa.idioma import T

INF = float("inf")


# ---------------------------------------------------------------------------
# RX
# ---------------------------------------------------------------------------
def candidatos_rx(linhas: list[dict], f: float, caminho: str, b_ghz: float, f_comut: float = 6.0) -> list[dict]:
    """Uma análise por combinação (estado dos ATT, LNA com bypass). Tudo é linear em Pin, por isso
    guarda-se o necessário: nível no detetor = Pin + G; margem = margem(0 dBm) − Pin; SNR = Pin − kT0B − NF."""
    lna = [False, True] if cd.tem(linhas, *cp.GRUPOS_LNA) else [False]
    atts = cp.ATT_ESTADOS if cd.tem(linhas, "HMC425A") else [0.0]
    n_att = cd.n_atenuadores(linhas)
    ktb = cd.ktb_dbm(b_ghz)
    out = []
    for byp in lna:
        for a in atts:
            r = cd.analisar(
                linhas, [f], cd.Estado(att=a, caminho=caminho, f_comut=f_comut, lna_bypass=byp, erro_att_tipico=False)
            )
            m = r.marg0[:, 0] if r.n else np.array([INF])
            i = int(np.argmin(m))
            out.append(
                {
                    "att": a,
                    "att_total": a * n_att,
                    "lna_bypass": byp,
                    "g": {k: float(v[0]) for k, v in r.g_tot.items()},
                    "nf": {k: float(v[0]) for k, v in r.nf_tot.items()},
                    "ktb": ktb,
                    "marg0": float(m[i]),
                    "critico": r.andares[i].nome if r.n else "—",
                }
            )
    return out


def agc_rx(
    cands: list[dict],
    pins,
    alvo: float,
    det_min: float,
    det_max: float,
    tol: float = 0.5,
    manual: tuple | None = None,
    regra: str = "prioridade",
    margem_min: float = 0.0,
) -> list[dict]:
    """Para cada Pin, a combinação escolhida.

    «Cumpre» = detetor a ±tol do alvo (típico) e margem até ao P1dB (pior caso) ≥ margem_min. Entre as que
    cumprem: regra «prioridade» → LNA a amplificar sempre que possível, depois menor atenuação;
    regra «nf» → menor NF típica, depois menor atenuação. Se nenhuma cumprir, a que viola menos."""
    res = []
    for pin in pins:
        pool = (
            cands
            if manual is None
            else ([c for c in cands if c["att"] == manual[0] and c["lna_bypass"] == manual[1]] or cands[:1])
        )
        best, bk = None, None
        for c in pool:
            det = pin + c["g"]["typ"]
            err = abs(det - alvo)
            comp = (c["marg0"] - pin) < margem_min
            fora = det > det_max or det < det_min
            ok = (not comp) and err <= tol + 1e-9
            pref = (
                (int(c["lna_bypass"]), c["att_total"])
                if regra == "prioridade"
                else (round(c["nf"]["typ"], 2), c["att_total"])
            )
            k = (0 if ok else 1, int(comp), int(fora), 0.0 if ok else round(err, 3)) + pref
            if bk is None or k < bk:
                best, bk = c, k
        c = best
        det = {k: pin + c["g"][k] for k in ("typ", "min", "max")}
        marg = c["marg0"] - pin
        if marg < 0:
            est = T("compression (worst case)", "compressão (pior caso)")
        elif marg < margem_min:
            est = T("margin to P1dB below the requested value", "margem até ao P1dB abaixo do pedido")
        elif det["typ"] > det_max:
            est = T("above the detector range", "acima da gama do detetor")
        elif det["typ"] < det_min:
            est = T("below the detector range", "abaixo da gama do detetor")
        elif abs(det["typ"] - alvo) > tol + 1e-9:
            est = T(
                "OK — off target, at the gain/attenuation limit", "OK — fora do alvo, no limite de ganho/atenuação"
            )
        else:
            est = "OK"
        res.append(
            {
                "pin": pin,
                "att": c["att"],
                "att_total": c["att_total"],
                "lna_bypass": c["lna_bypass"],
                "codigo": int(round(c["att"] / 0.5)),
                "det": det,
                "erro": det["typ"] - alvo,
                "nf": c["nf"],
                "snr": {"typ": pin - c["ktb"] - c["nf"]["typ"], "pior": pin - c["ktb"] - c["nf"]["pior"]},
                "ruido": {
                    "typ": c["ktb"] + c["nf"]["typ"] + c["g"]["typ"],
                    "pior": c["ktb"] + c["nf"]["pior"] + c["g"]["min"],
                },
                "margem": marg,
                "critico": c["critico"],
                "estado": est,
            }
        )
    return res


def janela_alvo(cands, pins, det_min, det_max, tol=0.5, margem_min=0.0, passo=0.05) -> list[tuple]:
    """Alvos (dBm) para os quais o AGC acerta (±tol) em TODOS os Pin, sem compressão, dentro da gama do
    detetor (a própria leitura, não só o alvo). Com um alvo na janela o detetor fica plano e os atenuadores nunca saturam."""
    t = np.arange(det_min, det_max + passo / 2, passo)
    ok = np.ones_like(t, dtype=bool)
    g = np.array([c["g"]["typ"] for c in cands])
    m0 = np.array([c["marg0"] for c in cands])
    for pin in pins:
        sel = (m0 - pin) >= margem_min
        if not sel.any():
            return []
        d = pin + g[sel]
        d = d[(d >= det_min - 1e-9) & (d <= det_max + 1e-9)]  # a leitura tem de estar na gama do AD8318
        ok &= (np.abs(d[:, None] - t[None, :]) <= tol + 1e-9).any(axis=0)
        if not ok.any():
            return []
    out, ini = [], None
    for i, v in enumerate(ok):
        if v and ini is None:
            ini = t[i]
        if not v and ini is not None:
            out.append((float(ini), float(t[i - 1])))
            ini = None
    if ini is not None:
        out.append((float(ini), float(t[-1])))
    return out


def intersetar(*janelas) -> list[tuple]:
    cur = janelas[0] if janelas else []
    for w in janelas[1:]:
        cur = [(max(a, c), min(b, d)) for a, b in cur for c, d in w if max(a, c) <= min(b, d) + 1e-9]
    return cur


def cobertura(cands, pins, t_min, t_max, tol=0.5, margem_min=0.0, passo=0.5):
    """Para cada alvo t, em quantos Pin o AGC acerta (±tol, sem compressão)."""
    t = np.arange(t_min, t_max + passo / 2, passo)
    n = np.zeros_like(t, dtype=int)
    g = np.array([c["g"]["typ"] for c in cands])
    m0 = np.array([c["marg0"] for c in cands])
    for pin in pins:
        sel = (m0 - pin) >= margem_min
        if sel.any():
            n += (np.abs((pin + g[sel])[:, None] - t[None, :]) <= tol + 1e-9).any(axis=0)
    return t, n


def melhor_alvo(covs) -> float | None:
    """Alvo comum que acerta mais pontos (somando as frequências); empate → o mais alto."""
    if not covs:
        return None
    t = covs[0][0]
    tot = sum(c[1] for c in covs)
    return float(t[np.flatnonzero(tot == tot.max())[-1]])


def topo(janela: list[tuple]) -> float | None:
    """Alvo mais alto da maior janela, arredondado ao passo de 0,5 dB para dentro."""
    if not janela:
        return None
    lo, hi = max(janela, key=lambda ab: ab[1] - ab[0])
    t = np.floor(hi * 2 + 1e-9) / 2
    return float(t) if t >= lo - 1e-9 else round((lo + hi) / 2, 2)


def centro(janela: list[tuple]) -> float | None:
    if not janela:
        return None
    lo, hi = max(janela, key=lambda ab: ab[1] - ab[0])
    return float(np.floor((lo + hi)) / 2)


def diagnostico(cands, pins, det_min, det_max, margem_min=0.0) -> dict:
    """Porque não há janela: Pin em que todas as combinações comprimem, ou o sinal fica abaixo/acima
    da gama do detetor mesmo no limite de ganho/atenuação."""
    g = np.array([c["g"]["typ"] for c in cands])
    m0 = np.array([c["marg0"] for c in cands])
    out = {"compressão": [], "fraco": [], "forte": [], "andar": None}
    for pin in pins:
        sel = (m0 - pin) >= margem_min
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


# ---------------------------------------------------------------------------
# TX
# ---------------------------------------------------------------------------
def grelha_tx(linhas: list[dict], f, caminho: str, adf_suave: bool, f_comut: float = 6.0) -> dict:
    """Saída da cadeia, saída do 1.º amplificador e detetor TX para todas as combinações
    (nível ADF4371 × estado do atenuador). Arrays (n_comb, n_f) por caso típ./mín./máx."""
    f = np.asarray(f, float)
    combos, out, amp, det, op1 = (
        [],
        {k: [] for k in ("typ", "min", "max")},
        {k: [] for k in ("typ", "min", "max")},
        {k: [] for k in ("typ", "min", "max")},
        None,
    )
    atts = cp.ATT_ESTADOS if cd.tem(linhas, "HMC425A") else [0.0]
    for lv in cp.ADF_NIVEIS:
        for a in atts:
            r = cd.analisar(
                linhas, f, cd.Estado(att=a, caminho=caminho, f_comut=f_comut, nivel_adf=lv, adf_suave=adf_suave)
            )
            nv = r.niveis()
            ia = next((i for i, x in enumerate(r.andares) if x.tipo == "amp"), None)
            lat = r.laterais()
            for k in out:
                out[k].append(nv[k][-1])
                amp[k].append(nv[k][ia + 1] if ia is not None else np.full(f.shape, -INF))
                det[k].append(lat[0]["P"][k] if lat else np.full(f.shape, np.nan))
            if op1 is None and ia is not None:
                op1 = r.andares[ia].OP1
            combos.append((lv, a))
    arr = lambda d: {k: np.array(v) for k, v in d.items()}  # noqa: E731
    return {"combos": combos, "out": arr(out), "amp": arr(amp), "det": arr(det), "op1": op1, "f": f}


def agc_tx(grelha: dict, alvo: float, modo: str = "fechada", limite_amp: float | None = None) -> dict:
    """Escolhe, por frequência, o nível do ADF4371 e o estado do atenuador TX.

    modo «fechada»: o firmware mede o detetor TX (porta acoplada) e corrige até a leitura chegar ao alvo
                    convertido com o acoplamento TÍPICO (calibração). Cada caso (típ./mín./máx.) escolhe com a
                    sua própria leitura do detetor, por isso a saída real herda o erro do acoplamento (20–22 dB).
                    Sem detetor na cadeia, corrige diretamente com a saída.
    modo «tabela» : escolhe com o típico e aplica o mesmo código a todos os casos.
    Erro ≤ 0,3 dB conta como «no alvo»; entre esses prefere −1 dBm e a menor atenuação."""
    combos = grelha["combos"]
    lv = np.array([c[0] for c in combos])
    at = np.array([c[1] for c in combos])
    nf_ = grelha["f"].size
    det_t, out_t = grelha["det"]["typ"], grelha["out"]["typ"]
    com_det = not np.isnan(det_t).any()
    cal = (det_t[0] - out_t[0]) if com_det else np.zeros(nf_)  # leitura do detetor − saída, no típico
    res = {}
    for k in ("typ", "min", "max"):
        ks = "typ" if modo == "tabela" else k
        if modo == "fechada" and com_det:
            o, ref = grelha["det"][ks], alvo + cal
        else:
            o, ref = grelha["out"][ks], np.full(nf_, alvo)
        a_ = grelha["amp"][ks]
        idx = np.zeros(nf_, dtype=int)
        for j in range(nf_):
            e = np.abs(o[:, j] - ref[j])
            e_key = np.where(e <= 0.3, 0.0, np.round(e, 3))
            ok = np.ones(len(combos), bool) if limite_amp is None else a_[:, j] <= limite_amp
            if not ok.any():
                idx[j] = int(np.argmin(np.where(lv == min(cp.ADF_NIVEIS), -at, INF)))
                continue
            order = np.lexsort((at, -lv, e_key))
            order = [i for i in order if ok[i]]
            idx[j] = order[0]
        cols = np.arange(nf_)
        res[k] = {
            "nivel": lv[idx],
            "att": at[idx],
            "codigo": (at[idx] / 0.5).astype(int),
            "out": grelha["out"][k][idx, cols],
            "amp": grelha["amp"][k][idx, cols],
            "det": grelha["det"][k][idx, cols],
            "erro": grelha["out"][k][idx, cols] - alvo,
        }
    return res
