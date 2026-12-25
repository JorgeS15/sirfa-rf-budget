"""
Motor único de cálculo de cadeias (TX ou RX).

Uma cadeia é uma lista de linhas {"Bloco", "Etiqueta", "G (dB)", "NF (dB)", "OP1dB (dBm)"}. Os grupos
(filtro comutado, LNA com bypass) expandem-se em andares conforme o estado escolhido. Tudo é vetorizado
na frequência: o mesmo cálculo serve para 2 frequências (balanço) ou 401 (resposta TX).

Fórmulas (grandezas lineares; dB só na apresentação):
  Ganho total ............ G = Π Gi   (andares adaptados a 50 Ω; |S21|)
  Passivo a T0 = 290 K ... F = L = 1/G
  Friis .................. F = F1 + (F2−1)/G1 + (F3−1)/(G1·G2) + …
  Ruído no detetor ....... N = k·T0·B·F·G
  Andar ativo ............ IP1 = OP1 − G + 1 dB
  P1dB da cascata ........ 1/IP1 = Σ (G1·…·G(i−1)) / IP1,i            (referido à entrada)
  Desadaptação ........... ±20·log10(1 ± |Γa|·|Γb|) por par de andares adjacentes (pior caso)
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from sirfa import componentes as cp
from sirfa.idioma import T, etiqueta

K_BOLTZMANN = 1.380649e-23  # J/K (SI 2019)
T0 = 290.0  # K
KT0_DBM_HZ = 10 * math.log10(K_BOLTZMANN * T0 * 1e3)  # ≈ −173,98 dBm/Hz
INF = float("inf")

NF_SETS = {"typ": ("typ", "typ"), "melhor": ("max", "min"), "pior": ("min", "max")}
IP_SETS = {"typ": ("typ", "typ"), "melhor": ("min", "max"), "pior": ("max", "min")}


@dataclass
class Estado:
    """Estado dos elementos comutáveis de uma cadeia."""

    att: float = 0.0  # estado de TODOS os HMC425A da cadeia (um só controlo)
    caminho: str = "filtros"  # "filtros", "bypass" ou "auto" (filtros até f_comut, bypass acima)
    f_comut: float = 6.0  # GHz — só no caminho «auto»
    lna_bypass: bool = False  # grupos «… com bypass» em bypass
    nivel_adf: float = -1.0  # dBm por saída (só cadeias com ADF4371)
    adf_suave: bool = True
    erro_att_tipico: bool = True  # típico do HMC425A com o erro digitalizado (TX); False = nominal (RX/AGC)


def _num(v):
    if v is None:
        return None
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(v) else v


def expandir(linhas: list[dict], est: Estado) -> list[dict]:
    """Substitui os grupos pelos andares do caminho escolhido. Cada linha ganha «Grupo» (nome do grupo)."""
    out = []
    for li, r in enumerate(linhas):
        b, et = r["Bloco"], etiqueta(r.get("Etiqueta")).strip()
        n0 = len(out)
        if b == "Filtro comutado":
            nm = et or T("Filter", "Filtro")
            if est.caminho == "bypass":
                out += [
                    {"Bloco": "ADRF5019 RF2", "Etiqueta": f"SW {nm} 1", "Grupo": nm},
                    {"Bloco": "ADRF5019 RF2", "Etiqueta": f"SW {nm} 2", "Grupo": nm},
                ]
            elif est.caminho == "auto":
                # três andares em todas as frequências; acima de f_comut cada um troca pelo «Alt» (bypass)
                out += [
                    {"Bloco": "ADRF5019 RF1", "Alt": "ADRF5019 RF2", "Etiqueta": f"SW {nm} 1", "Grupo": nm},
                    {
                        "Bloco": "LFCN-6000D+",
                        "Alt": "Caminho direto",
                        "Etiqueta": "LFCN | bypass (auto)",
                        "Grupo": nm,
                    },
                    {"Bloco": "ADRF5019 RF1", "Alt": "ADRF5019 RF2", "Etiqueta": f"SW {nm} 2", "Grupo": nm},
                ]
            else:
                out += [
                    {"Bloco": "ADRF5019 RF1", "Etiqueta": f"SW {nm} 1", "Grupo": nm},
                    {"Bloco": "LFCN-6000D+", "Etiqueta": "LFCN-6000D+", "Grupo": nm},
                    {"Bloco": "ADRF5019 RF1", "Etiqueta": f"SW {nm} 2", "Grupo": nm},
                ]
        elif b in cp.GRUPOS_LNA:
            nm = et or "LNA"
            sw = "ADRF5019 RF2" if est.lna_bypass else "ADRF5019 RF1"
            mid = (
                {"Bloco": "Caminho direto", "Etiqueta": f"{nm} (bypass)", "Grupo": nm}
                if est.lna_bypass
                else {"Bloco": cp.GRUPOS_LNA[b], "Etiqueta": nm, "Grupo": nm}
            )
            out += [
                {"Bloco": sw, "Etiqueta": T(f"SW {nm} in", f"SW {nm} ent."), "Grupo": nm},
                mid,
                {"Bloco": sw, "Etiqueta": T(f"SW {nm} out", f"SW {nm} saí."), "Grupo": nm},
            ]
        else:
            out.append(dict(r, Etiqueta=et, Grupo=""))
        for x in out[n0:]:
            x["Linha"] = li
    return out


@dataclass
class Resultado:
    f: np.ndarray
    andares: list  # list[cp.Andar]
    fonte: dict | None  # nível à saída da fonte (cadeias com ADF4371): tri
    cum: dict  # ganho acumulado até à saída de cada andar: tri, (n, nf)
    nf_cum: dict  # NF acumulada: typ/melhor/pior, (n, nf)
    ip1: dict  # P1dB de entrada da cascata: typ/melhor/pior, (nf,)
    marg0: np.ndarray  # margem até ao P1dB de cada andar com 0 dBm à entrada (pior caso), (n, nf)
    marg0_typ: np.ndarray  # idem, típico
    mismatch: tuple  # (+, −) dB, (nf,)
    avisos: list = field(default_factory=list)
    linha: list = field(default_factory=list)  # índice da linha da tabela de cada andar

    @property
    def n(self) -> int:
        return len(self.andares)

    @property
    def g_tot(self) -> dict:
        return {k: (v[-1] if self.n else np.zeros_like(self.f)) for k, v in self.cum.items()}

    @property
    def nf_tot(self) -> dict:
        return {k: (v[-1] if self.n else np.zeros_like(self.f)) for k, v in self.nf_cum.items()}

    def niveis(self, p_in: dict | None = None) -> dict:
        """Nível em cada nó (entrada + saída de cada andar): tri de arrays (n+1, nf).
        p_in: tri de arrays/escalares; por omissão a fonte (ADF4371)."""
        p = p_in if p_in is not None else self.fonte
        if p is None:
            raise ValueError(T("Chain without a source: give p_in", "Cadeia sem fonte: indicar p_in"))
        out = {}
        for k in ("typ", "min", "max"):
            p0 = np.broadcast_to(np.asarray(p[k], float), self.f.shape)
            out[k] = np.vstack([p0[None, :], p0[None, :] + self.cum[k]]) if self.n else p0[None, :]
        return out

    def margens(self, p_in: dict | None = None) -> tuple[np.ndarray, int, str]:
        """Margem mínima (pior caso) em cada frequência, índice e nome do andar mais apertado."""
        p = p_in if p_in is not None else self.fonte
        pm = np.broadcast_to(np.asarray(p["max"], float), self.f.shape)
        m = self.marg0 - pm[None, :]
        i = np.argmin(np.min(m, axis=1)) if self.n else 0
        return np.min(m, axis=0), int(i), (self.andares[i].nome if self.n else "—")

    def isoladas(self, p_in: dict | None = None, rl_ant: float = 10.0) -> list[dict]:
        """Portas isoladas de acopladores (2.º AD8318 do TX). Duas ondas chegam lá:
          fuga direta ... entrada do acoplador + isolamento (limitada pela diretividade);
          refletida ..... saída da cadeia (antena) − return loss da antena, de volta pelos andares a seguir ao
                          acoplador (ESD), + acoplamento inverso saída → porta isolada.
        Soma: típico = soma de potências (fase desconhecida); máx. = soma coerente dos máximos (em fase);
        mín. = soma de potências dos mínimos (não inclui o cancelamento em oposição de fase)."""
        nv = self.niveis(p_in)
        out = []
        for i, a in enumerate(self.andares):
            if not a.isolada:
                continue
            depois = {k: self.cum[k][-1] - self.cum[k][i] for k in ("typ", "min", "max")}  # ≤ 0
            fwd = {k: nv[k][i] + a.isolada["fwd"][k] for k in ("typ", "min", "max")}
            ref = {k: nv[k][-1] - rl_ant + depois[k] + a.isolada["ref"][k] for k in ("typ", "min", "max")}
            w = lambda x: 10 ** (np.asarray(x) / 10)  # noqa: E731
            tot = {
                "typ": 10 * np.log10(w(fwd["typ"]) + w(ref["typ"])),
                "min": 10 * np.log10(w(fwd["min"]) + w(ref["min"])),
                "max": 20 * np.log10(np.sqrt(w(fwd["max"])) + np.sqrt(w(ref["max"]))),
            }
            out.append(
                {
                    "nome": a.isolada["nome"],
                    "andar": a.nome,
                    "i": i,
                    "P": tot,
                    "fuga": fwd,
                    "refletida": ref,
                    "rl_ant": rl_ant,
                }
            )
        return out

    def laterais(self, p_in: dict | None = None) -> list[dict]:
        """Saídas laterais (ex.: porta acoplada → detetor TX): nível = entrada do andar + G lateral."""
        nv = self.niveis(p_in)
        out = []
        for i, a in enumerate(self.andares):
            if a.lateral:
                out.append(
                    {
                        "nome": a.lateral["nome"],
                        "andar": a.nome,
                        "i": i,
                        "P": {k: nv[k][i] + a.lateral["G"][k] for k in ("typ", "min", "max")},
                    }
                )
        return out


def analisar(linhas: list[dict], f, est: Estado | None = None) -> Resultado:
    est = est or Estado()
    f = np.atleast_1d(np.asarray(f, float))
    fonte = None
    ands: list[cp.Andar] = []
    linha = []
    for r in expandir(linhas, est):
        b = r["Bloco"]
        if b == "ADF4371":
            fonte = cp.adf4371(f, est.nivel_adf, est.adf_suave)
            continue
        linha.append(r["Linha"])
        kw = dict(
            att=est.att,
            erro_tip=est.erro_att_tipico,
            g_tabela=_num(r.get("G (dB)")),
            nf_tabela=_num(r.get("NF (dB)")),
            op1_tabela=_num(r.get("OP1dB (dBm)")),
        )
        if r.get("Alt"):
            ands.append(
                _mesclar(
                    cp.avaliar(b, f, r.get("Etiqueta") or "", **kw),
                    cp.avaliar(r["Alt"], f, r.get("Etiqueta") or "", **kw),
                    f <= est.f_comut + 1e-9,
                    f,
                )
            )
        else:
            ands.append(cp.avaliar(b, f, r.get("Etiqueta") or "", **kw))
    n, nf_ = len(ands), len(f)
    G = {k: np.array([a.G[k] for a in ands]).reshape(n, nf_) for k in ("typ", "min", "max")}
    cum = {k: np.cumsum(G[k], axis=0) for k in G}

    # Friis prefixo a prefixo
    nf_cum = {}
    for nome, (gs, ns) in NF_SETS.items():
        out = np.zeros((n, nf_))
        f_tot = np.zeros(nf_)
        g_acc = np.ones(nf_)
        for i, a in enumerate(ands):
            fi = 10 ** (a.NF[ns] / 10)
            f_tot = fi if i == 0 else f_tot + (fi - 1) / g_acc
            g_acc = g_acc * 10 ** (G[gs][i] / 10)
            out[i] = 10 * np.log10(f_tot)
        nf_cum[nome] = out

    # P1dB da cascata (entrada)
    ip1 = {}
    for nome, (gs, ips) in IP_SETS.items():
        s = np.zeros(nf_)
        g_acc = np.ones(nf_)
        for i, a in enumerate(ands):
            ip = a.IP1[ips]
            fin = np.isfinite(ip)
            s = s + np.where(fin, g_acc / 10 ** (np.where(fin, ip, 0) / 10), 0.0)
            g_acc = g_acc * 10 ** (G[gs][i] / 10)
        ip1[nome] = np.where(s > 0, -10 * np.log10(np.where(s > 0, s, 1)), INF)

    # Margens com 0 dBm à entrada (pior caso: ganhos máx., P1dB mín.)
    marg0 = np.full((n, nf_), INF)
    marg0_t = np.full((n, nf_), INF)
    for i, a in enumerate(ands):
        before_w = cum["max"][i - 1] if i else np.zeros(nf_)
        before_t = cum["typ"][i - 1] if i else np.zeros(nf_)
        if a.OP1 is not None:
            marg0[i] = a.OP1["min"] - cum["max"][i]
            marg0_t[i] = a.OP1["typ"] - cum["typ"][i]
        elif np.all(np.isfinite(a.IP1["min"])):
            marg0[i] = a.IP1["min"] - before_w
            marg0_t[i] = a.IP1["typ"] - before_t

    # Desadaptação (pares adjacentes com return loss conhecido)
    up, dn = np.zeros(nf_), np.zeros(nf_)
    for a, b in zip(ands, ands[1:]):
        if a.rl_out is not None and b.rl_in is not None:
            gg = 10 ** (-a.rl_out / 20) * 10 ** (-b.rl_in / 20)
            up += 20 * np.log10(1 + gg)
            dn += 20 * np.log10(1 - gg)

    avisos = sorted({f"{a.nome}: {m}" for a in ands for m in a.avisos})
    return Resultado(f, ands, fonte, cum, nf_cum, ip1, marg0, marg0_t, (up, dn), avisos, linha)


def _mesclar(a: cp.Andar, b: cp.Andar, usa_a: np.ndarray, f: np.ndarray) -> cp.Andar:
    """Andar do caminho «auto»: valores de «a» (filtros) onde usa_a, de «b» (bypass) no resto."""

    def tri(x, y):
        return {k: np.where(usa_a, x[k], y[k]) for k in ("typ", "min", "max")}

    def rl(x, y):
        if x is None and y is None:
            return None
        x = np.full(f.shape, 200.0) if x is None else x  # caminho direto: sem reflexão
        y = np.full(f.shape, 200.0) if y is None else y
        return np.where(usa_a, x, y)

    av = list(b.avisos) if not np.all(usa_a) else []
    if np.any(usa_a):
        filtro_fora = np.any(usa_a & (f > cp.LFCN6_CORTE + 1e-9))
        av += [m for m in a.avisos if filtro_fora or not any(t in m for t in cp.FORA_BANDA)]
    return cp.Andar(
        a.nome,
        a.peca,
        a.tipo,
        tri(a.G, b.G),
        tri(a.NF, b.NF),
        tri(a.IP1, b.IP1),
        None,
        None,
        rl(a.rl_in, b.rl_in),
        rl(a.rl_out, b.rl_out),
        None,
        sorted(set(av)),
    )


def caminho_em(caminho: str, f: float, f_comut: float) -> str:
    """Caminho efetivo do filtro comutado numa frequência («auto» resolve-se para «filtros» ou «bypass»)."""
    if caminho != "auto":
        return caminho
    return "filtros" if f <= f_comut + 1e-9 else "bypass"


def banda_ruido_ghz(
    caminho: str, bp_lo: float, bp_hi: float, bw_bypass: float, f: float | None = None, f_comut: float = 6.0
) -> float:
    """Banda de ruído RX. No caminho «auto» depende da frequência; sem f dá-se o pior caso (bypass)."""
    if caminho == "auto":
        caminho = "bypass" if f is None else caminho_em(caminho, f, f_comut)
    return bw_bypass if caminho == "bypass" else max(bp_hi - bp_lo, 1e-6)


def ktb_dbm(b_ghz: float) -> float:
    return KT0_DBM_HZ + 10 * math.log10(b_ghz * 1e9)


def tem(linhas: list[dict], *blocos: str) -> bool:
    return any(r["Bloco"] in blocos for r in linhas)


def n_atenuadores(linhas: list[dict]) -> int:
    return sum(1 for r in linhas if r["Bloco"] == "HMC425A")
