// Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
// Cadernos de prova + folhas de respostas. Os dados vêm de dados.json, montado por
// hamming/pdf/gerador.py. Todas as posições da folha (em mm na página) vêm do Python,
// que as calcula com hamming/core/layout.py — o mesmo contrato que o app Android usa.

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
#set page(
  paper: "a4",
  margin: (x: 18mm, top: 16mm, bottom: 18mm),
  footer: context align(center, text(8pt, fill: suave, font: sans)[
    #d.titulo · Versão #versao-atual.get() · página #counter(page).display()
  ]),
)

// Texto do professor: simples (quebras de linha preservadas) ou marcação Typst.
#let conteudo(texto, markup) = if markup {
  eval(texto, mode: "markup")
} else {
  texto.split("\n").map(linha => [#linha]).join(linebreak())
}

#let linha-em-branco = box(width: 1fr, baseline: 1pt, line(length: 100%, stroke: 0.5pt))

#let cabecalho(f) = block(width: 100%, inset: 10pt, radius: 3pt, stroke: 0.6pt + suave)[
  #set par(justify: false)
  #text(15pt, weight: "bold", fill: destaque, font: sans)[#d.titulo]
  #let linha2 = (d.disciplina, d.professor, d.data).filter(x => x != "")
  #if linha2.len() > 0 { linebreak(); text(10pt, font: sans)[#linha2.join("  ·  ")] }
  #v(8pt)
  #set text(10.5pt, font: sans)
  #grid(
    columns: (1fr, auto),
    column-gutter: 14pt,
    if f.aluno != none [Nome: *#f.aluno*] else [Nome: #linha-em-branco],
    [#if f.turma != none [Turma: *#f.turma* #h(10pt)]Versão *#f.versao*],
  )
  #if d.instrucoes != "" {
    v(6pt)
    text(9.5pt)[#conteudo(d.instrucoes, false)]
  }
]

#let dica(texto) = text(8.5pt, fill: suave, font: sans, style: "italic")[#texto]
#let rotulo(t) = text(weight: "bold", font: sans)[#t]

#let corpo-questao(q) = {
  if q.tipo == "multipla" {
    grid(
      columns: (7mm, 1fr),
      row-gutter: 7pt,
      ..q.alternativas.map(a => (rotulo[(#a.letra)], conteudo(a.texto, q.markup))).flatten(),
    )
  } else if q.tipo == "vf" {
    dica[Marque *V* (verdadeiro) ou *F* (falso) na folha de respostas.]
  } else if q.tipo == "associacao" {
    dica[Associe cada item da esquerda a um da direita: na folha, marque em cada item (a, b, …) o número correspondente.]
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
    dica[Coloque em ordem: na folha, marque em cada item (a, b, …) a sua posição na sequência (1 = primeiro).]
    v(4pt)
    grid(
      columns: (7mm, 1fr),
      row-gutter: 7pt,
      ..q.itens.map(i => (rotulo[(#i.letra)], conteudo(i.texto, q.markup))).flatten(),
    )
  } else {
    dica[Questão aberta: responda aqui no caderno.]
    for _ in range(q.linhas_resposta) {
      v(7.5mm, weak: false)
      line(length: 100%, stroke: 0.4pt + luma(150))
    }
    if q.linhas_resposta == 0 { v(30mm) }
  }
}

#let questao(q) = block(breakable: q.tipo == "aberta" and q.linhas_resposta > 12, width: 100%, above: 14pt)[
  #grid(
    columns: (7mm, 1fr),
    text(weight: "bold", fill: destaque, font: sans)[#q.numero.],
    [
      #conteudo(q.enunciado, q.markup)
      #if q.imagem != none {
        v(4pt)
        align(center, image(q.imagem.arquivo, width: q.imagem.largura * 1mm))
      }
      #v(6pt)
      #corpo-questao(q)
    ],
  )
]

#let em-mm(v) = v * 1mm
#let posicionar(x, y, corpo) = place(top + left, dx: em-mm(x), dy: em-mm(y), corpo)

#let folha(f) = page(margin: 0pt, header: none, footer: none)[
  #set text(font: sans)
  #set par(justify: false)
  // 4 marcadores pretos (definem o referencial da leitura)
  #let lado = L.marcador
  #for m in L.marcadores {
    posicionar(m.at(0) - lado / 2, m.at(1) - lado / 2,
      rect(width: em-mm(lado), height: em-mm(lado), fill: black, stroke: none))
  }
  // QR (gabarito cifrado + autoria em claro)
  #posicionar(L.qr.x, L.qr.y, image(f.qr, width: em-mm(L.qr.l), height: em-mm(L.qr.a)))
  // nome
  #posicionar(L.nome.x, L.nome.y, rect(
    width: em-mm(L.nome.l), height: em-mm(L.nome.a), inset: (x: 0pt, bottom: 2pt),
    stroke: (bottom: 0.6pt + black),
  )[
    #align(bottom + left)[
      #text(8pt, fill: suave)[NOME] #h(4pt)
      #if f.aluno != none { text(13pt, weight: "bold")[#f.aluno] }
    ]
  ])
  // informações
  #posicionar(L.info.x, L.info.y, box(width: em-mm(L.info.l), height: em-mm(L.info.a))[
    #set text(9pt)
    #if f.turma != none [Turma: *#f.turma* #h(12pt)]Versão: *#f.versao* \
    Prova: *#d.titulo* \
    #let extra = (d.disciplina, d.data).filter(x => x != "")
    #if extra.len() > 0 { text(fill: suave)[#extra.join("  ·  ")] }
  ])
  // instruções
  #posicionar(L.instrucoes.x, L.instrucoes.y, box(width: em-mm(L.instrucoes.l))[
    #text(7.5pt, fill: suave)[Preencha completamente *uma* bolinha por linha, com caneta azul ou preta. Não rasure e não escreva perto dos quadrados pretos.#if f.abertas == 1 [ A questão 1 é aberta: responda no caderno.] else if f.abertas > 1 [ As questões 1 a #f.abertas são abertas: responda no caderno.]]
  ])
  // grade de bolhas
  #let r = L.raio
  #for (i, linha) in f.linhas.enumerate() {
    for (j, rot) in linha.bolhas.enumerate() {
      let b = L.bolhas.at(i).at(j)
      posicionar(b.at(0) - r, b.at(1) - r, circle(radius: em-mm(r), inset: 0pt, stroke: 0.5pt + luma(80))[
        #set align(center + horizon)
        #text(6pt, fill: luma(150))[#rot]
      ])
    }
    let t = L.rotulos.at(i)
    posicionar(t.at(0), t.at(1) - 2.5, box(width: em-mm(L.rotulo - 2), height: 5mm,
      align(right + horizon, text(if linha.rotulo.len() > 2 { 8pt } else { 9pt }, weight: "bold")[#linha.rotulo])))
  }
  // autoria obrigatória (spec/layout-folha.md, região "rodapé")
  #posicionar(L.rodape.x, L.rodape.y, box(width: em-mm(L.rodape.l), height: em-mm(L.rodape.a),
    align(right + horizon, text(6pt, fill: luma(85))[#d.autoria])))
]

#for (i, f) in d.folhas.enumerate() {
  if i > 0 { pagebreak(to: if d.frente_verso { "odd" } else { none }) }
  versao-atual.update(f.versao)
  counter(page).update(1)
  cabecalho(f)
  for q in f.questoes { questao(q) }
  if d.frente_verso { pagebreak(to: "odd", weak: true) }
  folha(f)
}
