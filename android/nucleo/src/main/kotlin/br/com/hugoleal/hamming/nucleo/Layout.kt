// Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
package br.com.hugoleal.hamming.nucleo

import kotlin.math.ceil
import kotlin.math.floor

/**
 * Posições do bloco de respostas, em mm, no referencial dos marcadores
 * (spec/layout-folha.md, versão 3). Igual a `desktop/hamming/core/layout.py`.
 *
 * O bloco tem largura fixa; a altura (distância entre os marcadores de cima e de baixo)
 * depende de quantas linhas de bolhas a prova tem. A grade tem 2 ou 3 colunas, encostada à
 * direita, e o QR cresce no espaço livre à esquerda. As folhas do layout 2 (QR `GP2`/`GP1`)
 * continuam sendo lidas: `layout(q, a, versao = 2)`.
 */
object Layout {
    const val VERSAO_LAYOUT = 3

    const val QUADRO_LARGURA = 180.0
    const val DESLOCAMENTO_X = 15.0
    const val DESLOCAMENTO_Y = 56.0
    const val MARCADOR_LADO = 8.0

    const val LINHA = 6.5
    const val PASSO = 6.0
    const val DIAMETRO = 4.5
    const val ROTULO = 9.0
    const val ESPACO = 3.0
    const val MARGEM = 6.0
    const val GRADE_FIM = 176.0
    const val QR_X = 5.0
    const val QR_LADO = 38.0 // lado mínimo; cresce até QR_MAX com o espaço livre
    const val QR_MAX = 70.0
    const val FOLGA_DIVISORIA = 2.0
    const val COLUNAS_MAX = 3
    const val GRADE_L = GRADE_FIM - (QR_X + QR_LADO + 2 * FOLGA_DIVISORIA)
    const val LINHAS_MAX = 30
    const val BASE = 7.0

    /** Layout 2 (folhas com QR GP2 ou GP1): grade centralizada, QR fixo de 38 mm. */
    object V2 {
        const val ESPACO = 4.0
        const val GRADE_X = 50.0
        const val GRADE_L = 126.0
        const val QR_X = 8.0
        const val LINHAS_MIN = 5
        const val NOME_Y = -32.9
        const val NOME_A = 5.4
    }

    /**
     * Campo "Aluno:" do cabeçalho do caderno, acima do bloco (y negativo), no referencial
     * dos marcadores. Informativo, fora do contrato do bloco: o app recorta dali o nome
     * escrito à mão nas folhas sem nome (spec/layout-folha.md, "Campo do nome").
     */
    const val NOME_X = 0.0
    const val NOME_Y = -27.3
    const val NOME_L = 110.0
    const val NOME_A = 6.1

    /** Altura mínima e máxima do bloco (entre os centros dos marcadores). */
    val ALTURA_MIN = altura(1)
    val ALTURA_MAX = altura(LINHAS_MAX)

    fun larguraColuna(alternativas: Int): Double = ROTULO + alternativas * PASSO

    fun maxColunas(alternativas: Int, versao: Int = VERSAO_LAYOUT): Int =
        if (versao == 2) floor((V2.GRADE_L + V2.ESPACO) / (larguraColuna(alternativas) + V2.ESPACO)).toInt()
        else minOf(COLUNAS_MAX, floor((GRADE_L + ESPACO) / (larguraColuna(alternativas) + ESPACO)).toInt())

    /** Máximo de linhas que cabem no bloco com esse número de bolhas por linha. */
    fun capacidade(alternativas: Int, versao: Int = VERSAO_LAYOUT): Int = LINHAS_MAX * maxColunas(alternativas, versao)

    /** Distância entre os marcadores de cima e de baixo para uma grade com tantas linhas. */
    fun altura(linhas: Int): Double = MARGEM + maxOf(QR_LADO, linhas * LINHA) + BASE

    private fun faixa(altura: Double) = altura - BASE - MARGEM

    /**
     * Antes de decifrar o QR, o tamanho dele não é conhecido: esta é a maior região que ele
     * pode ocupar num bloco dessa altura (contém o QR de qualquer prova, nos layouts 2 e 3).
     */
    fun regiaoQr(altura: Double): Retangulo {
        val lado = minOf(QR_MAX, maxOf(QR_LADO, faixa(altura)))
        return Retangulo(QR_X, MARGEM + (faixa(altura) - lado) / 2, maxOf(lado, V2.QR_X + QR_LADO - QR_X), lado)
    }

    /** Região que fica dentro do QR em qualquer prova (para achar a orientação pela textura). */
    fun nucleoQr(altura: Double): Retangulo = Retangulo(V2.QR_X, MARGEM + (faixa(altura) - QR_LADO) / 2, QR_X + QR_LADO - V2.QR_X, QR_LADO)

    /** A grade também fica centralizada na faixa (só muda quando é mais baixa que o QR). */
    fun gradeY(linhas: Int): Double = MARGEM + (altura(linhas) - BASE - MARGEM - linhas * LINHA) / 2

    /** A altura possível mais perto de uma estimativa (ex.: medida na foto). */
    fun alturaMaisProxima(estimativa: Double): Double =
        (1..LINHAS_MAX).map { altura(it) }.minBy { Math.abs(it - estimativa) }

    /**
     * `questoes` = linhas de bolhas (campo `q`); `alternativas` = bolhas por linha (campo `a`);
     * `versao` = layout da folha impressa (ver [Qr.versaoLayout]).
     */
    fun layout(questoes: Int, alternativas: Int, versao: Int = VERSAO_LAYOUT): LayoutFolha {
        require(alternativas in Qr.MIN_ALTERNATIVAS..Qr.MAX_ALTERNATIVAS) { "alternativas deve estar entre 2 e 6" }
        require(questoes >= 1) { "a folha precisa de pelo menos 1 questão" }
        require(versao == 2 || versao == 3) { "layout desconhecido: $versao" }
        val porColunas = ceil(questoes.toDouble() / maxColunas(alternativas, versao)).toInt()
        val linhas = if (versao == 2) maxOf(minOf(questoes, V2.LINHAS_MIN), porColunas) else porColunas
        require(linhas <= LINHAS_MAX) {
            "$questoes questões com $alternativas alternativas não cabem na folha (máximo ${capacidade(alternativas, versao)})"
        }
        val colunas = ceil(questoes.toDouble() / linhas).toInt()
        val lc = larguraColuna(alternativas)
        val espaco = if (versao == 2) V2.ESPACO else ESPACO
        val larguraBloco = colunas * lc + (colunas - 1) * espaco
        val xInicio = if (versao == 2) V2.GRADE_X + (V2.GRADE_L - larguraBloco) / 2 else GRADE_FIM - larguraBloco
        val yInicio = gradeY(linhas)
        val h = altura(linhas)
        // O QR ocupa o espaço livre à esquerda da grade, sem aumentar a altura do bloco.
        val qrLado = if (versao == 2) QR_LADO else maxOf(QR_LADO, minOf(QR_MAX, xInicio - 2 * FOLGA_DIVISORIA - QR_X, faixa(h)))
        val qr = Retangulo(if (versao == 2) V2.QR_X else QR_X, MARGEM + (faixa(h) - qrLado) / 2, qrLado, qrLado)

        val bolhas = ArrayList<Bolha>(questoes * alternativas)
        val rotulos = ArrayList<Rotulo>(questoes)
        for (i in 0 until questoes) {
            val c = i / linhas
            val r = i % linhas
            val xColuna = xInicio + c * (lc + espaco)
            val y = yInicio + r * LINHA + LINHA / 2
            rotulos.add(Rotulo(i + 1, xColuna, y))
            for (j in 0 until alternativas) {
                bolhas.add(Bolha(i + 1, j, xColuna + ROTULO + j * PASSO + PASSO / 2, y))
            }
        }
        return LayoutFolha(questoes, alternativas, colunas, linhas, h, bolhas, rotulos, qr, versao)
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
    /** Distância entre os centros dos marcadores de cima e de baixo (mm). */
    val altura: Double,
    val bolhas: List<Bolha>,
    val rotulos: List<Rotulo>,
    /** QR com a zona de silêncio. */
    val qr: Retangulo,
    val versao: Int,
) {
    fun bolha(questao: Int, alternativa: Int): Bolha = bolhas[(questao - 1) * alternativas + alternativa]

    /**
     * Bolhas que existem de fato em cada linha da folha desta prova: a grade sempre tem
     * `a` posições, mas V/F, associação e ordenação usam só as primeiras.
     */
    fun bolhasUsadas(dados: DadosFolha): List<List<Bolha>> =
        (1..questoes).map { q -> (0 until dados.bolhasNaLinha(q - 1)).map { j -> bolha(q, j) } }
}
