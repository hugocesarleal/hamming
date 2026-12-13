// Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
package br.com.hugoleal.hamming.nucleo

/** Corpo compacto do GP2: os campos da folha em bits ("Corpo compacto" em spec/formato-qr.md). */
object Compacto {
    private const val TIPOS = "LV23456"
    private const val PRESENCA = "pntrud"

    private class Leitor(private val dados: ByteArray) {
        var pos = 0 // em bits
            private set

        fun bits(largura: Int): Int {
            var valor = 0
            repeat(largura) {
                val byte = pos / 8
                if (byte >= dados.size) throw FormatoInvalido("dados do QR terminaram antes da hora")
                valor = (valor shl 1) or ((dados[byte].toInt() shr (7 - pos % 8)) and 1)
                pos++
            }
            return valor
        }

        fun natural(): Int {
            var valor = 0
            var deslocamento = 0
            while (true) {
                val bloco = bits(7)
                valor = valor or ((bloco and 63) shl deslocamento)
                deslocamento += 6
                if (bloco and 64 == 0) return valor
                if (deslocamento > 24) throw FormatoInvalido("número grande demais no QR")
            }
        }

        fun decimal(): Double {
            val casas = bits(2)
            var div = 1
            repeat(casas) { div *= 10 }
            return natural().toDouble() / div
        }

        fun alinhar() {
            if (pos % 8 != 0 && bits(8 - pos % 8) != 0) throw FormatoInvalido("bits de preenchimento diferentes de zero")
        }
    }

    /** Bits para guardar um número de 0 a n − 1. */
    private fun largura(n: Int): Int = maxOf(1, 32 - Integer.numberOfLeadingZeros(n - 1))

    fun ler(corpo: ByteArray): DadosFolha {
        val r = Leitor(corpo)
        val versao = r.natural()
        val q = r.natural()
        val alternativas = r.bits(3) + Qr.MIN_ALTERNATIVAS
        val presente = PRESENCA.associateWith { r.bits(1) == 1 }
        if (q !in 1..1000) throw FormatoInvalido("número de linhas inválido")
        val notaMaxima = r.decimal()
        val tipos = if (presente.getValue('r')) {
            String(CharArray(q) {
                val c = r.bits(3)
                if (c >= TIPOS.length) throw FormatoInvalido("tipo de linha inválido")
                TIPOS[c]
            })
        } else null
        val linhas = if (presente.getValue('u')) {
            val lista = ArrayList<Int>()
            while (lista.sum() < q) {
                val u = r.natural()
                if (u < 1) throw FormatoInvalido("questão sem linhas")
                lista.add(u)
            }
            lista
        } else null
        val abertas = if (presente.getValue('d')) {
            val quantas = r.natural()
            if (quantas !in 1..1000) throw FormatoInvalido("número de abertas inválido")
            List(quantas) { r.decimal() }
        } else null
        val gabarito = String(CharArray(q) {
            when (val c = r.bits(3)) {
                7 -> Qr.ANULADA
                6 -> throw FormatoInvalido("gabarito inválido")
                else -> 'A' + c
            }
        })
        val fechadas = linhas?.size ?: q
        val na = abertas?.size ?: 0
        val w = largura(fechadas)
        val ordem = List(fechadas) { r.bits(w) + na + 1 }
        val pesos = if (presente.getValue('p')) List(fechadas) { r.decimal() } else null
        r.alinhar()
        val textos = HashMap<Char, String>()
        for (campo in "nt") {
            if (!presente.getValue(campo)) continue
            val tamanho = r.bits(8)
            val bytes = ByteArray(tamanho) { r.bits(8).toByte() }
            val decodificador = Charsets.UTF_8.newDecoder()
            textos[campo] = try {
                decodificador.decode(java.nio.ByteBuffer.wrap(bytes)).toString()
            } catch (e: java.nio.charset.CharacterCodingException) {
                throw FormatoInvalido("texto inválido no QR", e)
            }
        }
        if (r.pos != corpo.size * 8) throw FormatoInvalido("sobram dados no QR")
        return try {
            DadosFolha(
                versao = versao, alternativas = alternativas, gabarito = gabarito, ordemOriginal = ordem,
                notaMaxima = notaMaxima, pesos = pesos, nome = textos['n'], turma = textos['t'],
                tiposLinha = tipos, linhasPorQuestao = linhas, abertas = abertas,
            )
        } catch (e: IllegalArgumentException) {
            throw FormatoInvalido("conteúdo do QR inválido: ${e.message}", e)
        }
    }
}
