// Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
// Texto das questões: simples, com quebras de linha, e fórmulas em LaTeX entre \( \) (na
// linha) ou \[ \] (destacada). A conversão do LaTeX é do pacote mitex (pdf/pacotes, Apache-2.0).

#import "@preview/mitex:0.2.6": mi, mitex

#let _formula = regex("(?s)\\\\\\((.*?)\\\\\\)|\\\\\\[(.*?)\\\\\\]")

// Vírgula decimal (padrão no Brasil): "0,5" ou "0{,}5" sem o espaço que o LaTeX põe depois
// da vírgula. Uma lista como "(1, 2)", com espaço, não muda.
#let _decimal(f) = f.replace("{,}", ",").replace(regex("(\\d),(\\d)"), m => m.captures.at(0) + "\\mathord{,}" + m.captures.at(1))

#let _linhas(t) = t.split("\n").map(l => [#l]).join(linebreak())

#let com-formulas(t) = {
  let partes = ()
  let pos = 0
  for m in t.matches(_formula) {
    if m.start > pos { partes.push(_linhas(t.slice(pos, m.start))) }
    let (na-linha, destacada) = m.captures
    partes.push(if na-linha != none { mi(_decimal(na-linha)) } else { mitex(_decimal(destacada)) })
    pos = m.end
  }
  if pos < t.len() { partes.push(_linhas(t.slice(pos))) }
  partes.join()
}
