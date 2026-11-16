"""Testes do modelo contra valores calculados à mão (independentes do modelo antigo) e das conclusões
do projeto com os valores por omissão. Correr: python tests/test_modelo.py (ou pytest)."""
import math
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, ".."))
from sirfa import agc, analise as an, cadeia as cd, componentes as cp, ligacao as lg, presets as ps  # noqa: E402
from sirfa.parametros import Globais  # noqa: E402


def _gen(g, nf=None, op1=None):
    return {"Bloco": "Genérico", "Etiqueta": "", "G (dB)": g, "NF (dB)": nf, "OP1dB (dBm)": op1}


def perto(a, b, tol=0.01):
    return abs(float(a) - float(b)) <= tol


# ------------------------------------------------------------------ cadeia
def test_kt0():
    assert perto(cd.KT0_DBM_HZ, -173.98)
    assert perto(cd.ktb_dbm(1.0), -173.98 + 90)


def test_friis():
    # LNA 20 dB / NF 1 dB seguido de 10 dB de perda: F = 1,2589 + (10 − 1)/100 = 1,3489 → 1,30 dB
    r = cd.analisar([_gen(20.0, 1.0), _gen(-10.0)], [6.0])
    assert perto(r.g_tot["typ"][0], 10.0, 1e-9)
    assert perto(r.nf_tot["typ"][0], 10 * math.log10(10 ** 0.1 + 9 / 100), 1e-6)
    # passivo sozinho: NF = perda
    assert perto(cd.analisar([_gen(-6.0)], [6.0]).nf_tot["typ"][0], 6.0, 1e-9)
    # perda antes do LNA soma-se em dB
    assert perto(cd.analisar([_gen(-3.0), _gen(20.0, 1.0)], [6.0]).nf_tot["typ"][0], 4.0, 1e-6)


def test_p1db_cascata():
    # dois amplificadores iguais (G 10 dB, OP1dB +10 dBm → IP1dB +1 dBm): 1/IP = 1/1,259 + 10/1,259 mW⁻¹
    r = cd.analisar([_gen(10.0, 3.0, 10.0), _gen(10.0, 3.0, 10.0)], [6.0])
    assert perto(r.ip1["typ"][0], 1.0 - 10 * math.log10(11), 1e-6)
    # margem com 0 dBm à entrada: 1.º andar 10 − 10 = 0 dB; 2.º 10 − 20 = −10 dB
    assert perto(r.marg0[0, 0], 0.0, 1e-9) and perto(r.marg0[1, 0], -10.0, 1e-9)


def test_grupos_e_atenuador():
    rx = ps.RX_PRESETS["LNA → divisor → ATT → LNA → ATT"]
    r0 = cd.analisar(rx, [4.0, 8.0], cd.Estado(att=0.0, erro_att_tipico=False))
    r1 = cd.analisar(rx, [4.0, 8.0], cd.Estado(att=10.0, erro_att_tipico=False))
    assert all(perto(a - b, 20.0, 1e-6) for a, b in zip(r0.g_tot["typ"], r1.g_tot["typ"]))   # 2 ATT × 10 dB
    assert all(r0.g_tot["min"] <= r0.g_tot["typ"]) and all(r0.g_tot["typ"] <= r0.g_tot["max"])
    assert all(r0.nf_tot["melhor"] <= r0.nf_tot["typ"]) and all(r0.nf_tot["typ"] <= r0.nf_tot["pior"])
    byp = cd.analisar(rx, [6.0], cd.Estado(caminho="bypass", erro_att_tipico=False))
    assert byp.n == r0.n - 2                                                                # sem os 2 filtros


def test_lfcw8400():
    a = cp.avaliar("LFCW-8400+", [4.0, 8.0])
    assert perto(-a.G["typ"][0], 0.62) and perto(-a.G["typ"][1], 1.07) and perto(-a.G["min"][1], 1.7)
    assert cp.LPF_FILTRO_COMUTADO == "LFCW-8400+"
    r = cd.analisar([{"Bloco": "Filtro comutado"}], [6.0])
    assert [x.peca for x in r.andares] == ["ADRF5019 RF1", "HFCN-3800+", "LFCW-8400+", "ADRF5019 RF1"]
    h = an.harmonicas_tx(Globais())
    # 2 × 4,35 = 8,7 GHz ainda está na banda de passagem (1,32 − ≈0,63 dB); 20 dB só a partir de 2f ≈ 11,06 GHz
    assert perto(h[2]["f_pior"], 4.35) and h[2]["rej_min"] < 1.0 and 5.4 < h[2]["f_ate"] < 5.6
    assert h[3]["f_ate"] is None and h[3]["rej_min"] > 30        # 3.ª harmónica (13–24 GHz) sempre rejeitada


# ------------------------------------------------------------------ ligação
def test_radar():
    # 6 + 6 dBi, 4 GHz (λ = 74,95 mm), −25 dBsm, 100 mm:
    # 12 − 22,505 − 25 − 32,976 + 40 = −28,48 dB
    assert perto(lg.perda_radar_db(6, 6, 4.0, -25, 0.1), -28.48, 0.01)
    assert perto(lg.perda_radar_db(6, 6, 4.0, -25, 0.2) - lg.perda_radar_db(6, 6, 4.0, -25, 0.1), -12.04, 0.01)
    assert perto(lg.perda_radar_db(6, 6, 8.0, -25, 0.1) - lg.perda_radar_db(6, 6, 4.0, -25, 0.1), -6.02, 0.01)
    assert perto(lg.campo_distante_m(0.03, 8.0), 2 * 0.03 ** 2 / (lg.C0 / 8e9), 1e-9)
    assert perto(lg.psum_db(-10, -10), -6.99, 0.01)


def test_contraste():
    sem = lg.contraste_ressonancia(10, 6, 4.0, -25, 30, 0.1)
    assert perto(sem["visivel"], 30.0, 1e-9) and sem["coerente"] is None
    # acoplamento direto igual ao fundo da ressonância: o fundo sobe 3,01 dB
    iso = 10 - sem["tag_on"]
    c = lg.contraste_ressonancia(10, 6, 4.0, -25, 30, 0.1, iso)
    assert perto(c["fuga"], c["tag_on"], 1e-9) and perto(c["perdido"], 3.01, 0.01)
    assert c["coerente"][0] < c["visivel"] < c["coerente"][1]
    # acoplamento direto muito acima da tag: o mergulho desaparece
    assert lg.contraste_ressonancia(10, 6, 4.0, -25, 30, 0.1, 10.0)["visivel"] < 0.5
    # com o isolamento «necessário» (10 dB abaixo do fundo) perde-se menos de 0,5 dB
    nec = lg.isolamento_necessario_db(6, 4.0, -25, 30, 0.1)
    assert lg.contraste_ressonancia(10, 6, 4.0, -25, 30, 0.1, nec)["perdido"] < 0.5


# ------------------------------------------------------------------ AGC
def _cands(ganhos, marg0=100.0):
    return [{"att": i * 0.5, "att_total": i * 0.5, "lna_bypass": False, "g": {"typ": g, "min": g, "max": g},
             "nf": {"typ": 2.0, "melhor": 2.0, "pior": 2.0}, "ktb": -80.0, "marg0": marg0, "critico": "x"}
            for i, g in enumerate(ganhos)]


def test_janela_e_alvo():
    cands = _cands([30.0 - a for a in range(0, 31)])             # ganho 30 … 0 dB, passo de 1 dB
    pins = an.grelha_pin(-60.0, -40.0)
    jan = agc.janela_alvo(cands, pins, -60.0, 0.0, tol=0.5)
    # o Pin mais fraco chega no máximo a −30 dBm; o mais forte desce no mínimo a −40 dBm
    assert len(jan) == 1 and perto(jan[0][0], -40.5, 0.051) and perto(jan[0][1], -29.5, 0.051)
    for fn in (agc.topo, agc.centro):
        t = fn(jan)
        assert jan[0][0] - 1e-9 <= t <= jan[0][1] + 1e-9
    res = agc.agc_rx(cands, pins, agc.topo(jan), -60.0, 0.0, 0.5)
    assert all(r["estado"] == "OK" for r in res)
    # compressão: nenhuma combinação serve → sem janela
    assert agc.janela_alvo(_cands([30.0], marg0=-70.0), pins, -60.0, 0.0) == []
    assert agc.intersetar([(-50.0, -30.0)], [(-40.0, -20.0)]) == [(-40.0, -30.0)]
    assert agc.intersetar([(-50.0, -45.0)], [(-40.0, -20.0)]) == []


def test_centro_dentro_da_janela_estreita():
    for jan in ([(-40.4, -40.1)], [(-40.45, -40.3)], [(-33.0, -32.0)]):
        assert jan[0][0] <= agc.centro(jan) <= jan[0][1], jan
        assert jan[0][0] <= agc.topo(jan) <= jan[0][1], jan


# ------------------------------------------------------------------ conclusões com os valores por omissão
def _agc(nome, g=None):
    g = g or Globais()
    r_tx = an.tx_ponto(ps.TX_PRESETS[ps.TX_PRINCIPAL], g)
    return an.agc_rx_completo(ps.RX_PRESETS[nome], g, an.gama_pin(g, r_tx)), r_tx, g


def test_conclusoes_cadeias_rx():
    a3, _, _ = _agc("LNA → divisor → ATT → LNA → ATT")
    assert a3["comum"] and all(a3["janelas"])                    # cumpre nas duas frequências
    assert all(r["estado"] == "OK" for R in a3["res"] for r in R)
    a2, _, _ = _agc("LNA → divisor → LNA → ATT → ATT")
    assert not any(a2["janelas"])                                # o 2.º LNA comprime
    assert min(r["margem"] for R in a2["res"] for r in R) < 0
    a1, _, _ = _agc("LNA → divisor → ATT → ATT")
    assert not a1["comum"]                                       # sem alvo comum às duas frequências


def test_gama_radar_e_tx_plano():
    _, r_tx, g = _agc("LNA → divisor → ATT → LNA → ATT")
    gam = an.gama_pin_radar(g, r_tx)
    assert g.sinal_modo == "gama" and len(gam) == 2 and all(lo < hi for lo, hi in gam)
    assert gam == an.gama_pin(Globais(sinal_modo="radar"), r_tx)
    gr = agc.grelha_tx(ps.TX_PRESETS[ps.TX_PRINCIPAL], cp.F_CURVAS[::20], "filtros", True)
    p = an.tx_plano_garantido(gr)
    assert p["min"][0] < p["typ"][0] <= p["max"][0]
    alvo = p["typ"][0] - 0.5                                     # abaixo do plano típico o AGC TX acerta
    assert max(abs(e) for e in agc.agc_tx(gr, alvo)["typ"]["erro"]) <= 0.5 + 1e-9


def test_contraste_por_omissao():
    _, r_tx, g = _agc("LNA → divisor → ATT → LNA → ATT")
    c = an.contraste(g, r_tx, [1.3, 1.4])
    assert all(x["iso"] is None and x["coerente"] is None for x in c)      # isolamento por medir
    c30 = an.contraste(g, r_tx, [1.3, 1.4], iso=30.0)
    assert all(x["visivel"] < x["prof"] for x in c30) and all(x["iso_necessario"] > 30 for x in c30)


if __name__ == "__main__":
    for nome, fn in sorted(globals().items()):
        if nome.startswith("test_") and callable(fn):
            fn()
            print(nome, "ok")
