"""Cálculos comuns às páginas: ponto de operação TX, potência na antena RX e AGC RX."""

from __future__ import annotations

import numpy as np

from sirfa import agc, cadeia as cd, componentes as cp, ligacao as lg

INF = float("inf")
from sirfa.idioma import T, etiqueta
from sirfa.parametros import Globais, det_gama


def freqs(g: Globais) -> list[float]:
    return [g.f1, g.f2]


def estado_tx(g: Globais, att: float | None = None) -> cd.Estado:
    return cd.Estado(
        att=g.att_tx if att is None else att,
        caminho=g.caminho_tx,
        f_comut=g.f_comut,
        nivel_adf=g.nivel_adf,
        adf_suave=g.adf_suave,
    )


def tx_ponto(tx: list[dict], g: Globais) -> cd.Resultado:
    """Cadeia TX no ponto de operação, nas duas frequências de análise."""
    return cd.analisar(tx, freqs(g), estado_tx(g))


def potencia_antena_tx(r_tx: cd.Resultado) -> dict:
    """Potência à saída da cadeia TX (antena), típ./mín./máx., por frequência."""
    nv = r_tx.niveis()
    return {k: nv[k][-1] for k in nv}


def gama_pin(g: Globais, r_tx: cd.Resultado, fs=None) -> list[tuple[float, float]]:
    """(Pin mín., Pin máx.) na antena RX em cada frequência (por omissão as de análise; r_tx nas mesmas)."""
    fs = freqs(g) if fs is None else list(fs)
    if g.sinal_modo != "radar":
        return [(g.pin_min, g.pin_max)] * len(fs)
    pt = potencia_antena_tx(r_tx)
    out = []
    for j, f in enumerate(fs):
        d_max = max(g.dist_mm - g.dist_tol_mm, 1.0) / 1000
        d_min = (g.dist_mm + g.dist_tol_mm) / 1000
        p_hi = float(lg.pin_rx(pt["max"][j], g.g_ant_max, f, g.rcs_max, d_max, g.iso_ant))
        p_lo = float(lg.pin_rx(pt["min"][j], g.g_ant_min, f, g.rcs_min, d_min, g.iso_ant))
        out.append((min(p_lo, p_hi), max(p_lo, p_hi)))
    return out


def grelha_pin(pmin: float, pmax: float) -> list[float]:
    return np.round(np.arange(pmin, pmax + 0.25, 0.5), 2).tolist()


def banda_ruido(g: Globais, f: float | None = None) -> float:
    """Banda de ruído RX (GHz). No caminho «auto» depende de f; sem f, o pior caso (bypass)."""
    return cd.banda_ruido_ghz(g.caminho_rx, g.bp_lo, g.bp_hi, g.bw_bypass, f, g.f_comut)


def agc_rx_completo(rx: list[dict], g: Globais, gamas: list[tuple], manual: tuple | None = None) -> dict:
    """AGC RX nas duas frequências: candidatos, janelas, alvo escolhido e resultado por Pin."""
    fs = freqs(g)
    b = banda_ruido(g)
    pins = [grelha_pin(*gm) for gm in gamas]
    cands, jan, dets = [], [], []
    for f, pl in zip(fs, pins):
        dmn, dmx = (float(x) for x in det_gama(g, f))
        c = agc.candidatos_rx(rx, f, g.caminho_rx, banda_ruido(g, f), g.f_comut)
        cands.append(c)
        dets.append((dmn, dmx))
        jan.append(agc.janela_alvo(c, pl, dmn, dmx, g.tol, g.margem_p1db))
    comum = agc.intersetar(*jan)

    # alvo
    sem_janela, origem = [], {}
    if g.alvo_modo == "manual":
        alvos = [g.alvo_manual] * 2
        origem = {"tipo": "manual"}
    elif g.alvo_modo == "meio":
        alvos = [(a + b_) / 2 for a, b_ in dets]
        origem = {"tipo": T("middle of the AD8318 range", "meio da gama do AD8318")}
    elif g.alvo_modo == "comum_topo":
        t = agc.topo(comum)
        if t is None:
            lo = max(d[0] for d in dets) + g.tol
            hi = min(d[1] for d in dets) - g.tol
            covs = (
                [agc.cobertura(c, pl, lo, hi, g.tol, g.margem_p1db) for c, pl in zip(cands, pins)] if hi >= lo else []
            )
            t = agc.melhor_alvo(covs)
            sem_janela = list(fs)
            if t is None:
                t = sum((a + b_) / 2 for a, b_ in dets) / 2
        alvos = [t, t]
        origem = {
            "tipo": T("top of the common window", "topo da janela comum")
            if not sem_janela
            else T("common target that hits the most points", "alvo comum que acerta mais pontos")
        }
    else:  # topo / centro por frequência
        alvos = []
        for c, pl, j, (dmn, dmx), f in zip(cands, pins, jan, dets, fs):
            t = (agc.topo if g.alvo_modo == "topo" else agc.centro)(j)
            if t is None:
                sem_janela.append(f)
                tk, nk = agc.cobertura(c, pl, dmn + g.tol, dmx - g.tol, g.tol, g.margem_p1db)
                t = float(tk[np.flatnonzero(nk == nk.max())[-1]]) if len(tk) else (dmn + dmx) / 2
            alvos.append(t)
        origem = {
            "tipo": T("top of the window per frequency", "topo da janela por frequência")
            if g.alvo_modo == "topo"
            else T("centre of the window", "centro da janela")
        }

    res = [
        agc.agc_rx(c, pl, t, dmn, dmx, g.tol, manual, g.regra_bypass, g.margem_p1db)
        for c, pl, t, (dmn, dmx) in zip(cands, pins, alvos, dets)
    ]
    diag = [
        agc.diagnostico(c, pl, dmn, dmx, g.margem_p1db) if not j else None
        for c, pl, j, (dmn, dmx) in zip(cands, pins, jan, dets)
    ]
    return {
        "freqs": fs,
        "pins": pins,
        "cands": cands,
        "janelas": jan,
        "comum": comum,
        "alvos": alvos,
        "dets": dets,
        "res": res,
        "sem_janela": sem_janela,
        "origem": origem,
        "diag": diag,
        "b_ghz": b,
    }


def itens_visuais(res: cd.Resultado, linhas: list[dict]) -> list[dict]:
    """Blocos como aparecem no diagrama v34: o filtro comutado mostra-se em três caixas (switch 1, filtro ou
    bypass, switch 2), as restantes linhas numa caixa. Cada item: {"linha", "titulo", "sub", "idx" (andares),
    "fantasma" (caixa do caminho não usado / bypass, sem andar)}. A numeração das interfaces segue esta lista."""
    por_linha: dict[int, list[int]] = {}
    for i, li in enumerate(res.linha):
        por_linha.setdefault(li, []).append(i)
    out = []
    for li, r in enumerate(linhas):
        idx = por_linha.get(li, [])
        if r["Bloco"] == "Filtro comutado" and len(idx) in (2, 3):
            a = [res.andares[i] for i in idx]
            out.append({"linha": li, "titulo": a[0].nome, "sub": "ADRF5019", "idx": [idx[0]], "fantasma": False})
            if len(idx) == 3:
                out.append(
                    {
                        "linha": li,
                        "titulo": a[1].nome,
                        "sub": cp.PECAS[a[1].peca].nome.split(" (")[-1].rstrip(")"),
                        "idx": [idx[1]],
                        "fantasma": False,
                    }
                )
            else:
                out.append(
                    {
                        "linha": li,
                        "titulo": "bypass",
                        "sub": T("LFCN-6000D+ out of the path", "LFCN-6000D+ fora do caminho"),
                        "idx": [],
                        "fantasma": True,
                    }
                )
            out.append({"linha": li, "titulo": a[-1].nome, "sub": "ADRF5019", "idx": [idx[-1]], "fantasma": False})
        else:
            out.append(
                {
                    "linha": li,
                    "titulo": etiqueta(r.get("Etiqueta")) or cp.nome_bloco(r["Bloco"]),
                    "sub": "",
                    "idx": idx,
                    "fantasma": False,
                }
            )
    return out


def nos_por_linha(
    res: cd.Resultado, linhas: list[dict], p_in: dict | None, primeiro: int, nome_entrada: str
) -> list[dict]:
    """Níveis nas interfaces entre blocos, numeradas como no diagrama (o filtro comutado conta três caixas).
    Devolve [{"n", "nome", "P": tri (nf,), "i": índice do nó em niveis()}]. Uma fonte (ADF4372) na 1.ª linha
    dá o nível de entrada."""
    nv = res.niveis(p_in)
    out, n = [], primeiro
    com_fonte = bool(linhas) and linhas[0]["Bloco"] == "ADF4372"
    if not com_fonte:
        out.append({"n": n, "nome": nome_entrada, "P": {k: nv[k][0] for k in nv}, "i": 0})
        n += 1
    no = 0
    for it in itens_visuais(res, linhas):
        if linhas[it["linha"]]["Bloco"] == "ADF4372":
            no = 0
        elif it["idx"]:
            no = it["idx"][-1] + 1
        elif not it["fantasma"]:
            continue
        out.append(
            {
                "n": n,
                "nome": T(f"output of {it['titulo']}", f"saída de {it['titulo']}"),
                "P": {k: nv[k][no] for k in nv},
                "i": no,
            }
        )
        n += 1
    return out


def interface_do_andar(nos: list[dict], i_andar: int) -> int | None:
    """Número da interface à saída do andar i_andar (None se a saída não for uma interface do diagrama)."""
    return next((d["n"] for d in nos if d["i"] == i_andar + 1), None)


def freqs_banda(g: Globais, passo: float = 0.1) -> np.ndarray:
    lo, hi = sorted((g.f1, g.f2))
    return np.round(np.arange(lo, hi + passo / 2, passo), 3)


def varrimento_rx(rx: list[dict], tx: list[dict], g: Globais, alvo: float, passo: float = 0.1) -> dict:
    """AGC RX em toda a banda entre f1 e f2, com o alvo do detetor que o AGC usa (um só valor).

    Para cada frequência: janela de alvos possível, pontos de Pin resolvidos, margem mínima até ao P1dB
    (pior caso), SNR do sinal mais fraco e leitura do detetor nos extremos de Pin. As combinações
    (estado dos ATT × LNA com bypass) são analisadas de uma vez em todas as frequências."""
    fs = freqs_banda(g, passo)
    b = banda_ruido(g)
    ktbs = [cd.ktb_dbm(banda_ruido(g, float(x))) for x in fs]
    lna = [False, True] if cd.tem(rx, *cp.GRUPOS_LNA) else [False]
    atts = cp.ATT_ESTADOS if cd.tem(rx, "HMC425A") else [0.0]
    n_att = cd.n_atenuadores(rx)
    combos = []
    for byp in lna:
        for a in atts:
            r = cd.analisar(
                rx,
                fs,
                cd.Estado(att=a, caminho=g.caminho_rx, f_comut=g.f_comut, lna_bypass=byp, erro_att_tipico=False),
            )
            m = r.marg0 if r.n else np.full((1, len(fs)), INF)
            i = np.argmin(m, axis=0)
            combos.append((a, byp, r, m[i, np.arange(len(fs))], [r.andares[k].nome if r.n else "—" for k in i]))
    gamas = gama_pin(g, cd.analisar(tx, fs, estado_tx(g)), fs)
    dmin, dmax = (np.asarray(x, float) for x in det_gama(g, fs))
    out = {
        k: []
        for k in (
            "janela",
            "n_ok",
            "n",
            "margem",
            "critico",
            "snr_typ",
            "snr_pior",
            "det_fraco",
            "det_forte",
            "att_max",
            "pin",
        )
    }
    for j, f in enumerate(fs):
        cands = [
            {
                "att": a,
                "att_total": a * n_att,
                "lna_bypass": byp,
                "g": {k: float(v[j]) for k, v in r.g_tot.items()},
                "nf": {k: float(v[j]) for k, v in r.nf_tot.items()},
                "ktb": ktbs[j],
                "marg0": float(m0[j]),
                "critico": crit[j],
            }
            for a, byp, r, m0, crit in combos
        ]
        pins = grelha_pin(*gamas[j])
        dmn, dmx = float(dmin[j]), float(dmax[j])
        res = agc.agc_rx(cands, pins, alvo, dmn, dmx, g.tol, None, g.regra_bypass, g.margem_p1db)
        k_m = int(np.argmin([x["margem"] for x in res]))
        out["janela"].append(agc.janela_alvo(cands, pins, dmn, dmx, g.tol, g.margem_p1db, passo=0.1))
        out["n_ok"].append(sum(x["estado"].startswith("OK") for x in res))
        out["n"].append(len(res))
        out["margem"].append(res[k_m]["margem"])
        out["critico"].append(f"{res[k_m]['critico']} (Pin {res[k_m]['pin']:+g} dBm)")
        out["snr_typ"].append(res[0]["snr"]["typ"])
        out["snr_pior"].append(res[0]["snr"]["pior"])
        out["det_fraco"].append(res[0]["det"]["min"])
        out["det_forte"].append(res[-1]["det"]["max"])
        out["att_max"].append(max(x["att"] for x in res))
        out["pin"].append(gamas[j])
    out.update(
        f=fs.tolist(),
        det_min=dmin.tolist(),
        det_max=dmax.tolist(),
        alvo=alvo,
        b_ghz=b,
        comum=agc.intersetar(*out["janela"]) if all(out["janela"]) else [],
    )
    return out
