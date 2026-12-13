# Arquitetura — Hamming

**Hamming** é uma ferramenta para gerar provas de múltipla escolha com questões e alternativas
embaralhadas e corrigi-las pelo celular. Sem servidor na nuvem: tudo roda no PC do
professor e no celular Android.

O nome vem da **distância de Hamming**: o número de posições em que duas sequências
diferem. É exatamente o que a correção mede entre as respostas do aluno e o gabarito.

Copyright © 2026 Hugo Leal. Software livre sob a GPL-3.0 (ver `LICENSE` e `NOTICE`).

## Visão geral

```
┌──────────────────── PC (Python) ────────────────────┐          ┌──────────── Android (Kotlin) ────────────┐
│ servidor local (FastAPI) aberto no navegador        │          │ 1. lê o QR Code da folha                 │
│  • turmas e alunos                                  │  papel   │ 2. usa a chave da prova (pede só 1 vez)  │
│  • banco de questões / provas                       │ ───────► │ 3. decifra o gabarito                    │
│  • gera N versões (embaralhamento com seed)         │          │ 4. lê a folha pelos 4 marcadores         │
│  • PDF: cadernos com o gabarito (QR) na 1ª página  │          │ 5. mostra a nota, professor confere      │
└─────────────────────────────────────────────────────┘          │ 6. lista de notas de todos da prova      │
                                                                 └──────────────────────────────────────────┘
```

- O único canal do PC para o celular é o **papel** (o QR Code impresso).
- Não há canal de volta. O professor passa as notas para a planilha dele; o app
  mostra a lista de notas de cada prova.

## Decisões

| Tema | Decisão |
|---|---|
| App do PC | Python, servidor local aberto no navegador |
| App do celular | Kotlin nativo (Android Studio) |
| Identificação da prova | QR Code ao lado da grade de respostas, num bloco no alto da 1ª página do caderno (layout v2; até a v1 era uma folha separada, de página inteira) |
| Fluxo de correção | Primeiro o QR (identifica a prova), depois as bolhas (4 marcadores nos cantos do bloco) |
| Gabarito | Dentro do QR, criptografado com **uma chave por prova**, gerada no PC ao criar a prova e válida para todas as folhas dela |
| Alunos | Dois modos: folha sem nome (o aluno preenche) ou turma cadastrada (nome impresso) |
| Notas | Ficam só no celular, com uma tela que lista todas as notas de uma prova |
| Autoria | "Gerado por Hamming © Hugo Leal" sai em dois lugares: em texto aberto na 1ª linha do QR (autenticado na cifra) e no rodapé de todo bloco de respostas |
| Impressão | Ao exportar o PDF, o professor escolhe **preto e branco** ou **colorido**; no P&B o próprio app converte e trata as imagens |

## Stack

### PC — `desktop/`

| Função | Biblioteca |
|---|---|
| Servidor web local | FastAPI + Uvicorn (abre o navegador sozinho ao iniciar) |
| Interface | Jinja2 + HTML e JavaScript puros (sem build de front-end nem bibliotecas baixadas) |
| Banco de dados | SQLite (via SQLModel) — um arquivo `.db` |
| PDF | Typst (pacote `typst` do pip, sem binário externo) |
| QR Code | `segno` (gera SVG, que vai direto para o Typst) |
| Tratamento de imagens | Pillow (conversão para P&B no modo de impressão) |
| Criptografia | `cryptography` (AES-GCM + PBKDF2) |

### Android — `android/`

| Função | Biblioteca |
|---|---|
| UI | Jetpack Compose |
| Câmera | CameraX |
| Leitura do QR | ZXing core (`com.google.zxing:core`, Java puro), dentro do `nucleo` |
| Leitura das marcações | Código próprio em Kotlin puro (`nucleo/.../leitura/`) |
| Banco local | Room |
| Criptografia | `javax.crypto`: AES/GCM/NoPadding; o PBKDF2-HMAC-SHA256 é feito à mão sobre `Mac`, para não depender do provedor |

Módulos: `nucleo/` é Kotlin puro (QR, layout, correção, leitor de JSON próprio, leitor da
folha), testado na JVM com os vetores de `spec/vetores/` e as fotos de `spec/amostras/`;
`app/` é o app Android, que depende do núcleo.

Anulação e estatísticas ficam no celular: o QR já traz `o` (questão original em cada
posição), então anular a questão original *k* vale para todas as versões sem reimprimir.
O app guarda as anuladas por `prova_id` no histórico e recorrige as folhas com elas;
`nucleo/Estatisticas.kt` calcula acerto e discriminação (27% melhores − 27% piores) por
questão original.

A leitura da folha começou planejada com OpenCV e ML Kit e acabou em Kotlin puro + ZXing:
a folha tem marcadores e posições fixas, então o problema é pequeno (limiar, manchas,
homografia, média de pixels). Sem biblioteca nativa o APK fica menor e todo o caminho
foto → nota roda nos testes da JVM, sem emulador.

## Contrato entre PC e celular — `spec/`

Python e Kotlin precisam concordar exatamente sobre dois pontos: o **formato do QR** e a
**posição de cada bolinha** na folha. Esse contrato fica em `spec/` com **vetores de teste**
(entradas e saídas esperadas, em JSON). Os testes dos dois lados leem os mesmos vetores;
se um lado mudar e o outro não, um teste quebra.

### Formato do QR (GP2; o GP1 continua sendo lido)

Texto do QR, em duas linhas:

```
Gerado por Hamming © Hugo Leal
GP2.<Base44 do binário abaixo>
```

- **Linha 1, autoria em texto aberto.** Qualquer leitor de QR mostra essa linha.
- A autoria também entra no dado autenticado da cifra. Remover ou trocar a linha, ou
  cifrar com outro nome, faz o app recusar a folha.

```
cabeçalho (em claro)
  provaId     8 bytes   aleatório, gerado ao criar a prova (serve também de salt)
  nonce      12 bytes   aleatório, um por folha
conteúdo cifrado (AES-256-GCM, cabeçalho usado como dado autenticado)
  corpo compacto + tag de 16 bytes
```

Os campos são versão, linhas, alternativas, gabarito, ordem original, nota máxima e, quando
houver, pesos, nome, turma, tipos de linha, linhas por questão e pesos das abertas. No GP2
eles vão **em bits**: 3 bits por resposta, poucos bits por número da ordem, números pequenos
em blocos de 7 bits. A carga vai em Base44, que cabe no modo alfanumérico do QR (5,5 bits
por caractere, contra 8 do modo byte). Resultado: QR ~3,5× menor que no GP1 (JSON + Base64).
Isso permite o nível de correção H e a **logo do Hamming no centro**, e mesmo assim o QR
ficou menos denso. Uma prova de 75 questões com nome e pesos é lida a 100 dpi; antes
precisava de 150.

Detalhes bit a bit em `spec/formato-qr.md`.

| Campo | Significado |
|---|---|
| `v` | número da versão (do caderno) |
| `q`, `a` | nº de questões e de alternativas — define o layout da grade |
| `g` | gabarito desta versão, já embaralhado (`X` = questão anulada) |
| `o` | questão original em cada posição — permite anular uma questão depois da impressão |
| `m` | nota máxima |
| `n`, `t` | nome do aluno e turma (ausentes na folha sem nome) |
| `p` | pesos por questão (ausente = todas valem igual) |

A especificação completa e normativa está em [`spec/formato-qr.md`](../spec/formato-qr.md).

**Chave:** `PBKDF2-HMAC-SHA256(chave da prova, salt = provaId, 200 000 iterações) → 32 bytes`.

Ciclo de vida da chave:

1. **Ao criar a prova (PC):** o app sugere uma chave aleatória fácil de digitar
   de 12 letras e números (ex.: `K7QM-2XPA-9TRD`; sem 0, O, 1, I e L). Você pode trocar por outra no mesmo formato. Ela é mostrada na tela da prova
   e numa página "só do professor" no PDF. Nunca vai nos cadernos dos alunos.
2. **Todas as folhas da prova** (todas as versões, todos os alunos) são cifradas com essa
   mesma chave.
3. **Na primeira folha corrigida (celular):** o app lê o `provaId` do QR, vê que não
   conhece a prova e pede a chave **uma única vez**.
4. **Todas as folhas seguintes** da mesma prova são decifradas direto, sem pedir nada. O
   app guarda a chave derivada associada ao `provaId`.
5. Ao escanear a folha de **outra prova**, o app pede a chave dessa outra prova (uma vez).
   Dá para ter várias provas ativas ao mesmo tempo.

- Chave errada → a tag do GCM falha → o app diz "chave incorreta" e pede de novo.
- Um aluno que escaneie o QR com outro app vê só texto sem sentido.
- Como o `provaId` fica em claro, o app sabe qual prova é antes de pedir a chave.

### Folha de respostas

```
 ■                                                    ■
   ┌──────┐  Nome: Maria Souza (ou linha em branco)
   │  QR  │  Turma: 1ºA     Prova: Avaliação 1  v17
   └──────┘
             01 (A)(B)(C)(D)(E)    11 (A)(B)(C)(D)(E)
             02 (A)(B)(C)(D)(E)    12 (A)(B)(C)(D)(E)
             ...
 ■                                                    ■
```

- Os 4 marcadores pretos definem o sistema de coordenadas (em mm). O celular corrige a
  perspectiva para esse retângulo e mede o preenchimento de cada bolinha nas posições
  calculadas.
- A posição das bolinhas vem de uma função determinística `layout(q, a)`, implementada em
  Python e em Kotlin e validada pelos vetores de teste em `spec/`.
- No canto inferior direito vai sempre, em ~6 pt, **"Gerado por Hamming © Hugo Leal"**
  (região "rodapé" de `spec/layout-folha.md`). Não é configurável.
- Na folha sem nome, o nome escrito pelo aluno fica no cabeçalho, fora do bloco lido. O
  campo "Aluno:" tem posição fixa em relação aos marcadores (título sempre numa linha), e o
  app recorta essa imagem com a mesma homografia do bloco quando a foto pega o cabeçalho
  ("Campo do nome" em `spec/layout-folha.md`).

### Exportação do PDF: preto e branco ou colorido

Ao exportar, o app pergunta como a prova será impressa:

- **Colorido:** o PDF sai como foi montado.
- **Preto e branco:** o próprio app gera um PDF já em tons de cinza. Isso evita que a
  impressora faça a conversão, que costuma deixar imagens coloridas escuras, borradas ou
  com cores diferentes virando o mesmo cinza.

O tratamento no modo preto e branco:

| Conteúdo | Tratamento |
|---|---|
| Texto, fórmulas, linhas | Cor → preto puro (texto colorido não vira cinza-claro ilegível) |
| Fotos | Escala de cinza por luminância (Rec. 709), ajuste automático de níveis (corta 1% dos extremos), leve aumento de contraste e nitidez (unsharp mask) |
| Diagramas, gráficos, prints de tela | Detectados por poucas cores distintas. Escala de cinza com **cores diferentes mapeadas para cinzas bem separados**, para que vermelho e verde não virem o mesmo cinza; fundos quase brancos viram branco puro |
| Imagens com fundo claro | Fundo levado a branco puro, para economizar toner e não sair "sujo" |

- Feito com Pillow antes de entregar as imagens ao Typst; o tema do Typst também tem uma
  variante P&B (cores de destaque → preto/cinzas).
- A prévia na tela mostra exatamente o que vai sair, para o professor conferir antes de
  imprimir.
- O bloco de respostas já é P&B por natureza (marcadores, bolinhas, QR) e sai igual nos
  dois modos.
- A escolha fica salva como padrão da próxima exportação.

### Leitura da folha (Android)

Detalhes em `spec/layout-folha.md`, seção Leitura.

1. Achar os 4 marcadores (manchas quadradas, pretas, nos cantos do bloco) e a orientação pelo QR.
2. Transformação de perspectiva (homografia) do retângulo padrão para a foto.
3. Para cada bolinha: quanto mais escura que o papel em volta.
4. Para cada questão: 1 marcada → resposta; 0 → em branco; 2+ → dupla marcação (zera).
5. Mostrar a leitura sobre a foto e salvar no histórico. O professor corrige qualquer linha
   tocando nela na tabela; a correção fica guardada por cima da leitura.

## Modelo de dados (PC)

```
Turma(id, nome)                  Aluno(id, turma_id, nome, número)
Questao(id, enunciado, imagem?, tags)
Alternativa(id, questao_id, texto, correta, posição_fixa)
Prova(id, provaId, título, data, turma_id?, nº_versões, seed, chave)
ProvaQuestao(prova_id, questao_id, ordem, peso, embaralhar_alternativas)
```

- `chave` é a chave da prova, guardada no banco local do PC para você consultá-la e para
  reimprimir folhas com a mesma chave.
- `posição_fixa` serve para alternativas como "todas as anteriores", que não podem mudar
  de lugar.
- A versão `k` de uma prova é sempre gerada pela seed `(seed, k)`. Reimprimir a versão 17
  gera exatamente a mesma prova.

## Modelo de dados (Android)

```
ProvaConhecida(provaId, chave_derivada, apelido)
Correcao(id, provaId, versão, nome?, turma?, imagem_nome?, respostas, acertos, nota, data)
```

Tela "Notas da prova": lista de todas as `Correcao` de um `provaId`, ordenada por nome,
com média da turma. Se o mesmo aluno for corrigido duas vezes, o app avisa.

## Estrutura do repositório

```
hamming/
├── docs/        ARQUITETURA.md, RELEASES.md, marca/ (logo)
├── spec/        formato-qr.md, layout-folha.md, vetores/*.json
├── desktop/     app Python (FastAPI)
└── android/     projeto Android Studio (Kotlin)
```

## Fases

1. **spec + núcleo Python:** formato do QR, criptografia, `layout(q, a)`, embaralhamento
   e vetores de teste.
2. **Gerador no PC:** turmas, questões, provas e o PDF (cadernos + folhas), com o modo
   de impressão preto e branco ou colorido.
3. **Núcleo Kotlin:** decifrar o QR e calcular o layout, passando nos mesmos vetores.
4. **Leitor de folha:** primeiro com fotos estáticas (testes instrumentados), depois com a
   câmera ao vivo.
5. **Telas do app:** chaves das provas, correção, lista de notas.
6. **Acabamento:** questões anuladas, pesos e estatísticas por questão.
