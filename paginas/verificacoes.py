"""Página «Verificações»: lista de critérios do projeto, com o valor calculado e o limite."""


import pandas as pd
import streamlit as st

from sirfa import analise as an, cadeia as cd, ligacao as lg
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
for iso in r_tx.isoladas(rl_ant=g.rl_ant_tx):
    for j, f in enumerate(fs):
        dmn, dmx = (float(v) for v in det_gama(g, f))
        lo, hi = float(iso["P"]["min"][j]), float(iso["P"]["max"][j])
        add("TX", f"{iso['nome']}: dentro da gama do AD8318", f, f"{lo:+.1f} a {hi:+.1f} dBm",
            f"{dmn:+g} a {dmx:+g} dBm", OK if dmn <= lo and hi <= dmx else FALHA,
            f"pressuposto: antena (por escolher) com return loss {g.rl_ant_tx:g} dB; mín. sem cancelamento de fase")
        d = float(iso["refletida"]["typ"][j] - iso["fuga"]["max"][j])
        add("TX", f"{iso['nome']}: refletida acima da fuga direta", f, f"{d:+.1f} dB", "≥ 0 dB",
            OK if d >= 0 else AV, "refletida típica − fuga máx. (diretividade mín. 20 dB); abaixo de 0 a leitura "
            "é dominada pela fuga e não pela antena")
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
        f"B = {an.banda_ruido(g, f):g} GHz, NF {fraco['nf']['typ']:.2f} dB")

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

df = pd.DataFrame(linhas)
n_fl, n_a = (df["Estado"] == FALHA).sum(), (df["Estado"] == AV).sum()
c = st.columns(3)
c[0].metric("Cumpre", int((df["Estado"] == OK).sum()))
c[1].metric("Atenção", int(n_a))
c[2].metric("Não cumpre", int(n_fl))
for grp in ("TX", "RX", "Ligação"):
    st.markdown(f"**{grp}**")
    st.dataframe(df[df["Grupo"] == grp].drop(columns="Grupo"), width="stretch", hide_index=True)
st.caption("SNR: «atenção» quando o típico cumpre e o pior caso não. Pior caso de SNR = NF máx. com ganhos mín.")

avisos = sorted(set(r_tx.avisos + estado.analisar(rx, fs, cd.Estado(caminho=g.caminho_rx, f_comut=g.f_comut,
                                                                     erro_att_tipico=False)).avisos))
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
