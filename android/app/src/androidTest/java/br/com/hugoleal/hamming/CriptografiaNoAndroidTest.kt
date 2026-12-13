// Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
package br.com.hugoleal.hamming

import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import br.com.hugoleal.hamming.nucleo.ChaveIncorreta
import br.com.hugoleal.hamming.nucleo.DadosFolha
import br.com.hugoleal.hamming.nucleo.FormatoInvalido
import br.com.hugoleal.hamming.nucleo.Json
import br.com.hugoleal.hamming.nucleo.Qr
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.fail
import org.junit.Test
import org.junit.runner.RunWith

/**
 * Roda os vetores de QR no aparelho: o provedor de criptografia do Android (Conscrypt)
 * não é o mesmo da JVM dos testes do núcleo.
 */
@RunWith(AndroidJUnit4::class)
@Suppress("UNCHECKED_CAST")
class CriptografiaNoAndroidTest {
    private fun hex(s: String) = ByteArray(s.length / 2) { s.substring(it * 2, it * 2 + 2).toInt(16).toByte() }

    private val qr: Map<String, Any?> by lazy {
        val ctx = InstrumentationRegistry.getInstrumentation().context
        Json.ler(ctx.assets.open("qr.json").bufferedReader(Charsets.UTF_8).readText()) as Map<String, Any?>
    }

    @Test
    fun derivaAChaveEDecifraOsVetores() {
        val pid = hex(qr["prova_id"] as String)
        val chave = Qr.derivarChave(qr["senha"] as String, pid)
        assertArrayEquals(hex(qr["chave"] as String), chave)
        val validos = qr["validos"] as List<Map<String, Any?>>
        for (c in validos) {
            val esperado = DadosFolha.deJson(c["dados"] as Map<String, Any?>)
            assertEquals(c["caso"] as String, esperado, Qr.decodificar(c["texto"] as String, chave))
        }
        val porNome = validos.associate { it["caso"] to it["dados"] as Map<String, Any?> }
        for (c in qr["variantes"] as List<Map<String, Any?>>) {
            assertEquals(c["caso"] as String, DadosFolha.deJson(porNome.getValue(c["igual_a"])), Qr.decodificar(c["texto"] as String, chave))
        }
    }

    @Test
    fun recusaOsInvalidos() {
        val pid = hex(qr["prova_id"] as String)
        val chaves = HashMap<String, ByteArray>()
        for (c in qr["invalidos"] as List<Map<String, Any?>>) {
            val chave = chaves.getOrPut(c["senha"] as String) { Qr.derivarChave(c["senha"] as String, pid) }
            try {
                Qr.decodificar(c["texto"] as String, chave)
                fail("${c["caso"]} deveria falhar")
            } catch (e: ChaveIncorreta) {
                assertEquals(c["caso"] as String, "chave_incorreta", c["erro"])
            } catch (e: FormatoInvalido) {
                assertEquals(c["caso"] as String, "formato_invalido", c["erro"])
            }
        }
    }
}
