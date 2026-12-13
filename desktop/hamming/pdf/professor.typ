// Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
// Página só do professor: chave da prova e gabaritos. Não distribuir aos alunos.

#import "texto.typ": com-formulas

#let d = json("dados.json")
#let destaque = rgb(d.destaque)
#let sans = ("Segoe UI", "Arial", "Liberation Sans", "DejaVu Sans", "Libertinus Serif")
#let mono = ("Cascadia Mono", "Consolas", "DejaVu Sans Mono", "Libertinus Mono")

#set document(title: d.titulo + " — professor", author: d.autoria)
#set text(lang: "pt", region: "br", size: 10.5pt, font: sans)
#set page(
  paper: "a4",
  margin: 18mm,
  footer: align(right, text(7pt, fill: luma(110))[#d.autoria]),
)

#block(fill: rgb("#FDECE4"), inset: 8pt, radius: 3pt, width: 100%)[
  *Documento do professor — não distribua aos alunos.*
]
#v(6pt)
#text(16pt, weight: "bold", fill: destaque)[#d.titulo]
#let linha2 = (d.disciplina, d.data).filter(x => x != "")
#if linha2.len() > 0 { linebreak(); linha2.join("  ·  ") }

#v(10pt)
#block(stroke: 1pt + destaque, inset: 12pt, radius: 4pt, width: 100%)[
  Código da prova (o celular pede na primeira correção):
  #v(4pt)
  #align(center, text(24pt, weight: "bold", font: mono, tracking: 1pt)[#d.chave])
  #v(2pt)
  #align(center, text(8pt, fill: luma(110))[identificador da prova: #d.prova_id · nota máxima: #d.nota_maxima])
]

#v(12pt)
== Questões da prova
Estes são os números "originais" das questões, os mesmos em todas as versões: o celular usa
estes números nas estatísticas por questão e para anular uma questão depois da prova.
#if d.abertas.len() > 0 [
  As questões abertas vêm primeiro em todos os cadernos, sempre com estes números. Corrija no
  caderno e lance a nota de cada uma no celular, depois de ler a folha de respostas.
]
#v(4pt)
#table(
  columns: (auto, 1fr, auto, auto),
  stroke: 0.4pt + luma(170),
  inset: 5pt,
  table.header([*Nº*], [*Enunciado*], [*Tipo*], [*Peso*]),
  ..d.questoes.map(q => ([#q.numero], if q.markup { eval(q.enunciado, mode: "markup") } else { com-formulas(q.enunciado) }, text(9pt)[#q.tipo], [#q.peso])).flatten(),
)

#v(12pt)
== Gabarito por versão
#v(4pt)
#table(
  columns: (auto, auto, 1fr, 28%),
  stroke: 0.4pt + luma(170),
  inset: 5pt,
  table.header([*Versão*], [*Aluno*], [*Gabarito* (número da questão no caderno e resposta)], [*Questões originais*]),
  ..d.versoes.map(v => (
    [#v.versao],
    [#v.aluno],
    text(font: mono)[#v.gabarito.map(g => box[#text(fill: luma(120))[#g.at(0))]#h(2pt)*#g.at(1).replace(" ", "")*]).join(h(9pt))],
    text(8pt, font: mono)[#v.ordem.join(" ")],
  )).flatten(),
)
