# SIRFA — análise da cadeia RF do leitor

Ferramenta Streamlit de análise das cadeias TX e RX do leitor SIRFA (projeto de Jorge Santos).
Todos os valores aparecem como **típico** com banda **mín./máx.** tirada das especificações dos datasheets;
as fontes de cada número e as fórmulas estão na página «Fontes e fórmulas».

## Páginas

| Página | O que mostra |
|---|---|
| Início | Contexto do projeto e como usar a ferramenta |
| Diagrama de blocos | Diagrama TX/RX (estilo v29) e editor das cadeias, com presets guardáveis |
| Balanço | Potência em cada interface (TX no ponto de operação; RX com sinal forte e fraco) |
| Resposta TX | Resposta 4–8 GHz da cadeia TX, AGC TX e detetor TX (porta acoplada) |
| AGC RX | Estado dos atenuadores, detetor, NF, SNR e margem ao P1dB em função do Pin |
| AGC RX na banda | AGC RX varrido de f1 a f2 com o alvo usado |
| Ruído e compressão RX | NF acumulada (Friis), comparação de presets RX, P1dB da cascata |
| Ligação pelo ar | Equação do radar, campo distante, contraste das ressonâncias |
| Verificações | Critérios do projeto com valor, limite e estado; exportação Excel/LaTeX |
| Fontes e fórmulas | Fórmulas (LaTeX), origem dos dados, parâmetros globais e pressupostos |

Os parâmetros globais (presets ativos, frequências, ponto de operação TX, Pin, detetor, AGC, ruído)
estão na barra lateral e valem para todas as páginas.

## Estrutura

```
app.py            navegação e barra lateral
sirfa/            modelo, sem Streamlit
  componentes.py  biblioteca de peças (valores e fontes)
  cadeia.py       motor: ganho, Friis, P1dB, margens, desadaptação
  agc.py          AGC RX e TX
  ligacao.py      equação do radar
  parametros.py   parâmetros globais e a sua origem
  presets.py      cadeias pré-definidas e gravação em presets.json
  analise.py      cálculos comuns às páginas
  dados/          curvas digitalizadas (curvas_tx.csv, hmc425a_erro.csv)
ui/               barra lateral, editor, diagrama SVG, gráficos, cache
paginas/          uma página por tarefa
tests/            regressão numérica, modelo contra valores à mão e teste das páginas
```

## Correr localmente

```
python -m venv .venv
.venv\Scripts\activate        (Windows)
pip install -r requirements.txt
python -m streamlit run app.py
```

Testes: `python tests/test_regressao.py`, `python tests/test_modelo.py` e `python tests/smoke_paginas.py` (correm sozinhos no GitHub a
cada push — separador «Actions»).

Na Streamlit Cloud o `presets.json` é apagado a cada reinício: guarda os presets com «Exportar JSON».
Versão em `pyproject.toml`; alterações em `CHANGELOG.md`.
Ficheiro principal para a Streamlit Community Cloud: `app.py`.
