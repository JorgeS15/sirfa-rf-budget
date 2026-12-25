"""Exportação para o relatório: as tabelas principais num Excel e em LaTeX (booktabs)."""

from __future__ import annotations

import io
import re
import zipfile
from datetime import date

import pandas as pd

from sirfa import VERSAO, cadeia as cd, componentes as cp
from sirfa.idioma import T, etiqueta
from sirfa.parametros import meta, para_dict, valor_texto
from ui import estado


def _andares(r: cd.Resultado, fs) -> pd.DataFrame:
    rows = []
    for i, a in enumerate(r.andares):
        d = {"Pos.": i + 1, T("Stage", "Andar"): a.nome, T("Part", "Peça"): cp.nome_bloco(a.peca)}
        for j, f in enumerate(fs):
            d[T(f"G typ. {f:g} GHz (dB)", f"G típ. {f:g} GHz (dB)")] = round(float(a.G["typ"][j]), 2)
            d[T(f"G min. {f:g} GHz (dB)", f"G mín. {f:g} GHz (dB)")] = round(float(a.G["min"][j]), 2)
            d[T(f"G max. {f:g} GHz (dB)", f"G máx. {f:g} GHz (dB)")] = round(float(a.G["max"][j]), 2)
            d[T(f"NF typ. {f:g} GHz (dB)", f"NF típ. {f:g} GHz (dB)")] = round(float(a.NF["typ"][j]), 2)
            d[T(f"OP1dB min. {f:g} GHz (dBm)", f"OP1dB mín. {f:g} GHz (dBm)")] = (
                round(float(a.OP1["min"][j]), 1) if a.OP1 else None
            )
        rows.append(d)
    return pd.DataFrame(rows)


def _niveis(r: cd.Resultado, fs, p_in=None) -> pd.DataFrame:
    nv = r.niveis(p_in)
    nomes = [T("input", "entrada")] + [T(f"output of {a.nome}", f"saída de {a.nome}") for a in r.andares]
    rows = []
    for i, nm in enumerate(nomes):
        d = {"Interface": i, T("Point", "Ponto"): nm}
        for j, f in enumerate(fs):
            for k, lab in (("typ", T("typ.", "típ.")), ("min", T("min.", "mín.")), ("max", T("max.", "máx."))):
                d[f"P {lab} {f:g} GHz (dBm)"] = round(float(nv[k][i][j]), 1)
        rows.append(d)
    return pd.DataFrame(rows)


def tabelas(verificacoes: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Todas as tabelas do relatório, com a configuração atual."""
    g = estado.globais()
    tx, rx = estado.cadeias(g)
    fs = [g.f1, g.f2]
    d = para_dict(g)
    conf = [
        {
            T("Parameter", "Parâmetro"): T("Tool version", "Versão da ferramenta"),
            T("Value", "Valor"): VERSAO,
            T("Unit", "Unidade"): "",
            T("Origin", "Origem"): "",
        },
        {
            T("Parameter", "Parâmetro"): T("Date", "Data"),
            T("Value", "Valor"): date.today().isoformat(),
            T("Unit", "Unidade"): "",
            T("Origin", "Origem"): "",
        },
    ]
    conf += [
        {
            T("Parameter", "Parâmetro"): nome,
            T("Value", "Valor"): valor_texto(k, d.get(k)),
            T("Unit", "Unidade"): un,
            T("Origin", "Origem"): fonte,
        }
        for k, (nome, un, fonte) in meta().items()
    ]
    r_tx = estado.tx_ponto(g)
    r_rx = estado.analisar(rx, fs, cd.Estado(caminho=g.caminho_rx, f_comut=g.f_comut, erro_att_tipico=False))
    out = {
        T("Configuration", "Configuração"): pd.DataFrame(conf),
        T("TX chain", "Cadeia TX"): _andares(r_tx, fs),
        T("TX budget", "Balanço TX"): _niveis(r_tx, fs),
        T("RX chain (ATT 0 dB)", "Cadeia RX (ATT 0 dB)"): _andares(r_rx, fs),
        T("Checks", "Verificações"): verificacoes,
    }
    A = estado.agc_rx(g)
    for j, f in enumerate(A["freqs"]):
        out[T(f"RX AGC {f:g} GHz", f"AGC RX {f:g} GHz")] = pd.DataFrame(
            [
                {
                    "Pin (dBm)": x["pin"],
                    T("ATT each (dB)", "ATT cada (dB)"): x["att"],
                    T("Code", "Código"): x["codigo"],
                    "LNA": "bypass" if x["lna_bypass"] else T("amplifying", "amplifica"),
                    T("Detector typ. (dBm)", "Detetor típ. (dBm)"): round(x["det"]["typ"], 2),
                    T("Detector min. (dBm)", "Detetor mín. (dBm)"): round(x["det"]["min"], 2),
                    T("Detector max. (dBm)", "Detetor máx. (dBm)"): round(x["det"]["max"], 2),
                    T("Typ. NF (dB)", "NF típ. (dB)"): round(x["nf"]["typ"], 2),
                    T("SNR typ. (dB)", "SNR típ. (dB)"): round(x["snr"]["typ"], 1),
                    T("SNR worst (dB)", "SNR pior (dB)"): round(x["snr"]["pior"], 1),
                    T("P1dB margin (dB)", "Margem P1dB (dB)"): round(x["margem"], 1),
                    T("Status", "Estado"): x["estado"],
                }
                for x in A["res"][j]
            ]
        )
    V = estado.varrimento_rx(g)
    out[T("RX AGC across the band", "AGC RX na banda")] = pd.DataFrame(
        {
            "Freq. (GHz)": V["f"],
            T("Target window (dBm)", "Janela de alvos (dBm)"): [
                "; ".join(T(f"{a:+.1f} to {b:+.1f}", f"{a:+.1f} a {b:+.1f}") for a, b in w) or T("none", "nenhuma")
                for w in V["janela"]
            ],
            T("Resolved Pin", "Pin resolvidos"): [f"{k}/{n}" for k, n in zip(V["n_ok"], V["n"])],
            T("Min. margin (dB)", "Margem mín. (dB)"): [round(x, 1) for x in V["margem"]],
            T("Critical stage", "Andar crítico"): V["critico"],
            T("Weak SNR typ. (dB)", "SNR fraco típ. (dB)"): [round(x, 1) for x in V["snr_typ"]],
            T("Weak SNR worst (dB)", "SNR fraco pior (dB)"): [round(x, 1) for x in V["snr_pior"]],
        }
    )
    out[T("TX chain", "Cadeia TX")].attrs["titulo"] = T(
        f"TX chain “{etiqueta(g.tx_preset)}”", f"Cadeia TX «{etiqueta(g.tx_preset)}»"
    )
    out[T("RX chain (ATT 0 dB)", "Cadeia RX (ATT 0 dB)")].attrs["titulo"] = T(
        f"RX chain “{etiqueta(g.rx_preset)}”, attenuators at 0 dB",
        f"Cadeia RX «{etiqueta(g.rx_preset)}», atenuadores a 0 dB",
    )
    return out


def excel(tabs: dict[str, pd.DataFrame]) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        for nome, df in tabs.items():
            df.to_excel(xw, sheet_name=nome[:31], index=False)
            ws = xw.sheets[nome[:31]]
            for col in ws.columns:
                larg = max(len(str(c.value)) if c.value is not None else 0 for c in col)
                ws.column_dimensions[col[0].column_letter].width = min(max(10, larg + 2), 60)
    return buf.getvalue()


_ESC = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}
_TROCA = {
    "✅ pass": "pass",
    "⚠ caution": "caution",
    "❌ fail": r"\textbf{fail}",
    "✅ cumpre": "cumpre",
    "⚠ atenção": "atenção",
    "❌ não cumpre": r"\textbf{não cumpre}",
    "−": "$-$",
    "≥": r"$\geq$",
    "≤": r"$\leq$",
    "±": r"$\pm$",
    "→": r"$\rightarrow$",
    "×": r"$\times$",
    "–": "--",
    "—": "---",
    "₀": r"$_0$",
    "₁": r"$_1$",
    "₂": r"$_2$",
    "≈": r"$\approx$",
    "·": r"$\cdot$",
    "λ": r"$\lambda$",
    "σ": r"$\sigma$",
    "Γ": r"$\Gamma$",
    "µ": r"$\mu$",
    "μ": r"$\mu$",
    "²": r"$^2$",
    "³": r"$^3$",
    "°": r"$^\circ$",
    "≠": r"$\neq$",
    "…": r"\ldots{}",
    "’": "'",
    "“": "``",
    "”": "''",
    "⚠": "",
    "✅": "",
    "❌": "",
}


def _tex(v) -> str:
    if v is None or (isinstance(v, float) and v != v):
        return "--"
    s = f"{v:g}" if isinstance(v, float) else str(v)
    s = "".join(_ESC.get(c, c) for c in s)
    for a, b in _TROCA.items():
        s = s.replace(a, b)
    s = re.sub(r"(?<![\w$])-(?=\d)", "$-$", s)  # sinal menos nos números
    return "".join(c if ord(c) < 0x250 else "?" for c in s)  # o que ainda não tem tradução LaTeX


def latex(df: pd.DataFrame, titulo: str) -> str:
    cols = list(df.columns)
    al = "".join("r" if pd.api.types.is_numeric_dtype(df[c]) else "l" for c in cols)
    lin = [
        T(
            rf"% {titulo} — generated by the SIRFA tool v{VERSAO}; requires \usepackage{{booktabs}}",
            rf"% {titulo} — gerado pela ferramenta SIRFA v{VERSAO}; requer \usepackage{{booktabs}}",
        ),
        r"\begin{table}[htbp]",
        r"\centering",
        rf"\caption{{{_tex(titulo)}}}",
        r"\resizebox{\textwidth}{!}{%",
        rf"\begin{{tabular}}{{{al}}}",
        r"\toprule",
        " & ".join(_tex(c) for c in cols) + r" \\",
        r"\midrule",
    ]
    for _, r in df.iterrows():
        lin.append(" & ".join(_tex(r[c]) for c in cols) + r" \\")
    lin += [r"\bottomrule", r"\end{tabular}}", r"\end{table}", ""]
    return "\n".join(lin)


def latex_zip(tabs: dict[str, pd.DataFrame]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        nomes = []
        for nome, df in tabs.items():
            fn = re.sub(r"[^a-z0-9]+", "_", nome.lower().translate(str.maketrans("áàâãçéêíóôõú", "aaaaceeiooou")))
            fn = fn.strip("_") + ".tex"
            z.writestr(fn, latex(df, df.attrs.get("titulo", nome)))
            nomes.append(fn)
        z.writestr(
            "todas.tex",
            T(
                "% \\usepackage{booktabs} and \\usepackage{graphicx} in the preamble\n",
                "% \\usepackage{booktabs} e \\usepackage{graphicx} no preâmbulo\n",
            )
            + "".join(f"\\input{{{n}}}\n" for n in nomes),
        )
    return buf.getvalue()
