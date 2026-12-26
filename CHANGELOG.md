# Changelog

Histórico de alterações da ferramenta SIRFA (formato [Keep a Changelog](https://keepachangelog.com/pt-PT/1.1.0/),
versões [SemVer](https://semver.org/lang/pt-PT/)). A versão aparece no fundo da barra lateral.

## [1.7.2] - 2026-12-26

### Changed
- Página web: o link para o repositório passa a ser uma das abas do cabeçalho, também em ecrãs pequenos.

## [1.7.1] - 2026-12-25

### Fixed
- Página Fontes: só a antena TX tem um condensador em série (C122). O C123 está na saída de teste RX_OUT.

## [1.7.0] - 2026-12-25

### Added
- PGB1010402 na biblioteca, a proteção ESD da placa RF. O datasheet só dá a capacidade (0,04 pF), por isso a perda é
  calculada a partir dela: cerca de 0,01 dB a 8 GHz.

### Changed
- O sintetizador das cadeias é o ADF4371, a peça da placa. A Fig. 13 do datasheet é igual à do ADF4372, por isso os
  níveis não mudam. As cadeias guardadas com o nome anterior passam para o novo.
- As cadeias de exemplo têm o PGB1010402 nas duas antenas, em vez do ESD106-B1-W0201. A potência nas antenas e o ganho
  do RX sobem 0,1 a 0,2 dB, e o AGC passa a resolver toda a banda com Pin de −60 dBm em valores típicos.
- Atenuação TX por omissão de 6,5 dB, a menor atenuação fixa que o firmware aceita, em vez de 0 dB.

## [1.6.1] - 2026-12-25

### Fixed
- Página web: os links do menu abrem bem num separador novo, e a lista de páginas que não cabem no menu usa a letra
  do resto da página.

## [1.6.0] - 2026-12-25

### Added
- Página web em https://jorges15.github.io/sirfa-rf-budget/ : a ferramenta corre no browser (stlite), sem servidor.
  Publicada pelo GitHub Actions a cada alteração no `main` (pasta `web/`, workflow `pages.yml`). Os presets ficam
  guardados no browser.
- Interface em inglês (por omissão) e em português. A língua muda na barra lateral ou, na página web, no cabeçalho;
  `?lang=pt` abre em português. As exportações saem na língua escolhida.
- Teste das páginas nas duas línguas, incluindo que os números são iguais e que mudar a língua mantém os parâmetros.

### Changed
- Código formatado com o ruff (118 colunas). Os cálculos não mudaram.
- Em ecrãs pequenos a barra lateral começa fechada.

## [1.5.0] - 2026-12-07

Cadeia alinhada com o esquema SIRFA_RF v0.7 (relatório v3).

### Added
- Porta isolada do FPC06076 com o 2.º AD8318 («Detetor TX isolado»): nível = fuga direta da entrada + onda
  refletida pela antena (novo parâmetro «Return loss da antena TX», 10 dB por omissão: pressuposto, antenas por escolher). Aparece no
  diagrama (interface 23), no Balanço (total e as duas componentes) e nas Verificações (gama do AD8318 e
  refletida acima da fuga direta).
- ESD106-B1-W0201 na biblioteca: perda típica da Figure 9 do datasheet digitalizada (≈ 0,13 dB a 4 GHz,
  0,21 dB a 8 GHz). Substitui a «Proteção ESD» a 0 dB nas cadeias TX e RX de exemplo.
- Caminho «auto» no filtro comutado (TX e RX): LFCN-6000D+ até à frequência de comutação (6 GHz por omissão)
  e bypass acima, por frequência (gama válida pelos datasheets do LFCN-6000D+ e do LFCW-8000+: 5,5–6 GHz).
  Passa a ser o caminho por omissão. A banda de ruído RX segue o caminho em cada
  frequência. A Resposta TX compara auto, filtros e bypass.
- sirfa/dados/fpc06076.csv e gerar_fpc06076.py (extração do FPC06076_Data.s4p da Knowles).

### Changed
- FPC06076 com os dados do S4P do fabricante em vez de três leituras do gráfico: perda típica 0,17–0,28 dB
  (máx. 0,3 dB), acoplamento típico 20,8–21,9 dB (banda 20–22 dB). O .s4p numera as portas de outra forma
  (acoplada = 3); os pinos seguem a configuração 1 do datasheet, a mesma do esquema v0.7.
- PMA3-14LN+: a fonte indica que os valores do datasheet já incluem as bobinas de polarização de 900 nH (Fig. 1).
- Os exemplos guardados no presets.json por versões anteriores são substituídos (versão 5).

## [1.4.0] - 2026-12-06

### Added
- Acoplador FPC06076 (Knowles, SMT soldável) na biblioteca: linha principal 0,3 dB máx., porta acoplada
  20–22 dB com típico de leituras aproximadas do gráfico do datasheet, return loss mín. 15 dB.

### Changed
- «TX principal» passa a usar o FPC06076 em vez do FPC06152; os exemplos guardados por versões anteriores
  são substituídos.

## [1.3.1] - 2026-12-03

### Fixed
- LFCN-6000D+ com os dados do datasheet (REV. D): perda típica da tabela a +25 °C, máximo 1,2 dB até 6 GHz,
  return loss a partir do VSWR. Deixa de entrar com 0 dB.
- LFCW-8000+ passa a usar o datasheet (REV. OR) em vez dos pontos do S2P: típico e return loss da tabela,
  máximo 2,3 dB até 8 GHz.

## [1.3.0] - 2026-12-03

### Changed
- Cadeias de exemplo atualizadas para o diagrama de blocos v34:
  - TX: amplificador PMA3-14LN+ (em vez do HMC8410) e sem bias-tees;
  - TX e RX: passa-baixo LFCW-8000+ fixo antes do filtro comutado;
  - filtro comutado = 2× ADRF5019 com LFCN-6000D+ (passa-baixo 6 GHz) ou bypass (antes HFCN-3800+ + LFCW-8700+).
- Diagrama de blocos com o filtro comutado em três caixas (switch, filtro/bypass, switch) e a numeração das
  interfaces do v34 (1–10 TX, 11–20 RX, 21 porta acoplada, 22 RX_OUT); o Balanço usa a mesma numeração.
- Banda de ruído RX por omissão: 0,05–6 GHz no caminho «filtros» e 9 GHz em bypass (já não há passa-alto).
- Os exemplos guardados no presets.json por versões anteriores são substituídos pelos novos.

### Added
- LFCW-8000+ na biblioteca (típico do S2P a +25 °C; sem perda máxima no projeto).
- LFCN-6000D+ na biblioteca, **sem dados**: perda 0 dB [assunção] e aviso; zona acima de 6 GHz assinalada
  na Resposta TX como inválida no caminho «filtros».

## [1.2.0] - 2026-11-27

### Added
- «Resposta TX»: opção «Fixar escala» que congela os eixos Y (saída, detetor e amplificador) para comparar
  parâmetros na mesma escala; os limites podem ser ajustados.
- «Resposta TX» (AGC desligado): tabela com a contribuição de cada bloco para a largura da banda mín./máx.
- Diagrama de blocos: a caixa do detetor TX mostra o acoplamento típico da porta acoplada a f1 / f2.

### Changed
- AGC TX em malha fechada: o AGC passa a corrigir pela leitura do detetor TX (alvo convertido com o
  acoplamento típico), como o firmware fará. Nos casos mín./máx. a saída herda o erro do acoplamento (20–22 dB),
  por isso o erro ao alvo deixa de ser quase nulo nesses casos.
- Gama do AD8318 com os limites superior e inferior a tracejado em todos os gráficos.

### Fixed
- Banda mín./máx. com o AGC TX ligado: a área sombreada cruzava-se quando os casos mín. e máx. trocavam de
  lado; agora é a envolvente ponto a ponto (inclui o típico).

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
