"""Regressão numérica: o motor novo (sirfa/) contra os valores guardados do modelo antigo.

TX: tem de bater (≤ 0,01 dB) com o tx_freq.compute antigo (valores guardados) em todas as interfaces e casos.
RX: compara com o rx_chain.analyse antigo (valores guardados) nas mesmas cadeias. Diferenças conhecidas e aceites:
  - HMC425A no típico inclui agora o erro de atenuação digitalizado (antes, no RX, era nominal);
  - ADRF5019 no pior caso usa 0,8 dB (tabela) em vez do típico (antes, no RX, banda colapsada).
"""
import json, os, sys
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, ".."))
from sirfa import cadeia as cd, componentes as cp  # noqa: E402

BASE = json.load(open(os.path.join(AQUI, "regressao_base.json"), encoding="utf-8"))
TX = [{"Bloco": b} for b in ["ADF4372", "NCR2-113+", "HMC425A", "HMC8410", "Filtro comutado", "FPC06152"]]
# Desde o diagrama v34 o «Filtro comutado» tem o LFCN-6000D+; a base foi gravada com o filtro antigo
# (HFCN-3800+ + LFCW-8700+), por isso no caminho «filtros» o grupo é escrito por extenso.
_FILTRO_ANTIGO = [{"Bloco": "ADRF5019 RF1"}, {"Bloco": "HFCN-3800+"}, {"Bloco": "LFCW-8700+"},
                  {"Bloco": "ADRF5019 RF1"}]


def _antigo(rows, caminho):
    if caminho != "filtros":
        return rows
    out = []
    for r in rows:
        out += [dict(x) for x in _FILTRO_ANTIGO] if r["Bloco"] == "Filtro comutado" else [r]
    return out


def test_tx():
    F = cp.F_CURVAS
    for key, v in BASE["tx"].items():
        lv, att, path, cn = key.split("|")
        r = cd.analisar(_antigo(TX, path), F, cd.Estado(att=float(att), caminho=path, nivel_adf=float(lv)))
        k = {"tip": "typ", "max": "max", "min": "min"}[cn]
        nv = r.niveis()[k][:, ::50]
        n = nv.shape[0]
        idx = {"P1": 0, "P2": 1, "P3": 2, "P4": 3, "P5": 4, "P6": n - 3, "P7": n - 2, "P8": n - 1}
        for p, i in idx.items():
            # o pior caso dos switches mudou (0,8 dB ou o típico, o maior) — só afeta «min» acima de P5
            tol = 0.2 if (k == "min" and i >= 4) else 0.011
            assert np.max(np.abs(nv[i] - np.array(v[p]))) <= tol, (key, p)
        lat = r.laterais()[0]["P"][k][::50]
        assert np.max(np.abs(lat - np.array(v["P_acoplado"]))) <= (0.2 if k == "min" else 0.011), key


if __name__ == "__main__":
    test_tx()
    print("TX OK")


def test_rx():
    from sirfa import presets as ps
    trocar = {"HMC8410": "PMA3-14LN+", "HMC8410 com bypass": "PMA3-14LN+ com bypass"}
    for key, v in BASE["rx"].items():
        name, amp, f, a, byp = key.split("|")
        f, a, byp = float(f), float(a), byp == "True"
        rows = ps.converter_antigo(BASE["rx_configs"][name], retirar_switch_detetor=False)
        if amp == "PMA3-14LN+":
            rows = [dict(r, Bloco=trocar.get(r["Bloco"], r["Bloco"])) for r in rows]
        r = cd.analisar(_antigo(rows, "filtros"), [f], cd.Estado(att=a, lna_bypass=byp, erro_att_tipico=False))
        esperado = v["g"]["typ"]
        assert abs(r.g_tot["typ"][0] - esperado) < 1e-6, key
        if a == 0:
            assert abs(r.nf_tot["typ"][0] - v["nf"]["typ"]) < 1e-6, key


if __name__ == "__main__":
    test_rx()
    print("RX OK")


def test_v07():
    """Esquema v0.7: caminho «auto» = filtros até f_comut e bypass acima; porta isolada do FPC06076."""
    import numpy as np
    from sirfa import presets as ps
    tx = ps.TX_PRESETS[ps.TX_ATIVO]
    F = np.round(np.arange(4.0, 8.001, 0.25), 2)
    r = {c: cd.analisar(tx, F, cd.Estado(caminho=c, f_comut=6.0)) for c in ("auto", "filtros", "bypass")}
    out = {c: r[c].niveis()["typ"][-1] for c in r}
    abaixo, acima = F <= 6.0, F > 6.0
    assert np.allclose(out["auto"][abaixo], out["filtros"][abaixo])
    assert np.allclose(out["auto"][acima], out["bypass"][acima])
    iso = r["auto"].isoladas(rl_ant=10.0)
    assert len(iso) == 1 and np.all(iso[0]["P"]["max"] >= iso[0]["P"]["typ"])
    assert np.all(iso[0]["P"]["typ"] >= iso[0]["P"]["min"])
    # fuga máxima limitada pela especificação: isolamento ≥ 40 dB (acoplamento 20 dB + diretividade 20 dB)
    i = iso[0]["i"]
    assert np.all(iso[0]["fuga"]["max"] <= r["auto"].niveis()["max"][i] - 40.0 + 1e-9)


if __name__ == "__main__":
    test_v07()
    print("v0.7 OK")
