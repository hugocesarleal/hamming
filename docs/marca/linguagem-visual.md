# Linguagem visual do Hamming

Escolhida em 2026-12-12: **"Editorial com lousa"**. É uma mistura de três direções
estudadas: o rigor do *caderno técnico*, a sobriedade de uma *revista acadêmica* e o
verde da *lousa* de escola. Vale para o app do PC e para o app Android.

## Princípios

1. **Papel, não tela.** O fundo é marfim, como papel. Use linhas finas no lugar de
   sombras e cantos quase retos (4 px). Nada de degradês.
2. **A lousa organiza.** O verde-lousa marca a navegação e a ação principal. O amarelo de
   giz aparece só para dizer "você está aqui".
3. **Serifa para ler, mono para conferir.** Títulos com serifa. Números, chaves e
   gabaritos em fonte monoespaçada, para conferir caractere por caractere.
4. **A cor tem função.** Verde = certo / principal. Terracota = erro / atenção. As duas
   diferem também em claridade, então quem não distingue cores consegue diferenciar.
5. **Uma ação principal por tela.** Um botão verde cheio; o resto é secundário.

## Cores

| Token | Hex | Uso |
|---|---|---|
| `lousa` | `#1E3A2F` | barra de navegação, cabeçalho do app Android |
| `lousa-texto` | `#C3D3CA` | texto sobre a lousa |
| `giz` | `#FFF3C4` | logotipo e marca sobre a lousa |
| `giz-forte` | `#F2DC9B` | item ativo da navegação (texto `lousa` por cima) |
| `verde` | `#1F5136` | botão principal, links, bolha marcada certa |
| `verde-escuro` | `#163C28` | botão principal ao passar o mouse / pressionado |
| `verde-claro` | `#ECF1EA` | seleção, opção escolhida, etiquetas |
| `papel` | `#F7F3EA` | fundo das telas |
| `cartao` | `#FFFDF8` | cartões, campos |
| `linha` | `#E3DACA` | bordas e divisórias |
| `linha-forte` | `#CFC4AE` | borda de campos e botões secundários |
| `tinta` | `#1C1A17` | texto principal |
| `suave` | `#625C52` | texto secundário (contraste 6:1 sobre `papel`) |
| `terracota` | `#B8502A` | erro, resposta errada, ação destrutiva |
| `terracota-claro` | `#F7E4DA` | fundo de aviso de erro |

## Tipografia

| Papel | Fonte | Peso | Tamanho (PC) |
|---|---|---|---|
| Título da página | Source Serif 4 | 600 | 34 px |
| Título de seção | Source Serif 4 | 600 | 20 px |
| Texto | IBM Plex Sans | 400 / 500 / 600 | 15 px |
| Rótulos e ajuda | IBM Plex Sans | 400 | 13 px |
| Números, chave, gabarito | IBM Plex Mono | 500 / 600 | conforme o contexto |

As três fontes são livres (SIL Open Font License).

## Forma

- Raio: 4 px em cartões, botões e campos. As bolhas são sempre círculos.
- Borda: 1 px `linha`. Campos e botões secundários usam `linha-forte`.
- Sombra: nenhuma. A única exceção é a janela de confirmação, para destacá-la do fundo.
- Espaçamento: múltiplos de 4 px.
- Ícones: traço de 1,75 px, cantos arredondados, sempre ao lado de um texto.
- Áreas de toque no celular: no mínimo 48 dp.

## Logotipo na interface

Na barra verde, o símbolo das bolhas usa `giz` (gabarito) e `terracota-claro` para as
diferenças. Sobre fundo claro, usa `verde` e `terracota`.
