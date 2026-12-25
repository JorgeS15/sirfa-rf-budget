"""Página «Fontes e fórmulas»: de onde vem cada número, fórmulas usadas e pressupostos."""

import pandas as pd
import streamlit as st

from sirfa import cadeia as cd, componentes as cp
from sirfa.idioma import T
from sirfa.parametros import meta, para_dict, valor_texto
from ui import estado

_TIPOS_EN = {"fonte": "source", "pas": "passive", "grupo": "group", "generico": "generic"}

g = estado.globais()
st.title(T("Sources and formulas", "Fontes e fórmulas"))

t1, t2, t3, t4 = st.tabs(
    [
        T("Formulas", "Fórmulas"),
        T("Components", "Componentes"),
        T("Global parameters", "Parâmetros globais"),
        T("Assumptions", "Pressupostos"),
    ]
)

with t1:
    st.markdown(
        T(
            "All calculations are done in linear quantities; dB is only for display. Bands: **typ.** = "
            "typical values; **min./max.** = limits of the datasheet specifications (where only the typical "
            "is given, the band collapses to the typical).",
            "Todas as contas são feitas em grandezas lineares; os dB só servem para apresentar. Bandas: "
            "**típ.** = valores típicos; **mín./máx.** = limites das especificações dos datasheets (onde só "
            "há típico, a banda colapsa no típico).",
        )
    )
    st.markdown(T("**Chain gain** (stages matched to 50 Ω)", "**Ganho da cadeia** (andares adaptados a 50 Ω)"))
    st.latex(r"G_{tot} = \prod_i G_i \qquad G_{tot}\,[\mathrm{dB}] = \sum_i G_i\,[\mathrm{dB}]")
    st.markdown(
        T(
            "**Noise figure** — passive at the reference temperature and Friis formula",
            "**Figura de ruído** — passivo à temperatura de referência e fórmula de Friis",
        )
    )
    st.latex(
        T(
            r"F_{passive} = L = 1/G \qquad (T = T_0 = 290\ \mathrm{K})",
            r"F_{passivo} = L = 1/G \qquad (T = T_0 = 290\ \mathrm{K})",
        )
    )
    st.latex(
        r"F_{tot} = F_1 + \frac{F_2-1}{G_1} + \frac{F_3-1}{G_1G_2} + \cdots + "
        r"\frac{F_n-1}{G_1G_2\cdots G_{n-1}}"
    )
    st.markdown(
        T(
            "NF band: *best* = max. gains and min. NF; *worst* = min. gains and max. NF.",
            "Banda da NF: *melhor* = ganhos máx. e NF mín.; *pior* = ganhos mín. e NF máx.",
        )
    )
    st.markdown(T("**Noise and SNR**", "**Ruído e SNR**"))
    st.latex(
        T(
            rf"N_{{in}} = k\,T_0\,B \;\Rightarrow\; N_{{in}}\,[\mathrm{{dBm}}] = {cd.KT0_DBM_HZ:.2f} + 10\log_{{"
            rf"10}}B\,[\mathrm{{Hz}}]",
            rf"N_{{ent}} = k\,T_0\,B \;\Rightarrow\; N_{{ent}}\,[\mathrm{{dBm}}] = {cd.KT0_DBM_HZ:.2f} + 10\log_"
            rf"{{10}}B\,[\mathrm{{Hz}}]",
        )
    )
    st.latex(r"N_{det} = k\,T_0\,B\,F_{tot}\,G_{tot} \qquad SNR = P_{in} - (kT_0B)_{\mathrm{dBm}} - NF_{tot}")
    st.markdown(T("**Compression**", "**Compressão**"))
    st.latex(r"IP_{1dB} = OP_{1dB} - G + 1\ \mathrm{dB}")
    st.latex(
        T(
            r"\frac{1}{IP_{1dB,tot}} = \sum_i \frac{G_1 G_2\cdots "
            r"G_{i-1}}{IP_{1dB,i}}\quad\text{(input-referred, in mW)}",
            r"\frac{1}{IP_{1dB,tot}} = \sum_i \frac{G_1 G_2\cdots G_{i-1}}{IP_{1dB,i}}\quad\text{(referido à "
            r"entrada, em mW)}",
        )
    )
    st.markdown(
        T(
            "Margin per stage (worst case): amplifier → min. OP1dB − (Pin + max. cumulative gain up to its "
            "output); passive with a specified P1dB → min. IP1dB − (Pin + max. cumulative gain up to its "
            "input). Band of the cascade IP1dB: *worst* = max. gains before the stage and min. IP1dB.",
            "Margem por andar (pior caso): amplificador → OP1dB mín. − (Pin + ganho acumulado máx. até à "
            "sua saída); passivo com P1dB especificado → IP1dB mín. − (Pin + ganho acumulado máx. até à sua "
            "entrada). Banda do IP1dB da cascata: *pior* = ganhos máx. antes do andar e IP1dB mín.",
        )
    )
    st.markdown(
        T(
            "**Mismatch** (pairs of adjacent stages with known return loss, unknown phases)",
            "**Desadaptação** (pares de andares adjacentes com return loss conhecido, fases desconhecidas)",
        )
    )
    st.latex(r"|\Gamma| = 10^{-RL/20} \qquad \Delta G = 20\log_{10}\!\left(1 \pm |\Gamma_a|\,|\Gamma_b|\right)")
    st.markdown(
        T("**Over-the-air link** (bistatic radar equation)", "**Ligação pelo ar** (equação do radar, bi-estática)")
    )
    st.latex(r"\frac{P_r}{P_t} = \frac{G_t G_r \lambda^2 \sigma}{(4\pi)^3 R^4} \qquad \lambda = c/f")
    st.latex(
        T(
            r"R_{far\ field} \geq \max\!\left(\frac{2D^2}{\lambda},\ \lambda\right)",
            r"R_{campo\ distante} \geq \max\!\left(\frac{2D^2}{\lambda},\ \lambda\right)",
        )
    )
    st.markdown(
        T(
            "Direct coupling between antennas (when an isolation is given) added in power: P = "
            "10·log₁₀(10^(P_tag/10) + 10^((P_t − Iso)/10)).",
            "Acoplamento direto entre antenas (quando há isolamento indicado) somado em potência: P = "
            "10·log₁₀(10^(P_tag/10) + 10^((P_t − Iso)/10)).",
        )
    )
    st.markdown(T("**TX source (ADF4371)**", "**Fonte TX (ADF4371)**"))
    st.latex(
        T(
            r"P_{balun,in} = P_{level} + \left(C(f) - C(4\ \mathrm{GHz}) + 1\right) + 10\log_{10}2 \pm 1\ "
            r"\mathrm{dB}",
            r"P_{balun,in} = P_{n\acute{\imath}vel} + \left(C(f) - C(4\ \mathrm{GHz}) + 1\right) + 10\log_{10}2 "
            r"\pm 1\ \mathrm{dB}",
        )
    )
    st.markdown(
        T(
            "C(f) = digitised curve of Fig. 13; +10·log₁₀2 = 3.01 dB from adding the two differential "
            "outputs in the balun.",
            "C(f) = curva da Fig. 13 digitalizada; +10·log₁₀2 = 3,01 dB pela soma das duas saídas "
            "diferenciais no balun.",
        )
    )
    st.markdown("**AGC**")
    st.markdown(
        T(
            "- *RX*: for each Pin, among all combinations (common attenuator state × LNA amplifying/bypass), the "
            "one that passes puts the detector within ±tolerance of the target (typical) with a margin to P1dB ≥ "
            "the requested margin (worst case). “Priority” rule: LNA amplifying whenever possible, then least "
            "attenuation; “NF” rule: lowest NF, then least attenuation. The *window* is the set of targets for "
            "which this holds for every Pin.\n- *TX*: for each frequency, ADF4371 level × attenuator state; an "
            "error ≤ 0.3 dB counts as on target; among those it prefers −1 dBm and the least attenuation. *Closed "
            "loop*: each case corrects until the TX detector reading reaches the target + typical coupling "
            "(calibration), so the output inherits the coupling error (20–22 dB); the accuracy of the AD8318 is not "
            "included. *Table*: codes of the typical case applied to all cases. The min./max. band drawn is the "
            "point-by-point envelope of the three cases.",
            "- *RX*: para cada Pin, entre todas as combinações (estado comum dos atenuadores × LNA a "
            "amplificar/bypass), cumpre a que põe o detetor a ±tolerância do alvo (típico) com margem até ao P1dB ≥ "
            "margem pedida (pior caso). Regra «prioridade»: LNA a amplificar sempre que possível, depois menor "
            "atenuação; regra «nf»: menor NF, depois menor atenuação. A *janela* é o conjunto de alvos para os "
            "quais isto acontece em todo o Pin.\n- *TX*: para cada frequência, nível do ADF4371 × estado do "
            "atenuador; erro ≤ 0,3 dB conta como no alvo; entre esses prefere −1 dBm e a menor atenuação. *Malha "
            "fechada*: cada caso corrige até a leitura do detetor TX chegar ao alvo + acoplamento típico "
            "(calibração), por isso a saída herda o erro do acoplamento (20–22 dB); a exatidão do AD8318 não está "
            "incluída. *Tabela*: códigos do típico aplicados a todos os casos. A banda mín./máx. desenhada é a "
            "envolvente ponto a ponto dos três casos.",
        )
    )

with t2:
    st.markdown(
        T(
            "Origin of the values of each block in the library. The digitised curves are in "
            "`sirfa/dados/curvas_tx.csv` (4–8 GHz, 10 MHz step) and `hmc425a_erro.csv`.",
            "Origem dos valores de cada bloco da biblioteca. As curvas digitalizadas estão em "
            "`sirfa/dados/curvas_tx.csv` (4–8 GHz, passo de 10 MHz) e `hmc425a_erro.csv`.",
        )
    )
    st.dataframe(
        pd.DataFrame(
            [
                {
                    T("Block", "Bloco"): cp.nome_bloco(k),
                    T("Description", "Descrição"): p.nome,
                    T("Type", "Tipo"): T(_TIPOS_EN.get(p.tipo, p.tipo), p.tipo),
                    T("Source of the values", "Fonte dos valores"): p.fonte,
                }
                for k, p in cp.PECAS.items()
            ]
        ),
        width="stretch",
        hide_index=True,
        column_config={T("Source of the values", "Fonte dos valores"): st.column_config.TextColumn(width="large")},
    )

with t3:
    d = para_dict(g)
    rows = []
    for k, (nome, un, fonte) in meta().items():
        v = d.get(k)
        rows.append(
            {
                T("Parameter", "Parâmetro"): nome,
                T("Current value", "Valor atual"): f"{v:g}"
                if isinstance(v, (int, float))
                else str(valor_texto(k, v)),
                T("Unit", "Unidade"): un,
                T("Origin", "Origem"): fonte,
            }
        )
    st.dataframe(
        pd.DataFrame(rows),
        width="stretch",
        hide_index=True,
        column_config={T("Origin", "Origem"): st.column_config.TextColumn(width="large")},
    )

with t4:
    st.markdown(
        T(
            """
- **HMC425A in RX/AGC with nominal attenuation.** The digitised typical error is used only in the TX chain; RX uses
  the nominal state (the error fragmented the AGC windows). The min./max. band (±(0.5 + 5 % of the state)) is kept.
- **All attenuators of an RX chain have the same code** (a single control).
- **AD8318 range between f1 and f2** interpolated linearly between the values at the two frequencies [assumption].
- **PMA3-14LN+** between 2, 4, 8 and 10 GHz: linear interpolation of the table [assumption]; no minimum P1dB
  specified → the P1dB band collapses to the typical.
- **ADRF5019:** 0.8 dB (typical in table 1) used as the worst case.
- **PDR06390:** typical 6 dB (as given); the second output (RX_OUT) is for monitoring and is not in the calculations.
- **TX detector** at the coupled port of the coupler (FPC06076); there is no RX/TX switch nor leakage through that path.
- **Isolated TX detector** (2nd AD8318) at the isolated port of the FPC06076. It receives two waves: the
  direct leakage from the input (S4P isolation, worst case 40 dB = min. coupling 20 dB + min. directivity 20 dB) and
  the wave reflected by the antenna (antenna return loss in the sidebar: **assumption**, 10 dB by default, because
  the antennas have not been chosen yet), which comes back
  through the ESD and reaches the isolated port with the reverse coupling. Typical = power sum; max. = in-phase sum;
  min. = power sum of the minima (does not include cancellation in phase opposition).
- **ESD protection:** PGB1010402 at both antennas. The datasheet gives only the capacitance (0.04 pF typical), so the loss is
  calculated from it and is about 0.01 dB at 8 GHz [assumption: the same capacitance up to 8 GHz].
- **Series capacitor of the TX antenna** (C122, 100 pF): not modelled, no loss data in the project. The RX antenna has none; the
  line is blocked by the input capacitor of the LNA (C72), which is part of the circuit of the amplifier.
- **PMA3-14LN+ bias** (900 nH inductors): not a separate block; the datasheet values were already measured with
  the L1/L2 inductors of the Fig. 1 circuit (Coilcraft 0402DF-901XJRU). Valid if the board uses the same inductor.
- **Bias-tees and generic protections** with the loss written in the table (0 dB while the part is not chosen).
- **Switched filter, “auto” path:** LFCN-6000D+ up to the switching frequency and bypass above. 6 GHz by default,
  from the datasheets: the LFCN-6000D+ only has a specified loss up to 6 GHz (≤ 1.2 dB; −3 dB at 6.8 GHz) and the LFCW-8000+
  only guarantees rejection from 11 GHz (≥ 20 dB in 11–12 GHz, ≥ 30 dB in 12–15.5 GHz). Without the LFCN-6000D+, the
  2nd harmonic only has guaranteed rejection for f ≥ 5.5 GHz, so the switching must be between 5.5 and 6 GHz;
  at 6 GHz, the 2nd harmonic in bypass falls above 12 GHz (≥ 30 dB). The RX noise bandwidth follows the path at each
  frequency.
- **Schematic of the RF board:** TX amplifier = PMA3-14LN+ (no bias-tees: VDD through RF-OUT); fixed LFCW-8000+ low-pass
  and switched filter LFCN-6000D+ | bypass in both chains.
- **LFCN-6000D+ and LFCW-8000+:** typical from the datasheet tables at +25 °C, interpolated linearly in dB between
  the points [assumption]; datasheet maximum only in the passband (1.2 dB up to 6 GHz; 2.3 dB up to 8 GHz).
- **Noise:** bandwidth B = 0.05–6 GHz in the “filters” path (PMA3-14LN+ up to the LFCN-6000D+ cut-off) and 9 GHz in bypass (LFCW-8000+) [assumption]; reference temperature T₀ = 290 K.
- **Radar equation** only valid in the far field; below max(2D²/λ, λ) the values are indicative.
""",
            """
- **HMC425A no RX/AGC com atenuação nominal.** O erro típico digitalizado entra só na cadeia TX; no RX usa-se
  o estado nominal (o erro fragmentava as janelas do AGC). A banda mín./máx. (±(0,5 + 5 % do estado)) mantém-se.
- **Os atenuadores de uma cadeia RX têm todos o mesmo código** (um só controlo).
- **Gama do AD8318 entre f1 e f2** interpolada linearmente entre os valores das duas frequências [assunção].
- **PMA3-14LN+** entre 2, 4, 8 e 10 GHz: interpolação linear da tabela [assunção]; sem P1dB mínimo
  especificado → a banda do P1dB colapsa no típico.
- **ADRF5019:** 0,8 dB (típico da tabela 1) usado como pior caso.
- **PDR06390:** típico 6 dB (indicado); a segunda saída (RX_OUT) é monitorização e não entra nas contas.
- **Detetor TX** na porta acoplada do acoplador (FPC06076); não há switch RX/TX nem fuga por esse caminho.
- **Detetor TX isolado** (2.º AD8318) na porta isolada do FPC06076. Recebe duas ondas: a fuga
  direta da entrada (isolamento do S4P, pior caso 40 dB = acoplamento mín. 20 dB + diretividade mín. 20 dB) e
  a onda refletida pela antena (return loss da antena na barra lateral: **pressuposto**, 10 dB por omissão, porque
  as antenas ainda não estão escolhidas), que volta
  pela ESD e chega à porta isolada com o acoplamento inverso. Típico = soma de potências; máx. = soma em fase;
  mín. = soma de potências dos mínimos (não inclui o cancelamento em oposição de fase).
- **Proteção ESD:** PGB1010402 nas duas antenas. O datasheet só dá a capacidade (0,04 pF típicos), por isso a perda é
  calculada a partir dela e é cerca de 0,01 dB a 8 GHz [assunção: a mesma capacidade até 8 GHz].
- **Condensador em série da antena TX** (C122, 100 pF): não modelado, sem dados de perda no projeto. A antena RX não tem nenhum;
  a linha é isolada pelo condensador de entrada do LNA (C72), que faz parte do circuito do amplificador.
- **Bias do PMA3-14LN+** (bobinas de 900 nH): não entra como bloco; os valores do datasheet já foram medidos com
  as bobinas L1/L2 do circuito da Fig. 1 (Coilcraft 0402DF-901XJRU). Vale se a placa usar a mesma bobina.
- **Bias-tees e proteções genéricas** com a perda escrita na tabela (0 dB enquanto a peça não está escolhida).
- **Filtro comutado, caminho «auto»:** LFCN-6000D+ até à frequência de comutação e bypass acima. 6 GHz por omissão,
  pelos datasheets: o LFCN-6000D+ só tem perda especificada até 6 GHz (≤ 1,2 dB; −3 dB a 6,8 GHz) e o LFCW-8000+
  só garante rejeição a partir de 11 GHz (≥ 20 dB em 11–12 GHz, ≥ 30 dB em 12–15,5 GHz). Sem o LFCN-6000D+, a
  2.ª harmónica só tem rejeição garantida para f ≥ 5,5 GHz, por isso a comutação tem de ficar entre 5,5 e 6 GHz;
  a 6 GHz, a 2.ª harmónica no bypass cai acima de 12 GHz (≥ 30 dB). A banda de ruído RX segue o caminho em cada
  frequência.
- **Esquema da placa RF:** amplificador TX = PMA3-14LN+ (sem bias-tees: VDD pelo RF-OUT); passa-baixo LFCW-8000+ fixo
  e filtro comutado LFCN-6000D+ | bypass nas duas cadeias.
- **LFCN-6000D+ e LFCW-8000+:** típico das tabelas dos datasheets a +25 °C, interpolado linearmente em dB entre
  os pontos [assunção]; máximo do datasheet só na banda passante (1,2 dB até 6 GHz; 2,3 dB até 8 GHz).
- **Ruído:** banda B = 0,05–6 GHz no caminho «filtros» (PMA3-14LN+ até ao corte do LFCN-6000D+) e 9 GHz em bypass (LFCW-8000+) [assunção]; temperatura de referência T₀ = 290 K.
- **Equação do radar** só válida em campo distante; abaixo de máx(2D²/λ, λ) os valores são indicativos.
""",
        )
    )
