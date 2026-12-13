# Layout do bloco de respostas — versão 2

Contrato de posições entre o gerador de PDF (Python/Typst) e o leitor (Android).
Vetores de teste: `vetores/layout.json`.

A versão 1 (folha de respostas separada, com marcadores nos cantos da página) foi
substituída antes de qualquer uso real e não é mais lida.

## Onde fica

O gabarito do aluno é um **bloco** no alto da 1ª página do caderno: QR à esquerda, bolhas à
direita e um marcador preto em cada canto. Acima dele fica o cabeçalho da prova (aluno,
turma, versão, data, quadro da nota); abaixo, as questões em duas colunas. Nada disso faz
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
| QR (com zona de silêncio) | 8 | `6 + (H − 13 − 38) / 2` (centralizado) | 38 | 38 |
| Divisória (linha fina) | 48 | 6 | — | `H − 13` |
| Grade de respostas | 50 | `grade_y` (centralizada) | 126 | `linhas × LINHA` |
| Rodapé (aviso de autoria) | 90 | `H − 6` | 80 | 4 |

### Rodapé obrigatório

Todo bloco de respostas gerado traz, no canto inferior direito, o texto

```
Gerado por Hamming © Hugo Leal
```

- alinhado à direita em x = 170, centralizado verticalmente na região do rodapé;
- fonte sem serifa, ~6 pt, cinza escuro (`#555555`, ou preto no modo preto e branco);
- fica 6 mm à esquerda do marcador inferior direito, para não atrapalhar a detecção dele;
- não é configurável e não pode ser removido (ver `LICENSE`).

O leitor ignora essa região.

### Campo do nome (informativo)

Fora do bloco, no cabeçalho do caderno, o campo "Aluno:" fica sempre no retângulo
`x = 0, y = −32,9, largura 110, altura 5,4` (mm, no mesmo referencial; y negativo é acima
dos marcadores de cima). O título do cabeçalho ocupa sempre uma linha (a letra diminui se
ele for comprido), para o campo não mudar de lugar.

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
ESPACO     = 4.0    # espaço entre colunas
MARGEM     = 6.0    # do centro dos marcadores de cima até a faixa de conteúdo
GRADE_X, GRADE_L = 50.0, 126.0
QR_X, QR_LADO    = 8.0, 38.0
LINHAS_MIN = 5
LINHAS_MAX = 30
BASE       = 7.0    # do fim do conteúdo ao centro dos marcadores de baixo
```

Cálculo (divisões inteiras com `floor`/`ceil`):

```
largura_coluna = ROTULO + a * PASSO
max_colunas    = floor((GRADE_L + ESPACO) / (largura_coluna + ESPACO))
linhas         = max(min(q, LINHAS_MIN), ceil(q / max_colunas))   # erro se linhas > LINHAS_MAX
colunas        = ceil(q / linhas)
H              = MARGEM + max(QR_LADO, linhas * LINHA) + BASE      # altura(linhas)
faixa          = H - BASE - MARGEM                                  # altura do conteúdo
qr_y           = MARGEM + (faixa - QR_LADO) / 2                     # QR centralizado
grade_y        = MARGEM + (faixa - linhas * LINHA) / 2              # grade centralizada
largura_bloco  = colunas * largura_coluna + (colunas - 1) * ESPACO
x_inicio       = GRADE_X + (GRADE_L - largura_bloco) / 2           # grade centralizada

para a questão i (0-based, na ordem da folha) e a alternativa j (0 = A):
    c = i div linhas         # coluna
    r = i mod linhas         # linha
    x_coluna = x_inicio + c * (largura_coluna + ESPACO)
    centro_x = x_coluna + ROTULO + j * PASSO + PASSO / 2
    centro_y = grade_y + r * LINHA + LINHA / 2
    rotulo (número da questão) ocupa [x_coluna, x_coluna + ROTULO) na mesma linha
```

Ou seja: o bloco usa o máximo de colunas que cabe, para ficar o mais baixo possível, mas
nunca mais baixo que o QR.

Aqui `q` é o número de **linhas** de bolhas (campo `q` do QR) e "questão `i`" é a linha `i`.
Uma linha com menos bolhas que `a` (V/F, associação ou ordenação; ver `r` em `formato-qr.md`)
usa só as posições `j = 0 .. bolhas-1` e deixa o resto vazio; as posições não mudam. O rótulo
é o número da questão no caderno, seguido de `a`, `b`, `c`… quando a questão ocupa várias
linhas (ex.: `5a`, `5b`, `5c`).

Limites válidos: `1 ≤ q`, `2 ≤ a ≤ 6` e `linhas ≤ LINHAS_MAX`. Capacidade máxima (em linhas):

| a | colunas máx. | questões máx. |
|---|---|---|
| 2 | 5 | 150 |
| 3 | 4 | 120 |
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
2. Antes de decifrar o QR, a altura `H` não é conhecida: ela é estimada pela proporção dos
   lados na foto (modelo pinhole, arredondada para uma altura possível). Isso basta para
   achar o QR; o recorte dele tem margem para cobrir o erro da estimativa.
3. Das 4 orientações, vale a que tem o QR na região do QR (primeiro a de região mais
   "texturizada"). O QR é lido num recorte "desentortado" da sua região; se falhar, nos
   pixels originais em volta dela.
4. Decifrar o QR com a chave. Com `q`, `a` e `r`, calcular a altura exata `H`, refazer a
   homografia e saber quais bolhas cada linha usa.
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
