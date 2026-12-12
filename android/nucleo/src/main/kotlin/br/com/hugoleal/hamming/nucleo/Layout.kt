// Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
package br.com.hugoleal.hamming.nucleo

import kotlin.math.ceil
import kotlin.math.floor

/**
 * Posições da folha de respostas, em mm, no referencial dos marcadores
 * (spec/layout-folha.md). Igual a `desktop/hamming/core/layout.py`.
 */
object Layout {
    const val VERSAO_LAYOUT = 1

    const val QUADRO_LARGURA = 180.0
    const val QUADRO_ALTURA = 267.0
    const val DESLOCAMENTO_X = 15.0
    const val DESLOCAMENTO_Y = 15.0
    const val MARCADOR_LADO = 8.0

    const val LINHA = 8.0
    const val PASSO = 7.0
    const val DIAMETRO = 5.0
    const val ROTULO = 10.0
    const val ESPACO = 8.0
    const val GRADE_X = 8.0
    const val GRADE_Y = 56.0
    const val GRADE_L = 164.0
    const val GRADE_A = 203.0

    val REGIAO_QR = Retangulo(8.0, 8.0, 36.0, 36.0)
    val REGIAO_NOME = Retangulo(50.0, 8.0, 122.0, 14.0)
    val REGIAO_INFO = Retangulo(50.0, 26.0, 122.0, 18.0)
    val REGIAO_GRADE = Retangulo(GRADE_X, GRADE_Y, GRADE_L, GRADE_A)
    val REGIAO_RODAPE = Retangulo(90.0, 261.0, 80.0, 4.0)

    /** Centros dos 4 marcadores: superior esquerdo, superior direito, inferior esquerdo, inferior direito. */
    val MARCADORES = listOf(0.0 to 0.0, QUADRO_LARGURA to 0.0, 0.0 to QUADRO_ALTURA, QUADRO_LARGURA to QUADRO_ALTURA)

    fun larguraColuna(alternativas: Int): Double = ROTULO + alternativas * PASSO

    fun maxLinhas(): Int = floor(GRADE_A / LINHA).toInt()

    fun maxColunas(alternativas: Int): Int = floor((GRADE_L + ESPACO) / (larguraColuna(alternativas) + ESPACO)).toInt()

    /** Máximo de linhas que cabem numa folha com esse número de bolhas por linha. */
    fun capacidade(alternativas: Int): Int = maxLinhas() * maxColunas(alternativas)

    /** `questoes` = linhas de bolhas (campo `q`); `alternativas` = bolhas por linha (campo `a`). */
    fun layout(questoes: Int, alternativas: Int): LayoutFolha {
        require(alternativas in Qr.MIN_ALTERNATIVAS..Qr.MAX_ALTERNATIVAS) { "alternativas deve estar entre 2 e 6" }
        require(questoes >= 1) { "a folha precisa de pelo menos 1 questão" }
        val colunas = ceil(questoes.toDouble() / maxLinhas()).toInt()
        require(colunas <= maxColunas(alternativas)) {
            "$questoes questões com $alternativas alternativas não cabem numa folha (máximo ${capacidade(alternativas)})"
        }
        val linhas = ceil(questoes.toDouble() / colunas).toInt()
        val lc = larguraColuna(alternativas)
        val larguraBloco = colunas * lc + (colunas - 1) * ESPACO
        val xInicio = GRADE_X + (GRADE_L - larguraBloco) / 2

        val bolhas = ArrayList<Bolha>(questoes * alternativas)
        val rotulos = ArrayList<Rotulo>(questoes)
        for (i in 0 until questoes) {
            val c = i / linhas
            val r = i % linhas
            val xColuna = xInicio + c * (lc + ESPACO)
            val y = GRADE_Y + r * LINHA + LINHA / 2
            rotulos.add(Rotulo(i + 1, xColuna, y))
            for (j in 0 until alternativas) {
                bolhas.add(Bolha(i + 1, j, xColuna + ROTULO + j * PASSO + PASSO / 2, y))
            }
        }
        return LayoutFolha(questoes, alternativas, colunas, linhas, bolhas, rotulos)
    }

    /** Do referencial dos marcadores para coordenadas na página A4 (mm). */
    fun paraPagina(x: Double, y: Double): Pair<Double, Double> = (x + DESLOCAMENTO_X) to (y + DESLOCAMENTO_Y)
}

data class Retangulo(val x: Double, val y: Double, val largura: Double, val altura: Double)

/** Centro de uma bolha. `questao` = linha (1-based); `alternativa` 0 = primeira bolha. */
data class Bolha(val questao: Int, val alternativa: Int, val x: Double, val y: Double)

/** `x` = canto esquerdo do rótulo; `y` = centro vertical da linha. */
data class Rotulo(val questao: Int, val x: Double, val y: Double)

data class LayoutFolha(
    val questoes: Int,
    val alternativas: Int,
    val colunas: Int,
    val linhas: Int,
    val bolhas: List<Bolha>,
    val rotulos: List<Rotulo>,
) {
    fun bolha(questao: Int, alternativa: Int): Bolha = bolhas[(questao - 1) * alternativas + alternativa]

    /**
     * Bolhas que existem de fato em cada linha da folha desta prova: a grade sempre tem
     * `a` posições, mas V/F, associação e ordenação usam só as primeiras.
     */
    fun bolhasUsadas(dados: DadosFolha): List<List<Bolha>> =
        (1..questoes).map { q -> (0 until dados.bolhasNaLinha(q - 1)).map { j -> bolha(q, j) } }
}
