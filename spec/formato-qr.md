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
  O PC sugere uma aleatória (`XXXX-XXXX-XXXX`, alfabeto sem 0/O/1/I/L), mas aceita qualquer texto.
- Senha vazia (depois do trim) é inválida.
- O app pede a senha só na primeira folha de um `prova_id` desconhecido e guarda a `chave`
  derivada para as folhas seguintes. Nunca guarda a senha em si.
- Senha errada → falha na verificação da tag do GCM → erro "chave incorreta".

## JSON cifrado

UTF-8 e compacto. Campos opcionais são **omitidos** quando não se aplicam.

| Chave | Tipo | Obrigatório | Significado |
|---|---|---|---|
| `v` | int ≥ 1 | sim | número da versão do caderno |
| `q` | int ≥ 1 | sim | número de questões na folha |
| `a` | int 2–6 | sim | alternativas por questão (A…) |
| `g` | string, tamanho `q` | sim | gabarito na ordem da folha: `A`…, ou `X` = anulada |
| `o` | int[`q`] | sim | número **original** (1-based) da questão em cada posição da folha |
| `m` | número > 0 | sim | nota máxima (ex.: 10) |
| `p` | número[`q`] > 0 | não | pesos na ordem da folha. Ausente = todos iguais |
| `n` | string | não | nome do aluno (folha nominal) |
| `t` | string | não | turma |

O campo `o` permite anular uma questão **depois** de impressa. O professor anula a "questão
original 7" no app, e cada folha descobre em que posição ela caiu.

Exemplo:

```json
{"v":3,"q":5,"a":4,"g":"BDACA","o":[2,5,1,4,3],"m":10,"n":"Maria Souza","t":"1º A"}
```

## Correção

Entrada: os dados do QR, as respostas lidas e um conjunto opcional de questões originais
anuladas depois da impressão. Vetores: `vetores/correcao.json`.

Respostas: string de tamanho `q`, um caractere por posição:
- `A`…: alternativa marcada
- `-`: em branco
- `*`: mais de uma marcada

Situação de cada posição `i`, avaliada nesta ordem:

1. `g[i] == 'X'` **ou** `o[i]` está nas anuladas → `anulada` (ganha o ponto)
2. resposta `-` → `branco`
3. resposta `*` → `multipla`
4. resposta == `g[i]` → `certa`
5. senão → `errada`

```
peso_i  = p[i] se existir p, senão 1
pontos  = soma de peso_i das posições "certa" ou "anulada"
total   = soma de todos os peso_i
acertos = quantidade de posições "certa" ou "anulada"
nota    = m * pontos / total            # sem arredondar; o arredondamento é só na exibição
```
