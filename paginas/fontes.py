"""Página «Fontes e fórmulas»: de onde vem cada número, fórmulas usadas e pressupostos."""

import pandas as pd
import streamlit as st

from sirfa import cadeia as cd, componentes as cp
from sirfa.parametros import META, para_dict
from ui import estado

g = estado.globais()
st.title("Fontes e fórmulas")

t1, t2, t3, t4 = st.tabs(["Fórmulas", "Componentes", "Parâmetros globais", "Pressupostos"])

with t1:
    st.markdown("Todas as contas são feitas em grandezas lineares; os dB só servem para apresentar. "
                "Bandas: **típ.** = valores típicos; **mín./máx.** = limites das especificações dos datasheets "
                "(onde só há típico, a banda colapsa no típico).")
    st.markdown("**Ganho da cadeia** (andares adaptados a 50 Ω)")
    st.latex(r"G_{tot} = \prod_i G_i \qquad G_{tot}\,[\mathrm{dB}] = \sum_i G_i\,[\mathrm{dB}]")
    st.markdown("**Figura de ruído** — passivo à temperatura de referência e fórmula de Friis")
    st.latex(r"F_{passivo} = L = 1/G \qquad (T = T_0 = 290\ \mathrm{K})")
    st.latex(r"F_{tot} = F_1 + \frac{F_2-1}{G_1} + \frac{F_3-1}{G_1G_2} + \cdots + "
             r"\frac{F_n-1}{G_1G_2\cdots G_{n-1}}")
    st.markdown("Banda da NF: *melhor* = ganhos máx. e NF mín.; *pior* = ganhos mín. e NF máx.")
    st.markdown("**Ruído e SNR**")
    st.latex(rf"N_{{ent}} = k\,T_0\,B \;\Rightarrow\; N_{{ent}}\,[\mathrm{{dBm}}] = "
             rf"{cd.KT0_DBM_HZ:.2f} + 10\log_{{10}}B\,[\mathrm{{Hz}}]")
    st.latex(r"N_{det} = k\,T_0\,B\,F_{tot}\,G_{tot} \qquad SNR = P_{in} - (kT_0B)_{\mathrm{dBm}} - NF_{tot}")
    st.markdown("**Compressão**")
    st.latex(r"IP_{1dB} = OP_{1dB} - G + 1\ \mathrm{dB}")
    st.latex(r"\frac{1}{IP_{1dB,tot}} = \sum_i \frac{G_1 G_2\cdots G_{i-1}}{IP_{1dB,i}}"
             r"\quad\text{(referido à entrada, em mW)}")
    st.markdown("Margem por andar (pior caso): amplificador → OP1dB mín. − (Pin + ganho acumulado máx. até à "
                "sua saída); passivo com P1dB especificado → IP1dB mín. − (Pin + ganho acumulado máx. até à "
                "sua entrada). Banda do IP1dB da cascata: *pior* = ganhos máx. antes do andar e IP1dB mín.")
    st.markdown("**Desadaptação** (pares de andares adjacentes com return loss conhecido, fases desconhecidas)")
    st.latex(r"|\Gamma| = 10^{-RL/20} \qquad \Delta G = 20\log_{10}\!\left(1 \pm |\Gamma_a|\,|\Gamma_b|\right)")
    st.markdown("**Ligação pelo ar** (equação do radar, bi-estática)")
    st.latex(r"\frac{P_r}{P_t} = \frac{G_t G_r \lambda^2 \sigma}{(4\pi)^3 R^4} \qquad \lambda = c/f")
    st.latex(r"R_{campo\ distante} \geq \max\!\left(\frac{2D^2}{\lambda},\ \lambda\right)")
    st.markdown("Acoplamento direto entre antenas (quando há isolamento indicado) somado em potência: "
                "P = 10·log₁₀(10^(P_tag/10) + 10^((P_t − Iso)/10)).")
    st.markdown("**Fonte TX (ADF4372)**")
    st.latex(r"P_{balun,in} = P_{n\acute{\imath}vel} + \left(C(f) - C(4\ \mathrm{GHz}) + 1\right) + "
             r"10\log_{10}2 \pm 1\ \mathrm{dB}")
    st.markdown("C(f) = curva da Fig. 13 digitalizada; +10·log₁₀2 = 3,01 dB pela soma das duas saídas "
                "diferenciais no balun.")
    st.markdown("**AGC**")
    st.markdown(
        "- *RX*: para cada Pin, entre todas as combinações (estado comum dos atenuadores × LNA a amplificar/"
        "bypass), cumpre a que põe o detetor a ±tolerância do alvo (típico) com margem até ao P1dB ≥ margem "
        "pedida (pior caso). Regra «prioridade»: LNA a amplificar sempre que possível, depois menor atenuação; "
        "regra «nf»: menor NF, depois menor atenuação. A *janela* é o conjunto de alvos para os quais isto "
        "acontece em todo o Pin.\n"
        "- *TX*: para cada frequência, nível do ADF4372 × estado do atenuador; erro ≤ 0,3 dB conta como no "
        "alvo; entre esses prefere −1 dBm e a menor atenuação. *Malha fechada*: cada caso escolhe com a sua "
        "resposta; *tabela*: códigos do típico aplicados a todos os casos.")

with t2:
    st.markdown("Origem dos valores de cada bloco da biblioteca. As curvas digitalizadas estão em "
                "`sirfa/dados/curvas_tx.csv` (4–8 GHz, passo de 10 MHz) e `hmc425a_erro.csv`.")
    st.dataframe(pd.DataFrame([{"Bloco": k, "Descrição": p.nome, "Tipo": p.tipo, "Fonte dos valores": p.fonte}
                               for k, p in cp.PECAS.items()]), width="stretch", hide_index=True,
                 column_config={"Fonte dos valores": st.column_config.TextColumn(width="large")})

with t3:
    d = para_dict(g)
    rows = []
    for k, (nome, un, fonte) in META.items():
        v = d.get(k)
        rows.append({"Parâmetro": nome, "Valor atual": f"{v:g}" if isinstance(v, (int, float)) else str(v),
                     "Unidade": un, "Origem": fonte})
    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True,
                 column_config={"Origem": st.column_config.TextColumn(width="large")})

with t4:
    st.markdown("""
- **HMC425A no RX/AGC com atenuação nominal.** O erro típico digitalizado entra só na cadeia TX; no RX usa-se
  o estado nominal (o erro fragmentava as janelas do AGC). A banda mín./máx. (±(0,5 + 5 % do estado)) mantém-se.
- **Os atenuadores de uma cadeia RX têm todos o mesmo código** (um só controlo).
- **Gama do AD8318 entre f1 e f2** interpolada linearmente entre os valores das duas frequências [assunção].
- **PMA3-14LN+** entre 2, 4, 8 e 10 GHz: interpolação linear da tabela [assunção]; sem P1dB mínimo
  especificado → a banda do P1dB colapsa no típico.
- **ADRF5019:** 0,8 dB (típico da tabela 1) usado como pior caso.
- **PDR06390:** típico 6 dB (indicado); a segunda saída (RX_OUT) é monitorização e não entra nas contas.
- **Detetor TX** na porta acoplada do FPC06152; não há switch RX/TX nem fuga por esse caminho.
- **Bias-tees e proteções** com a perda escrita na tabela (0 dB enquanto a peça não está escolhida).
- **Ruído:** banda B = banda do filtro RX (ou a de bypass); temperatura de referência T₀ = 290 K.
- **Acoplamento direto entre antenas:** com o isolamento a 0 não é considerado, e as verificações marcam o
  mergulho visível como «por calcular». Quando é dado, soma-se em potência (valor médio) e mostram-se também
  os extremos com fase (em fase / em oposição), porque as duas ondas têm a mesma frequência e interferem.
- **Desadaptação:** calculada, mas não incluída nos limites de pior caso (aparece nas verificações como
  incerteza). Perdas das pistas e conectores não estão modeladas.
- **Filtros:** nas cadeias só entra a perda na banda de passagem. A rejeição do LFCW-8400+ nas harmónicas
  (tabela típica até 16 GHz) é usada só na verificação das harmónicas do TX; o nível das harmónicas do
  ADF4372 e a rejeição do HFCN-3800+ não estão modelados.
- **Equação do radar** só válida em campo distante; abaixo de máx(2D²/λ, λ) os valores são indicativos.
""")
