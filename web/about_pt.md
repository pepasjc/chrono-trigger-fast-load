### O que este patch faz

Este patch reduz drasticamente os tempos de carregamento de **Chrono Trigger** no PlayStation 1, com suporte às versões **USA (`SLUS-01363`)** (*Final Fantasy Chronicles*) e **Japão (`SLPS-02430`)**:

- **Menu de Pausa Instantâneo**: Abre instantaneamente (0 quadros pretos) em vez de 5,5 s usando um menu nativo residente montado a partir dos gráficos, fontes (inglês ou japonês) e tabelas originais do seu próprio disco (pressione **SELECT** ou escolha **SAVE** em um Save Point / Mapa-Múndi para abrir o menu original de Memory Card).
- **Batalhas, Mapas e Mapa-Múndi 2,5x–3x mais rápidos**: Overlays, mapas, músicas e sprites são comprimidos em DEFLATE, descomprimidos em streaming por um decodificador MIPS R3000A otimizado à mão e reorganizados no disco para minimizar seeks do leitor de CD.

### Um único disco para todas as plataformas

- **PS1 Real (2 MB de RAM)** — CD-R, PSIO, XStation e emuladores padrão.
- **Emuladores e FPGA com 8 MB de RAM** — detecta automaticamente 8 MB de RAM (DuckStation / SwanStation / MiSTer) e ativa um mega-cache de 6 MB para transições quase instantâneas.
- **PS2 POPStarter (OPL)** — inicia e é jogável, mas com problemas conhecidos na 1.0: o menu de pausa é o original (não o menu instantâneo) e o jogo engasga sempre que carrega do disco (ao abrir um diálogo, ao trocar de sala). Use um PS1, MiSTer ou emulador para o patch completo.

### O que você precisa

Uma cópia Redump limpa `.bin` (`MODE2/2352`) de uma das versões suportadas (detecção automática):

- **USA — Final Fantasy Chronicles - Chrono Trigger (`SLUS-01363`)**
  - Tamanho: **547.470.336 bytes**
  - SHA-1: `7cc5ae691eeb92584d74db45be4d971bc6bb3366`
- **Japão — Chrono Trigger (`SLPS-02430`)**
  - Tamanho: **610.367.520 bytes**
  - SHA-1: `af9a47c3aaf72581c1d57eb23b52b7124e47d429`

### Privacidade e legalidade

Tudo roda localmente no seu navegador. Sua imagem de disco nunca é enviada a nenhum servidor e esta página contém **zero arquivos protegidos por direitos autorais** — todos os sprites, retratos, fontes e tabelas são extraídos diretamente do seu próprio disco durante a montagem.

Código-fonte e documentação completa: [github.com/pepasjc/chrono-trigger-fast-load](https://github.com/pepasjc/chrono-trigger-fast-load)
