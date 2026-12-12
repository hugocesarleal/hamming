# Layout da folha de respostas — versão 1

Contrato de posições entre o gerador de PDF (Python/Typst) e o leitor (Android).
Vetores de teste: `vetores/layout.json`.

## Sistema de coordenadas

- Folha A4 retrato (210 × 297 mm), impressa em **escala 100%**.
- Todas as medidas em **milímetros**, no **referencial dos marcadores**:
  - origem = centro do marcador superior esquerdo
  - x cresce para a direita, y cresce para baixo
- Os 4 marcadores são **quadrados pretos sólidos de 8 mm**, com centro em:

| Marcador | Referencial | Página |
|---|---|---|
| superior esquerdo | (0, 0) | (15, 15) |
| superior direito | (180, 0) | (195, 15) |
| inferior esquerdo | (0, 267) | (15, 282) |
| inferior direito | (180, 267) | (195, 282) |

Coordenada na página = referencial + (15, 15).

**Orientação:** o QR fica sempre no canto superior esquerdo. O leitor usa a posição do QR
na imagem para decidir qual marcador é o superior esquerdo. Isso cobre folhas fotografadas
de cabeça para baixo.

## Regiões fixas

| Região | x | y | largura | altura |
|---|---|---|---|---|
| QR (com zona de silêncio) | 8 | 8 | 36 | 36 |
| Nome (recorte para a folha sem nome) | 50 | 8 | 122 | 14 |
| Informações (turma, prova, versão) | 50 | 26 | 122 | 18 |
| Grade de respostas | 8 | 56 | 164 | 203 |
| Rodapé (aviso de autoria) | 90 | 261 | 80 | 4 |

### Rodapé obrigatório

Toda folha de respostas gerada traz, no canto inferior direito, o texto

```
Gerado por Hamming © Hugo Leal
```

- alinhado à direita em x = 170, centralizado verticalmente na região do rodapé;
- fonte sem serifa, ~6 pt, cinza escuro (`#555555`, ou preto no modo preto e branco);
- fica 6 mm à esquerda do marcador inferior direito, para não atrapalhar a detecção dele;
- não é configurável e não pode ser removido (ver `LICENSE`).

O leitor ignora essa região.

## Grade de bolhas — `layout(q, a)`

Constantes:

```
LINHA      = 8.0    # altura de cada linha
PASSO      = 7.0    # distância entre centros de bolhas vizinhas
DIAMETRO   = 5.0    # diâmetro da bolha
ROTULO     = 10.0   # largura do número da questão, à esquerda das bolhas
ESPACO     = 8.0    # espaço entre colunas
GRADE_X, GRADE_Y, GRADE_L, GRADE_A = 8.0, 56.0, 164.0, 203.0
```

Cálculo (divisões inteiras com `floor`/`ceil`):

```
largura_coluna = ROTULO + a * PASSO
max_linhas     = floor(GRADE_A / LINHA)                                   # 25
max_colunas    = floor((GRADE_L + ESPACO) / (largura_coluna + ESPACO))
colunas        = ceil(q / max_linhas)              # erro se colunas > max_colunas
linhas         = ceil(q / colunas)
largura_bloco  = colunas * largura_coluna + (colunas - 1) * ESPACO
x_inicio       = GRADE_X + (GRADE_L - largura_bloco) / 2                   # bloco centralizado

para a questão i (0-based, na ordem da folha) e a alternativa j (0 = A):
    c = i div linhas         # coluna
    r = i mod linhas         # linha
    x_coluna = x_inicio + c * (largura_coluna + ESPACO)
    centro_x = x_coluna + ROTULO + j * PASSO + PASSO / 2
    centro_y = GRADE_Y + r * LINHA + LINHA / 2
    rotulo (número da questão) ocupa [x_coluna, x_coluna + ROTULO) na mesma linha
```

Aqui `q` é o número de **linhas** de bolhas (campo `q` do QR) e "questão `i`" é a linha `i`.
Uma linha com menos bolhas que `a` (V/F, associação ou ordenação; ver `r` em `formato-qr.md`)
usa só as posições `j = 0 .. bolhas-1` e deixa o resto vazio; as posições não mudam. O rótulo
é o número da questão no caderno, seguido de `a`, `b`, `c`… quando a questão ocupa várias
linhas (ex.: `5a`, `5b`, `5c`).

Limites válidos: `1 ≤ q`, `2 ≤ a ≤ 6` e `colunas ≤ max_colunas`. Capacidade máxima (em linhas):

| a | colunas máx. | questões máx. |
|---|---|---|
| 2 | 5 | 125 |
| 3 | 4 | 100 |
| 4 | 3 | 75 |
| 5 | 3 | 75 |
| 6 | 2 | 50 |

## Leitura (orientação para o app, não faz parte do contrato)

Implementação de referência: `android/nucleo/.../leitura/` (Kotlin puro, testado na JVM com
as fotos sintéticas de `spec/amostras/`, geradas por `desktop/tests/gerar_amostras.py`).

1. Achar os 4 marcadores: limiar adaptativo (média local), manchas escuras conexas e, entre
   elas, as que são quadrados cheios (`área / raio máximo² ≈ 2`; numa bolha cheia ≈ π).
   Escolher as 4 maiores que formem um quadrilátero convexo com a proporção 267/180.
2. O lado curto liga os dois marcadores de cima. Sobram duas orientações (em pé ou de
   cabeça para baixo): vale a que tem o QR na região do QR. Isso cobre foto girada e
   deitada.
3. Homografia de (0,0)–(180,267) mm para a foto. O QR é lido num recorte "desentortado"
   da sua região; se falhar, nos pixels originais em volta dela.
4. Decifrar o QR com a chave. Com `q`, `a` e `r`, saber quais bolhas cada linha usa.
5. Para cada bolha: escuridão = `1 − média num círculo de raio 0,7 × DIAMETRO/2 ÷ papel`,
   onde "papel" vem de pontos entre as bolhas vizinhas. Assim sombra e luz desigual se
   cancelam.
6. Marcada se a escuridão passar do limiar (≥ 0,30, ou a escuridão típica de uma bolha vazia
   da folha + 0,22). Nenhuma → `-`; várias → `*`. Linhas perto do limiar são marcadas
   como duvidosas, para o professor conferir.

QRs densos (provas com muitas linhas) têm módulos de ~0,35 mm: pedem foto nítida e de perto.

**Câmera ao vivo** (`LeituraContinua`): cada quadro passa pelos passos acima, com o QR lido
só do jeito mais barato; depois que o QR de uma folha é lido, os quadros seguintes reusam o
texto e escolhem a orientação pela textura da região do QR (sem ZXing). A folha só conta
como lida quando 3 quadros seguidos dão as mesmas respostas. Depois de "Próxima folha", a
mesma folha é ignorada até sair do quadro.
