// Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
// Cadernos de prova + folhas de respostas. Os dados vêm de dados.json, montado por
// hamming/pdf/gerador.py. Todas as posições da folha (em mm na página) vêm do Python,
// que as calcula com hamming/core/layout.py — o mesmo contrato que o app Android usa.

#import "texto.typ": com-formulas

#let d = json("dados.json")
#let L = d.layout
#let destaque = rgb(d.cores.destaque)
#let suave = rgb(d.cores.suave)
#let sans = ("Segoe UI", "Arial", "Liberation Sans", "DejaVu Sans", "Libertinus Serif")
#let serif = ("Libertinus Serif", "Georgia", "Times New Roman", "DejaVu Serif")

#set document(title: d.titulo, author: d.autoria)
#set text(lang: "pt", region: "br", size: 11pt, font: serif)
#set par(justify: true, leading: 0.6em)

#let versao-atual = state("versao", 0)
// Marcas de início e fim de cada caderno. As páginas em branco depois do fim (frente e
// verso) ficam sem divisória e sem rodapé; a última página com questões mantém os dois.
// Usa as marcas do documento inteiro, não um state: o fundo da página é desenhado antes do
// conteúdo, e um state ainda teria o fim do caderno anterior na 1ª página do seguinte.
#let depois-do-caderno() = {
  let p = here().page()
  let inicio = query(<inicio-caderno>).map(m => m.location().page()).filter(i => i <= p)
  let fim = query(<fim-caderno>).map(m => m.location().page()).filter(f => f < p)
  fim.len() > 0 and (inicio.len() == 0 or fim.last() >= inicio.last())
}
// Margens: o conteúdo começa em (MX, MY) na página; posicionar() usa coordenadas da página.
#let MX = 15
#let MY = 12
#let MB = 16
#let COLUNAS-GUTTER = 10
// Divisória entre as duas colunas de questões: na 1ª página começa abaixo do gabarito.
#let divisoria-colunas = context {
  if depois-do-caderno() { return }
  // 1ª página do caderno? (não dá para usar counter(page): ele é zerado depois do fundo)
  let primeira = query(<inicio-caderno>).any(m => m.location().page() == here().page())
  let topo = if primeira { L.moldura.y + L.moldura.a + 5 } else { MY }
  place(top + left, dx: 105mm, dy: topo * 1mm,
    line(length: (297 - MB - 3 - topo) * 1mm, angle: 90deg, stroke: 0.8pt + luma(110)))
}
#set page(
  paper: "a4",
  margin: (x: MX * 1mm, top: MY * 1mm, bottom: MB * 1mm),
  background: divisoria-colunas,
  footer: context {
    if depois-do-caderno() { return }
    line(length: 100%, stroke: 0.4pt + luma(200))
    v(-6pt)
    text(8pt, fill: suave, font: sans)[#d.titulo #h(1fr) Versão #versao-atual.get() · página #counter(page).display()]
  },
)

// Texto do professor: simples (quebras de linha preservadas, fórmulas LaTeX entre \( \) ou
// \[ \]) ou, na opção avançada, marcação Typst.
#let conteudo(texto, markup) = if markup {
  eval(texto, mode: "markup")
} else {
  com-formulas(texto, pb: d.at("modo", default: "cor") == "pb")
}

#let linha-em-branco = box(width: 1fr, baseline: 1pt, line(length: 100%, stroke: 0.5pt))

// Cabeçalho da 1ª página, no formato de prova impressa: campos com linha para preencher e
// um quadro para a nota. Ocupa a faixa de cima, até a moldura do bloco de respostas.
// Campo preenchido: só o texto. Em branco: uma linha para escrever, de comprimento `vazio`
// (none = até o fim da linha).
#let campo(rotulo, valor, vazio: none) = if valor != none and valor != "" {
  box[#rotulo #h(2pt)*#valor*]
} else if vazio == none {
  box(width: 100%)[#rotulo #box(width: 1fr, baseline: 1pt, line(length: 100%, stroke: 0.5pt))]
} else {
  box[#rotulo #box(width: vazio, baseline: 1pt, line(length: 100%, stroke: 0.5pt))]
}

#let titulo-uma-linha(titulo) = box(width: 100%, layout(espaco => {
  let estilo(tam) = text(tam, weight: "bold", fill: destaque, upper(titulo))
  let largura = measure(estilo(11.5pt)).width
  if largura <= espaco.width { estilo(11.5pt) } else { estilo(11.5pt * (espaco.width / largura) * 0.98) }
}))

// Altura das linhas do cabeçalho: um campo já preenchido na geração ocupa só a altura da
// letra; um campo em branco tem espaço para o aluno escrever. A última linha (turma
// e data) tem sempre a altura maior, e tudo fica encostado no bloco de respostas: assim o
// campo "Aluno:" em branco fica sempre no mesmo lugar (L.CAMPO_NOME).
#let CAB-TOPO = 10
#let LINHA-TITULO = 5
#let LINHA-PREENCHIDA = 5
#let LINHA-EM-BRANCO = 6.5
#let preenchido(v) = v != none and v != ""
#let linha-cab(altura, corpo) = block(height: altura * 1mm, width: 100%, spacing: 0pt, align(bottom, corpo))

#let cabecalho(f) = place(top + left, dy: (CAB-TOPO - MY) * 1mm,
  block(width: 100%, height: (L.moldura.y - CAB-TOPO - 2) * 1mm, spacing: 0pt, {
  set par(justify: false, leading: 0.5em)
  set text(10pt, font: serif)
  let NOTA = 38mm
  let VAO = 6mm
  layout(espaco => {
    let largura = espaco.width - NOTA - VAO
    // Itens lado a lado, em ordem, enquanto couberem na largura; o que não cabe vai para a
    // linha seguinte.
    let juntar(itens) = {
      let linhas = ()
      let atual = ()
      let usado = 0pt
      for x in itens {
        let w = measure(x.at(1)).width
        if atual.len() > 0 and usado + 8mm + w > largura {
          linhas.push(atual)
          atual = ()
          usado = 0pt
        }
        usado += if atual.len() > 0 { 8mm + w } else { w }
        atual.push(x)
      }
      if atual.len() > 0 { linhas.push(atual) }
      linhas
    }
    let item(v, corpo) = (preenchido(v), corpo)
    let professor = item(d.professor, campo("Professor:", d.professor, vazio: 45mm))
    let disciplina = item(d.disciplina, campo("Disciplina:", d.disciplina, vazio: 40mm))
    let turma = item(f.turma, campo("Turma:", f.turma, vazio: 35mm))
    let data = item(d.data != "", box[Data: #if d.data != "" [*#d.data*] else [\_\_\_/\_\_\_/\_\_\_\_\_\_]])
    let linhas = juntar((professor, disciplina))
    if preenchido(f.aluno) {
      // nome já impresso: a turma vem na mesma linha, se couber
      let aluno = item(f.aluno, campo("Aluno:", f.aluno))
      linhas += juntar((aluno, turma, data))
    } else {
      // nome em branco: linha inteira, sempre no mesmo lugar (o celular recorta dali)
      linhas += (((false, campo("Aluno:", none)),), (turma, data))
    }
    let altura(l) = if l.all(x => x.at(0)) { LINHA-PREENCHIDA } else { LINHA-EM-BRANCO }
    let alturas = linhas.enumerate().map(((k, l)) => if k == linhas.len() - 1 { LINHA-EM-BRANCO } else { altura(l) })
    let total = LINHA-TITULO + alturas.sum()
    block(height: espaco.height, width: 100%, spacing: 0pt, align(bottom, grid(
      columns: (1fr, NOTA),
      column-gutter: VAO,
      stack(
        linha-cab(LINHA-TITULO, titulo-uma-linha(d.titulo)),
        ..linhas.zip(alturas).map(((l, a)) => linha-cab(a, l.map(x => x.at(1)).join(h(8mm)))),
      ),
      // quadro da nota com a mesma altura das linhas ao lado
      block(width: 100%, height: total * 1mm, stroke: 0.8pt + black, inset: 4pt,
        align(center + top, text(11pt, weight: "bold")[Nota])),
    )))
  })
}))

#let dica(texto) = text(8.5pt, fill: suave, font: sans, style: "italic")[#texto]
#let rotulo(t) = text(weight: "bold", font: sans)[#t]

#let LINHAS-JUNTAS = 2
#let ITENS-JUNTOS = 2
#let ALTURA-DIVISIVEL = 70mm
#let linha-resposta() = {
  v(7.5mm, weak: false)
  line(length: 100%, stroke: 0.4pt + luma(150))
}

// Alternativas (múltipla escolha) ou itens (ordenação), como pares (rótulo, texto).
#let itens-lista(q) = if q.tipo == "multipla" {
  q.alternativas.map(a => (rotulo[(#a.letra)], a.texto))
} else if q.tipo == "ordenacao" {
  q.itens.map(i => (rotulo[(#i.letra)], i.texto))
} else { () }

#let lista(pares, q) = grid(
  columns: (7mm, 1fr),
  row-gutter: 7pt,
  ..pares.map(p => (p.at(0), conteudo(p.at(1), q.markup))).flatten(),
)

// `ate`: mostra só os primeiros itens da lista (o restante vem depois, ver `questao`).
#let corpo-questao(q, ate: none) = {
  let pares = itens-lista(q)
  if ate != none { pares = pares.slice(0, calc.min(ate, pares.len())) }
  if q.tipo == "multipla" {
    lista(pares, q)
  } else if q.tipo == "vf" {
    dica[Marque *V* (verdadeiro) ou *F* (falso) no gabarito.]
  } else if q.tipo == "associacao" {
    set par(justify: false)
    dica[Associe cada item da esquerda a um da direita: no gabarito, marque em cada item (a, b, …) o número correspondente.]
    v(4pt)
    grid(
      columns: (1fr, 1fr),
      column-gutter: 12pt,
      grid(columns: (7mm, 1fr), row-gutter: 7pt,
        ..q.itens.map(i => (rotulo[(#i.letra)], conteudo(i.texto, q.markup))).flatten()),
      grid(columns: (7mm, 1fr), row-gutter: 7pt,
        ..q.opcoes.map(o => (rotulo[#o.numero.], conteudo(o.texto, q.markup))).flatten()),
    )
  } else if q.tipo == "ordenacao" {
    dica[Coloque em ordem: no gabarito, marque em cada item (a, b, …) a sua posição na sequência (1 = primeiro).]
    v(4pt)
    lista(pares, q)
  } else {
    dica[Questão aberta: responda aqui no caderno.]
    for _ in range(calc.min(q.linhas_resposta, LINHAS-JUNTAS)) { linha-resposta() }
    if q.linhas_resposta == 0 { v(30mm) }
  }
}

#let questao-inteira(q, ate: none) = grid(
  columns: (8mm, 1fr),
  text(12pt, weight: "bold", fill: destaque, font: sans)[#q.numero],
  [
    #conteudo(q.enunciado, q.markup)
    #if q.imagem != none {
      v(4pt)
      align(center, image(q.imagem.arquivo, width: q.imagem.largura * 1mm))
    }
    #v(6pt)
    #corpo-questao(q, ate: ate)
  ],
)

// Questão aberta: enunciado, figura e as primeiras linhas ficam juntos; as demais linhas podem
// seguir na próxima coluna ou página. Um bloco inteiro maior que a coluna vazaria da página.
#let questao(q) = if q.tipo == "aberta" {
  block(breakable: true, width: 100%, above: 16pt)[
    #block(breakable: false, width: 100%, questao-inteira(q))
    #pad(left: 8mm)[#for _ in range(q.linhas_resposta - calc.min(q.linhas_resposta, LINHAS-JUNTAS)) { linha-resposta() }]
  ]
} else if q.tipo in ("multipla", "ordenacao") {
  // Questão alta (em geral, com figura): se não couber no espaço que resta na coluna, o
  // enunciado, a figura e os primeiros itens ficam juntos e os demais itens seguem na coluna
  // seguinte, em vez de a questão inteira pular de coluna e deixar um vazio grande.
  context {
    let largura = (210 - 2 * MX - COLUNAS-GUTTER) / 2 * 1mm
    let altura = measure(questao-inteira(q), width: largura).height
    let pares = itens-lista(q)
    if altura <= ALTURA-DIVISIVEL or pares.len() <= ITENS-JUNTOS {
      block(breakable: false, width: 100%, above: 16pt, questao-inteira(q))
    } else {
      block(breakable: true, width: 100%, above: 16pt)[
        #block(breakable: false, width: 100%, below: 7pt, questao-inteira(q, ate: ITENS-JUNTOS))
        #block(breakable: true, width: 100%, above: 7pt, inset: (left: 8mm), lista(pares.slice(ITENS-JUNTOS), q))
      ]
    }
  }
} else {
  block(breakable: false, width: 100%, above: 16pt, questao-inteira(q))
}

// Medidas para a paginação (pdf/paginacao.py): altura de cada questão na largura da coluna,
// altura da parte que não se divide e linhas de resposta que podem ir para a coluna seguinte.
#let medida(q) = context {
  let largura = (210 - 2 * MX - COLUNAS-GUTTER) / 2 * 1mm
  let altura = measure(questao-inteira(q), width: largura).height
  let divisivel = q.tipo in ("multipla", "ordenacao") and itens-lista(q).len() > ITENS-JUNTOS and altura > ALTURA-DIVISIVEL
  let cabeca = if divisivel { measure(questao-inteira(q, ate: ITENS-JUNTOS), width: largura).height } else { altura }
  let linhas = if q.tipo == "aberta" { q.linhas_resposta - calc.min(q.linhas_resposta, LINHAS-JUNTAS) } else { 0 }
  [#metadata((id: q.id, altura: altura.mm(), cabeca: cabeca.mm(), linhas: linhas))<medida>]
}

#let em-mm(v) = v * 1mm
// (x, y) em mm na página; dentro do corpo, a origem é o canto das margens.
#let posicionar(x, y, corpo) = place(top + left, dx: em-mm(x - MX), dy: em-mm(y - MY), corpo)

#let instrucoes-bolhas(f) = text(7.5pt, fill: luma(40), font: sans)[Marque o gabarito preenchendo completamente *uma* bolinha por linha, com caneta azul ou preta. Não rasure e não escreva perto dos quadrados pretos.]

// Bloco de respostas (spec/layout-folha.md): marcadores, QR, grade de bolhas e autoria.
#let bloco(f) = {
  set text(font: sans)
  set par(justify: false)
  // moldura fina, longe dos marcadores (não pode encostar neles)
  let mo = L.moldura
  posicionar(mo.x, mo.y, rect(width: em-mm(mo.l), height: em-mm(mo.a), stroke: 0.6pt + black))
  posicionar(mo.x, mo.y, box(width: em-mm(mo.l), height: em-mm(L.legenda),
    align(center + horizon, instrucoes-bolhas(f))))
  // 4 marcadores pretos (definem o referencial da leitura)
  let lado = L.marcador
  for m in L.marcadores {
    posicionar(m.at(0) - lado / 2, m.at(1) - lado / 2,
      rect(width: em-mm(lado), height: em-mm(lado), fill: black, stroke: none))
  }
  // QR (gabarito cifrado + autoria em claro), centralizado na altura do bloco
  posicionar(L.qr.x, L.qr.y, image(f.qr, width: em-mm(L.qr.l), height: em-mm(L.qr.a)))
  // divisória entre o QR e a grade
  posicionar(L.divisoria.x, L.divisoria.y,
    line(length: em-mm(L.divisoria.a), angle: 90deg, stroke: 0.5pt + luma(150)))
  // grade de bolhas
  let r = L.raio
  for (i, linha) in f.linhas.enumerate() {
    for (j, rot) in linha.bolhas.enumerate() {
      let b = L.bolhas.at(i).at(j)
      posicionar(b.at(0) - r, b.at(1) - r, circle(radius: em-mm(r), inset: 0pt, stroke: 0.5pt + luma(80))[
        #set align(center + horizon)
        #text(5pt, fill: luma(150))[#rot]
      ])
    }
    let t = L.rotulos.at(i)
    posicionar(t.at(0), t.at(1) - 2.25, box(width: em-mm(L.rotulo - 1.5), height: 4.5mm,
      align(right + horizon, text(if linha.rotulo.len() > 2 { 7pt } else { 8pt }, weight: "bold")[#linha.rotulo])))
  }
  // autoria obrigatória (spec/layout-folha.md, região "rodapé")
  posicionar(L.rodape.x, L.rodape.y, box(width: em-mm(L.rodape.l), height: em-mm(L.rodape.a),
    align(right + horizon, text(6pt, fill: luma(85))[#d.autoria])))
}

// Páginas em branco no fim de cada caderno, calculadas pelo gerador.py numa primeira passada
// (vêm por sys.inputs para o mesmo compilador reaproveitar o trabalho da primeira passada).
#let brancas = sys.inputs.at("brancas", default: "").split(",").filter(x => x != "").map(int)
#for (i, f) in d.folhas.enumerate() {
  if i > 0 { pagebreak(to: if d.frente_verso { "odd" } else { none }) }
  [#metadata(none)<inicio-caderno>]
  context [#metadata(here().page())<pagina-inicio>]
  versao-atual.update(f.versao)
  counter(page).update(1)
  cabecalho(f)
  bloco(f)
  // pula a área do bloco e segue o caderno em duas colunas
  v((L.moldura.y + L.moldura.a - MY + 4) * 1mm, weak: false)
  if d.instrucoes != "" {
    // fundo branco: cobre o começo da divisória das colunas
    block(width: 100%, inset: (x: 6pt, y: 5pt), stroke: 0.6pt + black, fill: white, below: 10pt,
      text(9.5pt)[#conteudo(d.instrucoes, false)])
  }
  columns(2, gutter: COLUNAS-GUTTER * 1mm)[
    #if i == 0 {
      context [#metadata(here().position().y.mm())<topo-colunas>]
      for q in f.questoes { medida(q) }
    }
    #for q in f.questoes { questao(q) }
  ]
  [#metadata(none)<fim-caderno>]
  context [#metadata(here().page())<pagina-fim>]
  // páginas em branco para todos os cadernos terem o mesmo tamanho (gerador.py)
  for _ in range(brancas.at(i, default: 0)) {
    pagebreak()
    place(center + horizon, text(9pt, fill: luma(120))[Página deixada em branco])
  }
}
