// Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
package br.com.hugoleal.hamming.nucleo

import br.com.hugoleal.hamming.nucleo.leitura.ImagemCinza
import br.com.hugoleal.hamming.nucleo.leitura.LeitorFolha
import java.awt.image.BufferedImage
import java.io.File
import javax.imageio.ImageIO
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** Recorte do campo "Aluno:" nas fotos de spec/amostras/ (o nome impresso é "Maria Souza"). */
class NomeTest {
    private val pasta = File(System.getProperty("hamming.amostras") ?: "../../spec/amostras")

    private fun cinza(nome: String): ImagemCinza {
        val lida = ImageIO.read(File(pasta, nome))
        val img = BufferedImage(lida.width, lida.height, BufferedImage.TYPE_BYTE_GRAY)
        img.graphics.apply { drawImage(lida, 0, 0, null); dispose() }
        return ImagemCinza(img.width, img.height, (img.raster.dataBuffer as java.awt.image.DataBufferByte).data)
    }

    /** Fração de pixels escuros numa faixa de colunas do recorte. */
    private fun tinta(r: ImagemCinza, de: Double, ate: Double): Double {
        var escuros = 0
        var total = 0
        for (y in 0 until r.altura) for (x in (r.largura * de).toInt() until (r.largura * ate).toInt()) {
            total++
            if (r[x, y] < 110) escuros++
        }
        return escuros.toDouble() / total
    }

    @Test
    fun recortaOCampoDoAlunoQuandoOCabecalhoApareceNaFoto() {
        for (arquivo in listOf("reta.jpg", "inclinada.jpg", "de_cabeca.jpg", "paisagem.jpg")) {
            val img = cinza(arquivo)
            val recorte = LeitorFolha.recortarNome(img, LeitorFolha.localizar(img))
            assertNotNull(arquivo, recorte)
            // "Aluno:" e "Maria Souza" ficam no primeiro terço; o resto é a linha do campo
            assertTrue("$arquivo: sem texto no começo do campo", tinta(recorte!!, 0.0, 0.25) > 0.02)
            assertTrue("$arquivo: texto demais no fim do campo", tinta(recorte, 0.6, 1.0) < 0.06)
        }
    }

    @Test
    fun semOCabecalhoNaFotoNaoRecorta() {
        val img = cinza("so_o_bloco.jpg")
        assertNull(LeitorFolha.recortarNome(img, LeitorFolha.localizar(img)))
    }
}
