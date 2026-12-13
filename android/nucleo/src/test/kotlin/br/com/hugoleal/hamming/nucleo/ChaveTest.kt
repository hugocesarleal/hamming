// Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
package br.com.hugoleal.hamming.nucleo

import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

/** Mesmos casos de `test_formatar_chave` (desktop/tests/test_qr.py). */
class ChaveTest {
    @Test
    fun formataEValidaOCodigoDaProva() {
        assertEquals("K7QM-2XPA-9TRD", Qr.formatarChave("k7qm 2xpa-9trd"))
        assertEquals("K7QM-2XPA-9TRD", Qr.formatarChave("K7QM2XPA9TRD"))
        for (ruim in listOf("K7QM-2XPA-9TR", "K7QM-2XPA-9TRDX", "K7QM-2XPA-9TR0", "K7QM-2XPA-9TRI", "")) {
            assertThrows(ruim, IllegalArgumentException::class.java) { Qr.formatarChave(ruim) }
        }
    }
}
