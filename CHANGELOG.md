# Changelog

Histórico de alterações da ferramenta SIRFA (formato [Keep a Changelog](https://keepachangelog.com/pt-PT/1.1.0/),
versões [SemVer](https://semver.org/lang/pt-PT/)). A versão aparece no fundo da barra lateral.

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
