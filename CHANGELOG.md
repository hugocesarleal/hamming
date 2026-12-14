# Changelog

Todas as mudanças relevantes do Hamming. Formato baseado em
[Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/); versões em
[SemVer](https://semver.org/lang/pt-BR/) (ver [docs/RELEASES.md](docs/RELEASES.md)).

## [Não lançado]

## [0.10.3] — 2026-12-13

### Corrigido

- Folhas sem nome impresso da mesma versão (mesmo QR) não se substituem mais na correção:
  cada foto conta como um aluno, no PC e no celular. Só a mesma foto enviada de novo, ou uma
  folha com o nome do aluno impresso, substitui a correção anterior.
- No PC, o aviso "Conferir N linhas", o recorte do nome e cada foto da lista de envio abrem a
  folha com a leitura marcada.
- Singular e plural nas contagens ("1 prova", "1 aluno", "1 folha sem nome").

## [0.10.2] — 2026-12-13

### Corrigido
- Depois de uma atualização, o navegador podia continuar usando os estilos da versão
  anterior; a área de envio das fotos aparecia como texto solto. Agora cada versão carrega
  os próprios arquivos, e a área de envio ficou mais visível, com o botão "Escolher fotos".

## [0.10.1] — 2026-12-13

### Alterado
- O Hamming passa a ser software livre, sob a GNU General Public License versão 3
  (`LICENSE`), com termos adicionais em `NOTICE`: o aviso "Gerado por Hamming © Hugo Leal"
  nas folhas e no QR deve ser mantido, versões modificadas devem ser identificadas como tais
  e o nome e o logotipo não são licenciados como marca. Os dois apps mostram a licença no
  rodapé.

## [0.10.0] — 2026-12-13

### Adicionado
- Correção pelo PC a partir das fotos das folhas, para quem não usa o app Android (iPhone,
  por exemplo): na página da prova, **Corrigir pelas fotos** recebe várias fotos de uma vez
  (JPEG, PNG ou HEIC), cada uma vai para a prova certa pelo QR Code e a nota sai na hora.
  Notas em ordem alfabética com avisos (linhas para conferir, abertas sem nota, nome
  repetido), conferência de cada folha sobre a foto com a leitura marcada, nota das questões
  abertas, anulação de questões, acerto por questão e planilha CSV. Lê também as folhas do
  layout anterior (QR `GP2`/`GP1`).

## [0.9.0] — 2026-12-13

### Adicionado
- App do PC para Linux (`Hamming-X.Y.Z-x86_64.AppImage`): arquivo único, sem instalação,
  para distribuições de 64 bits (Ubuntu 22.04, Mint 21, Debian 12, Fedora 36 ou mais
  recentes). Ao abrir, cria o atalho no menu de aplicativos. Os dados ficam em `Hamming`, na
  pasta de documentos do sistema. A página Atualizações baixa o AppImage novo, substitui o
  atual e reabre o Hamming na versão nova.

## [0.8.1] — 2026-12-13

### Corrigido
- Celular: exportar o histórico pede só a pasta onde salvar; o arquivo é criado com a data e
  a hora no nome, e a pasta escolhida fica lembrada para a próxima vez.

## [0.8.0] — 2026-12-13

### Adicionado
- Celular: a foto da correção (no resultado e no histórico) abre em tela cheia com zoom por
  pinça, arraste e toque duplo. A foto é guardada com mais resolução (2000 px no lado maior).
- Celular: uma linha em branco com marca fraca (um X ou um risco sobre a bolha) não conta como
  resposta, mas fica destacada para o professor conferir.

### Alterado
- Novo arranjo do gabarito (layout 3): as bolhas ficam sempre em 3 colunas (2 com 6
  alternativas), encostadas à direita, e o QR cresce no espaço livre à esquerda, de 38 mm até
  70 mm, sem aumentar a altura do bloco. O QR passa a usar o formato `GP3`; folhas impressas
  com versões anteriores (`GP2` e `GP1`) continuam sendo corrigidas.
- Capacidade com 2 ou 3 alternativas por linha passa a ser de 90 linhas (antes 150 e 120).
- Cabeçalho da prova: campos já preenchidos na geração ocupam só a altura da letra, campos
  em branco têm mais espaço para o aluno escrever, e o quadro da nota tem a mesma altura das
  linhas ao lado. Campos curtos dividem a mesma linha (professor e disciplina; aluno e turma,
  quando o nome já vem impresso), e as linhas em branco têm um comprimento máximo. A versão
  sai do cabeçalho: ela já aparece no rodapé de cada página.

## [0.7.2] — 2026-12-13

### Alterado
- Paginação do caderno com menos espaços em branco: em cada versão embaralhada, quando a
  próxima questão não cabe no espaço que resta na coluna, entra no lugar dela uma das
  seguintes que caiba. Questões fixas continuam na mesma posição, e provas sem embaralhamento
  mantêm a ordem definida.
- Questões de múltipla escolha e de ordenação mais altas (em geral, com figura) não deixam
  mais a coluna vazia: o enunciado, a figura e os dois primeiros itens ficam juntos e os
  demais continuam na coluna seguinte.
- Mensagens de validação do editor de questões e de provas revisadas.

### Corrigido
- Questão aberta com muitas linhas no início do caderno pulava a coluna da esquerda e as
  linhas passavam do rodapé. Agora o enunciado, a figura e as primeiras linhas ficam juntos e
  as demais linhas continuam na coluna seguinte.

## [0.7.1] — 2026-12-13

### Alterado
- Textos revisados no README, na documentação e nas telas do PC e do celular: mensagens mais
  diretas e objetivas, com terminologia padronizada ("Restaurar" no backup, "Ajuste manual"
  na leitura da folha, "Verificar atualizações").

## [0.7.0] — 2026-12-13

Fase 7: instalador para Windows com aviso de versão nova, formatação no texto das questões,
etiquetas coloridas, backup completo, modo escuro (PC e celular) e correção de várias fotos
de uma vez no celular.

### Adicionado
- **Negrito, itálico, sublinhado e cor da letra** no texto das questões (enunciado,
  alternativas e itens), por botões acima do enunciado ou Ctrl+B, Ctrl+I e Ctrl+U. A cor tem
  paleta e "outra cor"; no modo preto e branco ela vira um cinza escuro legível.
- **Duplicar prova**, para segunda chamada, recuperação ou outra turma: mesmas questões, pesos
  e posições fixas, com código, embaralhamento e QR novos.
- **Etiquetas coloridas.** Cada etiqueta ganha uma cor sorteada e aparece como ficha com um
  marcador nessa cor. No formulário, escreva e tecle Enter (ou clique numa já usada) e tire
  pelo ×. As listas de provas e questões e a escolha de questões da prova filtram por fichas.
  Nova página **Etiquetas** (link "Gerenciar"): mudar a cor, renomear, juntar duas (renomeando
  uma com o nome da outra) e apagar, valendo em todas as questões e provas.
- **Modo escuro** no app do PC ("lousa à noite"). O botão na barra alterna entre claro, escuro
  e automático (segue o Windows). A prévia da questão continua clara, como sai na impressão.
- **Backup completo**, no GitHub ou num arquivo .zip (novo: "Baixar backup" e "Trazer de um
  arquivo"). Além das questões, agora vão as provas (com código e embaralhamento: reimprimem
  iguais e as folhas já impressas continuam valendo), as turmas com os alunos (pode desmarcar)
  e as cores das etiquetas. Trazer só acrescenta o que falta, sem duplicar. A página virou
  "Backup", com link no rodapé.
- **Celular: corrigir várias fotos de uma vez.** Em "Foto", escolha a turma inteira (até 60
  fotos): o app corrige uma por uma, mostra a nota de cada folha e a média, e diz quais fotos
  não deram. Tocando numa linha, vê-se a correção. Fotos de provas já conhecidas usam o código
  guardado.
- **Celular: exportar e importar o histórico** (botões no alto do Histórico). Um arquivo JSON
  com as correções, as fotos das folhas, os nomes e as notas das abertas e os códigos das
  provas. Importar no celular novo só acrescenta o que falta.
- **Instalador para Windows** (`Hamming-X.Y.Z-instalador.exe`): instala sem Python e sem
  pedir administrador, com atalho no menu Iniciar e, se quiser, na área de trabalho. Abre sem
  janela preta e desinstala pelas Configurações do Windows sem apagar os dados.
- **Aviso de versão nova** no app do PC: ao abrir, ele confere as releases no GitHub e, se
  houver versão mais nova, mostra um aviso. Na página **Atualizações** (rodapé) estão as
  novidades da versão e o botão para baixar o instalador e instalar direto; o download é
  conferido (tamanho e SHA-256) antes de abrir. Dá para pular uma versão ou desligar a procura.
- **Celular: modo escuro**, com o botão no alto: claro, escuro ou automático (segue o celular).

### Corrigido
- Hamming aberto antes de uma atualização dava "Internal Server Error" ao abrir páginas
  (por exemplo, "Nova prova"): agora as páginas são carregadas junto com o programa.
- A linha de cada questão no banco tinha um link dentro de outro e se desmontava no navegador.

## [0.6.0] — 2026-12-13

Fase 6: anulação e estatísticas por questão, impressão sem surpresas e etiquetas.

### Adicionado
- **Anular questão depois da prova.** Em "Notas da prova" → "Questões", cada questão tem
  o botão "Anular questão": ela passa a contar como certa para todos, em todas as versões,
  e as notas de todas as folhas da prova são refeitas (inclusive as corrigidas depois).
  Dá para desfazer. A anulação fica guardada no celular.
- **Estatísticas por questão** (pela numeração do PC, igual em todas as versões): acerto,
  certas, em parte, erradas, em branco, duas marcadas e discriminação (quanto os melhores
  alunos acertam mais que os piores). O app avisa as questões que merecem uma conferida:
  poucos acertaram, ou os alunos com as maiores notas erraram mais que os outros.
- **Planilha das questões** (CSV), pelo "Compartilhar", como a de notas.
- **PDF do professor:** lista de todas as questões com o número original, enunciado
  resumido, tipo e peso, para achar a "questão 7" na hora de anular.
- **Mesmo número de páginas para todos os alunos.** A ordem aleatória pode deixar um
  caderno maior que os outros; agora os menores ganham páginas "deixada em branco" no fim.
- **Impressão frente e verso:** ao gerar o PDF, a escolha entre "Só frente" e "Frente e
  verso" é explícita. Em frente e verso, um caderno com número ímpar de páginas ganha uma
  página em branco, para a prova de um aluno nunca dividir folha com a do próximo.
- **Etiquetas nas provas** (como já havia nas questões), com filtro na lista de provas e na
  busca. Os formulários de questão e de prova mostram as etiquetas já usadas para marcar com
  um clique; maiúsculas e acentos não fazem diferença no filtro.
- **Nova questão sem sair da prova.** Na página da prova, "Nova questão" abre o formulário
  completo numa janela por cima. Ao salvar, a questão vai para o banco e já entra na prova,
  com as etiquetas da prova; o que estava preenchido na prova continua lá.

### Segurança
- O app do PC só aceita pedidos das próprias páginas, neste computador. Antes, um site
  malicioso aberto no navegador podia mandar o Hamming apagar questões, encerrar ou trocar o
  repositório do backup (e mandar as questões para outro lugar), e um ataque de "DNS
  rebinding" podia ler as páginas, inclusive os códigos das provas.

### Corrigido
- Estatísticas: os grupos "melhores" e "piores" passam a considerar só o que já foi corrigido.
  Antes, folhas esperando a nota de uma questão aberta caíam no grupo de baixo e podiam
  gerar o aviso falso "os alunos com as maiores notas erraram mais que os outros". Empates na
  divisa dos grupos não dependem mais da ordem em que as folhas foram corrigidas.
- PDF do professor: o resumo do enunciado não corta mais uma fórmula no meio, e questões em
  marcação Typst aparecem formatadas.
- O PDF dos alunos com páginas igualadas é gerado sem compilar tudo duas vezes.
- Celular: se o arquivo do histórico ficar ilegível, o app guarda uma cópia antes de gravar
  de novo (nada se perde).

## [0.5.0] — 2026-12-13

Fase 5: telas do app para corrigir a turma inteira, e a logo do Hamming no QR.

### Adicionado
- **Corrigir a leitura à mão.** Na tabela da folha, um toque na linha mostra as opções
  (ou "em branco"). A nota é refeita na hora, a linha ganha ✎ e o resumo lista as
  linhas corrigidas à mão. Linhas duvidosas ficam destacadas até serem conferidas.
- **Notas da prova.** Um toque no nome da prova, no histórico, abre os alunos em ordem
  alfabética, com média, maior e menor nota. A tela avisa sobre aluno corrigido mais de
  uma vez, folhas sem nome e questões abertas ainda sem nota.
- **Planilha de notas** (CSV com ";" e vírgula decimal, que abre direto no Excel e no
  Google Planilhas), enviada pelo "Compartilhar" do Android: e-mail, Drive, WhatsApp.
- **Folhas sem nome:** o app recorta da foto o nome que o aluno escreveu no campo
  "Aluno:" e mostra no resultado, no histórico e nas notas. O professor pode digitar o
  nome, que vale para a lista e para a planilha. O nome também pode ser corrigido nas
  folhas que já vêm com nome.
- **Logo do Hamming no centro do QR.** O conteúdo do QR passou para um formato compacto
  (GP2: dados em bits e texto no modo alfanumérico do QR), cerca de 3,5× menor. Isso deixa
  usar a correção de erros máxima com a logo no meio e, mesmo assim, o QR fica menos denso
  e mais fácil de ler do que antes. O celular continua lendo as provas já impressas (GP1).

### Alterado
- O título no cabeçalho do caderno fica sempre numa linha (a letra diminui se ele for
  comprido), para o campo "Aluno:" ter posição fixa (`spec/layout-folha.md`).

## [0.4.0] — 2026-12-13

Fase 4: correção pelo celular, testada com provas impressas num celular de verdade.

### Adicionado
- **Leitor da folha no celular**, em Kotlin puro com ZXing. Ele acha os 4 marcadores,
  descobre a orientação pelo QR, corrige a perspectiva e mede cada bolha em relação ao
  papel. Foi conferido com fotos sintéticas (`spec/amostras/`): foto inclinada, de cabeça
  para baixo, de longe, a lápis, com dupla marcação e com 75 linhas.
- **Correção pela câmera ao vivo.** A câmera mostra o contorno do gabarito e dá a nota
  quando 3 quadros seguidos concordam. Também corrige por foto da galeria.
- **App do celular:**
  - menu Corrigir · Histórico · Foto;
  - histórico das correções agrupado por prova, com média, foto com as bolhas lidas e
    tabela linha a linha (dá para renomear a prova e apagar uma correção);
  - **nota das questões abertas** lançada no celular (0, ¼, ½, ¾ ou inteira), que entra
    na nota final e na média.
- **Código da prova** com 12 letras e números (por exemplo, `K7QM-2XPA-9TRD`), digitado
  em caixinhas no celular e guardado nele depois da primeira vez.
- **Fórmulas em LaTeX** nas questões, entre `\( \)` ou `\[ \]`. O editor tem botão de
  inserir fórmula com atalhos e prévia ao vivo, e o PDF as desenha com o pacote mitex,
  incluído para funcionar sem internet.
- **Busca** de provas, questões, turmas e alunos, sem diferença entre maiúsculas e
  acentos.
- **Backup do banco de questões** num repositório privado do GitHub: "fazer backup" e
  "trazer do GitHub", sem duplicar questões.
- **`Iniciar Hamming.bat`**: abre o programa com dois cliques e oferece criar o atalho na
  área de trabalho, com o ícone do Hamming, sempre que ele não existir. O botão
  "Encerrar o Hamming" fica no rodapé.

### Alterado
- **Layout da folha, versão 2** (`spec/layout-folha.md`): o gabarito virou um bloco no alto
  da 1ª página do caderno, com cabeçalho, quadro de nota e as questões em duas colunas
  separadas por uma linha. O QR tem 38 mm e fica centralizado. A versão 1 foi trocada
  antes de qualquer uso real e não é mais lida.
- Textos do PC revisados ("código da prova"). O programa mostra só o copyright; "Gerado
  por Hamming © Hugo Leal" continua na prova.

### Corrigido
- Rodapé e divisória das colunas em todas as páginas com questões, inclusive a última do
  caderno e a 1ª do segundo aluno em diante.
- Números decimais nas fórmulas (`0,5`) sem o espaço depois da vírgula.
- Coluna do aluno espremida na tabela de gabaritos do PDF do professor.

## [0.3.0] — 2026-12-12

Fase 3: núcleo Kotlin do app Android, mais novos tipos de questão e a nova identidade visual.

### Adicionado
- Projeto Android em `android/`: módulo `nucleo` (Kotlin puro) que lê o QR GP1, calcula
  `layout(q, a)` e corrige a folha, conferido pelos mesmos vetores de `spec/vetores/` que o
  Python; teste instrumentado confirma a criptografia no próprio Android. Módulo `app` com
  uma tela de teste do QR, no tema lousa e com o ícone novo.
- Linguagem visual "Editorial com lousa" no app do PC, com as telas redesenhadas.
- Novos tipos de questão: **verdadeiro ou falso**, **associação de colunas**, **ordenação**
  e **aberta**.
  - As abertas vão sempre para o início do caderno, na mesma ordem em todas as versões,
    com linhas para a resposta. A nota delas é lançada à mão depois da leitura da folha.
  - Associação e ordenação ocupam uma linha da folha por item (`5a`, `5b`…) e valem
    crédito parcial.
  - O PDF do professor mostra o gabarito como o aluno marca (`B`, `V`, `213`) e lista as
    abertas.

### Alterado
- Fontes (IBM Plex Sans, IBM Plex Mono e Source Serif 4, licença OFL) embutidas no app: a
  interface não depende mais da internet nem do Google Fonts.
- Logo, ícones e destaques do PDF migram do azul-tinta para a paleta lousa, giz e
  terracota. O logotipo passa a usar Source Serif 4.
- Contrato: campos opcionais `r`, `u` e `d` no QR e regra de correção por linha
  (`spec/formato-qr.md`, `spec/layout-folha.md`). Provas só de múltipla escolha geram o
  mesmo QR de antes. Novos vetores em `spec/vetores/`.
- Bancos de dados antigos ganham as colunas novas sozinhos, ao abrir o app.

## [0.2.0] — 2026-12-12

Fase 2: o app do PC.

### Adicionado
- App local (`python -m hamming`), aberto no navegador e ouvindo só em `127.0.0.1`.
- Turmas com lista de alunos colada da planilha.
- Banco de questões: até 6 alternativas, alternativas fixas, imagem, etiquetas e
  formatação Typst opcional (fórmulas), validada ao salvar.
- Montagem da prova: questões com posição e peso, turma ou número de versões, chave
  sugerida, nota máxima e embaralhamento.
- PDF dos alunos com Typst: caderno com a versão de cada aluno e a folha de respostas
  no layout v1 (marcadores, QR, nome, bolhas e o rodapé de autoria).
- Exportação em **preto e branco** (o Hamming trata as imagens: fotos com contraste e
  nitidez ajustados, cores diferentes em cinzas diferentes nos diagramas) ou
  **colorida**. O app lembra a última escolha.
- Impressão frente e verso: cada prova começa em folha nova.
- PDF do professor com a chave e o gabarito de cada versão.
- Testes que medem os marcadores no PDF renderizado e leem o QR impresso no pior caso
  (75 questões, nome longo) a 150 dpi.
- Nome **Hamming** e logotipo (`docs/marca/`).
- Aviso obrigatório "Gerado por Hamming © Hugo Leal" no rodapé de toda folha de
  respostas (região "rodapé" no layout v1).
- Linha de autoria em texto aberto no QR ("Gerado por Hamming © Hugo Leal"), também
  autenticada na cifra (AAD).
- `LICENSE` (todos os direitos reservados), README e esquema de releases.

### Alterado
- Pacote Python renomeado de `gerador_provas` para `hamming`.
- **Incompatível:** o texto do QR `GP1` passa a ter duas linhas (autoria + carga) e o AAD
  inclui a autoria. QRs gerados pela `v0.1.0` não são mais aceitos. Nenhuma folha tinha
  sido impressa e o app Android ainda não existe, então o prefixo continua `GP1`.

## [0.1.0] — 2026-12-12

Fase 1: especificação e núcleo Python.

### Adicionado
- Arquitetura: app Python no PC, app Kotlin no Android, sem servidor.
- Formato `GP1` do QR: gabarito cifrado com AES-256-GCM e chave PBKDF2 por prova.
- Layout v1 da folha de respostas com 4 marcadores de canto.
- Embaralhamento determinístico de questões e alternativas, com posições fixas.
- Correção com pesos, questões anuladas e anulação depois da impressão.
- Vetores de teste em `spec/vetores/` para o app Android.

[Não lançado]: https://github.com/hugocesarleal/hamming/compare/v0.10.3...HEAD
[0.10.3]: https://github.com/hugocesarleal/hamming/compare/v0.10.2...v0.10.3
[0.10.2]: https://github.com/hugocesarleal/hamming/compare/v0.10.1...v0.10.2
[0.10.1]: https://github.com/hugocesarleal/hamming/compare/v0.10.0...v0.10.1
[0.10.0]: https://github.com/hugocesarleal/hamming/compare/v0.9.0...v0.10.0
[0.9.0]: https://github.com/hugocesarleal/hamming/compare/v0.8.1...v0.9.0
[0.8.1]: https://github.com/hugocesarleal/hamming/compare/v0.8.0...v0.8.1
[0.8.0]: https://github.com/hugocesarleal/hamming/compare/v0.7.2...v0.8.0
[0.7.2]: https://github.com/hugocesarleal/hamming/compare/v0.7.1...v0.7.2
[0.7.1]: https://github.com/hugocesarleal/hamming/compare/v0.7.0...v0.7.1
[0.7.0]: https://github.com/hugocesarleal/hamming/compare/v0.6.0...v0.7.0
[0.6.0]: https://github.com/hugocesarleal/hamming/compare/v0.5.0...v0.6.0
[0.5.0]: https://github.com/hugocesarleal/hamming/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/hugocesarleal/hamming/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/hugocesarleal/hamming/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/hugocesarleal/hamming/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/hugocesarleal/hamming/releases/tag/v0.1.0
