"""Cálculos comuns às páginas: ponto de operação TX, potência na antena RX e AGC RX."""

from __future__ import annotations

import numpy as np

from sirfa import agc, cadeia as cd, ligacao as lg
from sirfa.parametros import Globais, det_gama


def freqs(g: Globais) -> list[float]:
    return [g.f1, g.f2]


def estado_tx(g: Globais, att: float | None = None) -> cd.Estado:
    return cd.Estado(att=g.att_tx if att is None else att, caminho=g.caminho_tx, nivel_adf=g.nivel_adf,
                     adf_suave=g.adf_suave)


def tx_ponto(tx: list[dict], g: Globais) -> cd.Resultado:
    """Cadeia TX no ponto de operação, nas duas frequências de análise."""
    return cd.analisar(tx, freqs(g), estado_tx(g))


def potencia_antena_tx(r_tx: cd.Resultado) -> dict:
    """Potência à saída da cadeia TX (antena), típ./mín./máx., por frequência."""
    nv = r_tx.niveis()
    return {k: nv[k][-1] for k in nv}


def gama_pin(g: Globais, r_tx: cd.Resultado) -> list[tuple[float, float]]:
    """(Pin mín., Pin máx.) na antena RX em cada frequência de análise."""
    if g.sinal_modo != "radar":
        return [(g.pin_min, g.pin_max)] * 2
    pt = potencia_antena_tx(r_tx)
    out = []
    for j, f in enumerate(freqs(g)):
        d_max = max(g.dist_mm - g.dist_tol_mm, 1.0) / 1000
        d_min = (g.dist_mm + g.dist_tol_mm) / 1000
        p_hi = float(lg.pin_rx(pt["max"][j], g.g_ant_max, f, g.rcs_max, d_max, g.iso_ant))
        p_lo = float(lg.pin_rx(pt["min"][j], g.g_ant_min, f, g.rcs_min, d_min, g.iso_ant))
        out.append((min(p_lo, p_hi), max(p_lo, p_hi)))
    return out


def grelha_pin(pmin: float, pmax: float) -> list[float]:
    return np.round(np.arange(pmin, pmax + 0.25, 0.5), 2).tolist()


def banda_ruido(g: Globais) -> float:
    return cd.banda_ruido_ghz(g.caminho_rx, g.bp_lo, g.bp_hi, g.bw_bypass)


def agc_rx_completo(rx: list[dict], g: Globais, gamas: list[tuple], manual: tuple | None = None) -> dict:
    """AGC RX nas duas frequências: candidatos, janelas, alvo escolhido e resultado por Pin."""
    fs = freqs(g)
    b = banda_ruido(g)
    pins = [grelha_pin(*gm) for gm in gamas]
    cands, jan, dets = [], [], []
    for f, pl in zip(fs, pins):
        dmn, dmx = (float(x) for x in det_gama(g, f))
        c = agc.candidatos_rx(rx, f, g.caminho_rx, b)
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
        origem = {"tipo": "meio da gama do AD8318"}
    elif g.alvo_modo == "comum_topo":
        t = agc.topo(comum)
        if t is None:
            lo = max(d[0] for d in dets) + g.tol
            hi = min(d[1] for d in dets) - g.tol
            covs = [agc.cobertura(c, pl, lo, hi, g.tol, g.margem_p1db) for c, pl in zip(cands, pins)] \
                if hi >= lo else []
            t = agc.melhor_alvo(covs)
            sem_janela = list(fs)
            if t is None:
                t = sum((a + b_) / 2 for a, b_ in dets) / 2
        alvos = [t, t]
        origem = {"tipo": "topo da janela comum" if not sem_janela else "alvo comum que acerta mais pontos"}
    else:   # topo / centro por frequência
        alvos = []
        for c, pl, j, (dmn, dmx), f in zip(cands, pins, jan, dets, fs):
            t = (agc.topo if g.alvo_modo == "topo" else agc.centro)(j)
            if t is None:
                sem_janela.append(f)
                tk, nk = agc.cobertura(c, pl, dmn + g.tol, dmx - g.tol, g.tol, g.margem_p1db)
                t = float(tk[np.flatnonzero(nk == nk.max())[-1]]) if len(tk) else (dmn + dmx) / 2
            alvos.append(t)
        origem = {"tipo": "topo da janela por frequência" if g.alvo_modo == "topo" else "centro da janela"}

    res = [agc.agc_rx(c, pl, t, dmn, dmx, g.tol, manual, g.regra_bypass, g.margem_p1db)
           for c, pl, t, (dmn, dmx) in zip(cands, pins, alvos, dets)]
    diag = [agc.diagnostico(c, pl, dmn, dmx, g.margem_p1db) if not j else None
            for c, pl, j, (dmn, dmx) in zip(cands, pins, jan, dets)]
    return {"freqs": fs, "pins": pins, "cands": cands, "janelas": jan, "comum": comum, "alvos": alvos,
            "dets": dets, "res": res, "sem_janela": sem_janela, "origem": origem, "diag": diag, "b_ghz": b}


def nos_por_linha(res: cd.Resultado, linhas: list[dict], p_in: dict | None, primeiro: int,
                  nome_entrada: str) -> list[dict]:
    """Níveis nas interfaces entre blocos da tabela (como no diagrama): a entrada e a saída de cada linha.
    Devolve [{"n", "nome", "P": tri (nf,)}]. Uma fonte (ADF4372) na 1.ª linha dá o nível de entrada."""
    nv = res.niveis(p_in)
    ult = {}
    for i, li in enumerate(res.linha):
        ult[li] = i
    out, n = [], primeiro
    com_fonte = bool(linhas) and linhas[0]["Bloco"] == "ADF4372"
    if not com_fonte:
        out.append({"n": n, "nome": nome_entrada, "P": {k: nv[k][0] for k in nv}})
        n += 1
    for li, r in enumerate(linhas):
        if r["Bloco"] == "ADF4372":
            idx = 0
        elif li in ult:
            idx = ult[li] + 1
        else:
            continue
        nm = (r.get("Etiqueta") or r["Bloco"])
        out.append({"n": n, "nome": f"saída de {nm}", "P": {k: nv[k][idx] for k in nv}})
        n += 1
    return out
