// Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
// Texto das questões: simples, com quebras de linha, fórmulas em LaTeX entre \( \) (na
// linha) ou \[ \] (destacada) e formatação pelos botões do editor: <b>negrito</b>,
// <i>itálico</i>, <u>sublinhado</u> e <cor=#C0392B>cor da letra</cor>. A conversão do LaTeX é do pacote mitex (pdf/pacotes, Apache-2.0).

#import "@preview/mitex:0.2.6": mi, mitex

#let _formula = regex("(?s)\\\\\\((.*?)\\\\\\)|\\\\\\[(.*?)\\\\\\]")

// Vírgula decimal (padrão no Brasil): "0,5" ou "0{,}5" sem o espaço que o LaTeX põe depois
// da vírgula. Uma lista como "(1, 2)", com espaço, não muda.
#let _decimal(f) = f.replace("{,}", ",").replace(regex("(\\d),(\\d)"), m => m.captures.at(0) + "\\mathord{,}" + m.captures.at(1))

#let _linhas(t) = t.split("\n").map(l => [#l]).join(linebreak())

// Fórmula ou marca de formatação (as marcas fora deste formato ficam como texto).
#let _peca = regex("(?s)\\\\\\((.*?)\\\\\\)|\\\\\\[(.*?)\\\\\\]|<(/?)(b|i|u|cor)(?:=(#[0-9A-Fa-f]{6}))?>")

// No preto e branco a cor vira um cinza escuro (legível), proporcional à claridade dela.
#let _cor(hex, pb) = {
  let c = rgb(hex)
  if not pb { return c }
  let (r, g, b, ..) = c.components()
  let claridade = 0.2126 * r / 100% + 0.7152 * g / 100% + 0.0722 * b / 100%
  luma(calc.round(calc.min(claridade * 0.55, 0.42) * 255))
}

#let _estilizar(c, estilos, pb) = {
  for (tipo, valor) in estilos {
    c = if tipo == "b" { text(weight: "bold", c) } else if tipo == "i" { text(style: "italic", c) } else if tipo == "u" { underline(c) } else { text(fill: _cor(valor, pb), c) }
  }
  c
}

#let com-formulas(t, pb: false) = {
  let partes = ()
  let pos = 0
  let estilos = ()
  for m in t.matches(_peca) {
    if m.start > pos { partes.push(_estilizar(_linhas(t.slice(pos, m.start)), estilos, pb)) }
    let (na-linha, destacada, fecha, tipo, valor) = m.captures
    if tipo != none {
      if fecha == "/" {
        let k = estilos.rev().position(e => e.at(0) == tipo)
        if k != none { let _ = estilos.remove(estilos.len() - 1 - k) }
      } else if tipo != "cor" or valor != none {
        estilos.push((tipo, valor))
      }
    } else {
      let f = if na-linha != none { mi(_decimal(na-linha)) } else { mitex(_decimal(destacada)) }
      partes.push(_estilizar(f, estilos, pb))
    }
    pos = m.end
  }
  if pos < t.len() { partes.push(_estilizar(_linhas(t.slice(pos)), estilos, pb)) }
  partes.join()
}
