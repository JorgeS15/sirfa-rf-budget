"""
Gera sirfa/dados/fpc06076.csv (3–9 GHz, passo de 10 MHz) a partir do FPC06076_Data.s4p da Knowles
(pasta Componentes/sparam/FPC06076; medida de 12/02/2015, Agilent N5225A, 10 MHz–20 GHz, 50 Ω).
Corre-se uma vez; a aplicação só lê o CSV. Só precisa de numpy e pandas.

    python sirfa/dados/gerar_fpc06076.py <caminho para FPC06076_Data.s4p>

Atenção à numeração das portas: no .s4p, com entrada na porta 1, a porta que acopla ≈ −21 dB é a 3 e a
que fica a ≈ −50 dB é a 4. Na tabela «Coupler Port Configuration» do datasheet (configuração 1) a porta 3
é a isolada e a 4 a acoplada. Os papéis aqui são atribuídos pelos valores medidos, não pelos números:
  entrada = 1, saída = 2, acoplada = 3 (.s4p), isolada = 4 (.s4p).
Colunas (dB):
  il        perda na linha principal, −S21
  cpl       acoplamento entrada → porta acoplada, S31
  iso_fwd   fuga entrada → porta isolada, S41 (isolamento; diretividade = iso_fwd − cpl)
  cpl_rev   acoplamento saída → porta isolada (onda refletida pela antena), S42
  iso_rev   fuga saída → porta acoplada, S32
  rl_in, rl_out   −S11, −S22
"""
import sys

import numpy as np
import pandas as pd


def ler_s4p(fn: str):
    toks = []
    with open(fn, encoding="latin-1") as fh:
        for line in fh:
            line = line.split("!")[0].strip()
            if line and not line.startswith("#"):
                toks += [float(x) for x in line.split()]
    a = np.array(toks).reshape(-1, 33)       # f + 16 × (dB, ângulo)
    return a[:, 0] / 1e9, a[:, 1::2].reshape(-1, 4, 4)


if __name__ == "__main__":
    f, s = ler_s4p(sys.argv[1])
    F = np.round(np.arange(3.0, 9.0001, 0.01), 2)
    col = lambda i, j: np.round(np.interp(F, f, s[:, i, j]), 3)   # noqa: E731
    df = pd.DataFrame({"f_GHz": F, "il": -col(1, 0), "cpl": col(2, 0), "iso_fwd": col(3, 0),
                       "cpl_rev": col(3, 1), "iso_rev": col(2, 1), "rl_in": -col(0, 0), "rl_out": -col(1, 1)})
    df.to_csv(__file__.replace("gerar_fpc06076.py", "fpc06076.csv"), index=False)
    m = (F >= 4) & (F <= 8)
    print(df[m].describe().loc[["min", "max"]].T)
