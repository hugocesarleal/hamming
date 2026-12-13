// Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
package br.com.hugoleal.hamming.nucleo

import java.io.File
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test

/**
 * O núcleo Kotlin precisa dar exatamente o mesmo resultado que o Python nos vetores de
 * spec/vetores/ (gerados por desktop/tests/gerar_vetores.py).
 */
@Suppress("UNCHECKED_CAST")
class VetoresTest {
    private val pasta = File(System.getProperty("hamming.vetores") ?: "../../spec/vetores")

    private fun carregar(nome: String): Any? = Json.ler(File(pasta, nome).readText(Charsets.UTF_8))

    private fun hex(s: String): ByteArray = ByteArray(s.length / 2) { s.substring(it * 2, it * 2 + 2).toInt(16).toByte() }

    private fun Map<String, Any?>.texto(k: String) = this[k] as String
    private fun Map<String, Any?>.mapa(k: String) = this[k] as Map<String, Any?>
    private fun Map<String, Any?>.lista(k: String) = this[k] as List<Any?>
    private fun Any?.num() = (this as Number).toDouble()

    private fun perto(esperado: Double, obtido: Double, msg: String) =
        assertEquals(msg, esperado, obtido, 1e-9 * maxOf(1.0, Math.abs(esperado)))

    @Test
    fun chave() {
        val casos = carregar("chave.json") as List<Map<String, Any?>>
        assertTrue(casos.isNotEmpty())
        for (c in casos) {
            assertArrayEquals(c.texto("senha"), hex(c.texto("chave")), Qr.derivarChave(c.texto("senha"), hex(c.texto("prova_id"))))
        }
    }

    @Test
    fun qrValidosEVariantes() {
        val v = carregar("qr.json") as Map<String, Any?>
        assertEquals(Marca.ATRIBUICAO, v.texto("autoria"))
        val chave = hex(v.texto("chave"))
        assertArrayEquals(chave, Qr.derivarChave(v.texto("senha"), hex(v.texto("prova_id"))))
        val porNome = HashMap<String, Map<String, Any?>>()
        for (c in v.lista("validos") as List<Map<String, Any?>>) {
            val texto = c.texto("texto")
            assertEquals(Marca.ATRIBUICAO, texto.split("\n")[0])
            assertArrayEquals(hex(v.texto("prova_id")), Qr.lerProvaId(texto))
            assertEquals(c.texto("caso"), (c["layout"] as Number).toInt(), Qr.versaoLayout(texto))
            assertEquals(c.texto("caso"), DadosFolha.deJson(c.mapa("dados")), Qr.decodificar(texto, chave))
            if (c["corpo"] != null) assertEquals(c.texto("caso"), DadosFolha.deJson(c.mapa("dados")), Compacto.ler(hex(c.texto("corpo"))))
            assertTrue(texto.split("\n")[1].startsWith(c.texto("formato") + "."))
            porNome[c.texto("caso")] = c.mapa("dados")
        }
        assertTrue("faltou o caso com tipos de questão", "tipos" in porNome)
        assertTrue("faltou o formato antigo", "gp1_tipos" in porNome)
        for (c in v.lista("variantes") as List<Map<String, Any?>>) {
            val esperado = DadosFolha.deJson(porNome.getValue(c.texto("igual_a")))
            assertEquals(c.texto("caso"), esperado, Qr.decodificar(c.texto("texto"), chave))
        }
    }

    @Test
    fun qrInvalidos() {
        val v = carregar("qr.json") as Map<String, Any?>
        val pid = hex(v.texto("prova_id"))
        for (c in v.lista("invalidos") as List<Map<String, Any?>>) {
            val chave = Qr.derivarChave(c.texto("senha"), pid)
            try {
                Qr.decodificar(c.texto("texto"), chave)
                fail("${c.texto("caso")}: deveria falhar")
            } catch (e: ChaveIncorreta) {
                assertEquals(c.texto("caso"), "chave_incorreta", c.texto("erro"))
            } catch (e: FormatoInvalido) {
                assertEquals(c.texto("caso"), "formato_invalido", c.texto("erro"))
            }
        }
    }

    @Test
    fun layout() = verificarLayout("layout.json", Layout.VERSAO_LAYOUT)

    /** Folhas já impressas no layout 2 continuam sendo lidas. */
    @Test
    fun layoutAnterior() = verificarLayout("layout-v2.json", 2)

    private fun verificarLayout(arquivo: String, versao: Int) {
        val v = carregar(arquivo) as Map<String, Any?>
        assertEquals(versao.toLong(), v["versao"])
        assertEquals(Layout.QUADRO_LARGURA, v["largura"].num(), 0.0)
        assertEquals(Layout.MARCADOR_LADO, v["marcador_lado"].num(), 0.0)
        assertEquals(Layout.DIAMETRO, v["diametro_bolha"].num(), 0.0)
        val desl = v.lista("deslocamento_pagina")
        assertEquals(Layout.DESLOCAMENTO_X, desl[0].num(), 0.0)
        assertEquals(Layout.DESLOCAMENTO_Y, desl[1].num(), 0.0)
        val qr = v.mapa("qr")
        assertEquals(if (versao == 2) Layout.V2.QR_X else Layout.QR_X, qr["x"].num(), 0.0)
        if (versao == 2) assertEquals(Layout.QR_LADO, qr["lado"].num(), 0.0)
        else {
            assertEquals(Layout.QR_LADO, qr["lado_minimo"].num(), 0.0)
            assertEquals(Layout.QR_MAX, qr["lado_maximo"].num(), 0.0)
        }
        for ((a, cap) in v.mapa("capacidade")) assertEquals("a=$a", (cap as Number).toInt(), Layout.capacidade(a.toInt(), versao))

        for (e in v.lista("validos") as List<Map<String, Any?>>) {
            val q = (e["questoes"] as Number).toInt()
            val a = (e["alternativas"] as Number).toInt()
            val l = Layout.layout(q, a, versao)
            assertEquals((e["colunas"] as Number).toInt(), l.colunas)
            assertEquals((e["linhas"] as Number).toInt(), l.linhas)
            assertEquals(e["altura"].num(), l.altura, 1e-9)
            val r = e.mapa("qr")
            val esperado = Retangulo(r["x"].num(), r["y"].num(), r["largura"].num(), r["altura"].num())
            assertEquals(esperado.x, l.qr.x, 1e-9)
            assertEquals(esperado.y, l.qr.y, 1e-9)
            assertEquals(esperado.largura, l.qr.largura, 1e-9)
            // a região procurada antes de decifrar contém o QR de verdade
            val busca = Layout.regiaoQr(l.altura)
            assertTrue(busca.x <= l.qr.x && l.qr.x + l.qr.largura <= busca.x + busca.largura + 5)
            assertTrue(busca.y <= l.qr.y + 1e-9 && l.qr.y + l.qr.altura <= busca.y + busca.altura + 1e-9)
            val bolhas = e.lista("bolhas") as List<List<Any?>>
            assertEquals(bolhas.size, l.bolhas.size)
            for ((b, esperado) in l.bolhas.zip(bolhas)) {
                assertEquals((esperado[0] as Number).toInt(), b.questao)
                assertEquals((esperado[1] as Number).toInt(), b.alternativa)
                assertEquals(esperado[2].num(), b.x, 1e-9)
                assertEquals(esperado[3].num(), b.y, 1e-9)
            }
        }
        for (c in v.lista("invalidos") as List<Map<String, Any?>>) {
            try {
                Layout.layout((c["questoes"] as Number).toInt(), (c["alternativas"] as Number).toInt(), versao)
                fail("layout $c deveria falhar")
            } catch (_: IllegalArgumentException) {
            }
        }
    }

    @Test
    fun correcao() {
        val casos = carregar("correcao.json") as List<Map<String, Any?>>
        assertTrue(casos.any { it.texto("caso").startsWith("tipos") })
        for (c in casos) {
            val nome = c.texto("caso")
            val r = Correcao.corrigir(
                DadosFolha.deJson(c.mapa("dados")),
                c.texto("respostas"),
                (c.lista("anuladas_originais")).map { (it as Number).toInt() },
                (c["notas_abertas"] as List<Any?>?)?.map { it.num() },
            )
            val e = c.mapa("esperado")
            assertEquals(nome, e.lista("situacoes"), r.situacoes.map { it.valor })
            assertEquals(nome, (e["acertos"] as Number).toInt(), r.acertos)
            perto(e["pontos"].num(), r.pontos, "$nome pontos")
            perto(e["total"].num(), r.total, "$nome total")
            perto(e["nota"].num(), r.nota, "$nome nota")
            val pq = e.lista("pontos_questoes")
            assertEquals(nome, pq.size, r.pontosQuestoes.size)
            pq.zip(r.pontosQuestoes).forEach { (a, b) -> perto(a.num(), b, "$nome pontos_questoes") }
            assertEquals(nome, e["abertas_pendentes"], r.abertasPendentes)
        }
    }

    @Test
    fun bolhasUsadasPorTipoDeLinha() {
        val d = DadosFolha(
            1, 4, "CBBAC", listOf(3, 4, 5),
            tiposLinha = "LV444", linhasPorQuestao = listOf(1, 1, 3), abertas = listOf(2.0, 3.0),
        )
        val usadas = Layout.layout(d.questoes, d.alternativas).bolhasUsadas(d)
        assertEquals(listOf(4, 2, 4, 4, 4), usadas.map { it.size })
        assertEquals("VF", Qr.rotulosDoTipo('V', 4))
        assertEquals("123", Qr.rotulosDoTipo('3', 4))
        assertEquals(listOf(0, 1, 2, 2, 2), d.questaoDaLinha())
        assertFalse(Correcao.corrigir(d, "CBBAC", notasAbertas = listOf(1.0, 1.0)).abertasPendentes)
    }

    @Test
    fun jsonComEscapes() {
        val j = Json.ler("""{"n":"João \"Zé\"","l":[1,2.5,-3e2,true,null],"o":{}}""") as Map<String, Any?>
        assertEquals("João \"Zé\"", j["n"])
        assertEquals(listOf(1L, 2.5, -300.0, true, null), j["l"])
        assertEquals(emptyMap<String, Any?>(), j["o"])
    }
}
