"""Página «Verificações»: lista de critérios do projeto, com o valor calculado e o limite."""


import pandas as pd
import streamlit as st

from sirfa import analise as an, cadeia as cd, componentes as cp, ligacao as lg
from sirfa.parametros import det_gama
from ui import estado, relatorio

g = estado.globais()
tx, rx = estado.cadeias(g)
fs = [g.f1, g.f2]
r_tx = estado.tx_ponto(g)
A = estado.agc_rx(g)
gamas = estado.gamas(g)

st.title("Verificações")
st.caption(f"TX: **{g.tx_preset}** no ponto de operação (ADF {g.nivel_adf:+g} dBm, ATT {g.att_tx:g} dB, filtro "
           f"{g.caminho_tx}). RX: **{g.rx_preset}** com o AGC (alvo e regras da barra lateral), filtro {g.caminho_rx}. "
           "Os limites usam o pior caso (bandas mín./máx. dos datasheets).")

OK, AV, FALHA = "✅ cumpre", "⚠ atenção", "❌ não cumpre"
linhas = []


def add(grupo, nome, f, valor, limite, estado_, nota=""):
    linhas.append({"Grupo": grupo, "Verificação": nome, "Freq. (GHz)": f if isinstance(f, str) else f"{f:g}",
                   "Valor": valor, "Limite": limite, "Estado": estado_, "Nota": nota})


# ---------------------------------------------------------------- TX
nv = r_tx.niveis()
for i, a in enumerate(r_tx.andares):
    if a.tipo != "amp" or a.OP1 is None:
        continue
    for j, f in enumerate(fs):
        p = float(nv["max"][i + 1][j])
        m = float(a.OP1["min"][j]) - p
        add("TX", f"{a.nome}: saída máx. abaixo do OP1dB mín.", f, f"{p:+.1f} dBm", f"{a.OP1['min'][j]:+.1f} dBm",
            OK if m >= 0 else FALHA, f"margem {m:+.1f} dB")
        if a.psat is not None:
            ms = float(a.psat[j]) - p
            add("TX", f"{a.nome}: saída máx. abaixo do PSAT", f, f"{p:+.1f} dBm", f"{a.psat[j]:+.1f} dBm",
                OK if ms >= 0 else FALHA, f"margem {ms:+.1f} dB")
for lat in r_tx.laterais():
    for j, f in enumerate(fs):
        dmn, dmx = (float(v) for v in det_gama(g, f))
        lo, hi = float(lat["P"]["min"][j]), float(lat["P"]["max"][j])
        ok = dmn <= lo and hi <= dmx
        add("TX", f"{lat['nome']}: dentro da gama do AD8318", f, f"{lo:+.1f} a {hi:+.1f} dBm",
            f"{dmn:+g} a {dmx:+g} dBm", OK if ok else FALHA)
if not r_tx.laterais():
    add("TX", "Detetor TX (porta acoplada)", "—", "—", "—", AV, "a cadeia TX não tem acoplador com saída lateral")
if r_tx.fonte is not None:
    plano = an.tx_plano_garantido(estado.grelha_tx(g.caminho_tx, g))
    add("TX", "Nível máx. que o AGC TX mantém plano de 4 a 8 GHz (típ. / pior caso; informativo)", "4–8",
        f"{plano['typ'][0]:+.1f} / {plano['min'][0]:+.1f} dBm", "—", "—",
        f"limitado em {plano['typ'][1]:g} GHz (típ.) e {plano['min'][1]:g} GHz (pior caso); um alvo acima do "
        "pior caso pode não ser atingido por todas as placas")
if cd.tem(tx, "Filtro comutado") and g.caminho_tx == "filtros":
    H = an.harmonicas_tx(g)
    for n_h in (2, 3):
        h = H[n_h]
        add("TX", f"{n_h}.ª harmónica: rejeição do {cp.LPF_FILTRO_COMUTADO} ≥ {an.REJ_HARM_MIN:g} dB", H["banda"],
            f"mín. {h['rej_min']:.1f} dB (em {h['f_pior']:g} GHz → {n_h}f = {n_h * h['f_pior']:g} GHz)",
            f"≥ {an.REJ_HARM_MIN:g} dB", OK if h["f_ate"] is None else AV,
            "" if h["f_ate"] is None else
            f"abaixo de {an.REJ_HARM_MIN:g} dB para f < {h['f_ate']:.2f} GHz; o detetor soma a harmónica ao sinal. "
            "Típico de um filtro (o do RX volta a aplicá-la); corte ±5 % entre unidades")
up_tx, dn_tx = r_tx.mismatch
add("TX", "Incerteza de desadaptação acumulada (informativo)", " / ".join(f"{f:g}" for f in fs),
    " / ".join(f"+{u:.2f}/{d:.2f} dB" for u, d in zip(up_tx, dn_tx)), "—", "—",
    "não está incluída nos limites; só pares de blocos com return loss conhecido")
pa = nv["typ"][-1]
add("TX", "Potência típica na antena TX (informativo)", " / ".join(f"{f:g}" for f in fs),
    " / ".join(f"{v:+.1f} dBm" for v in pa), "—", "—")

# ---------------------------------------------------------------- RX
for j, f in enumerate(fs):
    pmin, pmax = gamas[j]
    jan = A["janelas"][j]
    R = A["res"][j]
    dmn, dmx = A["dets"][j]
    if jan:
        txt = "; ".join(f"{a:+.1f} a {b:+.1f}" for a, b in jan)
        add("RX", "Existe alvo no detetor que o AGC cumpre para todo o Pin", f, txt + " dBm", "janela não vazia", OK)
    else:
        d = A["diag"][j] or {}
        nota = []
        if d.get("compressão"):
            nota.append(f"compressão para Pin ≥ {min(d['compressão']):+g} dBm ({d.get('andar')})")
        if d.get("fraco"):
            nota.append(f"sinal fraco abaixo da gama até {max(d['fraco']):+g} dBm")
        if d.get("forte"):
            nota.append(f"sinal forte acima da gama a partir de {min(d['forte']):+g} dBm")
        add("RX", "Existe alvo no detetor que o AGC cumpre para todo o Pin", f, "sem janela", "janela não vazia",
            FALHA, "; ".join(nota))
    n_ok = sum(r["estado"].startswith("OK") for r in R)
    add("RX", f"Pontos de Pin resolvidos pelo AGC (alvo {A['alvos'][j]:+.1f} dBm)", f, f"{n_ok} de {len(R)}",
        "todos", OK if n_ok == len(R) else FALHA, f"Pin {pmin:+.1f} a {pmax:+.1f} dBm")
    mg = min(r["margem"] for r in R)
    add("RX", "Margem até ao P1dB (pior caso, todo o Pin)", f, f"{mg:+.1f} dB", f"≥ {g.margem_p1db:g} dB",
        OK if mg >= g.margem_p1db else FALHA, min(R, key=lambda r: r["margem"])["critico"])
    fraco = R[0]
    add("RX", "Sinal fraco dentro da gama do detetor (mín.)", f, f"{fraco['det']['min']:+.1f} dBm",
        f"≥ {dmn:+g} dBm", OK if fraco["det"]["min"] >= dmn else FALHA, f"Pin {fraco['pin']:+.1f} dBm")
    forte = R[-1]
    add("RX", "Sinal forte dentro da gama do detetor (máx.)", f, f"{forte['det']['max']:+.1f} dBm",
        f"≤ {dmx:+g} dBm", OK if forte["det"]["max"] <= dmx else FALHA, f"Pin {forte['pin']:+.1f} dBm")
    st_t, st_p = fraco["snr"]["typ"], fraco["snr"]["pior"]
    add("RX", "SNR do sinal fraco (típ. / pior)", f, f"{st_t:.1f} / {st_p:.1f} dB", f"≥ {g.snr_min:g} dB",
        OK if st_p >= g.snr_min else (AV if st_t >= g.snr_min else FALHA),
        f"B = {A['b_ghz']:g} GHz, NF {fraco['nf']['typ']:.2f} dB")

r_rx0 = estado.analisar(rx, fs, cd.Estado(caminho=g.caminho_rx, erro_att_tipico=False))
up_rx, dn_rx = r_rx0.mismatch
add("RX", "Incerteza de desadaptação acumulada (informativo)", " / ".join(f"{f:g}" for f in fs),
    " / ".join(f"+{u:.2f}/{d:.2f} dB" for u, d in zip(up_rx, dn_rx)), "—", "—",
    "não está incluída nos limites: uma verificação que cumpre ou falha por menos do que isto não é conclusiva")

# ---------------------------------------------------------------- RX em toda a banda
V = estado.varrimento_rx(g)
fb = f"{V['f'][0]:g}–{V['f'][-1]:g}"
n_f = sum(k == nn for k, nn in zip(V["n_ok"], V["n"]))
mau = [x for x, k, nn in zip(V["f"], V["n_ok"], V["n"]) if k < nn]
add("RX", f"Banda inteira (passo 0,1 GHz): AGC resolve todo o Pin com o alvo {V['alvo']:+.1f} dBm", fb,
    f"{n_f} de {len(V['f'])} frequências", "todas", OK if not mau else FALHA,
    ("falha em " + ", ".join(f"{x:g}" for x in mau[:8]) + (" …" if len(mau) > 8 else "") + " GHz") if mau else "")
im = int(min(range(len(V["f"])), key=lambda i: V["margem"][i]))
add("RX", "Banda inteira: margem mín. até ao P1dB (pior caso)", fb, f"{V['margem'][im]:+.1f} dB",
    f"≥ {g.margem_p1db:g} dB", OK if V["margem"][im] >= g.margem_p1db else FALHA,
    f"{V['f'][im]:g} GHz — {V['critico'][im]}")
i_s = int(min(range(len(V["f"])), key=lambda i: V["snr_pior"][i]))
st_t, st_p = min(V["snr_typ"]), V["snr_pior"][i_s]
add("RX", "Banda inteira: SNR mín. do sinal fraco (típ. / pior)", fb, f"{st_t:.1f} / {st_p:.1f} dB",
    f"≥ {g.snr_min:g} dB", OK if st_p >= g.snr_min else (AV if st_t >= g.snr_min else FALHA), f"{V['f'][i_s]:g} GHz")
fr = [(x, d - lim_) for x, d, lim_ in zip(V["f"], V["det_fraco"], V["det_min"])]
x_fr, m_fr = min(fr, key=lambda t: t[1])
add("RX", "Banda inteira: sinal fraco dentro da gama do detetor (pior caso)", fb, f"margem {m_fr:+.1f} dB ao mínimo",
    "≥ 0 dB", OK if m_fr >= 0 else FALHA,
    f"mais apertado em {x_fr:g} GHz" + ("" if m_fr >= 0 else "; falha em "
                                         + ", ".join(f"{x:g}" for x, m in fr if m < 0)[:60] + " GHz"))
ft = [(x, lim_ - d) for x, d, lim_ in zip(V["f"], V["det_forte"], V["det_max"])]
x_ft, m_ft = min(ft, key=lambda t: t[1])
add("RX", "Banda inteira: sinal forte dentro da gama do detetor (pior caso)", fb, f"margem {m_ft:+.1f} dB ao máximo",
    "≥ 0 dB", OK if m_ft >= 0 else FALHA, f"mais apertado em {x_ft:g} GHz")
add("RX", "Banda inteira: janela de alvos comum", fb,
    "; ".join(f"{a:+.1f} a {b:+.1f}" for a, b in V["comum"]) + " dBm" if V["comum"] else "nenhuma",
    "janela não vazia", OK if V["comum"] else AV,
    "" if V["comum"] else "pode haver alvo que sirva, mas sem margem de tolerância em toda a banda")

# ---------------------------------------------------------------- ligação
if g.sinal_modo == "radar":
    d = max(g.dist_mm - g.dist_tol_mm, 1.0)
    for f in fs:
        ff = float(lg.campo_distante_m(g.d_ant_mm / 1000, f)) * 1000
        add("Ligação", "Distância mínima em campo distante", f, f"{d:g} mm", f"≥ {ff:.1f} mm",
            OK if d >= ff else FALHA, "R ≥ máx(2D²/λ, λ)")
else:
    add("Ligação", "Campo distante", "—", "—", "—", "—", "Pin definido diretamente (modo «gama»)")
    for f, (lo, hi) in zip(fs, an.gama_pin_radar(g, r_tx)):
        cobre = g.pin_min <= lo and hi <= g.pin_max
        add("Ligação", "A gama de Pin definida cobre a da equação do radar", f, f"{lo:+.1f} a {hi:+.1f} dBm",
            f"{g.pin_min:+g} a {g.pin_max:+g} dBm", OK if cobre else AV,
            "" if cobre else "a equação do radar (antenas, RCS, distância e TX da barra lateral) dá sinais fora "
                             "da gama usada nas verificações RX; rever a gama ou o ponto de operação TX")
for c_ in an.contraste(g, r_tx, r_rx0.nf_tot["typ"]):
    if c_["iso"] is None:
        add("Ligação", "Mergulho da ressonância visível no detetor", c_["f"], "por calcular",
            f"≥ {g.contraste_min:g} dB", AV,
            f"isolamento TX→RX por medir (0 na barra lateral); para não perder mergulho são precisos "
            f"≥ {c_['iso_necessario']:.0f} dB")
    else:
        ok_m, ok_c = c_["visivel"] >= g.contraste_min, c_["coerente"][0] >= g.contraste_min
        add("Ligação", "Mergulho da ressonância visível no detetor", c_["f"],
            f"{c_['visivel']:.1f} dB (com fase: {c_['coerente'][0]:+.1f} a {c_['coerente'][1]:+.1f})",
            f"≥ {g.contraste_min:g} dB", OK if ok_m and ok_c else (AV if ok_m else FALHA),
            f"de {c_['prof']:g} dB na RCS, isolamento {c_['iso']:g} dB (não perder: ≥ {c_['iso_necessario']:.0f} dB); "
            "«atenção» = cumpre em média mas não com as fases em oposição")

df = pd.DataFrame(linhas)
n_fl, n_a = (df["Estado"] == FALHA).sum(), (df["Estado"] == AV).sum()
c = st.columns(3)
c[0].metric("Cumpre", int((df["Estado"] == OK).sum()))
c[1].metric("Atenção", int(n_a))
c[2].metric("Não cumpre", int(n_fl))
for grp in ("TX", "RX", "Ligação"):
    st.markdown(f"**{grp}**")
    st.dataframe(df[df["Grupo"] == grp].drop(columns="Grupo"), width="stretch", hide_index=True)
st.caption("SNR: «atenção» quando o típico cumpre e o pior caso não. Pior caso de SNR = NF máx. com ganhos mín. "
           "Mergulho visível: valores típicos à distância nominal, RCS máx./mín. e isolamento da barra lateral "
           "(detalhe e hipóteses na página «Ligação pelo ar»).")

avisos = sorted(set(r_tx.avisos + r_rx0.avisos))
if avisos:
    st.markdown("**Avisos sobre os dados**")
    for a in avisos:
        st.caption("⚠ " + a)

# ---------------------------------------------------------------- exportação
st.markdown("**Exportar para o relatório**")
st.caption("Configuração (com a origem de cada parâmetro), andares e balanço TX, andares RX, verificações, AGC RX "
           "por Pin nas duas frequências e AGC RX na banda. Os gráficos descarregam-se em PNG no ícone da câmara "
           "de cada gráfico; o diagrama de blocos em SVG na sua página.")
tabs = relatorio.tabelas(df)
c = st.columns(2)
c[0].download_button("Excel (todas as tabelas)", relatorio.excel(tabs), "sirfa_relatorio.xlsx",
                     "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch")
c[1].download_button("LaTeX (tabelas booktabs, .zip)", relatorio.latex_zip(tabs), "sirfa_tabelas_latex.zip",
                     "application/zip", width="stretch")
