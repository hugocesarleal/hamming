# Changelog

Todas as mudanças relevantes do Hamming. Formato baseado em
[Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/); versões em
[SemVer](https://semver.org/lang/pt-BR/) (ver [docs/RELEASES.md](docs/RELEASES.md)).

## [Não lançado]

### Adicionado
- Nome **Hamming** e logotipo (`docs/marca/`).
- Aviso obrigatório "Gerado por Hamming © Hugo Leal" no rodapé de toda folha de
  respostas (região "rodapé" no layout v1).
- Linha de autoria em texto aberto no QR ("Gerado por Hamming © Hugo Leal"), também
  autenticada na cifra (AAD).
- Planejamento da exportação do PDF em preto e branco ou colorido, com tratamento de
  imagens no modo P&B.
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

[Não lançado]: https://github.com/hugocesarleal/hamming/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/hugocesarleal/hamming/releases/tag/v0.1.0
