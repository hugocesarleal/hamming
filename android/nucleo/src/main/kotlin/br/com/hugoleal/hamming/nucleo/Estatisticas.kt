// Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
package br.com.hugoleal.hamming.nucleo

/** Uma folha corrigida, como entra nas estatísticas da prova. */
class FolhaCorrigidaDaProva(
    val dados: DadosFolha,
    val resultado: Resultado,
    /** Fração (0 a 1) de cada questão aberta; `null` = ainda sem nota. */
    val notasAbertas: List<Double?>? = null,
)

/** Como a turma foi numa questão, pela numeração original (a da prova no PC). */
data class EstatisticaQuestao(
    val original: Int,
    val aberta: Boolean,
    val anulada: Boolean,
    val peso: Double,
    /** Folhas que contam (nas abertas, só as que já têm nota). */
    val folhas: Int,
    /** Média do crédito na questão, de 0 a 1 (associação e ordenação valem por linha). */
    val acerto: Double,
    val certas: Int,
    val parciais: Int,
    val erradas: Int,
    val brancos: Int,
    /** Folhas com duas ou mais bolhas marcadas numa linha da questão. */
    val duplas: Int,
    /**
     * Acerto dos ~27% com as maiores notas menos o dos ~27% com as menores, de −1 a 1.
     * `null` com menos de [Estatisticas.MIN_FOLHAS_DISCRIMINACAO] folhas.
     */
    val discriminacao: Double?,
) {
    /** Motivos para o professor conferir a questão (gabarito errado, enunciado confuso…). */
    val alertas: List<Alerta>
        get() = buildList {
            if (anulada || folhas < Estatisticas.MIN_FOLHAS_ALERTA) return@buildList
            if (acerto < Estatisticas.ACERTO_BAIXO) add(Alerta.POUCOS_ACERTARAM)
            if (discriminacao != null && discriminacao < 0) add(Alerta.MELHORES_ERRARAM)
        }
}

enum class Alerta(val texto: String) {
    POUCOS_ACERTARAM("Poucos acertaram"),
    MELHORES_ERRARAM("Os alunos com as maiores notas erraram mais que os outros"),
}

object Estatisticas {
    const val MIN_FOLHAS_DISCRIMINACAO = 6
    const val MIN_FOLHAS_ALERTA = 5
    const val ACERTO_BAIXO = 0.3
    const val FRACAO_DO_GRUPO = 0.27

    fun porQuestao(folhas: List<FolhaCorrigidaDaProva>, anuladas: Set<Int> = emptySet()): List<EstatisticaQuestao> {
        if (folhas.isEmpty()) return emptyList()
        // crédito (0 a 1) de cada folha em cada questão original, e o que aconteceu nela
        class Marca(val credito: Double, val tipo: Char, val dupla: Boolean)
        val porOriginal = sortedMapOf<Int, MutableMap<Int, Marca>>()
        val pesos = HashMap<Int, Double>()
        val abertas = HashSet<Int>()
        for ((f, folha) in folhas.withIndex()) {
            val d = folha.dados
            val linhas = d.linhasPorQuestao ?: List(d.fechadas) { 1 }
            val daLinha = d.questaoDaLinha()
            for (k in 0 until d.fechadas) {
                val sit = folha.resultado.situacoes.filterIndexed { i, _ -> daLinha[i] == k }
                val certas = sit.count { it == Situacao.CERTA || it == Situacao.ANULADA }
                val credito = certas.toDouble() / linhas[k]
                val tipo = when {
                    certas == linhas[k] -> 'c'
                    certas > 0 -> 'p'
                    sit.all { it == Situacao.BRANCO } -> 'b'
                    else -> 'e'
                }
                val o = d.ordemOriginal[k]
                porOriginal.getOrPut(o) { HashMap() }[f] = Marca(credito, tipo, Situacao.MULTIPLA in sit)
                pesos.putIfAbsent(o, d.pesos?.get(k) ?: 1.0)
            }
            d.abertas?.forEachIndexed { j, peso ->
                abertas += j + 1
                pesos.putIfAbsent(j + 1, peso)
                val nota = folha.notasAbertas?.getOrNull(j) ?: return@forEachIndexed
                val tipo = when (nota) { 1.0 -> 'c'; 0.0 -> 'e'; else -> 'p' }
                porOriginal.getOrPut(j + 1) { HashMap() }[f] = Marca(nota, tipo, false)
            }
            for (j in abertas) porOriginal.getOrPut(j) { HashMap() }
        }

        // Desempenho de cada folha só no que já foi corrigido (abertas sem nota ficam de fora,
        // senão quem ainda espera a nota cairia no grupo de baixo).
        val desempenho = DoubleArray(folhas.size) { f ->
            var pontos = 0.0
            var total = 0.0
            for ((o, marcas) in porOriginal) {
                val m = marcas[f] ?: continue
                pontos += m.credito * pesos.getValue(o)
                total += pesos.getValue(o)
            }
            if (total == 0.0) 0.0 else pontos / total
        }
        return porOriginal.map { (o, marcas) ->
            val n = marcas.size
            val disc = if (n >= MIN_FOLHAS_DISCRIMINACAO) {
                val g = maxOf(1, Math.round(n * FRACAO_DO_GRUPO).toInt())
                val quem = marcas.keys.toList()
                val cima = grupo(quem.sortedByDescending { desempenho[it] }, g) { desempenho[it] }
                val baixo = grupo(quem.sortedBy { desempenho[it] }, g) { desempenho[it] }
                cima.entries.sumOf { (f, w) -> w * marcas.getValue(f).credito } / g -
                    baixo.entries.sumOf { (f, w) -> w * marcas.getValue(f).credito } / g
            } else null
            EstatisticaQuestao(
                original = o,
                aberta = o in abertas,
                anulada = o in anuladas,
                peso = pesos.getValue(o),
                folhas = n,
                acerto = if (n == 0) 0.0 else marcas.values.sumOf { it.credito } / n,
                certas = marcas.values.count { it.tipo == 'c' },
                parciais = marcas.values.count { it.tipo == 'p' },
                erradas = marcas.values.count { it.tipo == 'e' },
                brancos = marcas.values.count { it.tipo == 'b' },
                duplas = marcas.values.count { it.dupla },
                discriminacao = disc,
            )
        }
    }

    /**
     * Peso de cada folha num grupo dos [g] primeiros de [ordenadas]. Empatados na fronteira
     * dividem as vagas que sobram, para o resultado não depender da ordem da correção.
     */
    private fun grupo(ordenadas: List<Int>, g: Int, valor: (Int) -> Double): Map<Int, Double> {
        val pesos = HashMap<Int, Double>()
        var i = 0
        while (i < ordenadas.size && i < g) {
            var j = i
            while (j < ordenadas.size && Math.abs(valor(ordenadas[j]) - valor(ordenadas[i])) < 1e-9) j++
            val fracao = (minOf(j, g) - i).toDouble() / (j - i)
            for (t in i until j) pesos[ordenadas[t]] = fracao
            i = j
        }
        return pesos
    }
}
