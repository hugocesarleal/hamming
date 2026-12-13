// Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
package br.com.hugoleal.hamming

import android.graphics.BitmapFactory
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import br.com.hugoleal.hamming.nucleo.Correcao
import br.com.hugoleal.hamming.nucleo.Json
import br.com.hugoleal.hamming.nucleo.Qr
import br.com.hugoleal.hamming.nucleo.leitura.ImagemCinza
import br.com.hugoleal.hamming.nucleo.leitura.LeitorFolha
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith

/**
 * Lê as fotos de spec/amostras/ no aparelho, pelo mesmo caminho do app: JPEG →
 * BitmapFactory → pixels ARGB → cinza → leitor → nota.
 */
@RunWith(AndroidJUnit4::class)
@Suppress("UNCHECKED_CAST")
class LeituraNoAndroidTest {
    @Test
    fun leAsAmostras() {
        val ctx = InstrumentationRegistry.getInstrumentation().context
        val casos = Json.ler(ctx.assets.open("amostras.json").bufferedReader(Charsets.UTF_8).readText()) as List<Map<String, Any?>>
        for (c in casos) {
            val nome = c["caso"] as String
            val bmp = ctx.assets.open(c["arquivo"] as String).use { BitmapFactory.decodeStream(it) }
            val argb = IntArray(bmp.width * bmp.height)
            bmp.getPixels(argb, 0, bmp.width, 0, 0, bmp.width, bmp.height)
            val img = ImagemCinza.deArgb(bmp.width, bmp.height, argb)
            bmp.recycle()
            val folha = LeitorFolha.localizar(img)
            val dados = Qr.decodificar(folha.textoQr, Qr.derivarChave(c["senha"] as String, Qr.lerProvaId(folha.textoQr)))
            val lidas = LeitorFolha.lerBolhas(folha, img, dados)
            assertEquals(nome, c["respostas"] as String, lidas.respostas)
            assertEquals(nome, (c["nota"] as Number).toDouble(), Correcao.corrigir(dados, lidas.respostas).nota, 1e-9)
        }
    }
}
