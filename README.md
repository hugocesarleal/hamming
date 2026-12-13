<p align="center">
  <img src="docs/marca/hamming-logo.svg" alt="Hamming" width="360">
</p>

<p align="center">
  <b>Provas embaralhadas no PC. Correção no celular.</b><br>
  Sem servidor, sem nuvem, sem assinatura.
</p>

---

O **Hamming** gera provas de múltipla escolha com uma versão diferente para cada aluno e
corrige as folhas de respostas pela câmera do celular. O gabarito de cada versão vai cifrado
num QR Code impresso na própria folha: nada depende de servidor ou de conexão.

> O nome vem da **distância de Hamming**, o número de posições em que duas sequências
> diferem — exatamente o que a correção mede entre as respostas do aluno e o gabarito.

## Recursos

**No PC**
- Banco de questões com múltipla escolha, verdadeiro ou falso, associação de colunas,
  ordenação e questões abertas, com imagens, fórmulas LaTeX e formatação de texto.
- Uma versão por aluno, com questões e alternativas embaralhadas e o nome do aluno impresso
  quando a turma está cadastrada.
- PDF pronto para impressão, colorido ou em preto e branco, frente e verso, com o mesmo
  número de páginas para todos os alunos.
- Correção pelas fotos das folhas, tiradas com qualquer celular (inclusive iPhone): notas,
  conferência linha a linha sobre a foto, questões abertas, anulação, acerto por questão e
  planilha CSV.
- Etiquetas, busca em tudo, duplicação de provas e modo escuro.
- Backup completo em arquivo ou em um repositório privado do GitHub.

**No celular (Android)**
- Correção pela câmera ou por fotos da galeria, inclusive a turma inteira de uma vez.
- Notas da turma, lançamento das questões abertas e ajuste manual da leitura.
- Anulação de questões com recálculo de todas as versões.
- Estatísticas por questão e exportação de notas em CSV.
- Histórico com exportação e importação entre aparelhos.

**Segurança**
- Gabarito cifrado com AES-256-GCM e um código de 12 caracteres por prova. O QR não revela
  nada a quem o escanear sem o código.
- O app do PC só aceita conexões do próprio computador.

## Download

Baixe a versão mais recente em [Releases](https://github.com/hugocesarleal/hamming/releases):

| Arquivo | Para |
|---|---|
| `Hamming-X.Y.Z-instalador.exe` | Windows 10 ou 11. Não exige Python nem permissão de administrador. |
| `Hamming-X.Y.Z-x86_64.AppImage` | Linux 64 bits (Ubuntu 22.04, Mint 21, Debian 12, Fedora 36 ou mais recentes). |
| `hamming-X.Y.Z.apk` | Android 8.0 ou mais recente. |

O app do PC verifica atualizações ao iniciar e pode instalá-las pela página
**Atualizações**. Os dados ficam em `Documentos\Hamming` (no Linux, `Hamming` na pasta de
documentos) e são mantidos em atualizações e desinstalações.

**Linux:** guarde o AppImage numa pasta fixa (por exemplo, `~/Aplicativos`), marque
"Permitir execução como programa" nas propriedades do arquivo (ou `chmod +x`) e abra com dois
cliques. Na primeira vez, o Hamming aparece no menu de aplicativos.

## Desenvolvimento

| Pasta | Conteúdo |
|---|---|
| [`desktop/`](desktop/) | app do PC (Python, FastAPI, Typst) |
| [`android/`](android/) | app do celular (Kotlin, Jetpack Compose) |
| [`spec/`](spec/) | contrato entre PC e celular: [formato do QR](spec/formato-qr.md), [layout da folha](spec/layout-folha.md) e vetores de teste |
| [`docs/`](docs/) | [arquitetura](docs/ARQUITETURA.md), [releases](docs/RELEASES.md) e [marca](docs/marca/) |

### App do PC

Requer Python 3.11 ou mais recente.

```powershell
cd desktop
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m pytest
.venv\Scripts\python -m hamming
```

O app abre em `http://127.0.0.1:8765`. A pasta de dados pode ser trocada com a variável
`HAMMING_DADOS`. Na raiz do repositório, `Iniciar Hamming.bat` prepara o ambiente e cria um
atalho na área de trabalho.

O instalador é gerado por `desktop\instalador\construir.ps1` (PyInstaller e
[Inno Setup 6](https://jrsoftware.org/isdl.php)). O AppImage é gerado no Linux por
`desktop/instalador/linux/construir.sh`; a cada release publicada, o GitHub Actions
(`.github/workflows/linux.yml`) monta, testa e anexa o AppImage.

Os vetores de `spec/vetores/` são gerados por `python tests/gerar_vetores.py` e só devem
mudar junto com a especificação.

### App do celular

Ver [android/README.md](android/README.md).

## Versões

Versionamento semântico; histórico no [CHANGELOG](CHANGELOG.md) e processo em
[docs/RELEASES.md](docs/RELEASES.md).

## Licença

Copyright © 2026 Hugo Leal. Software livre sob a
[GNU General Public License, versão 3](LICENSE) (GPL-3.0), com os termos adicionais de
[NOTICE](NOTICE): pode usar, estudar, modificar e redistribuir, desde que as versões
redistribuídas também sejam GPL-3.0 com o código-fonte disponível.

Termos adicionais: toda folha de respostas mantém a indicação *"Gerado por Hamming © Hugo
Leal"* (também na 1ª linha do QR); versões modificadas devem ser identificadas como tais; o
nome "Hamming" e o logotipo não são licenciados como marca.
