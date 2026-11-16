"""Ligação pelo ar TX → TAG → RX (equação do radar bi-estática) e somas de potência."""

from __future__ import annotations

import math

import numpy as np

C0 = 299792458.0


def comprimento_onda_m(f_ghz):
    return C0 / (np.asarray(f_ghz, float) * 1e9)


def perda_radar_db(g_tx_dbi, g_rx_dbi, f_ghz, rcs_dbsm, dist_m):
    """Pr/Pt = Gt·Gr·λ²·σ / ((4π)³·R⁴), em dB (negativo = perda)."""
    lam = comprimento_onda_m(f_ghz)
    return (g_tx_dbi + g_rx_dbi + 20 * np.log10(lam) + rcs_dbsm
            - 30 * math.log10(4 * math.pi) - 40 * np.log10(dist_m))


def campo_distante_m(d_ant_m, f_ghz):
    """Início do campo distante: o maior de 2D²/λ (Fraunhofer) e λ."""
    lam = comprimento_onda_m(f_ghz)
    return np.maximum(2 * d_ant_m ** 2 / lam, lam)


def psum_db(*vals):
    """Soma de potências em dB(m), ignorando NaN/−inf (fases desconhecidas → valor médio)."""
    arrs = [np.asarray(v, float) for v in vals]
    tot = sum(np.where(np.isfinite(a), 10 ** (np.where(np.isfinite(a), a, 0) / 10), 0.0) for a in arrs)
    return np.where(tot > 0, 10 * np.log10(np.where(tot > 0, tot, 1)), -np.inf)


def pin_rx(p_tx_ant_dbm, g_ant, f_ghz, rcs_dbsm, dist_m, iso_db=None):
    """Potência no conector da antena RX: retorno da tag ⊕ acoplamento direto entre antenas (se dado)."""
    tag = p_tx_ant_dbm + perda_radar_db(g_ant, g_ant, f_ghz, rcs_dbsm, dist_m)
    if iso_db is None or iso_db <= 0:
        return tag
    return psum_db(tag, p_tx_ant_dbm - iso_db)


def contraste_ressonancia(p_tx_dbm, g_ant, f_ghz, rcs_off_dbsm, prof_db, dist_m, iso_db=None, ruido_dbm=None):
    """Mergulho que chega ao detetor quando há um «chão» que não passa pela tag (acoplamento direto entre
    antenas e ruído). Níveis referidos ao conector da antena RX (o ganho da cadeia RX é comum e cancela).

    ruido_dbm: ruído referido à antena (kT0B + NF). Soma de potências (fases desconhecidas → valor médio);
    «coerente» dá os extremos com o acoplamento direto em fase / em oposição com o retorno da tag
    (um valor negativo = mergulho invertido: o detetor sobe na ressonância)."""
    tag_off = float(p_tx_dbm + perda_radar_db(g_ant, g_ant, f_ghz, rcs_off_dbsm, dist_m))
    tag_on = tag_off - prof_db
    fuga = float(p_tx_dbm - iso_db) if iso_db and iso_db > 0 else -math.inf
    ruido = -math.inf if ruido_dbm is None else float(ruido_dbm)
    off = float(psum_db(tag_off, fuga, ruido))
    on = float(psum_db(tag_on, fuga, ruido))
    coer = None
    if math.isfinite(fuga):
        a_off, a_on, a_f = (10 ** (v / 20) for v in (tag_off, tag_on, fuga))
        c = []
        for s in (1.0, -1.0):                    # fuga em fase / em oposição com o retorno da tag
            num, den = abs(a_off + s * a_f), abs(a_on + s * a_f)
            c.append(20 * math.log10(max(num, 1e-12) / max(den, 1e-12)))
        coer = (min(c), max(c))
    return {"tag_off": tag_off, "tag_on": tag_on, "fuga": fuga, "ruido": ruido, "off": off, "on": on,
            "visivel": off - on, "perdido": prof_db - (off - on), "coerente": coer}


def isolamento_necessario_db(g_ant, f_ghz, rcs_off_dbsm, prof_db, dist_m, margem_db=10.0):
    """Isolamento TX→RX para o acoplamento direto ficar margem_db abaixo do fundo da ressonância
    (com 10 dB perde-se ≈ 0,4 dB de mergulho na soma de potências)."""
    return float(-perda_radar_db(g_ant, g_ant, f_ghz, rcs_off_dbsm, dist_m) + prof_db + margem_db)
