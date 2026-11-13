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
