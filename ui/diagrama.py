"""Desenho do diagrama de blocos TX/RX (SVG), no estilo do diagrama v29."""

from __future__ import annotations

from html import escape


from sirfa import cadeia as cd, componentes as cp

W, H, GAP = 122, 74, 36
AZUL, AZUL_L = "#6c8ebf", "#dae8fc"
VERM, VERM_L = "#c0392b", "#f8d7d3"
CINZA = "#666"


def _fmt(v: float) -> str:
    return f"{v:+.1f}".replace(".", ",").replace("-", "−")


def _ganhos_por_linha(res: cd.Resultado, n_linhas: int) -> list:
    out = [None] * n_linhas
    for i, li in enumerate(res.linha):
        g = res.andares[i].G["typ"]
        out[li] = g if out[li] is None else out[li] + g
    return out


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
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{cor}" stroke-width="1.6" '
            f'marker-end="url(#ponta)"/>')


def _num(x, y, n):
    return (f'<circle cx="{x}" cy="{y}" r="10" fill="#fff" stroke="#333" stroke-width="1"/>'
            f'<text x="{x}" y="{y + 4}" class="n">{n}</text>')


def svg(tx: list[dict], rx: list[dict], r_tx: cd.Resultado, r_rx: cd.Resultado, f1: float, f2: float,
        alertas_tx: set | None = None, caminho_tx: str = "filtros", caminho_rx: str = "filtros",
        lna_bypass: bool = False) -> str:
    alertas_tx = alertas_tx or set()
    gtx = _ganhos_por_linha(r_tx, len(tx))
    grx = _ganhos_por_linha(r_rx, len(rx))
    n_max = max(len(tx), len(rx))
    x0 = 30
    largura = x0 + n_max * (W + GAP) + 230
    y_tx, y_rx = 60, 330
    el = []

    def sub_de(r, caminho):
        p = cp.PECAS.get(r["Bloco"])
        if r["Bloco"] == "Filtro comutado":
            return f"filtro comutado · {'filtros' if caminho == 'filtros' else 'bypass'}"
        if r["Bloco"] in cp.GRUPOS_LNA:
            return f"{cp.GRUPOS_LNA[r['Bloco']]} c/ bypass · {'bypass' if lna_bypass else 'a amplificar'}"
        return p.curto if p else r["Bloco"]

    def linha_g(gv):
        if gv is None:
            return ""
        return f"{_fmt(gv[0])} / {_fmt(gv[1])} dB"

    # ---------------- TX (esquerda → direita)
    el.append(f'<text x="{x0}" y="{y_tx - 22}" class="sec">CADEIA DE TRANSMISSÃO (TX)</text>')
    nint = 0
    xs_tx = []
    for i, r in enumerate(tx):
        x = x0 + i * (W + GAP)
        xs_tx.append(x)
        if r["Bloco"] == "ADF4372":
            p = r_tx.fonte["typ"]
            l3 = f"{_fmt(p[0])} / {_fmt(p[1])} dBm"
            el.append(_caixa(x, y_tx, r.get("Etiqueta") or "ADF4372", "sintetizador (2 saídas)", l3))
        else:
            tr = cp.PECAS.get(r["Bloco"], cp.PECAS["Genérico"]).tipo == "generico"
            el.append(_caixa(x, y_tx, r.get("Etiqueta") or sub_de(r, caminho_tx), sub_de(r, caminho_tx),
                             linha_g(gtx[i]), tracejado=tr, alerta=i in alertas_tx))
        if i < len(tx) - 1:
            nint += 1
            el.append(_seta(x + W, y_tx + H / 2, x + W + GAP - 2, y_tx + H / 2))
            el.append(_num(x + W + GAP / 2, y_tx + H / 2 - 16, nint))
        if r["Bloco"] == "FPC06152":
            el.append(_seta(x + W / 2, y_tx + H, x + W / 2, y_tx + H + 52, "#7ea6e0"))
            cpl = next((a for a in r_tx.andares if a.lateral), None)
            l4 = (f"{_fmt(cpl.lateral['G']['typ'][0])} / {_fmt(cpl.lateral['G']['typ'][1])} dB"
                  if cpl is not None else "")
            el.append(_caixa(x, y_tx + H + 54, "Detetor TX", "AD8318", "porta acoplada", linha4=l4,
                             alerta="det_tx" in alertas_tx, h=80 if l4 else 62))
    x_fim_tx = (xs_tx[-1] + W) if xs_tx else x0
    nint += 1
    xa = x_fim_tx + 70
    el.append(_seta(x_fim_tx, y_tx + H / 2, xa - 2, y_tx + H / 2, "#000"))
    el.append(_num(x_fim_tx + 30, y_tx + H / 2 - 16, nint))
    el.append(f'<text x="{xa + 6}" y="{y_tx + H / 2 + 4}" class="ar" text-anchor="start">antena TX</text>')

    # ---------------- TAG
    xt = largura - 170
    yt = (y_tx + y_rx + H) / 2 - 35
    el.append(f'<rect x="{xt}" y="{yt}" width="120" height="70" fill="#fff" stroke="#333" '
              f'stroke-dasharray="2,4"/><text x="{xt + 60}" y="{yt + 32}" class="t">Alvo passivo</text>'
              f'<text x="{xt + 60}" y="{yt + 50}" class="s">(TAG)</text>')
    el.append(f'<path d="M{xa + 70},{y_tx + H / 2} L{xt + 60},{y_tx + H / 2} L{xt + 60},{yt - 2}" fill="none" '
              f'stroke="#000" stroke-width="1.3" marker-end="url(#ponta)"/>')
    el.append(f'<text x="{xt + 66}" y="{y_tx + H / 2 - 8}" class="ar" text-anchor="start">onda incidente</text>')

    # ---------------- RX (direita → esquerda)
    el.append(f'<text x="{x0}" y="{y_rx - 22}" class="sec">CADEIA DE RECEÇÃO (RX)</text>')
    x_ant = largura - 260
    el.append(f'<path d="M{xt + 60},{yt + 72} L{xt + 60},{y_rx + H / 2} L{x_ant + 2},{y_rx + H / 2}" '
              f'fill="none" stroke="#000" stroke-width="1.3" marker-end="url(#ponta)"/>')
    el.append(f'<text x="{x_ant + 6}" y="{y_rx + H / 2 - 8}" class="ar" text-anchor="start">antena RX</text>')
    xs_rx = [x_ant - 60 - W - i * (W + GAP) for i in range(len(rx))]
    nint += 1
    if xs_rx:
        el.append(_seta(x_ant, y_rx + H / 2, xs_rx[0] + W + 2, y_rx + H / 2))
        el.append(_num(xs_rx[0] + W + 30, y_rx + H / 2 - 16, nint))
    for i, r in enumerate(rx):
        x = xs_rx[i]
        tr = cp.PECAS.get(r["Bloco"], cp.PECAS["Genérico"]).tipo == "generico"
        el.append(_caixa(x, y_rx, r.get("Etiqueta") or sub_de(r, caminho_rx), sub_de(r, caminho_rx),
                         linha_g(grx[i]), tracejado=tr))
        if i < len(rx) - 1:
            nint += 1
            el.append(_seta(x, y_rx + H / 2, x - GAP + 2, y_rx + H / 2))
            el.append(_num(x - GAP / 2, y_rx + H / 2 - 16, nint))
    if xs_rx:
        xd = xs_rx[-1] - GAP - W
        nint += 1
        el.append(_seta(xs_rx[-1], y_rx + H / 2, xd + W + 2, y_rx + H / 2))
        el.append(_num(xs_rx[-1] - GAP / 2, y_rx + H / 2 - 16, nint))
        el.append(_caixa(xd, y_rx, "Detetor RX", "AD8318", ""))
        x_min = min(xd, x0)
    else:
        x_min = x0
    el.append(f'<text x="{x0}" y="{y_rx + H + 40}" class="ar" text-anchor="start">Ganho típico por bloco: '
              f'{_fmt(f1).lstrip("+")} GHz / {_fmt(f2).lstrip("+")} GHz. Tracejado = peça por escolher '
              f'(valor da tabela). Vermelho = acima do P1dB mínimo ou fora da gama do detetor no ponto de '
              f'operação TX.</text>')

    vb_x = min(0, x_min - 20)
    alt = y_rx + H + 60
    css = ("<style>.t{font:600 12px sans-serif;text-anchor:middle;fill:#1b2b44}"
           ".s{font:11px sans-serif;text-anchor:middle;fill:#444}"
           ".g{font:11px sans-serif;text-anchor:middle;fill:#1f4e9c}"
           ".n{font:600 9px sans-serif;text-anchor:middle;fill:#333}"
           ".sec{font:600 13px sans-serif;fill:#666}.ar{font:10px sans-serif;fill:#333}</style>")
    defs = ('<defs><marker id="ponta" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">'
            '<path d="M0,0 L8,4 L0,8 z" fill="#555"/></marker></defs>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb_x} 0 {largura - vb_x} {alt}" '
            f'style="width:100%;height:auto;background:#fff">{css}{defs}{"".join(el)}</svg>')
