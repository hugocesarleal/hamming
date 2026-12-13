# Versões e releases

## Numeração

[Versionamento semântico](https://semver.org/lang/pt-BR/): `MAJOR.MINOR.PATCH`.

| Parte | Quando sobe |
|---|---|
| `MAJOR` | mudança incompatível |
| `MINOR` | funcionalidade nova |
| `PATCH` | correções e ajustes |

O PC e o Android compartilham o número de versão: cada release traz os dois apps,
compatíveis entre si.

### Versões do contrato

O formato do QR (atualmente `GP3`) e o layout da folha (atualmente v3) têm versão própria,
em `spec/`. Uma mudança incompatível gera um novo formato ou layout, e os apps continuam lendo
os anteriores: uma folha já impressa sempre pode ser corrigida.

## Commits

- [Conventional Commits](https://www.conventionalcommits.org/pt-br/) em português: `feat:`,
  `fix:`, `docs:`, `test:`, `refactor:`, `chore:`, com escopo opcional (`feat(android): …`).
- Autoria exclusiva de Hugo Leal, sem coautorias.

## Publicação

1. Testes do PC (`pytest`) e do núcleo Android (`gradlew :nucleo:test`) passando.
2. Versão atualizada em `desktop/pyproject.toml`, `desktop/hamming/__init__.py` e
   `android/app/build.gradle.kts` (`versionName` e `versionCode`).
3. Entradas de `## [Não lançado]` do [CHANGELOG](../CHANGELOG.md) movidas para a nova versão,
   com a data.
4. Commit `chore(release): vX.Y.Z` e tag anotada `vX.Y.Z`, enviados com `git push --follow-tags`.
5. Release no GitHub com as notas do CHANGELOG e os arquivos:
   - `Hamming-X.Y.Z-instalador.exe`, gerado por `desktop\instalador\construir.ps1`
     (PyInstaller e Inno Setup 6);
   - `Hamming-X.Y.Z-x86_64.AppImage`, anexado automaticamente pelo GitHub Actions
     (`.github/workflows/linux.yml`) alguns minutos depois de a release ser publicada;
   - `hamming-X.Y.Z.apk`;
   - `hamming-X.Y.Z-py3-none-any.whl`.

O nome do instalador deve ser exatamente `Hamming-X.Y.Z-instalador.exe`, e o do AppImage,
`Hamming-X.Y.Z-x86_64.AppImage`. O app do PC usa a
tag `vX.Y.Z` para comparar versões, mostra as notas da release e só abre o instalador se o
SHA-256 baixado for igual ao informado pelo GitHub.
