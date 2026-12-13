// Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
package br.com.hugoleal.hamming.nucleo

import br.com.hugoleal.hamming.nucleo.leitura.ImagemCinza
import br.com.hugoleal.hamming.nucleo.leitura.LeitorFolha
import java.awt.image.BufferedImage
import java.io.File
import javax.imageio.ImageIO
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * Leitura de ponta a ponta nas fotos sintéticas de spec/amostras/ (geradas por
 * desktop/tests/gerar_amostras.py a partir do PDF real): marcadores → QR → chave →
 * bolhas → nota.
 */
@Suppress("UNCHECKED_CAST")
class LeituraTest {
    private val pasta = File(System.getProperty("hamming.amostras") ?: "../../spec/amostras")

    private fun cinza(arquivo: File): ImagemCinza {
        val lida = ImageIO.read(arquivo)
        val img = BufferedImage(lida.width, lida.height, BufferedImage.TYPE_BYTE_GRAY)
        img.graphics.apply { drawImage(lida, 0, 0, null); dispose() }
        val bytes = (img.raster.dataBuffer as java.awt.image.DataBufferByte).data
        return ImagemCinza(img.width, img.height, bytes)
    }

    @Test
    fun todasAsAmostras() = lerAmostras(pasta)

    /** Fotos de folhas no layout 2 (QR GP2), impressas antes do layout 3. */
    @Test
    fun amostrasDoLayoutAnterior() {
        val anteriores = File(pasta, "layout2")
        if (anteriores.isDirectory) lerAmostras(anteriores)
    }

    private fun lerAmostras(pasta: File) {
        val casos = Json.ler(File(pasta, "amostras.json").readText(Charsets.UTF_8)) as List<Map<String, Any?>>
        assertTrue(casos.size >= 8)
        val falhas = ArrayList<String>()
        for (c in casos) {
            val nome = c["caso"] as String
            val inicio = System.nanoTime()
            try {
                val img = cinza(File(pasta, c["arquivo"] as String))
                val folha = LeitorFolha.localizar(img)
                assertEquals(nome, c["texto_qr"], folha.textoQr)
                val chave = Qr.derivarChave(c["senha"] as String, Qr.lerProvaId(folha.textoQr))
                val dados = Qr.decodificar(folha.textoQr, chave)
                assertEquals(nome, DadosFolha.deJson(c["dados"] as Map<String, Any?>), dados)
                val lidas = LeitorFolha.lerBolhas(folha, img, dados)
                val ms = (System.nanoTime() - inicio) / 1_000_000
                val esperado = c["respostas"] as String
                println("$nome: ${img.largura}x${img.altura}, limiar ${"%.2f".format(lidas.limiar)}, duvidosas ${lidas.duvidosas.size}, $ms ms")
                if (lidas.respostas != esperado) {
                    val erradas = esperado.indices.filter { esperado[it] != lidas.respostas[it] }
                    falhas.add("$nome: linhas $erradas — esperado ${erradas.map { esperado[it] }}, lido ${erradas.map { lidas.respostas[it] }}, " +
                        "escuridão ${erradas.map { lidas.escuridao[it].map { v -> "%.2f".format(v) } }}")
                } else {
                    val nota = Correcao.corrigir(dados, lidas.respostas).nota
                    assertEquals(nome, (c["nota"] as Number).toDouble(), nota, 1e-9)
                }
            } catch (e: Exception) {
                falhas.add("$nome: ${e::class.simpleName}: ${e.message}")
            } catch (e: AssertionError) {
                falhas.add("$nome: ${e.message}")
            }
        }
        assertTrue(falhas.joinToString("\n"), falhas.isEmpty())
    }
}
