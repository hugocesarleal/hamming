# Formato do QR Code — `GP3` (atual), `GP2` e `GP1` (legados)

Contrato entre o gerador (Python) e o corretor (Android). Qualquer mudança incompatível cria
um novo prefixo, e o app continua aceitando os anteriores.

- **GP3** (atual): igual ao GP2 em tudo, só muda o nome (no prefixo e no AAD). O nome diz
  que a folha foi impressa no layout versão 3 (`layout-folha.md`), em que o tamanho e a
  posição do QR e da grade mudaram.
- **GP2** (legado, só leitura; folha no layout versão 2): os dados vão em bits ("Corpo compacto", abaixo) e o texto em Base44, que cabe
  no modo alfanumérico do QR. O QR fica cerca de 3,5× menor que no GP1, o que deixa usar o
  nível de correção H e pôr a logo no centro.
- **GP1** (legado, só leitura): os mesmos dados em JSON e Base64. Provas impressas antes do
  GP2 continuam sendo corrigidas.

Vetores de teste: `vetores/chave.json` e `vetores/qr.json` (válidos nos três formatos).

## Texto do QR

Duas linhas separadas por `\n` (LF):

```
Gerado por Hamming © Hugo Leal
GP3.<Base44 do binário>
```

- **Linha 1, autoria, em texto aberto.** É sempre exatamente
  `Gerado por Hamming © Hugo Leal`. Qualquer leitor de QR, até a câmera do celular, mostra
  essa linha. Ela é obrigatória.
- **Linha 2, carga cifrada.** Prefixo `GP3.` (ou `GP2.`) + Base44 do binário abaixo (no GP1: `GP1.` +
  Base64url sem padding).

### Base44

É o Base45 (RFC 9285) **sem o espaço**, para a carga não ter espaços que um leitor possa
cortar. Alfabeto, valor 0 a 43:

```
0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ$%*+-./:
```

Cada par de bytes vira o número `n = 256·b0 + b1` (0–65535), escrito em 3 símbolos
`c, d, e` com `n = c + 44·d + 1936·e` (o menos significativo primeiro). Um byte final que sobra
vira 2 símbolos (`n = c + 44·d`). Na leitura: tamanho com resto 1 na divisão por 3, símbolo fora
do alfabeto, bloco de 3 acima de 65535 ou bloco de 2 acima de 255 → **formato inválido**.

### Impressão

- **Dois segmentos**: a linha 1 com o `\n` em modo byte UTF-8 com ECI (para o `©` aparecer
  certo), e a linha 2 em modo **alfanumérico**.
- Nível de correção **H**.
- **Logo no centro**: o símbolo do Hamming num quadrado de lado ímpar, `int(0,22 × N)` módulos
  (N = lado do QR em módulos), centrado na grade, com 1 módulo de margem branca em volta.
  Cobre ~6% da área, bem abaixo dos ~30% que o nível H recupera, e nunca toca os
  padrões de localização dos cantos.
- Zona de silêncio de 4 módulos.

### Leitura da autoria

- Aceitar `\r\n` como quebra de linha.
- Antes de comparar a linha 1, aplicar NFC e `trim`. Corrigir também o *mojibake* comum
  de leitores que tratam UTF-8 como Latin-1 (`Â©` → `©`).
- Linha 1 ausente ou diferente do texto oficial → **formato inválido**, mesmo que a carga
  esteja correta.
- Além disso, o texto oficial da autoria entra no dado autenticado (AAD) da cifra, abaixo.
  Um gerador que troque o nome produz folhas que o app oficial rejeita como "chave
  incorreta".

## Binário

O mesmo nos dois formatos:

| Bytes | Campo | Observação |
|---|---|---|
| 0–7 | `prova_id` | aleatório, fixo para a prova. Em claro. Também é o salt da chave |
| 8–19 | `nonce` | aleatório, um por folha |
| 20–fim | `cifrado` | AES-256-GCM do JSON, com a tag de 16 bytes no final |

- **AAD** (dado autenticado): o nome do formato em ASCII (`"GP3"`, `"GP2"` ou `"GP1"`) + os 8 bytes
  do `prova_id` + o texto oficial da autoria em UTF-8 (`Gerado por Hamming © Hugo Leal`,
  sempre a constante, nunca o que foi lido do QR).
- O texto cifrado é o **corpo compacto** no GP3 e no GP2, e o JSON no GP1. Como o nome entra
  no AAD, trocar o prefixo de uma folha (de `GP2.` para `GP3.`, por exemplo) dá "chave
  incorreta".
- O `prova_id` é exibido como 16 caracteres hexadecimais minúsculos.
- Para saber qual é a prova **sem a senha**, basta ler os bytes 0–7.

## Chave

```
senha_normalizada = trim(NFC(senha))           # tira espaços/quebras do início e do fim
chave = PBKDF2-HMAC-SHA256(
    senha  = UTF-8(senha_normalizada),
    salt   = prova_id (8 bytes),
    iter   = 200 000,
    tamanho = 32 bytes)
```

- "senha" aqui é a **chave da prova**: uma só por prova, igual para todas as folhas e versões.

### Formato da chave

A chave da prova é um **código de 12 caracteres** do alfabeto
`23456789ABCDEFGHJKMNPQRSTUVWXYZ` (sem 0/O e 1/I/L, que se confundem). O PC sorteia um e
recusa outros formatos; o celular pede os 12 caracteres em caixinhas, como um código de
verificação.

Antes da derivação, o código digitado passa por `formatar_chave`: tira espaços e traços,
passa para maiúsculas, confere os 12 caracteres e o alfabeto e volta como `XXXX-XXXX-XXXX`
(ex.: `k7qm 2xpa 9trd` → `K7QM-2XPA-9TRD`). É esse texto, com os traços, que entra no PBKDF2;
por isso a derivação abaixo é a mesma de antes do formato fixo.
- Senha vazia (depois do trim) é inválida.
- O app pede a senha só na primeira folha de um `prova_id` desconhecido e guarda a `chave`
  derivada para as folhas seguintes. Nunca guarda a senha em si.
- Senha errada → falha na verificação da tag do GCM → erro "chave incorreta".

## Campos

Os campos são os mesmos nos dois formatos. No GP1 vão num JSON UTF-8 compacto; no GP2, em
bits ("Corpo compacto", abaixo). Campos opcionais são **omitidos** quando não se aplicam.

| Chave | Tipo | Obrigatório | Significado |
|---|---|---|---|
| `v` | int ≥ 1 | sim | número da versão do caderno |
| `q` | int ≥ 1 | sim | número de **linhas** de bolhas na folha |
| `a` | int 2–6 | sim | bolhas por linha da grade (`layout(q, a)`) |
| `g` | string, tamanho `q` | sim | gabarito de cada linha, na ordem da folha: `A` = 1ª bolha, `B` = 2ª…, ou `X` = anulada |
| `o` | int[`k`] | sim | número **original** (1-based) de cada questão fechada, na ordem da folha |
| `m` | número > 0 | sim | nota máxima (ex.: 10) |
| `p` | número[`k`] > 0 | não | pesos das questões fechadas, na ordem da folha. Ausente = todos 1 |
| `n` | string | não | nome do aluno (folha nominal) |
| `t` | string | não | turma |
| `r` | string, tamanho `q` | não | tipo de cada linha (abaixo). Ausente = todas `L` |
| `u` | int[`k`] ≥ 1 | não | quantas linhas cada questão fechada ocupa, na ordem da folha; soma = `q`. Ausente = 1 cada |
| `d` | número[] > 0 | não | pesos das questões **abertas** (a nota delas é lançada à mão). Ausente = nenhuma |

`k` é o número de questões fechadas: `len(u)` se `u` existir, senão `q`.

### Tipos de questão e de linha

Uma questão fechada ocupa uma ou mais linhas da grade. O caractere de `r` diz quantas bolhas a
linha tem e o que vem impresso nelas:

| `r[i]` | Bolhas | Impresso | Usado por |
|---|---|---|---|
| `L` | `a` | A, B, C… | múltipla escolha (1 linha) |
| `V` | 2 | V, F | verdadeiro ou falso (1 linha; `A` = V, `B` = F) |
| `2`…`6` | o próprio número | 1, 2, 3… | associação de colunas: 1 linha por item da coluna A, bolhas = opções da coluna B; ordenação: 1 linha por item, bolhas = número de itens |

Na associação, a resposta de cada linha é o número do par na coluna B (`A` = 1). Na ordenação,
é a posição do item na sequência correta (`A` = 1º). Em ambos, `r[i] ≤ a`.

Questões **abertas** não ocupam a folha. Elas vêm sempre primeiro no caderno, na mesma ordem
em todas as versões, numeradas `1..len(d)`. As fechadas recebem os números originais seguintes
(`len(d)+1 .. len(d)+k`), por isso `o` é uma permutação desse intervalo.

Uma prova só de múltipla escolha não usa `r`, `u` nem `d`: o QR fica igual ao de antes.

O campo `o` permite anular uma questão **depois** de impressa. O professor anula a "questão
original 7" no app, e cada folha descobre em que posição ela caiu (e, com `u`, em que linhas).

Exemplo:

```json
{"v":3,"q":5,"a":4,"g":"BDACA","o":[2,5,1,4,3],"m":10,"n":"Maria Souza","t":"1º A"}
```

## Corpo compacto (GP3 e GP2)

Uma sequência de bits, do mais significativo para o menos significativo de cada byte, nesta
ordem. Dois tipos de número:

- **natural**: blocos de 7 bits, o menos significativo primeiro. Em cada bloco, o 1º bit diz
  se vem outro bloco (1) e os 6 seguintes são o valor. Ex.: 5 → `0000101`; 100 → `1100100
  0000001`.
- **decimal** (> 0): 2 bits com o número de casas decimais `c` (0–3) + um natural com o
  número sem a vírgula (`valor × 10^c`). Ex.: 10 → `00` + 10; 1,5 → `01` + 15. O gerador usa
  o menor `c` que representa o valor exatamente e arredonda para 3 casas se nenhum servir.

| Ordem | Campo | Codificação |
|---|---|---|
| 1 | `v` | natural |
| 2 | `q` | natural (1–1000) |
| 3 | `a` | 3 bits: `a − 2` |
| 4 | presença | 6 bits, um por campo opcional, nesta ordem: `p n t r u d` (1 = presente) |
| 5 | `m` | decimal |
| 6 | `r` | se presente: `q` × 3 bits; `L`=0, `V`=1, `2`…`6` = o próprio número |
| 7 | `u` | se presente: naturais (≥ 1) até a soma dar `q`; `k` = quantos foram lidos |
| 8 | `d` | se presente: natural com a quantidade (1–1000) + um decimal por aberta |
| 9 | `g` | `q` × 3 bits: `A`=0 … `F`=5, `X`=7 (6 é inválido) |
| 10 | `o` | `k` × `w` bits, com `o[i] − len(d) − 1` (0-based entre as fechadas); `w` = bits para guardar `k − 1` (mínimo 1) |
| 11 | `p` | se presente: `k` decimais |
| 12 | — | bits 0 até completar o byte |
| 13 | `n` | se presente: 1 byte com o tamanho (0–255) + o texto em UTF-8 |
| 14 | `t` | se presente: igual a `n` |

Não pode sobrar nada depois do último campo. Corpo que termina antes da hora, bits de
preenchimento diferentes de zero, códigos inválidos ou bytes sobrando → **formato inválido**.
Depois de lidos, os campos passam pelas mesmas validações do JSON (ex.: `o` tem de ser uma
permutação). Os vetores `qr.json` trazem o `corpo` em hexadecimal de cada caso válido do GP2.

## Correção

Entrada: os dados do QR, as respostas lidas, um conjunto opcional de questões originais
anuladas depois da impressão e, se houver abertas, a nota de cada uma como fração de 0 a 1
(`notas_abertas`, digitada pelo professor no celular). Vetores: `vetores/correcao.json`.

Respostas: string de tamanho `q`, um caractere por **linha**:
- `A`…: bolha marcada (`A` = 1ª bolha da linha; nunca além das bolhas da linha)
- `-`: em branco
- `*`: mais de uma marcada

Seja `k(i)` a questão fechada (0-based, ordem da folha) a que a linha `i` pertence, pelo `u`.
Situação de cada linha `i`, avaliada nesta ordem:

1. `g[i] == 'X'` **ou** `o[k(i)]` está nas anuladas → `anulada` (conta como certa)
2. resposta `-` → `branco`
3. resposta `*` → `multipla`
4. resposta == `g[i]` → `certa`
5. senão → `errada`

Questões de várias linhas (associação, ordenação) valem **crédito parcial**, proporcional às
linhas certas:

```
peso_k          = p[k] se existir p, senão 1
pontos_k        = peso_k * (linhas certas ou anuladas da questão k) / u[k]
pontos_abertas  = soma de d[j] * notas_abertas[j]     # 0 se as notas ainda não foram lançadas
pontos          = soma de pontos_k + pontos_abertas
total           = soma de peso_k + soma de d
acertos         = quantidade de linhas "certa" ou "anulada"
nota            = m * pontos / total            # sem arredondar; o arredondamento é só na exibição
abertas_pendentes = existe d e notas_abertas não foi informado
```

Sem `u` nem `d`, isto é exatamente a regra da versão anterior (uma linha por questão).
