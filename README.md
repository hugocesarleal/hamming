<p align="center">
  <img src="docs/marca/hamming-logo.svg" alt="Hamming" width="360">
</p>

<p align="center">
  <b>Gere provas embaralhadas no PC. Corrija com o celular.</b><br>
  Sem servidor, sem nuvem, sem mensalidade: tudo roda no seu computador e no seu Android.
</p>

---

**Hamming** gera provas de múltipla escolha em que cada aluno recebe uma versão diferente
(ordem das questões e das alternativas embaralhadas). No alto da 1ª página de cada prova vai
o gabarito do aluno, com um QR Code. Na hora de corrigir, você aponta o celular para o
gabarito e recebe a nota na hora.

> O nome vem da **distância de Hamming**, o número de posições em que duas sequências
> diferem. É exatamente o que a correção mede entre as respostas do aluno e o gabarito.
> No logo, as bolinhas em coral são essa diferença: d = 2.

## Como funciona

```
        PC (navegador)                         papel                    celular (Android)
┌──────────────────────────────┐                                ┌──────────────────────────────┐
│ cadastra turmas e questões   │      ┌──────────────────┐      │ lê o QR → identifica a prova │
│ gera N versões embaralhadas  │ ───► │ caderno + folha  │ ───► │ lê a folha pelos 4 cantos    │
│ exporta o PDF (P&B ou cor)   │      │ de respostas c/QR│      │ mostra a nota na hora        │
└──────────────────────────────┘      └──────────────────┘      └──────────────────────────────┘
```

- **Gabarito dentro do QR, cifrado.** Cada prova tem um código de 12 caracteres
  (AES-256-GCM). O celular pede o código na primeira folha da prova e depois corrige as
  outras direto. Um aluno que escanear o QR não vê nada. O QR leva a logo do Hamming no centro.
- **Uma versão por aluno.** Com a turma cadastrada, cada folha já sai com o nome do aluno.
  Sem turma, o aluno escreve o nome e o app guarda a foto do campo.
- **Questão anulada depois da prova?** Anule a questão original no app e todas as versões
  são recalculadas.
- **Impressão preto e branco de verdade.** Ao exportar, escolha P&B ou colorido. No P&B o
  Hamming converte e trata as imagens antes de mandar para a impressora.
- **Fórmulas em LaTeX.** Escreva `\(\frac{1}{2}\)` no enunciado ou nas alternativas, ou use o
  botão "Inserir fórmula", com atalhos e prévia. No PDF sai como fórmula de livro.
- **Busca** de provas, questões, turmas e alunos, sem se preocupar com acentos.
- **Backup no GitHub.** O banco de questões vai para um repositório privado seu e volta em
  outro computador.
- **Histórico no celular.** Correções agrupadas por prova, com média, foto e tabela.
- **Notas da turma no celular.** Alunos em ordem alfabética, aviso de aluno repetido,
  leitura corrigida à mão com um toque e planilha de notas para o Excel ou o Google
  Planilhas.

## Situação

Em desenvolvimento. Veja o [CHANGELOG](CHANGELOG.md).

| Fase | Entrega | Situação |
|---|---|---|
| 1 | Especificação + núcleo Python (QR cifrado, layout, embaralhamento, correção) | ✅ `v0.1.0` |
| 2 | App do PC: turmas, questões, provas e PDF | ✅ `v0.2.0` |
| 3 | Núcleo Kotlin (mesmos vetores de teste) | ✅ `v0.3.0` |
| 4 | Leitura da folha pela câmera e pela galeria (Kotlin + ZXing) | ✅ `v0.4.0` |
| 5 | Telas do app: chaves, correção, notas | ✅ `v0.5.0` |
| 6 | Anulação, pesos e estatísticas por questão | ✅ `v0.6.0` |
| 7 | Instalador, aviso de versão nova, backup completo, modo escuro e correção em lote | ✅ `v0.7.0` |

## Estrutura

| Pasta | Conteúdo |
|---|---|
| [`docs/`](docs/) | [arquitetura](docs/ARQUITETURA.md), [releases](docs/RELEASES.md) e [marca](docs/marca/) |
| [`spec/`](spec/) | contrato entre PC e celular: [formato do QR](spec/formato-qr.md), [layout da folha](spec/layout-folha.md) e vetores de teste |
| [`desktop/`](desktop/) | app do PC (Python, FastAPI, Typst) |
| [`android/`](android/) | app de correção (Kotlin) |

## Usar o app do PC

**Com o instalador (mais fácil):** baixe `Hamming-X.Y.Z-instalador.exe` na
[release](https://github.com/hugocesarleal/hamming/releases) e dê dois cliques. Não precisa
de Python nem de permissão de administrador: o Hamming vai para a pasta de programas do
usuário, com atalho no menu Iniciar (e, se quiser, na área de trabalho). Desinstala-se pelas
Configurações do Windows; os dados em `Documentos\Hamming` continuam lá. Ao abrir, o Hamming
confere no GitHub se saiu versão nova e avisa; em **Atualizações** (rodapé) dá para baixar e
instalar direto, ou desligar essa procura.

**Pela pasta do projeto:** dê dois cliques em **`Iniciar Hamming.bat`**, na pasta do projeto. Na primeira vez ele
prepara o Python do programa (`desktop\.venv`, precisa do Python 3.11+ e de internet).
Sempre que não houver o atalho **Hamming** na área de trabalho (nunca criado ou apagado),
ele oferece criá-lo, com o ícone do programa. O atalho abre o Hamming sem janela preta. Se
ele já estiver aberto, só abre o navegador de novo. Para fechar, use **Encerrar o Hamming**
no rodapé. Para refazer o atalho à mão: `desktop\scripts\criar-atalho.ps1`.

Pelo terminal, com a janela das mensagens:

```powershell
cd desktop
.venv\Scripts\python -m hamming
```

O navegador abre em `http://127.0.0.1:8765`. O app só aceita conexões do próprio PC. Os
dados ficam em `Documentos\Hamming` (troque com a variável `HAMMING_DADOS`).

Para montar o instalador (precisa do [Inno Setup 6](https://jrsoftware.org/isdl.php)):
`powershell -ExecutionPolicy Bypass -File desktop\instalador\construir.ps1`. Ele gera
`desktop\dist\Hamming\Hamming.exe` (PyInstaller) e `desktop\dist\Hamming-X.Y.Z-instalador.exe`.

## Desenvolvimento (desktop)

Requer Python 3.11+.

```powershell
cd desktop
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m pytest
```

Os vetores de `spec/vetores/` são gerados com `python tests/gerar_vetores.py`. Regenere
somente quando a especificação mudar de propósito.

## Versões

Versionamento semântico, com uma versão por fase concluída. Detalhes em
[docs/RELEASES.md](docs/RELEASES.md).

## Licença

Copyright © 2026 Hugo Leal. **Todos os direitos reservados.** Nenhuma licença de uso,
cópia ou modificação é concedida sem autorização por escrito. Veja [LICENSE](LICENSE).

Toda folha de respostas gerada traz o aviso *"Gerado por Hamming © Hugo Leal"*.
