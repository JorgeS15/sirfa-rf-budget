# Changelog

Histórico de alterações da ferramenta SIRFA (formato [Keep a Changelog](https://keepachangelog.com/pt-PT/1.1.0/),
versões [SemVer](https://semver.org/lang/pt-PT/)). A versão aparece no fundo da barra lateral.

## [1.3.0] - 2026-11-16

### Changed
- Passa-baixo do filtro comutado (TX e RX): LFCW-8700+ → **LFCW-8400+** (decisão de 16/11/2026). Perda típica
  da tabela do fabricante a +25 °C (0,62 dB a 4 GHz, 1,07 dB a 8 GHz), máx. 1,7 dB até 8,4 GHz, return loss
  de entrada e de saída. O LFCW-8700+ fica na biblioteca como peça anterior.
- Verificações «TX»: o aviso da 2.ª harmónica passou a usar a rejeição típica do LFCW-8400+ (tabela até
  16 GHz) em toda a banda do varrimento, para a 2.ª e a 3.ª harmónicas, com limite de 20 dB.

## [1.2.0] - 2026-11-16

### Added
- Verificações «Ligação»: mergulho da ressonância visível no detetor com o acoplamento direto entre antenas
  (soma de potências e extremos com fase) e o isolamento necessário para não o perder. Com o isolamento a 0
  fica «atenção — por medir» em vez de não aparecer. Novo parâmetro «Mergulho mínimo visível» (10 dB, hipótese).
- Verificações «Ligação»: em modo «gama definida», compara a gama de Pin escrita com a que a equação do radar dá.
- Verificações «RX»: sinal fraco/forte dentro da gama do detetor no pior caso em toda a banda (antes só nas
  duas frequências de análise) e incerteza de desadaptação acumulada.
- Verificações «TX»: nível máximo que o AGC TX mantém plano de 4 a 8 GHz (típico e pior caso), aviso de que a
  2.ª harmónica das frequências baixas passa o LFCW-8700+ e incerteza de desadaptação.
- Página «Ligação pelo ar»: colunas «Extremos com fase» e «Isolamento para não perder mergulho».
- `tests/test_modelo.py`: Friis, P1dB da cascata, equação do radar, contraste e AGC contra valores calculados
  à mão, e as conclusões sobre as três cadeias RX com os valores por omissão. Corre no GitHub Actions.

### Changed
- O cálculo do contraste passou da página para o modelo (`sirfa/ligacao.py`, `sirfa/analise.py`).
- «Fontes e fórmulas»: pressupostos sobre acoplamento direto, desadaptação e rejeição dos filtros.

### Fixed
- `agc.centro` podia devolver um alvo fora de uma janela com menos de 0,5 dB.
- Extremos das janelas do AGC sem ruído de vírgula flutuante (−53,45000000000037 → −53,45).

## [1.1.1] - 2026-11-15

### Fixed
- Na Streamlit Cloud, depois de uma atualização, a app usava módulos antigos ainda em memória
  (`AttributeError` em `ps.NA_CLOUD` e `estado.varrimento_rx`). Agora um módulo importado por uma versão
  anterior é sempre recarregado, e os que dependem dele também.

## [1.1.0] - 2026-11-15

### Added
- Página «AGC RX na banda»: o AGC RX varrido de f1 a f2 (passo ajustável, 0,1 GHz por omissão) com o alvo
  do detetor usado — janela de alvos, pontos de Pin resolvidos, margem até ao P1dB e SNR por frequência.
- Verificações em toda a banda RX (AGC, margem, SNR e janela comum).
- Exportação para o relatório na página «Verificações»: Excel com todas as tabelas e tabelas LaTeX
  (booktabs) num .zip.
- Aviso no editor de presets quando a app corre na Streamlit Cloud (o presets.json é apagado a cada reinício).
- Versão da ferramenta no fundo da barra lateral (`pyproject.toml`) e este CHANGELOG.
- Testes automáticos no GitHub (pyflakes, regressão numérica e abertura de todas as páginas) a cada push.

### Changed
- Editor de presets: as células numéricas vazias aparecem em branco em vez de «None» (aceita vírgula decimal).

## [1.0.0] - 2026-11-13

### Added
- Página inicial, diagrama de blocos TX/RX com editor de presets, páginas por tarefa e barra lateral
  com todos os parâmetros globais.
- Presets: «TX principal»; RX com PMA3-14LN+ e divisor PDR06390 a seguir ao 1.º LNA
  (LNA → divisor → ATT → ATT; LNA → divisor → LNA → ATT → ATT; LNA → divisor → ATT → LNA → ATT).

### Changed
- Motor único vetorizado em frequência; valores típicos com banda mín./máx. em todas as páginas.
- A janela do AGC RX exige que a leitura do detetor (não só o alvo) fique na gama do AD8318.

### Removed
- Página «Cascata genérica», modelo Excel de 4 cantos e fuga pelo switch RX/TX (o TX tem detetor próprio).
