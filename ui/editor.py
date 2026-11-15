"""Editor de presets (tabela de blocos + botões) para a página «Diagrama de blocos»."""

from __future__ import annotations

import json

import pandas as pd
import streamlit as st

from sirfa import componentes as cp, presets as ps
from ui import estado


# As colunas numéricas vão como texto: o editor do Streamlit escreve «None» nas células numéricas vazias,
# e aqui uma célula vazia tem significado (NF vazia = passivo; OP1dB vazio = linear).
_NUM = r"^\s*[-+−]?\d+([.,]\d+)?\s*$"


def _txt(v) -> str:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return ""
    return "" if x != x else f"{x:g}"


def _num(v):
    s = str(v or "").strip().replace(",", ".").replace("−", "-")
    try:
        return float(s) if s else None
    except ValueError:
        return None


def _df(linhas: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(linhas, columns=ps.COLUNAS)
    for k in ps.COLUNAS[2:]:
        df[k] = df[k].map(_txt).astype(str)
    df["Etiqueta"] = df["Etiqueta"].fillna("")
    df.insert(0, "Pos.", range(1, len(df) + 1))
    return df


def _linhas(df: pd.DataFrame, permitidos: list[str]) -> list[dict]:
    d = df.copy()
    d["Pos."] = pd.to_numeric(d["Pos."], errors="coerce")
    for k in ps.COLUNAS[2:]:
        d[k] = d[k].map(_num)
    d["_o"] = range(len(d))
    d = d.sort_values(["Pos.", "_o"], na_position="last").drop(columns=["_o", "Pos."])
    return ps.limpar(d.to_dict("records"), permitidos)


def render(lado: str) -> None:
    ss = st.session_state
    p = estado.presets()
    nome = ss.get(f"g_{lado}_preset")
    if nome not in p[lado]:
        st.warning("Preset não encontrado.")
        return
    permitidos = cp.PECAS_TX if lado == "tx" else cp.PECAS_RX
    ver = ss.get("presets_ver", 0)
    st.markdown(f"**Preset ativo:** {nome}  ·  muda na barra lateral")
    st.caption("Cada linha é um bloco, pela ordem do sinal. «Pos.» reordena; as linhas vazias no fim acrescentam. "
               "As colunas G / NF / OP1dB só contam para «Bias-tee», «Proteção…» e «Genérico». As alterações "
               "entram logo em todas as páginas; «Guardar» grava-as no ficheiro presets.json.")
    ed = st.data_editor(
        _df(p[lado][nome]), key=f"ed_{lado}_{nome}_{ver}", num_rows="dynamic", width="stretch", hide_index=True,
        column_config={
            "Pos.": st.column_config.NumberColumn("Pos.", min_value=0, step=1, width="small"),
            "Bloco": st.column_config.SelectboxColumn("Bloco", options=permitidos, required=True, width="large"),
            "Etiqueta": st.column_config.TextColumn("Etiqueta", width="medium"),
            "G (dB)": st.column_config.TextColumn("G (dB)", validate=_NUM, default="",
                                                  help="Perda = negativo. Só peças genéricas."),
            "NF (dB)": st.column_config.TextColumn("NF (dB)", validate=_NUM, default="", help="Vazio = passivo (NF = perda)."),
            "OP1dB (dBm)": st.column_config.TextColumn("OP1dB (dBm)", validate=_NUM, default="", help="Vazio = linear."),
        })
    novas = _linhas(ed, permitidos)
    if novas != ps.limpar(p[lado][nome], permitidos):
        p[lado][nome] = novas
        ss["presets_ver"] = ver + 1
        ss["presets_sujos"] = True
        st.rerun()

    if ps.NA_CLOUD:
        st.warning("**App na Streamlit Cloud:** o ficheiro presets.json apaga-se quando a app reinicia ou é "
                   "atualizada. Para não perderes os teus presets, usa «Exportar todos os presets (JSON)» e, "
                   "depois de um reinício, «Importar». Para tornar um preset permanente, tem de ir para o "
                   "repositório (sirfa/presets.py).")
    c = st.columns([2, 1, 1, 1, 1, 1])
    novo = c[0].text_input("Nome", key=f"nome_{lado}", placeholder="nome para «Guardar como» / «Renomear»",
                           label_visibility="collapsed")
    msg = None
    if c[1].button("Guardar", key=f"b_save_{lado}", disabled=not ss.get("presets_sujos")):
        msg = ps.guardar(p) or ("Guardado em presets.json (temporário na Cloud: exporta o JSON)." if ps.NA_CLOUD
                                 else "Guardado em presets.json.")
        ss["presets_sujos"] = False
    if c[2].button("Guardar como", key=f"b_new_{lado}"):
        nm = (novo or "").strip()
        if not nm or nm in p[lado]:
            msg = "Escreve um nome novo."
        else:
            p[lado][nm] = json.loads(json.dumps(p[lado][nome]))
            ss[f"pend_{lado}_preset"] = nm
            msg = ps.guardar(p) or f"«{nm}» criado e ativo."
    if c[3].button("Renomear", key=f"b_ren_{lado}"):
        nm = (novo or "").strip()
        if not nm or nm in p[lado]:
            msg = "Escreve um nome novo."
        else:
            p[lado] = {(nm if k == nome else k): v for k, v in p[lado].items()}
            ss[f"pend_{lado}_preset"] = nm
            msg = ps.guardar(p) or f"Renomeado para «{nm}»."
    if c[4].button("Apagar", key=f"b_del_{lado}", disabled=len(p[lado]) <= 1):
        p[lado].pop(nome)
        ss[f"pend_{lado}_preset"] = next(iter(p[lado]))
        msg = ps.guardar(p) or f"«{nome}» apagado."
    if c[5].button("Repor exemplos", key=f"b_rep_{lado}",
                   help="Volta aos presets de exemplo deste lado (apaga os teus do ficheiro)."):
        p[lado] = json.loads(json.dumps(ps.TX_PRESETS if lado == "tx" else ps.RX_PRESETS))
        ss[f"pend_{lado}_preset"] = ps.TX_ATIVO if lado == "tx" else ps.RX_ATIVO
        msg = ps.guardar(p) or "Exemplos repostos."
    if msg:
        ss["presets_ver"] = ver + 1
        ss["msg_editor"] = msg
        st.rerun()
    if m := ss.pop("msg_editor", None):
        st.success(m)
    if ss.get("presets_sujos"):
        st.caption("⚠ Há alterações por guardar no ficheiro (já entram nas contas).")

    c2 = st.columns(2)
    c2[0].download_button("Exportar todos os presets (JSON)",
                          json.dumps({"tx": p["tx"], "rx": p["rx"]}, ensure_ascii=False, indent=1).encode("utf-8"),
                          "presets_sirfa.json", "application/json", key=f"exp_{lado}")
    up = c2[1].file_uploader("Importar presets (JSON)", type=["json"], key=f"imp_{lado}",
                             label_visibility="collapsed")
    if up is not None and ss.get(f"imp_last_{lado}") != (up.name, up.size):
        ss[f"imp_last_{lado}"] = (up.name, up.size)
        try:
            d = json.load(up)
            n = 0
            for ld in ("tx", "rx"):
                for k, v in (d.get(ld) or {}).items():
                    if isinstance(v, list):
                        p[ld][k] = ps.limpar(v, cp.PECAS_TX if ld == "tx" else cp.PECAS_RX)
                        n += 1
            ss["msg_editor"] = ps.guardar(p) or f"Importados {n} presets."
            ss["presets_ver"] = ver + 1
            st.rerun()
        except (ValueError, AttributeError) as e:
            st.error(f"Não foi possível ler o ficheiro: {e}")
