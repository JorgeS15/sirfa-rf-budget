"""Desenho do diagrama de blocos TX/RX (SVG), no estilo do diagrama v29."""

from __future__ import annotations

from html import escape


from sirfa import analise as an, cadeia as cd, componentes as cp
from sirfa.idioma import T, decimal, etiqueta

W, H, GAP = 122, 74, 36
AZUL, AZUL_L = "#6c8ebf", "#dae8fc"
VERM, VERM_L = "#c0392b", "#f8d7d3"
CINZA = "#666"


def _fmt(v: float) -> str:
    return decimal(f"{v:+.1f}").replace("-", "−")


def _caixa(x, y, titulo, sub, linha3, tracejado=False, alerta=False, w=W, h=H, linha4=""):
    st, fi = (VERM, VERM_L) if alerta else (AZUL, AZUL_L)
    dash = ' stroke-dasharray="5,3"' if tracejado else ""
    t = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fi}" stroke="{st}" stroke-width="1.4"{dash}/>']
    yy = y + 22
    for txt, cls in ((titulo, "t"), (sub, "s"), (linha3, "s" if linha4 else "g"), (linha4, "g")):
        if txt:
            t.append(f'<text x="{x + w / 2}" y="{yy}" class="{cls}">{escape(txt)}</text>')
            yy += 17
    return "".join(t)


def _seta(x1, y1, x2, y2, cor=AZUL):
    return (
        f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{cor}" stroke-width="1.6" marker-end="url(#ponta)"/>'
    )


def _num(x, y, n):
    return (
        f'<circle cx="{x}" cy="{y}" r="10" fill="#fff" stroke="#333" stroke-width="1"/>'
        f'<text x="{x}" y="{y + 4}" class="n">{n}</text>'
    )


def svg(
    tx: list[dict],
    rx: list[dict],
    r_tx: cd.Resultado,
    r_rx: cd.Resultado,
    f1: float,
    f2: float,
    alertas_tx: set | None = None,
    caminho_tx: str = "filtros",
    caminho_rx: str = "filtros",
    lna_bypass: bool = False,
) -> str:
    alertas_tx = alertas_tx or set()
    it_tx = an.itens_visuais(r_tx, tx)
    it_rx = an.itens_visuais(r_rx, rx)
    n_max = max(len(it_tx), len(it_rx))
    x0 = 30
    largura = x0 + n_max * (W + GAP) + 230
    y_tx, y_rx = 60, 330
    el = []

    def sub_de(r, caminho):
        p = cp.PECAS.get(r["Bloco"])
        if r["Bloco"] in cp.GRUPOS_LNA:
            modo = "bypass" if lna_bypass else T("amplifying", "a amplificar")
            return T(
                f"{cp.GRUPOS_LNA[r['Bloco']]} w/ bypass · {modo}", f"{cp.GRUPOS_LNA[r['Bloco']]} c/ bypass · {modo}"
            )
        return p.curto if p else r["Bloco"]

    def ganho(res, it):
        if not it["idx"]:
            return None
        g = sum(res.andares[i].G["typ"] for i in it["idx"])
        return f"{_fmt(g[0])} / {_fmt(g[1])} dB"

    def caixa_item(x, y, res, linhas, it, caminho, alerta=False):
        r = linhas[it["linha"]]
        if it["fantasma"]:
            return _caixa(
                x,
                y,
                "bypass",
                T("through path", "caminho direto"),
                T("LFCN-6000D+ out", "LFCN-6000D+ fora"),
                tracejado=True,
            )
        peca = cp.PECAS.get(r["Bloco"], cp.PECAS["Genérico"])
        if r["Bloco"] == "Filtro comutado":
            return _caixa(x, y, it["titulo"], it["sub"], ganho(res, it), alerta=alerta)
        return _caixa(
            x,
            y,
            etiqueta(r.get("Etiqueta")) or sub_de(r, caminho),
            sub_de(r, caminho),
            ganho(res, it),
            tracejado=peca.tipo == "generico",
            alerta=alerta,
        )

    # ---------------- TX (esquerda → direita)
    el.append(
        T(
            f'<text x="{x0}" y="{y_tx - 22}" class="sec">TRANSMIT CHAIN (TX)</text>',
            f'<text x="{x0}" y="{y_tx - 22}" class="sec">CADEIA DE TRANSMISSÃO (TX)</text>',
        )
    )
    nint = 0
    xs_tx = []
    pos_cpl = None
    for i, it in enumerate(it_tx):
        r = tx[it["linha"]]
        x = x0 + i * (W + GAP)
        xs_tx.append(x)
        if r["Bloco"] == "ADF4372":
            p = r_tx.fonte["typ"]
            l3 = f"{_fmt(p[0])} / {_fmt(p[1])} dBm"
            el.append(
                _caixa(
                    x,
                    y_tx,
                    etiqueta(r.get("Etiqueta")) or "ADF4372",
                    T("synthesizer (2 outputs)", "sintetizador (2 saídas)"),
                    l3,
                )
            )
        else:
            el.append(caixa_item(x, y_tx, r_tx, tx, it, caminho_tx, alerta=it["linha"] in alertas_tx))
        if i < len(it_tx) - 1:
            nint += 1
            el.append(_seta(x + W, y_tx + H / 2, x + W + GAP - 2, y_tx + H / 2))
            el.append(_num(x + W + GAP / 2, y_tx + H / 2 - 16, nint))
        if r["Bloco"] in ("FPC06152", "FPC06076"):
            pos_cpl = x
    x_fim_tx = (xs_tx[-1] + W) if xs_tx else x0
    nint += 1
    xa = x_fim_tx + 70
    el.append(_seta(x_fim_tx, y_tx + H / 2, xa - 2, y_tx + H / 2, "#000"))
    el.append(_num(x_fim_tx + 30, y_tx + H / 2 - 16, nint))
    el.append(f'<text x="{xa + 6}" y="{y_tx + H / 2 + 4}" class="ar" text-anchor="start">antena TX</text>')

    # ---------------- TAG
    xt = largura - 170
    yt = (y_tx + y_rx + H) / 2 - 35
    el.append(
        f'<rect x="{xt}" y="{yt}" width="120" height="70" fill="#fff" stroke="#333" '
        f'stroke-dasharray="2,4"/><text x="{xt + 60}" y="{yt + 32}" class="t">Alvo passivo</text>'
        f'<text x="{xt + 60}" y="{yt + 50}" class="s">(TAG)</text>'
    )
    el.append(
        f'<path d="M{xa + 70},{y_tx + H / 2} L{xt + 60},{y_tx + H / 2} L{xt + 60},{yt - 2}" fill="none" '
        f'stroke="#000" stroke-width="1.3" marker-end="url(#ponta)"/>'
    )
    el.append(f'<text x="{xt + 66}" y="{y_tx + H / 2 - 8}" class="ar" text-anchor="start">onda incidente</text>')

    # ---------------- RX (direita → esquerda)
    el.append(
        T(
            f'<text x="{x0}" y="{y_rx - 22}" class="sec">RECEIVE CHAIN (RX)</text>',
            f'<text x="{x0}" y="{y_rx - 22}" class="sec">CADEIA DE RECEÇÃO (RX)</text>',
        )
    )
    x_ant = largura - 260
    el.append(
        f'<path d="M{xt + 60},{yt + 72} L{xt + 60},{y_rx + H / 2} L{x_ant + 2},{y_rx + H / 2}" '
        f'fill="none" stroke="#000" stroke-width="1.3" marker-end="url(#ponta)"/>'
    )
    el.append(f'<text x="{x_ant + 6}" y="{y_rx + H / 2 - 8}" class="ar" text-anchor="start">antena RX</text>')
    xs_rx = [x_ant - 60 - W - i * (W + GAP) for i in range(len(it_rx))]
    nint += 1
    if xs_rx:
        el.append(_seta(x_ant, y_rx + H / 2, xs_rx[0] + W + 2, y_rx + H / 2))
        el.append(_num(xs_rx[0] + W + 30, y_rx + H / 2 - 16, nint))
    pos_div = None
    for i, it in enumerate(it_rx):
        x = xs_rx[i]
        el.append(caixa_item(x, y_rx, r_rx, rx, it, caminho_rx))
        if rx[it["linha"]]["Bloco"] == "PDR06390" and pos_div is None:
            pos_div = x
        if i < len(it_rx) - 1:
            nint += 1
            el.append(_seta(x, y_rx + H / 2, x - GAP + 2, y_rx + H / 2))
            el.append(_num(x - GAP / 2, y_rx + H / 2 - 16, nint))
    if xs_rx:
        xd = xs_rx[-1] - GAP - W
        nint += 1
        el.append(_seta(xs_rx[-1], y_rx + H / 2, xd + W + 2, y_rx + H / 2))
        el.append(_num(xs_rx[-1] - GAP / 2, y_rx + H / 2 - 16, nint))
        el.append(_caixa(xd, y_rx, T("RX detector", "Detetor RX"), "AD8318", ""))
        x_min = min(xd, x0)
    else:
        x_min = x0
    # saídas laterais, numeradas a seguir às cadeias (como no diagrama v34: 21 porta acoplada, 22 RX_OUT)
    if pos_cpl is not None:
        x = pos_cpl
        nint += 1
        el.append(_seta(x + W / 2, y_tx + H, x + W / 2, y_tx + H + 52, "#7ea6e0"))
        el.append(_num(x + W / 2 + 14, y_tx + H + 26, nint))
        cpl = next((a for a in r_tx.andares if a.lateral), None)
        l4 = f"{_fmt(cpl.lateral['G']['typ'][0])} / {_fmt(cpl.lateral['G']['typ'][1])} dB" if cpl is not None else ""
        el.append(
            _caixa(
                x,
                y_tx + H + 54,
                T("TX detector", "Detetor TX"),
                "AD8318",
                T("coupled port", "porta acoplada"),
                linha4=l4,
                alerta="det_tx" in alertas_tx,
                h=80 if l4 else 62,
            )
        )
    if pos_div is not None:
        x = pos_div
        nint += 1
        el.append(_seta(x + W / 2, y_rx + H, x + W / 2, y_rx + H + 40, "#7ea6e0"))
        el.append(_num(x + W / 2 + 14, y_rx + H + 20, nint))
        el.append(
            T(
                f'<text x="{x + W / 2}" y="{y_rx + H + 54}" class="t">RX_OUT</text><text x="{x + W / 2}'
                f'" y="{y_rx + H + 68}" class="s">monitoring (not calculated)</text>',
                f'<text x="{x + W / 2}" y="{y_rx + H + 54}" class="t">RX_OUT</text><text x="{x + W / 2}'
                f'" y="{y_rx + H + 68}" class="s">monitorização (não calculada)</text>',
            )
        )
    # porta isolada do acoplador (2.º AD8318, esquema v0.7): a seguir à porta acoplada, sem mudar a numeração v34
    iso = next((a for a in r_tx.andares if a.isolada), None)
    if pos_cpl is not None and iso is not None:
        x = pos_cpl + W + GAP
        nint += 1
        el.append(
            f'<path d="M{pos_cpl + W - 14},{y_tx + H} L{pos_cpl + W - 14},{y_tx + H + 30} '
            f'L{x + W / 2},{y_tx + H + 30} L{x + W / 2},{y_tx + H + 52}" fill="none" stroke="#7ea6e0" '
            f'stroke-width="2" marker-end="url(#ponta)"/>'
        )
        el.append(_num(x + W / 2 + 14, y_tx + H + 42, nint))
        l4 = f"refl. {_fmt(iso.isolada['ref']['typ'][0])} / {_fmt(iso.isolada['ref']['typ'][1])} dB"
        el.append(
            _caixa(
                x,
                y_tx + H + 54,
                T("Isolated TX detector", "Detetor TX isolado"),
                "AD8318",
                T("isolated port", "porta isolada"),
                linha4=l4,
                alerta="det_iso" in alertas_tx,
                h=80,
            )
        )
    fr = f"{_fmt(f1).lstrip('+')} GHz / {_fmt(f2).lstrip('+')} GHz"
    legenda = T(
        f"Typical gain per block: {fr}. Dashed = part not chosen yet (value from the table). Red = above "
        "the minimum P1dB or outside the detector range at the TX operating point.",
        f"Ganho típico por bloco: {fr}. Tracejado = peça por escolher (valor da tabela). Vermelho = acima "
        "do P1dB mínimo ou fora da gama do detetor no ponto de operação TX.",
    )
    el.append(f'<text x="{x0}" y="{y_rx + H + 92}" class="ar" text-anchor="start">{legenda}</text>')

    vb_x = min(0, x_min - 20)
    alt = y_rx + H + 110
    css = (
        "<style>.t{font:600 12px sans-serif;text-anchor:middle;fill:#1b2b44}"
        ".s{font:11px sans-serif;text-anchor:middle;fill:#444}"
        ".g{font:11px sans-serif;text-anchor:middle;fill:#1f4e9c}"
        ".n{font:600 9px sans-serif;text-anchor:middle;fill:#333}"
        ".sec{font:600 13px sans-serif;fill:#666}.ar{font:10px sans-serif;fill:#333}</style>"
    )
    defs = (
        '<defs><marker id="ponta" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">'
        '<path d="M0,0 L8,4 L0,8 z" fill="#555"/></marker></defs>'
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb_x} 0 {largura - vb_x} {alt}" '
        f'style="width:100%;height:auto;background:#fff">{css}{defs}{"".join(el)}</svg>'
    )
