"""Página «Diagrama de blocos»: ver e editar as cadeias TX e RX."""

import base64

import numpy as np
import streamlit as st

from sirfa import cadeia as cd
from sirfa.idioma import T, etiqueta
from ui import diagrama, editor, estado

g = estado.globais()
tx, rx = estado.cadeias(g)
r_tx = estado.tx_ponto(g)
r_rx = estado.analisar(
    rx, [g.f1, g.f2], cd.Estado(att=0.0, caminho=g.caminho_rx, f_comut=g.f_comut, erro_att_tipico=False)
)

st.title(T("Block diagram", "Diagrama de blocos"))
st.caption(
    T(
        f"TX: **{etiqueta(g.tx_preset)}** · RX: **{etiqueta(g.rx_preset)}**. Typical gains per block at "
        f"{g.f1:g} and {g.f2:g} GHz; TX at the operating point (ADF4371 {g.nivel_adf:+g} dBm, attenuation "
        f"{g.att_tx:g} dB); RX with the attenuators at 0 dB.",
        f"TX: **{etiqueta(g.tx_preset)}** · RX: **{etiqueta(g.rx_preset)}**. Ganhos típicos por bloco a "
        f"{g.f1:g} e {g.f2:g} GHz; TX no ponto de operação (ADF4371 {g.nivel_adf:+g} dBm, atenuação "
        f"{g.att_tx:g} dB); RX com os atenuadores a 0 dB.",
    )
)

# Alertas no ponto de operação TX: amplificador acima do P1dB mínimo, detetor TX fora da gama
alertas = set()
nv = r_tx.niveis()
from sirfa.parametros import det_gama  # noqa: E402

for i, a in enumerate(r_tx.andares):
    if a.OP1 is not None and np.any(nv["max"][i + 1] > a.OP1["min"]):
        alertas.add(r_tx.linha[i])
for lat in r_tx.laterais():
    dmn, dmx = det_gama(g, [g.f1, g.f2])
    if np.any(lat["P"]["max"] > dmx) or np.any(lat["P"]["min"] < dmn):
        alertas.add("det_tx")
for iso in r_tx.isoladas(rl_ant=g.rl_ant_tx):
    dmn, dmx = det_gama(g, [g.f1, g.f2])
    if np.any(iso["P"]["max"] > dmx) or np.any(iso["P"]["min"] < dmn):
        alertas.add("det_iso")

# O st.html filtra o SVG embutido; como imagem (data URI) desenha-se igual e pode rolar na horizontal.
_svg = diagrama.svg(tx, rx, r_tx, r_rx, g.f1, g.f2, alertas, g.caminho_tx, g.caminho_rx)
_vbw = float(_svg.split('viewBox="', 1)[1].split('"', 1)[0].split()[2])  # largura natural (px)
_b64 = base64.b64encode(_svg.encode("utf-8")).decode("ascii")
_alt = T("TX/RX block diagram", "Diagrama de blocos TX/RX")
st.markdown(
    f'<div style="overflow-x:auto"><img alt="{_alt}" '
    f'src="data:image/svg+xml;base64,{_b64}" style="width:{0.85 * _vbw:.0f}px;max-width:none"></div>',
    unsafe_allow_html=True,
)
with st.expander(T("Download the diagram", "Descarregar o diagrama")):
    st.download_button(
        T("SVG (for the report)", "SVG (para o relatório)"), _svg, "diagrama_sirfa.svg", "image/svg+xml"
    )

t1, t2 = st.tabs([T("Edit TX chain", "Editar cadeia TX"), T("Edit RX chain", "Editar cadeia RX")])
with t1:
    editor.render("tx")
with t2:
    editor.render("rx")

avisos = sorted(set(r_tx.avisos + r_rx.avisos))
if avisos:
    with st.expander(T(f"Warnings about the data ({len(avisos)})", f"Avisos sobre os dados ({len(avisos)})")):
        for a in avisos:
            st.caption("⚠ " + a)
