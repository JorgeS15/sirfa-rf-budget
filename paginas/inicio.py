"""Página inicial: contexto do projeto e como usar a ferramenta."""

import streamlit as st

from ui import estado

g = estado.globais()

st.title("SIRFA — análise da cadeia RF do leitor")
st.markdown(
    "O **SIRFA** é um sistema de autenticação com tags RFID passivas *chipless* não clonáveis, para uso em "
    "situações de elevada contrafação. A tag não tem chip: a sua identidade está na resposta espectral "
    "(as ressonâncias) e o leitor verifica a autenticidade lendo esse espectro. O leitor varre a banda, "
    "emite pela antena TX, recebe o retorno da tag pela antena RX e mede o nível com um detetor de potência "
    "(AD8318).")
st.markdown(
    "Esta ferramenta faz as contas da **cadeia RF do leitor** — transmissão e receção — com os dados dos "
    "datasheets dos componentes escolhidos, para dimensionar a cadeia e fundamentar as decisões no relatório.")

st.subheader("Como funciona")
c = st.columns(3)
with c[0]:
    st.markdown("**1. Escolher as cadeias**")
    st.markdown("Na página *Diagrama de blocos* vê-se o diagrama TX/RX e editam-se as cadeias bloco a bloco. "
                "As cadeias guardam-se como presets e escolhem-se na barra lateral.")
with c[1]:
    st.markdown("**2. Definir os parâmetros**")
    st.markdown("A **barra lateral** tem todos os parâmetros globais: frequências de análise, ponto de "
                "operação TX, potência na antena RX, gama do detetor, regras do AGC e ruído. Valem para todas "
                "as páginas.")
with c[2]:
    st.markdown("**3. Analisar**")
    st.markdown("Cada página responde a uma pergunta (ver tabela abaixo). A página *Verificações* junta os "
                "critérios do projeto com o valor calculado, o limite e se cumpre, e exporta as tabelas "
                "(Excel e LaTeX) para o relatório.")

st.subheader("Páginas")
st.markdown("""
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
""")

st.subheader("Convenções")
st.markdown("""
- Cada valor é o **típico**, com uma **banda mín./máx.** tirada das especificações dos datasheets. Onde o datasheet
  só dá o típico, a banda colapsa no típico.
- Os limites (compressão, gama do detetor) verificam-se no **pior caso** da banda.
- Ganhos em dB (perdas negativas), potências em dBm. As contas são feitas em grandezas lineares.
- Os pressupostos e as fontes de cada componente estão em *Fontes e fórmulas*; os parâmetros da barra lateral
  mostram a origem ao passar o rato no «?».
""")

st.info(f"Configuração atual — TX: **{g.tx_preset}** · RX: **{g.rx_preset}** · análise a {g.f1:g} e {g.f2:g} GHz.")
