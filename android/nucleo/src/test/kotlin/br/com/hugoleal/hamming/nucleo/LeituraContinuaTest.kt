// Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
package br.com.hugoleal.hamming.nucleo

import br.com.hugoleal.hamming.nucleo.leitura.ImagemCinza
import br.com.hugoleal.hamming.nucleo.leitura.LeituraContinua
import br.com.hugoleal.hamming.nucleo.leitura.LeituraContinua.Passo
import java.awt.image.BufferedImage
import java.awt.image.DataBufferByte
import java.io.File
import java.nio.ByteBuffer
import javax.imageio.ImageIO
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

@Suppress("UNCHECKED_CAST")
class LeituraContinuaTest {
    private val pasta = File(System.getProperty("hamming.amostras") ?: "../../spec/amostras")
    private val casos by lazy { Json.ler(File(pasta, "amostras.json").readText(Charsets.UTF_8)) as List<Map<String, Any?>> }

    private fun caso(nome: String) = casos.first { it["caso"] == nome }

    private fun cinza(nome: String): ImagemCinza {
        val lida = ImageIO.read(File(pasta, caso(nome)["arquivo"] as String))
        val img = BufferedImage(lida.width, lida.height, BufferedImage.TYPE_BYTE_GRAY)
        img.graphics.apply { drawImage(lida, 0, 0, null); dispose() }
        return ImagemCinza(img.width, img.height, (img.raster.dataBuffer as DataBufferByte).data)
    }

    @Test
    fun ficaProntaDepoisDeTresQuadrosIguais() {
        val c = caso("inclinada")
        val chaves = HashMap<String, ByteArray>()
        var pedidas = 0
        val leitura = LeituraContinua({ pid ->
            pedidas++
            chaves.getOrPut(pid.joinToString()) { Qr.derivarChave(c["senha"] as String, pid) }
        })
        val img = cinza("inclinada")
        val p1 = leitura.processar(img)
        assertTrue(p1 is Passo.Lendo && p1.iguais == 1)
        assertTrue(leitura.processar(img) is Passo.Lendo)
        val p3 = leitura.processar(img)
        assertTrue(p3 is Passo.Pronta)
        assertEquals(c["respostas"], (p3 as Passo.Pronta).lidas.respostas)
        assertEquals(3, pedidas)
        // Próxima folha: a mesma é ignorada até sair do quadro.
        leitura.proxima()
        assertTrue(leitura.processar(img) is Passo.JaLida)
        assertTrue(leitura.processar(ImagemCinza(400, 300, ByteArray(400 * 300) { 200.toByte() })) is Passo.SemFolha)
        assertTrue((leitura.processar(img) as Passo.Lendo).iguais == 1)
    }

    @Test
    fun pedeAChaveQuandoNaoConhece() {
        val leitura = LeituraContinua({ null })
        val p = leitura.processar(cinza("reta"))
        assertTrue(p is Passo.FaltaChave)
        assertEquals(caso("reta")["texto_qr"], (p as Passo.FaltaChave).textoQr)
    }

    @Test
    fun chaveErrada() {
        val leitura = LeituraContinua({ pid -> Qr.derivarChave("AAAA-AAAA-AAAA", pid) })
        assertTrue(leitura.processar(cinza("reta")) is Passo.ChaveErrada)
    }

    @Test
    fun semFolha() {
        val vazia = ImagemCinza(400, 300, ByteArray(400 * 300) { 200.toByte() })
        assertTrue(LeituraContinua({ null }).processar(vazia) is Passo.SemFolha)
    }

    @Test
    fun orientacaoComTextoConhecidoDeCabecaParaBaixo() {
        // Com o texto já conhecido, a orientação vem da textura do QR, sem ZXing.
        val c = caso("de_cabeca")
        val leitura = LeituraContinua({ pid -> Qr.derivarChave(c["senha"] as String, pid) })
        val img = cinza("de_cabeca")
        var p: Passo = Passo.SemFolha
        repeat(3) { p = leitura.processar(img) }
        assertEquals(c["respostas"], (p as Passo.Pronta).lidas.respostas)
    }

    @Test
    fun provaGrandeTambemFicaPronta() {
        // QR no meio de um bloco alto: se a altura estimada errar, os quadros seguintes
        // tentam as alturas vizinhas.
        val c = caso("cheia_90")
        val leitura = LeituraContinua({ pid -> Qr.derivarChave(c["senha"] as String, pid) })
        val img = cinza("cheia_90")
        var p: Passo = Passo.SemFolha
        var quadros = 0
        while (p !is Passo.Pronta && quadros < 15) { p = leitura.processar(img); quadros++ }
        println("cheia_90 ao vivo: $quadros quadros")
        assertEquals(c["respostas"], (p as Passo.Pronta).lidas.respostas)
    }

    @Test
    fun girarEPlanoY() {
        val img = ImagemCinza(3, 2, byteArrayOf(1, 2, 3, 4, 5, 6))
        val g90 = img.girar(90)
        assertEquals(2, g90.largura)
        assertArrayEquals(byteArrayOf(4, 1, 5, 2, 6, 3), g90.pixels)
        assertArrayEquals(byteArrayOf(3, 6, 2, 5, 1, 4), img.girar(270).pixels)
        assertArrayEquals(byteArrayOf(6, 5, 4, 3, 2, 1), img.girar(180).pixels)
        // plano com 2 bytes de sobra por linha
        val plano = ByteBuffer.wrap(byteArrayOf(1, 2, 3, 0, 0, 4, 5, 6, 0, 0))
        assertArrayEquals(img.pixels, ImagemCinza.doPlanoY(plano, 3, 2, 5).pixels)
    }
}
