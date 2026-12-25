"""Página inicial: contexto do projeto e como usar a ferramenta."""

import streamlit as st

from sirfa.idioma import T, etiqueta
from ui import estado

g = estado.globais()

st.title(T("SIRFA — analysis of the reader's RF chain", "SIRFA — análise da cadeia RF do leitor"))
st.markdown(
    T(
        "**SIRFA** is an authentication system with unclonable passive *chipless* RFID tags, for use where "
        "counterfeiting is common. The tag has no chip: its identity is in its spectral response (the resonances), "
        "and the reader verifies authenticity by reading that spectrum. The reader sweeps the band, transmits "
        "through the TX antenna, receives the return from the tag through the RX antenna and measures the level "
        "with a power detector (AD8318).",
        "O **SIRFA** é um sistema de autenticação com tags RFID passivas *chipless* não clonáveis, para uso em "
        "situações de elevada contrafação. A tag não tem chip: a sua identidade está na resposta espectral (as "
        "ressonâncias) e o leitor verifica a autenticidade lendo esse espectro. O leitor varre a banda, emite pela "
        "antena TX, recebe o retorno da tag pela antena RX e mede o nível com um detetor de potência (AD8318).",
    )
)
st.markdown(
    T(
        "This tool does the calculations for the **reader's RF chain** — transmit and receive — with the datasheet "
        "data of the chosen components, to size the chain and support the decisions in the report.",
        "Esta ferramenta faz as contas da **cadeia RF do leitor** — transmissão e receção — com os dados dos "
        "datasheets dos componentes escolhidos, para dimensionar a cadeia e fundamentar as decisões no relatório.",
    )
)

st.subheader(T("How it works", "Como funciona"))
c = st.columns(3)
with c[0]:
    st.markdown(T("**1. Choose the chains**", "**1. Escolher as cadeias**"))
    st.markdown(
        T(
            "The *Block diagram* page shows the TX/RX diagram and lets you edit the chains block by block. "
            "Chains are saved as presets and chosen in the sidebar.",
            "Na página *Diagrama de blocos* vê-se o diagrama TX/RX e editam-se as cadeias bloco a bloco. As "
            "cadeias guardam-se como presets e escolhem-se na barra lateral.",
        )
    )
with c[1]:
    st.markdown(T("**2. Set the parameters**", "**2. Definir os parâmetros**"))
    st.markdown(
        T(
            "The **sidebar** has all the global parameters: analysis frequencies, TX operating point, power "
            "at the RX antenna, detector range, AGC rules and noise. They apply to every page.",
            "A **barra lateral** tem todos os parâmetros globais: frequências de análise, ponto de operação "
            "TX, potência na antena RX, gama do detetor, regras do AGC e ruído. Valem para todas as páginas.",
        )
    )
with c[2]:
    st.markdown(T("**3. Analyse**", "**3. Analisar**"))
    st.markdown(
        T(
            "Each page answers one question (see the table below). The *Checks* page gathers the project "
            "criteria with the calculated value, the limit and whether it passes, and exports the tables "
            "(Excel and LaTeX) for the report.",
            "Cada página responde a uma pergunta (ver tabela abaixo). A página *Verificações* junta os "
            "critérios do projeto com o valor calculado, o limite e se cumpre, e exporta as tabelas (Excel "
            "e LaTeX) para o relatório.",
        )
    )

st.subheader(T("Pages", "Páginas"))
st.markdown(
    T(
        """
| Page | Question it answers |
|---|---|
| Block diagram | What does the chain look like and how much does each block gain or lose? |
| Power budget | How much power is there at each interface, with the strong and the weak signal? |
| TX response | How does the output power vary between 4 and 8 GHz, and can the TX AGC keep it constant? |
| RX AGC | For each power at the RX antenna, which attenuator state puts the detector on target — and is there one target that works for every Pin? |
| RX AGC across the band | And between f1 and f2 — does the same target work across the band, or are there frequencies where it fails? |
| RX noise and compression | What are the noise figure, the SNR and the margin to compression of each RX chain? |
| Over-the-air link | How much signal comes back from the tag with distance, and how much contrast do the resonances have? |
| Checks | Does the whole meet the project criteria? |
| Sources and formulas | Where does each number come from and which formulas are used? |
""",
        """
| Página | Pergunta a que responde |
|---|---|
| Diagrama de blocos | Como é a cadeia e quanto ganha/perde cada bloco? |
| Balanço | Que potência há em cada interface, com o sinal forte e com o fraco? |
| Resposta TX | Como varia a potência de saída entre 4 e 8 GHz, e o AGC TX consegue mantê-la constante? |
| AGC RX | Para cada potência na antena RX, que estado dos atenuadores põe o detetor no alvo — e há um alvo que sirva para todo o Pin? |
| AGC RX na banda | E entre f1 e f2 — o mesmo alvo serve em toda a banda, ou há frequências onde falha? |
| Ruído e compressão RX | Qual a figura de ruído, a SNR e a margem até à compressão de cada cadeia RX? |
| Ligação pelo ar | Quanto sinal volta da tag em função da distância, e quanto contraste têm as ressonâncias? |
| Verificações | O conjunto cumpre os critérios do projeto? |
| Fontes e fórmulas | De onde vem cada número e que fórmulas se usam? |
""",
    )
)

st.subheader(T("Conventions", "Convenções"))
st.markdown(
    T(
        """
- Each value is the **typical**, with a **min./max. band** taken from the datasheet specifications. Where the datasheet
  only gives the typical, the band collapses to the typical.
- The limits (compression, detector range) are checked in the **worst case** of the band.
- Gains in dB (losses are negative), powers in dBm. The calculations are done in linear quantities.
- The assumptions and the sources of each component are in *Sources and formulas*; the sidebar parameters
  show their origin when you hover over the “?”.
""",
        """
- Cada valor é o **típico**, com uma **banda mín./máx.** tirada das especificações dos datasheets. Onde o datasheet
  só dá o típico, a banda colapsa no típico.
- Os limites (compressão, gama do detetor) verificam-se no **pior caso** da banda.
- Ganhos em dB (perdas negativas), potências em dBm. As contas são feitas em grandezas lineares.
- Os pressupostos e as fontes de cada componente estão em *Fontes e fórmulas*; os parâmetros da barra lateral
  mostram a origem ao passar o rato no «?».
""",
    )
)

st.info(
    T(
        f"Current configuration — TX: **{etiqueta(g.tx_preset)}** · RX: **{etiqueta(g.rx_preset)}** · analysis "
        f"at {g.f1:g} and {g.f2:g} GHz.",
        f"Configuração atual — TX: **{etiqueta(g.tx_preset)}** · RX: **{etiqueta(g.rx_preset)}** · análise a "
        f"{g.f1:g} e {g.f2:g} GHz.",
    )
)
