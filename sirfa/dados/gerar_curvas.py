"""
Requer: numpy, pandas, scikit-rf (pip install scikit-rf) — só para regenerar os dados.

Gera sirfa/dados/curvas_tx.csv e sirfa/dados/hmc425a_erro.csv (4–8 GHz, passo de 10 MHz)
a partir dos ficheiros da pasta Componentes/. Corre-se uma vez; a aplicação só lê os CSV.

Fontes por componente (ver também PECAS em sirfa/componentes.py):
  ADF4372   — Fig. 13 do datasheet (curva "de-embedded"), digitalizada (página 12, 220 dpi);
              a Fig. 13 do datasheet do ADF4371, a peça da placa, é a mesma
  NCR2-113+ — tabela "Typical Performance Data" (perda referida a 0,60 dB de meio de banda)
  HMC425A   — Fig. "Insertion Loss" (+25 °C) e "Bit Error vs. Frequency", digitalizadas (página 2, 200 dpi)
  HMC8410   — HMC8410LP2FE.csv (ganho, OP1dB, S11, S22, passo de 200 MHz)
  ADRF5019  — .s3p a 25 °C (VDD 3,3 V, VSS −2,5 V)
  HFCN-3800+— tabela "Typical Performance Data" (só até 6,4 GHz)
  LFCW-8700+— tabela "Typical Performance Data"
  FPC06152  — gráfico "Coupling" digitalizado (página 2, 120 dpi); perda máx. 0,3 dB (tabela)

Calibração dos eixos (píxeis → unidades) e verificação por sobreposição: ver digitalizar.py
e as imagens ov_*.png geradas durante a extração.
"""
import glob
import os
import sys

import numpy as np
import pandas as pd

AQUI = os.path.dirname(os.path.abspath(__file__))
COMP = sys.argv[1] if len(sys.argv) > 1 else os.path.join(AQUI, "..", "..", "Componentes")
DIG = sys.argv[2] if len(sys.argv) > 2 else "/tmp"     # .npy da digitalização
F = np.round(np.arange(4.00, 8.0001, 0.01), 2)      # GHz

def interp(xp, fp):
    return np.interp(F, np.asarray(xp, float), np.asarray(fp, float))

def rl_from_vswr(v):
    v = np.asarray(v, float); g = (v - 1) / (v + 1); return -20 * np.log10(g)

out = pd.DataFrame({"f_GHz": F})

# ADF4372 — Fig. 13 (de-embedded), dBm com o nível máximo + indutores + balun
x, y = np.load(os.path.join(DIG, "adf4372_fig13.npy"))
raw = interp(x, y)
k = 25                                                   # média móvel de 250 MHz
pad = np.pad(raw, (k // 2, k // 2), mode="edge")
smooth = np.convolve(pad, np.ones(k) / k, mode="valid")
out["adf_fig13_dBm"] = raw
out["adf_fig13_suave_dBm"] = smooth

# NCR2-113+ — perda (tabela relativa + 0,60 dB) e return loss de entrada
bf = [3500, 4260, 5000, 5760, 6500, 7260, 8000, 8760]
out["balun_il_dB"] = interp(np.array(bf) / 1e3, [0.40, 0.03, 0.06, 0.13, 0.21, 0.30, 0.39, 0.43]) + 0.60
out["balun_rl_dB"] = interp(np.array(bf) / 1e3, [9.66, 13.51, 12.80, 12.06, 11.60, 11.13, 10.68, 10.82])

# HMC425A — perda de inserção (+25 °C)
x, y = np.load(os.path.join(DIG, "hmc425_il.npy"))
out["att_il_dB"] = -interp(x, y)

# HMC8410 — CSV do fabricante
t = open(glob.glob(os.path.join(COMP, "sparam", "hmc8410*", "HMC8410LP2FE.csv"))[0]).read().splitlines()
import io
amp = pd.read_csv(io.StringIO("\n".join([t[3]] + t[5:])))
fa = amp.iloc[:, 0].values / 1e3
out["amp_g_dB"] = interp(fa, amp["Gain"])
out["amp_op1db_dBm"] = interp(fa, amp["OP1dB"])
out["amp_nf_dB"] = interp(fa, amp["Noise Figure"])
out["amp_s11_dB"] = interp(fa, amp["S11m"])
out["amp_s22_dB"] = interp(fa, amp["S22m"])

# ADRF5019 — .s3p a 25 °C
import skrf as rf
base = os.path.join(COMP, "sparam", "ADRF5019_Sparameter", "25deg")
n1 = rf.Network(glob.glob(os.path.join(base, "*LS_3P30_CTL_0P00_25C.s3p"))[0])   # RFC→RF1 ligado
n2 = rf.Network(glob.glob(os.path.join(base, "*LS_0P00_CTL_0P00_25C.s3p"))[0])   # RFC→RF2 ligado
fs = n1.f / 1e9
out["sw_rf1_il_dB"] = -interp(fs, n1.s_db[:, 1, 0])
out["sw_rf2_il_dB"] = -interp(fs, n2.s_db[:, 2, 0])
out["sw_rf1_iso_dB"] = -interp(fs, n2.s_db[:, 1, 0])      # RF1 desligado
out["sw_rfc_rl_dB"] = -interp(fs, n1.s_db[:, 0, 0])
out["sw_rf1_rl_dB"] = -interp(fs, n1.s_db[:, 1, 1])
out["sw_rf2_rl_dB"] = -interp(fs, n2.s_db[:, 2, 2])

# HFCN-3800+ — tabela (até 6,4 GHz; acima mantém-se o último valor e marca-se)
hf = [3.8, 4.0, 4.25, 4.5, 5.0, 5.5, 6.0, 6.4]
out["hpf_il_dB"] = interp(hf, [3.55, 1.50, 0.97, 0.78, 0.70, 0.66, 0.61, 0.59])
out["hpf_rl_dB"] = rl_from_vswr(interp(hf, [2.30, 1.34, 1.31, 1.29, 1.31, 1.44, 1.48, 1.42]))
out["hpf_extrapolado"] = (F > 6.4).astype(int)

# LFCW-8700+ — tabela
lf = [3.0, 6.0, 8.7, 10.1]
out["lpf_il_dB"] = interp(lf, [0.15, 0.35, 0.92, 2.08])
out["lpf_rl_dB"] = interp(lf, [19.38, 21.56, 15.55, 12.90])

# FPC06152 — acoplamento digitalizado
x, y = np.load(os.path.join(DIG, "cpl_coupling.npy"))
out["cpl_coupling_dB"] = interp(x, y)

out.round(4).to_csv(os.path.join(AQUI, "curvas_tx.csv"), index=False)

# HMC425A — erro de atenuação (dB) por estado principal; 0,5 dB ilegível → 0
r = np.load(os.path.join(DIG, "hmc425_biterr.npy"), allow_pickle=True).item()
err = pd.DataFrame({"f_GHz": F, "0.0": 0.0, "0.5": 0.0})
for s in ("1", "2", "4", "8", "16", "31.5"):
    x, y = r[s]
    err[s] = interp(x, y)
err.round(4).to_csv(os.path.join(AQUI, "hmc425a_erro.csv"), index=False)
print("ok", len(out), "pontos")
