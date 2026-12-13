// Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
package br.com.hugoleal.hamming.nucleo

/** Cálculo da nota (spec/formato-qr.md, seção Correção). Igual a `core/correcao.py`. */
object Correcao {
    const val BRANCO = '-'
    const val MULTIPLA = '*'

    /**
     * Corrige uma folha.
     *
     * @param respostas um caractere por linha: bolha marcada (`A` = primeira), `-` ou `*`.
     * @param anuladasOriginais números de questões *originais* anuladas depois da impressão.
     * @param notasAbertas fração (0 a 1) de cada questão aberta; `null` = ainda não lançadas.
     */
    fun corrigir(
        dados: DadosFolha,
        respostas: String,
        anuladasOriginais: Collection<Int> = emptyList(),
        notasAbertas: List<Double>? = null,
    ): Resultado {
        require(respostas.length == dados.questoes) { "esperava ${dados.questoes} respostas, recebi ${respostas.length}" }
        for ((i, r) in respostas.withIndex()) {
            require(r == BRANCO || r == MULTIPLA || r in Qr.letras(dados.bolhasNaLinha(i))) {
                "resposta com caractere inválido na linha ${i + 1}: $respostas"
            }
        }
        val abertas = dados.abertas.orEmpty()
        if (notasAbertas != null) {
            require(notasAbertas.size == abertas.size) { "esperava ${abertas.size} notas de questões abertas" }
            require(notasAbertas.all { it in 0.0..1.0 }) { "as notas das questões abertas são frações entre 0 e 1" }
        }

        val anuladas = anuladasOriginais.toSet()
        val pesos = dados.pesos ?: List(dados.fechadas) { 1.0 }
        val questaoDaLinha = dados.questaoDaLinha()
        val linhasPorQuestao = dados.linhasPorQuestao ?: List(dados.fechadas) { 1 }

        val situacoes = ArrayList<Situacao>(respostas.length)
        val certas = IntArray(dados.fechadas)
        for ((i, r) in respostas.withIndex()) {
            val k = questaoDaLinha[i]
            val s = when {
                dados.gabarito[i] == Qr.ANULADA || dados.ordemOriginal[k] in anuladas -> Situacao.ANULADA
                r == BRANCO -> Situacao.BRANCO
                r == MULTIPLA -> Situacao.MULTIPLA
                r == dados.gabarito[i] -> Situacao.CERTA
                else -> Situacao.ERRADA
            }
            if (s == Situacao.CERTA || s == Situacao.ANULADA) certas[k]++
            situacoes.add(s)
        }

        val pontosQuestoes = (0 until dados.fechadas).map { k -> pesos[k] * certas[k] / linhasPorQuestao[k] }
        val notas = notasAbertas ?: List(abertas.size) { 0.0 }
        var pontosAbertas = 0.0
        for (j in abertas.indices) pontosAbertas += abertas[j] * notas[j]
        // Soma na mesma ordem do Python (sum() da esquerda para a direita), para bater bit a bit.
        var pontos = 0.0
        for (p in pontosQuestoes) pontos += p
        pontos += pontosAbertas
        var total = 0.0
        for (p in pesos) total += p
        var totalAbertas = 0.0
        for (p in abertas) totalAbertas += p
        total += totalAbertas
        val acertos = situacoes.count { it == Situacao.CERTA || it == Situacao.ANULADA }
        return Resultado(
            situacoes = situacoes,
            acertos = acertos,
            pontos = pontos,
            total = total,
            nota = dados.notaMaxima * pontos / total,
            pontosQuestoes = pontosQuestoes,
            abertasPendentes = abertas.isNotEmpty() && notasAbertas == null,
        )
    }
}

enum class Situacao(val valor: String) {
    CERTA("certa"),
    ERRADA("errada"),
    BRANCO("branco"),
    MULTIPLA("multipla"),
    ANULADA("anulada"),
}

data class Resultado(
    /** Uma por linha da folha. */
    val situacoes: List<Situacao>,
    /** Linhas certas ou anuladas. */
    val acertos: Int,
    /** Fechadas + abertas, na escala dos pesos. */
    val pontos: Double,
    /** Soma de todos os pesos (fechadas + abertas). */
    val total: Double,
    val nota: Double,
    /** Pontos de cada questão fechada, na ordem da folha. */
    val pontosQuestoes: List<Double>,
    /** Há questões abertas sem nota lançada (contam 0). */
    val abertasPendentes: Boolean,
)
