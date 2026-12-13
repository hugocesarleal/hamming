# Layout do bloco de respostas — versão 3

Contrato de posições entre o gerador de PDF (Python/Typst) e o leitor (Android).
Vetores de teste: `vetores/layout.json` (versão 3) e `vetores/layout-v2.json` (versão 2).

O formato do QR diz o layout da folha: `GP3` → versão 3; `GP2` e `GP1` → versão 2. As folhas
da versão 2 continuam sendo lidas (ver "Versão 2", no fim).

A versão 1 (folha de respostas separada, com marcadores nos cantos da página) foi
substituída antes de qualquer uso real e não é mais lida.

## Onde fica

O gabarito do aluno é um **bloco** no alto da 1ª página do caderno: QR à esquerda, bolhas à
direita e um marcador preto em cada canto. Acima dele fica o cabeçalho da prova (aluno,
turma, data, quadro da nota); abaixo, as questões em duas colunas. Nada disso faz
parte do contrato, só o bloco.

## Sistema de coordenadas

- Folha A4 retrato (210 × 297 mm), impressa em **escala 100%**.
- Medidas em **milímetros**, no **referencial dos marcadores**:
  - origem = centro do marcador superior esquerdo
  - x cresce para a direita, y cresce para baixo
- Os 4 marcadores são **quadrados pretos sólidos de 8 mm**. A largura do bloco é fixa; a
  altura `H` depende do número de linhas de bolhas (`altura(linhas)`, abaixo):

| Marcador | Referencial |
|---|---|
| superior esquerdo | (0, 0) |
| superior direito | (180, 0) |
| inferior esquerdo | (0, H) |
| inferior direito | (180, H) |

Na página, o bloco fica em referencial + (15, 56). Essa posição é do gerador; o leitor não
depende dela.

Em volta dos marcadores o gerador desenha uma moldura fina, **a 3 mm deles** (nunca
encostada: uma linha ligada ao marcador estraga a detecção), com a instrução de
preenchimento no alto.

**Orientação:** o QR fica sempre à esquerda, entre os marcadores da esquerda. O leitor
usa a região do QR para decidir qual marcador é o superior esquerdo. Isso cobre fotos
giradas e de cabeça para baixo.

## Regiões

| Região | x | y | largura | altura |
|---|---|---|---|---|
| QR (com zona de silêncio) | 5 | `qr_y` (centralizado) | `qr_lado` (38 a 70) | `qr_lado` |
| Divisória (linha fina) | `5 + qr_lado + 2` | 6 | — | `H − 13` |
| Grade de respostas | `x_inicio` (encostada à direita) | `grade_y` (centralizada) | `176 − x_inicio` | `linhas × LINHA` |
| Rodapé (aviso de autoria) | 90 | `H − 6` | 80 | 4 |

### Rodapé obrigatório

Todo bloco de respostas gerado traz, no canto inferior direito, o texto

```
Gerado por Hamming © Hugo Leal
```

- alinhado à direita em x = 170, centralizado verticalmente na região do rodapé;
- fonte sem serifa, ~6 pt, cinza escuro (`#555555`, ou preto no modo preto e branco);
- fica 6 mm à esquerda do marcador inferior direito, para não atrapalhar a detecção dele;
- não é configurável e não pode ser removido (termo adicional da licença, ver `NOTICE`).

O leitor ignora essa região.

### Campo do nome (informativo)

Fora do bloco, no cabeçalho do caderno, o campo "Aluno:" fica sempre no retângulo
`x = 0, y = −27,3, largura 110, altura 6,1` (mm, no mesmo referencial; y negativo é acima
dos marcadores de cima; no layout 2 era `y = −32,9, altura 5,4`). As linhas do cabeçalho
ficam encostadas no bloco, e a última (turma e data) tem altura fixa, para o campo
"Aluno:" em branco não mudar de lugar.

Não faz parte da leitura: o app recorta essa região, sem perspectiva, para mostrar o nome
escrito à mão nas folhas sem nome no QR. Se a foto não pegar o cabeçalho (só o bloco), o
recorte é descartado. Python: `layout.CAMPO_NOME`; Kotlin: `Layout.NOME_*`.

## Grade de bolhas — `layout(q, a)`

Constantes:

```
LINHA      = 6.5    # altura de cada linha
PASSO      = 6.0    # distância entre centros de bolhas vizinhas
DIAMETRO   = 4.5    # diâmetro da bolha
ROTULO     = 9.0    # largura do número da questão, à esquerda das bolhas
ESPACO     = 3.0    # espaço entre colunas
MARGEM     = 6.0    # do centro dos marcadores de cima até a faixa de conteúdo
GRADE_FIM  = 176.0  # a grade termina aqui (encostada à direita)
QR_X       = 5.0
QR_LADO    = 38.0   # lado mínimo do QR
QR_MAX     = 70.0   # lado máximo do QR
FOLGA      = 2.0    # da divisória até o QR e até a grade
COLUNAS_MAX = 3
GRADE_L    = GRADE_FIM - (QR_X + QR_LADO + 2 * FOLGA)   # 129
LINHAS_MAX = 30
BASE       = 7.0    # do fim do conteúdo ao centro dos marcadores de baixo
```

Cálculo (divisões inteiras com `floor`/`ceil`):

```
largura_coluna = ROTULO + a * PASSO
max_colunas    = min(COLUNAS_MAX, floor((GRADE_L + ESPACO) / (largura_coluna + ESPACO)))
linhas         = ceil(q / max_colunas)                              # erro se linhas > LINHAS_MAX
colunas        = ceil(q / linhas)
H              = MARGEM + max(QR_LADO, linhas * LINHA) + BASE      # altura(linhas)
faixa          = H - BASE - MARGEM                                  # altura do conteúdo
grade_y        = MARGEM + (faixa - linhas * LINHA) / 2              # grade centralizada
largura_bloco  = colunas * largura_coluna + (colunas - 1) * ESPACO
x_inicio       = GRADE_FIM - largura_bloco                          # grade encostada à direita
qr_lado        = max(QR_LADO, min(QR_MAX, x_inicio - 2 * FOLGA - QR_X, faixa))
qr_y           = MARGEM + (faixa - qr_lado) / 2                     # QR centralizado

para a questão i (0-based, na ordem da folha) e a alternativa j (0 = A):
    c = i div linhas         # coluna
    r = i mod linhas         # linha
    x_coluna = x_inicio + c * (largura_coluna + ESPACO)
    centro_x = x_coluna + ROTULO + j * PASSO + PASSO / 2
    centro_y = grade_y + r * LINHA + LINHA / 2
    rotulo (número da questão) ocupa [x_coluna, x_coluna + ROTULO) na mesma linha
```

Ou seja: a grade tem 3 colunas (2 com 6 alternativas, que não cabem em 3), para o bloco
ficar o mais baixo possível, mas nunca mais baixo que o QR de 38 mm. O QR cresce no espaço
livre à esquerda da grade, até a altura do conteúdo: ele nunca aumenta o bloco.

Aqui `q` é o número de **linhas** de bolhas (campo `q` do QR) e "questão `i`" é a linha `i`.
Uma linha com menos bolhas que `a` (V/F, associação ou ordenação; ver `r` em `formato-qr.md`)
usa só as posições `j = 0 .. bolhas-1` e deixa o resto vazio; as posições não mudam. O rótulo
é o número da questão no caderno, seguido de `a`, `b`, `c`… quando a questão ocupa várias
linhas (ex.: `5a`, `5b`, `5c`).

Limites válidos: `1 ≤ q`, `2 ≤ a ≤ 6` e `linhas ≤ LINHAS_MAX`. Capacidade máxima (em linhas):

| a | colunas máx. | questões máx. |
|---|---|---|
| 2 | 3 | 90 |
| 3 | 3 | 90 |
| 4 | 3 | 90 |
| 5 | 3 | 90 |
| 6 | 2 | 60 |

## Leitura (orientação para o app, não faz parte do contrato)

Implementação de referência: `android/nucleo/.../leitura/` (Kotlin puro, testado na JVM com
as fotos sintéticas de `spec/amostras/`, geradas por `desktop/tests/gerar_amostras.py`).

1. Achar os 4 marcadores: limiar adaptativo (média local), manchas escuras conexas e, entre
   elas, as que são quadrados cheios (`área / raio máximo² ≈ 2`; numa bolha cheia ≈ π).
   Escolher as 4 maiores que formem um retângulo (visto em perspectiva) com um dos lados
   compatível com 180 mm para o tamanho dos marcadores.
2. Antes de decifrar o QR, a altura `H`, o tamanho do QR e a versão do layout não são
   conhecidos. `H` é estimada pela proporção dos lados na foto (modelo pinhole, arredondada
   para uma altura possível). O QR é procurado na maior região que ele pode ocupar num bloco
   dessa altura (`x` de 5 a 46 ou mais, `lado = min(70, max(38, faixa))`, centralizada na
   faixa), que contém o QR de qualquer prova nas versões 2 e 3.
3. Das 4 orientações, vale a que tem o QR na região do QR (primeiro a de região mais
   "texturizada", medida em `x` de 8 a 43, que fica dentro do QR em qualquer prova). O QR é
   lido num recorte "desentortado" da sua região; se falhar, nos pixels originais em volta
   dela.
4. Decifrar o QR com a chave. Com o formato (versão do layout), `q`, `a` e `r`, calcular a
   altura exata `H`, refazer a homografia e saber quais bolhas cada linha usa.
5. Para cada bolha: escuridão = `1 − média num círculo de raio 0,7 × DIAMETRO/2 ÷ papel`,
   onde "papel" vem de pontos entre as bolhas vizinhas. Assim sombra e luz desigual se
   cancelam.
6. Marcada se a escuridão passar do limiar (≥ 0,30, ou a escuridão típica de uma bolha vazia
   da folha + 0,22). Nenhuma → `-`; várias → `*`. Linhas perto do limiar são marcadas
   como duvidosas, para o professor conferir.

QRs densos (provas com muitas linhas) têm módulos de ~0,35 mm: pedem foto nítida. Como basta
enquadrar o bloco, e não a página inteira, a foto pode ser bem mais de perto.

**Câmera ao vivo** (`LeituraContinua`): cada quadro passa pelos passos acima, com o QR lido
só do jeito mais barato; depois que o QR de uma folha é lido, os quadros seguintes reusam o
texto e escolhem a orientação pela textura da região do QR (sem ZXing). A folha só conta
como lida quando 3 quadros seguidos dão as mesmas respostas. Depois de "Próxima folha", a
mesma folha é ignorada até sair do quadro.

## Versão 2 (folhas com QR `GP2` ou `GP1`, só leitura)

Igual à versão 3, com estas diferenças: QR sempre de 38 mm em `x = 8`; divisória em
`x = 48`; `ESPACO = 4`; a grade é centralizada entre `x = 50` e `x = 176` e usa até 5
colunas:

```
max_colunas = floor((126 + 4) / (largura_coluna + 4))
linhas      = max(min(q, 5), ceil(q / max_colunas))
x_inicio    = 50 + (126 - largura_bloco) / 2
```

Capacidade: 150 linhas com a=2, 120 com a=3, 90 com a=4 ou 5, 60 com a=6.
