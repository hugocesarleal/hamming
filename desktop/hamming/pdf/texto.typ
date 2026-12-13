// Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
// Texto das questões: simples, com quebras de linha, e fórmulas em LaTeX entre \( \) (na
// linha) ou \[ \] (destacada). A conversão do LaTeX é do pacote mitex (pdf/pacotes, Apache-2.0).

#import "@preview/mitex:0.2.6": mi, mitex

#let _formula = regex("(?s)\\\\\\((.*?)\\\\\\)|\\\\\\[(.*?)\\\\\\]")

#let _linhas(t) = t.split("\n").map(l => [#l]).join(linebreak())

#let com-formulas(t) = {
  let partes = ()
  let pos = 0
  for m in t.matches(_formula) {
    if m.start > pos { partes.push(_linhas(t.slice(pos, m.start))) }
    let (na-linha, destacada) = m.captures
    partes.push(if na-linha != none { mi(na-linha) } else { mitex(destacada) })
    pos = m.end
  }
  if pos < t.len() { partes.push(_linhas(t.slice(pos))) }
  partes.join()
}
