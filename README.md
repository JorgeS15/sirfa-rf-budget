# SIRFA: RF budget

[Versão portuguesa](README_pt.md)

**SIRFA** (*System of Interrogation via RF for Authentication*) is a portable reader that authenticates products by their spectral response. It sends one tone at a time between **4 and 8 GHz** through one antenna and measures the power received at a second antenna.

This repository holds the analysis tool used to dimension the TX and RX chains of the reader. Each value has a **typical** figure and a **minimum/maximum** band taken from the datasheets. The source of each number and the formulas are on the page "Sources and formulas".

**[Open the tool](https://jorges15.github.io/sirfa-rf-budget/)** in the browser, in English or Portuguese, with nothing to install.

## About the project

SIRFA is an academic project, developed in the Project course unit of the Bachelor's degree in Electrical and Computer Engineering (Licenciatura em Engenharia Eletrotécnica e de Computadores) at the Escola Superior de Tecnologia e Gestão (ESTG) of the Universidade de Leiria e Oeste (ULO), in the 2026/2027 academic year.

It is divided into four repositories:

| Repository | Contents | Online |
|---|---|---|
| [sirfa-hardware](https://github.com/JorgeS15/sirfa-hardware) | Schematics and printed circuit boards, in KiCad | [3D view of the boards](https://jorges15.github.io/sirfa-hardware/) |
| [sirfa-firmware](https://github.com/JorgeS15/sirfa-firmware) | Program of the microcontroller and simulated reader | [Simulator of the reader](https://jorges15.github.io/sirfa-firmware/) |
| [sirfa-software](https://github.com/JorgeS15/sirfa-software) | Windows program that controls the reader and exports the measurements |  |
| **sirfa-rf-budget** | Analysis tool used to dimension the TX and RX chains | [RF budget](https://jorges15.github.io/sirfa-rf-budget/) |

## Structure

| Folder or file | Contents |
|---|---|
| `app.py` | Navigation and sidebar |
| `sirfa/` | Calculation model, independent of Streamlit: parts library, gain, noise and compression of the chain, AGC, radar equation, parameters, presets and digitised curves |
| `ui/` | Sidebar, chain editor, block diagram and graphs |
| `paginas/` | One file per page of the tool |
| `web/` | Page that runs the tool in the browser, published on GitHub Pages |
| `tests/` | Numerical regression and test of the pages |
| `LEIAME_instalacao.txt` | Installation steps for a new Windows PC, in Portuguese |

The code comments, the file names and the [changelog](CHANGELOG.md) are in Portuguese.

## Pages of the tool

| Page | What it shows |
|---|---|
| Home | Context of the project and how to use the tool |
| Block diagram | TX and RX diagram, and editor of the chains, with presets that can be saved |
| Power budget | Power at each interface: TX at the operating point, RX with a strong and a weak signal |
| TX response | Response of the TX chain from 4 to 8 GHz, TX AGC and TX detector (coupled port) |
| RX AGC | State of the attenuators, detector, noise figure, SNR and margin to P1dB against the input power |
| RX AGC across the band | RX AGC swept in frequency, with the target used |
| RX noise and compression | Cumulative noise figure (Friis), comparison of RX presets and P1dB of the cascade |
| Over-the-air link | Radar equation, far field and contrast of the resonances |
| Checks | Project criteria with value, limit and state, and export to Excel and LaTeX |
| Sources and formulas | Formulas, origin of the data, global parameters and assumptions |

The global parameters are in the sidebar and apply to all pages.

## Run locally

You need Python 3.10 or later.

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m streamlit run app.py
```

The activation command is the one for Windows. On the Streamlit Community Cloud, where the main file is `app.py`, `presets.json` is deleted at each restart: save the presets with the JSON export.

## Tests

```
python tests/test_regressao.py
python tests/smoke_paginas.py
```

They also run on GitHub at each push.

## Current status

- All results are calculated. There are no measurements of the reader yet.
- The default chains follow version 0.7 of the RF board schematic, with the ADF4372 synthesizer. The current schematic uses the ADF4371, which is pin-compatible and has the same VCO.
- The antennas have not been chosen yet. The return loss of the TX antenna is an adjustable assumption, 10 dB by default.

## Author

Jorge Santos, ESTG, Universidade de Leiria e Oeste.

Supervisor: Professor Doutor Luís Miguel Moreira Mendes.
