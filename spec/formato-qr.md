# Formato do QR Code — versão 1 (`GP1`)

Contrato entre o gerador (Python) e o corretor (Android). Qualquer mudança incompatível cria
um novo prefixo (`GP2.`), e o app continua aceitando os anteriores.

Vetores de teste: `vetores/chave.json` e `vetores/qr.json`.

## Texto do QR

Duas linhas separadas por `\n` (LF):

```
Gerado por Hamming © Hugo Leal
GP1.<base64url sem padding do binário>
```

- **Linha 1, autoria, em texto aberto.** É sempre exatamente
  `Gerado por Hamming © Hugo Leal`. Qualquer leitor de QR, até a câmera do celular, mostra
  essa linha. Ela é obrigatória.
- **Linha 2, carga cifrada.** Prefixo `GP1.` + Base64url do binário abaixo.

Recomendações de impressão:
- modo byte em **UTF-8, com ECI** (indicador de UTF-8), para o `©` aparecer corretamente;
- nível de correção **M**;
- zona de silêncio de 4 módulos.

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

| Bytes | Campo | Observação |
|---|---|---|
| 0–7 | `prova_id` | aleatório, fixo para a prova. Em claro. Também é o salt da chave |
| 8–19 | `nonce` | aleatório, um por folha |
| 20–fim | `cifrado` | AES-256-GCM do JSON, com a tag de 16 bytes no final |

- **AAD** (dado autenticado): `"GP1"` em ASCII + os 8 bytes do `prova_id` + o texto
  oficial da autoria em UTF-8 (`Gerado por Hamming © Hugo Leal`, sempre a constante, nunca
  o que foi lido do QR).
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

## JSON cifrado

UTF-8 e compacto. Campos opcionais são **omitidos** quando não se aplicam.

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
