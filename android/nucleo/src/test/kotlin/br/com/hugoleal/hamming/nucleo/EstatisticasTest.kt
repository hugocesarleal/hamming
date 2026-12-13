// Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
package br.com.hugoleal.hamming.nucleo

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class EstatisticasTest {
    private fun folha(dados: DadosFolha, respostas: String, anuladas: Set<Int> = emptySet(), abertas: List<Double?>? = null) =
        FolhaCorrigidaDaProva(dados, Correcao.corrigir(dados, respostas, anuladas, abertas?.map { it ?: 0.0 }?.takeIf { abertas.all { n -> n != null } }), abertas)

    @Test
    fun contaPelaNumeracaoOriginalEmVersoesEmbaralhadas() {
        // versão 1: posições 1,2,3 = originais 1,2,3; versão 2: = originais 3,1,2
        val v1 = DadosFolha(1, 4, "ABC", listOf(1, 2, 3))
        val v2 = DadosFolha(2, 4, "CAB", listOf(3, 1, 2))
        val e = Estatisticas.porQuestao(listOf(folha(v1, "ABD"), folha(v2, "C-*")))
        assertEquals(listOf(1, 2, 3), e.map { it.original })
        val (q1, q2, q3) = e
        assertEquals(0.5, q1.acerto, 0.0) // v1 certa (A), v2 em branco
        assertEquals(1, q1.certas); assertEquals(1, q1.brancos)
        assertEquals(0.5, q2.acerto, 0.0) // v1 certa (B), v2 dupla
        assertEquals(1, q2.duplas); assertEquals(1, q2.erradas)
        assertEquals(0.5, q3.acerto, 0.0) // v1 errada (D ≠ C), v2 certa (C)
        assertNull(q1.discriminacao)
    }

    @Test
    fun creditoParcialPesosAbertasEAnuladas() {
        // 1 aberta (original 1, peso 2) + múltipla (orig. 2) + associação de 3 linhas (orig. 3, peso 3)
        val d = DadosFolha(1, 4, "BABC", listOf(2, 3), pesos = listOf(1.0, 3.0), tiposLinha = "L333",
            linhasPorQuestao = listOf(1, 3), abertas = listOf(2.0))
        val e = Estatisticas.porQuestao(
            listOf(folha(d, "BABA", setOf(2), listOf(0.5)), folha(d, "A---", setOf(2), null)),
            anuladas = setOf(2),
        )
        val aberta = e.first { it.original == 1 }
        assertTrue(aberta.aberta); assertEquals(2.0, aberta.peso, 0.0)
        assertEquals(1, aberta.folhas) // só a folha com nota lançada
        assertEquals(0.5, aberta.acerto, 0.0); assertEquals(1, aberta.parciais)
        val anulada = e.first { it.original == 2 }
        assertTrue(anulada.anulada); assertEquals(1.0, anulada.acerto, 0.0)
        val assoc = e.first { it.original == 3 }
        assertEquals(3.0, assoc.peso, 0.0)
        assertEquals((2.0 / 3 + 0.0) / 2, assoc.acerto, 1e-12)
        assertEquals(1, assoc.parciais); assertEquals(1, assoc.brancos)
    }

    @Test
    fun discriminacaoNegativaViraAlerta() {
        // questão 1 fácil e "normal"; questão 2: só quem foi mal na prova acertou
        val d = DadosFolha(1, 4, "ABCD", listOf(1, 2, 3, 4))
        val folhas = listOf("ACCD", "ACCD", "ACCD", "ABAA", "ABAA", "ABAA").map { folha(d, it) }
        val e = Estatisticas.porQuestao(folhas)
        val q2 = e.first { it.original == 2 }
        assertEquals(-1.0, q2.discriminacao!!, 1e-12)
        assertEquals(listOf(Alerta.MELHORES_ERRARAM), q2.alertas)
        val q1 = e.first { it.original == 1 }
        assertEquals(0.0, q1.discriminacao!!, 1e-12)
        assertTrue(q1.alertas.isEmpty())
        val q3 = e.first { it.original == 3 }
        assertEquals(1.0, q3.discriminacao!!, 1e-12)
    }

    @Test
    fun poucosAcertaram() {
        val d = DadosFolha(1, 4, "AB", listOf(1, 2))
        val folhas = listOf("AA", "AA", "AA", "AA", "AB").map { folha(d, it) }
        val q2 = Estatisticas.porQuestao(folhas).first { it.original == 2 }
        assertEquals(0.2, q2.acerto, 1e-12)
        assertEquals(listOf(Alerta.POUCOS_ACERTARAM), q2.alertas)
        assertTrue(Estatisticas.porQuestao(folhas, anuladas = setOf(2)).first { it.original == 2 }.alertas.isEmpty())
    }

    @Test
    fun abertaSemNotaNaoPoeAFolhaNoGrupoDeBaixo() {
        // 1 aberta (peso 4) + 4 fechadas. Os 3 com a aberta já lançada erraram a questão 5;
        // os 3 ainda sem nota na aberta acertaram tudo. Pela nota final (aberta pendente = 0)
        // os que esperam a nota cairiam no grupo de baixo e a questão 5 daria um alarme falso.
        val d = DadosFolha(1, 4, "ABCD", listOf(2, 3, 4, 5), abertas = listOf(4.0))
        val folhas = listOf(
            folha(d, "ABCA", abertas = listOf(1.0)), folha(d, "ABCA", abertas = listOf(1.0)), folha(d, "ABCA", abertas = listOf(1.0)),
            folha(d, "ABCD"), folha(d, "ABCD"), folha(d, "ABCD"),
        )
        val q5 = Estatisticas.porQuestao(folhas).first { it.original == 5 }
        assertEquals(1.0, q5.discriminacao!!, 1e-12)
        assertTrue(q5.alertas.isEmpty())
    }

    @Test
    fun empateNaFronteiraNaoDependeDaOrdem() {
        val d = DadosFolha(1, 4, "AB", listOf(1, 2))
        // quatro folhas empatadas: a questão 1 é certa em duas delas, a 2 nas outras duas
        val a = listOf("AA", "AA", "BB", "BB", "AB", "--").map { folha(d, it) }
        val b = listOf("BB", "--", "AA", "AB", "BB", "AA").map { folha(d, it) }
        val ea = Estatisticas.porQuestao(a)
        val eb = Estatisticas.porQuestao(b)
        for (o in 1..2) assertEquals(ea.first { it.original == o }.discriminacao!!, eb.first { it.original == o }.discriminacao!!, 1e-12)
    }
}
