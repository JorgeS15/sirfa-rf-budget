# SIRFA — balanço de potência RF

Ferramenta Streamlit de análise da cadeia RF do leitor SIRFA (projeto de licenciatura em Engenharia
Eletrotécnica e de Computadores, Jorge Santos).

Separadores principais:

- **Gráfico** — níveis de potência nas cadeias TX e RX (4 e 8 GHz).
- **Resposta TX (4–8 GHz)** — resposta em frequência da cadeia TX, com AGC.
- **Cadeia RX (ruído)** — cadeia RX configurável: figura de ruído (Friis), P1dB em cascata, SNR.
- **Ajuste TX → RX**, **Balanço**, **Verificações**, **Ligação pelo ar**, **Pressupostos**.

## Correr localmente

```
python -m venv .venv
.venv\Scripts\activate        (Windows)
pip install -r requirements.txt
python -m streamlit run app.py
```

Ficheiro principal para a Streamlit Community Cloud: `app.py`.
