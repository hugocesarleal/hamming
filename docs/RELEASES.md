# Versões e releases

## Numeração

[Versionamento semântico](https://semver.org/lang/pt-BR/): `MAJOR.MINOR.PATCH`.

| Parte | Quando sobe | Exemplo |
|---|---|---|
| `MINOR` | ao concluir uma fase do roteiro (enquanto estivermos em `0.x`) | fase 2 → `v0.2.0` |
| `PATCH` | correções e ajustes sem nova funcionalidade | `v0.2.1` |
| `MAJOR` | `1.0.0` quando o fluxo completo funcionar (gerar no PC → corrigir no celular). Depois disso, só em mudança incompatível | `v2.0.0` |

O PC e o Android compartilham o mesmo número de versão. Uma release sempre contém os dois
apps compatíveis entre si.

### Versões do contrato (independentes)

O formato do QR (hoje `GP2`, desde a v0.5.0) e o layout da folha (hoje v2) têm versão
própria, em `spec/`. Uma mudança incompatível cria um novo formato (`GP3`) ou layout, e o app
continua lendo as folhas antigas (o `GP2` ainda lê o `GP1`).
Folhas já impressas nunca podem deixar de ser corrigidas.

## Commits

- Mensagens no padrão [Conventional Commits](https://www.conventionalcommits.org/pt-br/):
  `feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `chore:`, com escopo opcional
  (`feat(android): …`).
- Um commit por passo concluído, enviado para o GitHub em seguida.
- Autoria exclusiva de Hugo Leal. Sem coautorias.

## Como fazer uma release

1. Garantir que os testes passam (`pytest` no desktop; testes do Android quando existirem).
2. Atualizar a versão em:
   - `desktop/pyproject.toml` e `desktop/hamming/__init__.py`
   - `android/app/build.gradle.kts` (`versionName` e `versionCode`), quando existir
3. Mover as entradas de `## [Não lançado]` do [CHANGELOG](../CHANGELOG.md) para a nova
   versão, com a data.
4. Commit `chore(release): vX.Y.Z`.
5. Tag anotada: `git tag -a vX.Y.Z -m "vX.Y.Z — resumo"` e `git push --follow-tags`.
6. Criar a release no GitHub com as notas do CHANGELOG:
   `gh release create vX.Y.Z --title "vX.Y.Z — resumo" --notes-file <notas>`
7. Anexar os artefatos, quando existirem:
   - **PC:** o instalador para Windows (`desktop\instalador\construir.ps1`, que roda o
     PyInstaller e o Inno Setup 6 e gera `desktop\dist\Hamming-X.Y.Z-instalador.exe`) e o
     pacote Python (`.whl`)
     - O nome do instalador tem de ser exatamente `Hamming-X.Y.Z-instalador.exe`: é por ele
       que o app do PC acha a versão nova (aviso "Saiu a versão…" e página **Atualizações**).
       O app compara a tag `vX.Y.Z` com a própria versão, lê as notas da release (Markdown
       simples) e confere o SHA-256 do download com o que o GitHub informa.
   - **Android:** APK assinado

Releases `0.x` são marcadas como *pre-release* no GitHub.
