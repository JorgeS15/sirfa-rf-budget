# SIRFA: balanço RF

[English version](README.md)

O **SIRFA** (*Sistema de Interrogação por Radiofrequência para Autenticação*) é um leitor portátil que autentica produtos pela sua resposta espectral. Emite um tom de cada vez entre **4 e 8 GHz** por uma antena e mede a potência recebida numa segunda antena.

Este repositório contém a ferramenta de análise usada para dimensionar as cadeias TX e RX do leitor. Cada valor tem um número **típico** e uma banda **mínimo/máximo** tirada dos datasheets. A origem de cada número e as fórmulas estão na página «Fontes e fórmulas».

**[Abrir a ferramenta](https://jorges15.github.io/sirfa-rf-budget/)** no browser, em inglês ou português, sem instalar nada.

## Sobre o projeto

O SIRFA é um projeto académico, desenvolvido na unidade curricular de Projeto da Licenciatura em Engenharia Eletrotécnica e de Computadores da Escola Superior de Tecnologia e Gestão (ESTG) da Universidade de Leiria e Oeste (ULO), no ano letivo de 2026/2027.

Está dividido em quatro repositórios:

| Repositório | Conteúdo | Online |
|---|---|---|
| [sirfa-hardware](https://github.com/JorgeS15/sirfa-hardware) | Esquemas e placas de circuito impresso, em KiCad | [Vista 3D das placas](https://jorges15.github.io/sirfa-hardware/) |
| [sirfa-firmware](https://github.com/JorgeS15/sirfa-firmware) | Programa do microcontrolador e leitor simulado | [Simulador do leitor](https://jorges15.github.io/sirfa-firmware/) |
| [sirfa-software](https://github.com/JorgeS15/sirfa-software) | Programa para Windows que controla o leitor e exporta as medições |  |
| **sirfa-rf-budget** | Ferramenta de análise usada para dimensionar as cadeias TX e RX | [Balanço RF](https://jorges15.github.io/sirfa-rf-budget/) |

## Estrutura

| Pasta ou ficheiro | Conteúdo |
|---|---|
| `app.py` | Navegação e barra lateral |
| `sirfa/` | Modelo de cálculo, independente do Streamlit: biblioteca de peças, ganho, ruído e compressão da cadeia, AGC, equação do radar, parâmetros, presets e curvas digitalizadas |
| `ui/` | Barra lateral, editor das cadeias, diagrama de blocos e gráficos |
| `paginas/` | Um ficheiro por página da ferramenta |
| `web/` | Página que corre a ferramenta no browser, publicada no GitHub Pages |
| `tests/` | Regressão numérica e teste das páginas |
| `LEIAME_instalacao.txt` | Passos de instalação num PC novo com Windows |

Os comentários do código, os nomes dos ficheiros e o [registo de alterações](CHANGELOG.md) estão em português.

## Páginas da ferramenta

| Página | O que mostra |
|---|---|
| Início | Contexto do projeto e como usar a ferramenta |
| Diagrama de blocos | Diagrama TX e RX, e editor das cadeias, com presets que se podem guardar |
| Balanço | Potência em cada interface: TX no ponto de operação, RX com sinal forte e fraco |
| Resposta TX | Resposta da cadeia TX de 4 a 8 GHz, AGC TX e detetor TX (porta acoplada) |
| AGC RX | Estado dos atenuadores, detetor, fator de ruído, SNR e margem ao P1dB em função da potência de entrada |
| AGC RX na banda | AGC RX varrido em frequência, com o alvo usado |
| Ruído e compressão RX | Fator de ruído acumulado (Friis), comparação de presets RX e P1dB da cascata |
| Ligação pelo ar | Equação do radar, campo distante e contraste das ressonâncias |
| Verificações | Critérios do projeto com valor, limite e estado, e exportação para Excel e LaTeX |
| Fontes e fórmulas | Fórmulas, origem dos dados, parâmetros globais e pressupostos |

Os parâmetros globais estão na barra lateral e valem para todas as páginas.

## Correr localmente

É preciso o Python 3.10 ou mais recente.

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m streamlit run app.py
```

O comando de ativação é o do Windows. Na Streamlit Community Cloud, onde o ficheiro principal é o `app.py`, o `presets.json` é apagado a cada reinício: guardar os presets com a exportação JSON.

## Testes

```
python tests/test_regressao.py
python tests/smoke_paginas.py
```

Também correm no GitHub a cada push.

## Estado atual

- Todos os resultados são calculados. Ainda não há medições do leitor.
- As cadeias por omissão têm as peças do esquema da placa RF. Os condensadores de 100 pF em série com as antenas não estão modelados, porque o projeto não tem dados da sua perda.
- As antenas ainda não foram escolhidas. O return loss da antena TX é um pressuposto ajustável, de 10 dB por omissão.

## Autor

Jorge Santos, ESTG, Universidade de Leiria e Oeste.

Orientador: Professor Doutor Luís Miguel Moreira Mendes.
