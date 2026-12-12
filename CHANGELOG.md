# Changelog

Todas as mudanças relevantes do Hamming. Formato baseado em
[Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/); versões em
[SemVer](https://semver.org/lang/pt-BR/) (ver [docs/RELEASES.md](docs/RELEASES.md)).

## [Não lançado]

## [0.3.0] — 2026-12-12

Fase 3: núcleo Kotlin do app Android, mais novos tipos de questão e a nova identidade visual.

### Adicionado
- Projeto Android em `android/`: módulo `nucleo` (Kotlin puro) que lê o QR GP1, calcula
  `layout(q, a)` e corrige a folha, conferido pelos mesmos vetores de `spec/vetores/` que o
  Python; teste instrumentado confirma a criptografia no próprio Android. Módulo `app` com
  uma tela de teste do QR, no tema lousa e com o ícone novo.
- Linguagem visual "Editorial com lousa" no app do PC, com as telas redesenhadas.
- Novos tipos de questão: **verdadeiro ou falso**, **associação de colunas**, **ordenação**
  e **aberta**.
  - As abertas vão sempre para o início do caderno, na mesma ordem em todas as versões,
    com linhas para a resposta. A nota delas é lançada à mão depois da leitura da folha.
  - Associação e ordenação ocupam uma linha da folha por item (`5a`, `5b`…) e valem
    crédito parcial.
  - O PDF do professor mostra o gabarito como o aluno marca (`B`, `V`, `213`) e lista as
    abertas.

### Alterado
- Fontes (IBM Plex Sans, IBM Plex Mono e Source Serif 4, licença OFL) embutidas no app: a
  interface não depende mais da internet nem do Google Fonts.
- Logo, ícones e destaques do PDF migram do azul-tinta para a paleta lousa, giz e
  terracota. O logotipo passa a usar Source Serif 4.
- Contrato: campos opcionais `r`, `u` e `d` no QR e regra de correção por linha
  (`spec/formato-qr.md`, `spec/layout-folha.md`). Provas só de múltipla escolha geram o
  mesmo QR de antes. Novos vetores em `spec/vetores/`.
- Bancos de dados antigos ganham as colunas novas sozinhos, ao abrir o app.

## [0.2.0] — 2026-12-12

Fase 2: o app do PC.

### Adicionado
- App local (`python -m hamming`), aberto no navegador e ouvindo só em `127.0.0.1`.
- Turmas com lista de alunos colada da planilha.
- Banco de questões: até 6 alternativas, alternativas fixas, imagem, etiquetas e
  formatação Typst opcional (fórmulas), validada ao salvar.
- Montagem da prova: questões com posição e peso, turma ou número de versões, chave
  sugerida, nota máxima e embaralhamento.
- PDF dos alunos com Typst: caderno com a versão de cada aluno e a folha de respostas
  no layout v1 (marcadores, QR, nome, bolhas e o rodapé de autoria).
- Exportação em **preto e branco** (o Hamming trata as imagens: fotos com contraste e
  nitidez ajustados, cores diferentes em cinzas diferentes nos diagramas) ou
  **colorida**. O app lembra a última escolha.
- Impressão frente e verso: cada prova começa em folha nova.
- PDF do professor com a chave e o gabarito de cada versão.
- Testes que medem os marcadores no PDF renderizado e leem o QR impresso no pior caso
  (75 questões, nome longo) a 150 dpi.
- Nome **Hamming** e logotipo (`docs/marca/`).
- Aviso obrigatório "Gerado por Hamming © Hugo Leal" no rodapé de toda folha de
  respostas (região "rodapé" no layout v1).
- Linha de autoria em texto aberto no QR ("Gerado por Hamming © Hugo Leal"), também
  autenticada na cifra (AAD).
- `LICENSE` (todos os direitos reservados), README e esquema de releases.

### Alterado
- Pacote Python renomeado de `gerador_provas` para `hamming`.
- **Incompatível:** o texto do QR `GP1` passa a ter duas linhas (autoria + carga) e o AAD
  inclui a autoria. QRs gerados pela `v0.1.0` não são mais aceitos. Nenhuma folha tinha
  sido impressa e o app Android ainda não existe, então o prefixo continua `GP1`.

## [0.1.0] — 2026-12-12

Fase 1: especificação e núcleo Python.

### Adicionado
- Arquitetura: app Python no PC, app Kotlin no Android, sem servidor.
- Formato `GP1` do QR: gabarito cifrado com AES-256-GCM e chave PBKDF2 por prova.
- Layout v1 da folha de respostas com 4 marcadores de canto.
- Embaralhamento determinístico de questões e alternativas, com posições fixas.
- Correção com pesos, questões anuladas e anulação depois da impressão.
- Vetores de teste em `spec/vetores/` para o app Android.

[Não lançado]: https://github.com/hugocesarleal/hamming/compare/v0.3.0...HEAD
[0.3.0]: https://github.com/hugocesarleal/hamming/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/hugocesarleal/hamming/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/hugocesarleal/hamming/releases/tag/v0.1.0
