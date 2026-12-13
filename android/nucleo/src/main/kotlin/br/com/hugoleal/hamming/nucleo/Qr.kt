// Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
package br.com.hugoleal.hamming.nucleo

import java.text.Normalizer
import java.util.Base64
import javax.crypto.AEADBadTagException
import javax.crypto.Cipher
import javax.crypto.Mac
import javax.crypto.spec.GCMParameterSpec
import javax.crypto.spec.SecretKeySpec

/** Identidade do software. Igual a `desktop/hamming/core/marca.py`. */
object Marca {
    const val NOME = "Hamming"
    const val AUTOR = "Hugo Leal"

    /** Aviso de autoria: 1ª linha do QR (autenticada no AAD) e rodapé da folha. */
    const val ATRIBUICAO = "Gerado por $NOME © $AUTOR"
}

open class ErroQr(mensagem: String, causa: Throwable? = null) : Exception(mensagem, causa)

/** O texto não é um QR do Hamming bem formado. */
class FormatoInvalido(mensagem: String, causa: Throwable? = null) : ErroQr(mensagem, causa)

/** A chave não corresponde a esta prova (ou o QR foi alterado). */
class ChaveIncorreta(mensagem: String, causa: Throwable? = null) : ErroQr(mensagem, causa)

/** Conteúdo do QR da folha de respostas — formatos GP3 (atual), GP2 e GP1 (legado); spec/formato-qr.md. */
object Qr {
    const val PREFIXO = "GP3." // corpo do GP2, folha no layout 3
    const val PREFIXO_GP2 = "GP2."
    const val PREFIXO_GP1 = "GP1."
    const val ITERACOES_PBKDF2 = 200_000
    const val TAMANHO_PROVA_ID = 8
    const val TAMANHO_NONCE = 12
    const val TAMANHO_TAG = 16
    const val MIN_ALTERNATIVAS = 2
    const val MAX_ALTERNATIVAS = 6
    const val ANULADA = 'X'
    const val LINHA_LETRAS = 'L'
    const val LINHA_VF = 'V'

    /** Letras válidas para `alternativas` bolhas: 4 → "ABCD". */
    fun letras(alternativas: Int): String = "ABCDEFGHIJKLMNOPQRSTUVWXYZ".take(alternativas)

    /** Quantas bolhas tem uma linha da folha, pelo seu caractere em `r`. */
    fun bolhasDoTipo(tipoLinha: Char, alternativas: Int): Int = when {
        tipoLinha == LINHA_LETRAS -> alternativas
        tipoLinha == LINHA_VF -> 2
        tipoLinha.isDigit() && tipoLinha.digitToInt() in MIN_ALTERNATIVAS..MAX_ALTERNATIVAS -> tipoLinha.digitToInt()
        else -> throw IllegalArgumentException("tipo de linha inválido: '$tipoLinha'")
    }

    /** O que vem impresso dentro de cada bolha da linha. */
    fun rotulosDoTipo(tipoLinha: Char, alternativas: Int): String = when (tipoLinha) {
        LINHA_LETRAS -> letras(alternativas)
        LINHA_VF -> "VF"
        else -> "123456".take(bolhasDoTipo(tipoLinha, alternativas))
    }

    /** Símbolos do código da prova: sem 0/O e 1/I/L, que se confundem. */
    const val ALFABETO_CHAVE = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
    const val TAMANHO_CHAVE = 12

    /**
     * Código da prova digitado (com ou sem traços e espaços, maiúsculas ou minúsculas) no
     * formato que entra na derivação: `XXXX-XXXX-XXXX`. Ver "Formato da chave" em
     * spec/formato-qr.md.
     */
    fun formatarChave(codigo: String): String {
        val c = codigo.uppercase().filter { it.isLetterOrDigit() }
        require(c.length == TAMANHO_CHAVE) { "o código da prova tem $TAMANHO_CHAVE caracteres" }
        require(c.all { it in ALFABETO_CHAVE }) { "o código da prova só usa letras e números sem 0, O, 1, I e L" }
        return c.chunked(4).joinToString("-")
    }

    fun normalizarSenha(senha: String): String {
        val n = Normalizer.normalize(senha, Normalizer.Form.NFC).trim()
        require(n.isNotEmpty()) { "a senha não pode ser vazia" }
        return n
    }

    /**
     * Chave AES-256 da prova: PBKDF2-HMAC-SHA256(senha em UTF-8, sal = prova_id, 200 mil).
     *
     * Implementado aqui (e não com `SecretKeyFactory`) para não depender de como cada
     * provedor converte a senha em bytes.
     */
    fun derivarChave(senha: String, provaId: ByteArray): ByteArray {
        require(provaId.size == TAMANHO_PROVA_ID) { "prova_id deve ter $TAMANHO_PROVA_ID bytes" }
        val mac = Mac.getInstance("HmacSHA256")
        mac.init(SecretKeySpec(normalizarSenha(senha).toByteArray(Charsets.UTF_8), "HmacSHA256"))
        // dklen = 32 = um bloco do SHA-256: T1 = U1 ^ U2 ^ ... ^ Uc
        mac.update(provaId)
        var u = mac.doFinal(byteArrayOf(0, 0, 0, 1))
        val t = u.copyOf()
        repeat(ITERACOES_PBKDF2 - 1) {
            u = mac.doFinal(u)
            for (k in t.indices) t[k] = (t[k].toInt() xor u[k].toInt()).toByte()
        }
        return t
    }

    private fun aad(provaId: ByteArray, formato: String): ByteArray =
        formato.toByteArray(Charsets.US_ASCII) + provaId + Marca.ATRIBUICAO.toByteArray(Charsets.UTF_8)

    /** Base45 (RFC 9285) sem o espaço: ver "Base44" na spec. */
    const val BASE44 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ$%*+-./:"

    fun deBase44(texto: String): ByteArray {
        if (texto.length % 3 == 1) throw FormatoInvalido("Base44 inválido")
        val saida = java.io.ByteArrayOutputStream()
        var i = 0
        while (i < texto.length) {
            val bloco = texto.substring(i, minOf(i + 3, texto.length))
            var n = 0
            var peso = 1
            for (c in bloco) {
                val v = BASE44.indexOf(c)
                if (v < 0) throw FormatoInvalido("Base44 inválido")
                n += v * peso
                peso *= 44
            }
            if (bloco.length == 3) {
                if (n > 0xFFFF) throw FormatoInvalido("Base44 inválido")
                saida.write(n shr 8)
                saida.write(n and 0xFF)
            } else {
                if (n > 0xFF) throw FormatoInvalido("Base44 inválido")
                saida.write(n)
            }
            i += 3
        }
        return saida.toByteArray()
    }

    /** Tolera leitores que decodificam UTF-8 como Latin-1 ("Â©"). */
    private fun normalizarAutoria(linha: String): String =
        Normalizer.normalize(linha.replace("Â©", "©"), Normalizer.Form.NFC).trim()

    /** Layout da folha impressa com este QR: 3 no GP3; 2 nos formatos anteriores. */
    fun versaoLayout(texto: String): Int = if (binario(texto).first == "GP3") 3 else 2

    /** O formato ("GP1", "GP2" ou "GP3") e o binário da carga. */
    private fun binario(texto: String): Pair<String, ByteArray> {
        val linhas = texto.replace("\r\n", "\n").trim().split("\n")
        if (linhas.size != 2) throw FormatoInvalido("não é um QR do Hamming (esperava autoria + carga)")
        val autoria = linhas[0]
        val carga = linhas[1].trim()
        if (normalizarAutoria(autoria) != Marca.ATRIBUICAO) throw FormatoInvalido("QR sem a autoria oficial do Hamming")
        val (formato, bin) = when {
            carga.startsWith(PREFIXO) || carga.startsWith(PREFIXO_GP2) ->
                carga.substring(0, 3) to deBase44(carga.substring(PREFIXO.length))
            carga.startsWith(PREFIXO_GP1) -> {
                val corpo = carga.substring(PREFIXO_GP1.length)
                "GP1" to try {
                    Base64.getUrlDecoder().decode(corpo + "=".repeat((4 - corpo.length % 4) % 4))
                } catch (e: IllegalArgumentException) {
                    throw FormatoInvalido("base64 inválido", e)
                }
            }
            else -> throw FormatoInvalido("não é um QR do Hamming (prefixo GP3. ausente)")
        }
        if (bin.size < TAMANHO_PROVA_ID + TAMANHO_NONCE + TAMANHO_TAG + 1) throw FormatoInvalido("QR curto demais")
        return formato to bin
    }

    /** Identifica a prova sem precisar da senha. */
    fun lerProvaId(texto: String): ByteArray = binario(texto).second.copyOfRange(0, TAMANHO_PROVA_ID)

    fun decodificar(texto: String, chave: ByteArray): DadosFolha {
        val (formato, bin) = binario(texto)
        val provaId = bin.copyOfRange(0, TAMANHO_PROVA_ID)
        val nonce = bin.copyOfRange(TAMANHO_PROVA_ID, TAMANHO_PROVA_ID + TAMANHO_NONCE)
        val cifrado = bin.copyOfRange(TAMANHO_PROVA_ID + TAMANHO_NONCE, bin.size)
        val claro = try {
            val cifra = Cipher.getInstance("AES/GCM/NoPadding")
            cifra.init(Cipher.DECRYPT_MODE, SecretKeySpec(chave, "AES"), GCMParameterSpec(TAMANHO_TAG * 8, nonce))
            cifra.updateAAD(aad(provaId, formato))
            cifra.doFinal(cifrado)
        } catch (e: AEADBadTagException) {
            throw ChaveIncorreta("chave incorreta para esta prova", e)
        }
        if (formato == "GP2" || formato == "GP3") return Compacto.ler(claro)
        val json = try {
            Json.ler(String(claro, Charsets.UTF_8))
        } catch (e: Json.Erro) {
            throw FormatoInvalido("JSON inválido dentro do QR", e)
        }
        @Suppress("UNCHECKED_CAST")
        val mapa = json as? Map<String, Any?> ?: throw FormatoInvalido("conteúdo do QR inválido: não é um objeto")
        return DadosFolha.deJson(mapa)
    }
}

/**
 * O que vai cifrado no QR de uma folha. A folha é uma grade de *linhas* de bolhas: cada
 * questão de múltipla escolha ou V/F é uma linha; associação e ordenação usam várias
 * (`linhasPorQuestao`); as abertas não usam nenhuma (`abertas`).
 */
data class DadosFolha(
    val versao: Int,
    val alternativas: Int,
    val gabarito: String,
    val ordemOriginal: List<Int>,
    val notaMaxima: Double = 10.0,
    val pesos: List<Double>? = null,
    val nome: String? = null,
    val turma: String? = null,
    val tiposLinha: String? = null,
    val linhasPorQuestao: List<Int>? = null,
    val abertas: List<Double>? = null,
) {
    init {
        val q = gabarito.length
        require(versao >= 1) { "versao deve ser >= 1" }
        require(alternativas in Qr.MIN_ALTERNATIVAS..Qr.MAX_ALTERNATIVAS) { "alternativas deve estar entre 2 e 6" }
        require(q >= 1) { "o gabarito não pode ser vazio" }
        require(tiposLinha == null || tiposLinha.length == q) { "tipos_linha deve ter um caractere por linha" }
        for ((i, g) in gabarito.withIndex()) {
            val n = bolhasNaLinha(i)
            require(n <= alternativas) { "linha ${i + 1}: mais bolhas que alternativas" }
            require(g == Qr.ANULADA || g in Qr.letras(n)) { "gabarito com letra inválida: $gabarito" }
        }
        if (linhasPorQuestao != null) {
            require(linhasPorQuestao.all { it >= 1 } && linhasPorQuestao.sum() == q) { "linhas_por_questao deve somar o número de linhas" }
        }
        val na = abertas?.size ?: 0
        require(ordemOriginal.size == fechadas) { "ordem_original deve ter um item por questão fechada" }
        require(ordemOriginal.sorted() == (na + 1..na + fechadas).toList()) { "ordem_original deve ser uma permutação das questões fechadas" }
        require(notaMaxima > 0) { "nota_maxima deve ser > 0" }
        if (pesos != null) {
            require(pesos.size == fechadas) { "pesos deve ter um item por questão fechada" }
            require(pesos.all { it > 0 }) { "pesos devem ser > 0" }
        }
        require(abertas == null || (abertas.isNotEmpty() && abertas.all { it > 0 })) { "abertas deve ter pesos > 0" }
    }

    /** Número de linhas de bolhas na folha (o campo `q`). */
    val questoes: Int get() = gabarito.length

    /** Número de questões fechadas (marcadas na folha). */
    val fechadas: Int get() = linhasPorQuestao?.size ?: gabarito.length

    fun tipoDaLinha(i: Int): Char = tiposLinha?.get(i) ?: Qr.LINHA_LETRAS

    fun bolhasNaLinha(i: Int): Int = Qr.bolhasDoTipo(tipoDaLinha(i), alternativas)

    /** Para cada linha, o índice (0-based, ordem da folha) da questão fechada. */
    fun questaoDaLinha(): List<Int> =
        linhasPorQuestao?.flatMapIndexed { k, u -> List(u) { k } } ?: List(gabarito.length) { it }

    companion object {
        /** Monta a partir do JSON decifrado; qualquer problema vira [FormatoInvalido]. */
        fun deJson(d: Map<String, Any?>): DadosFolha {
            val folha = try {
                DadosFolha(
                    versao = inteiro(d["v"]),
                    alternativas = inteiro(d["a"]),
                    gabarito = d["g"] as? String ?: throw IllegalArgumentException("g ausente"),
                    ordemOriginal = lista(d["o"]).map(::inteiro),
                    notaMaxima = numero(d["m"]),
                    pesos = d["p"]?.let { p -> lista(p).map(::numero) },
                    nome = d["n"] as String?,
                    turma = d["t"] as String?,
                    tiposLinha = d["r"] as String?,
                    linhasPorQuestao = d["u"]?.let { u -> lista(u).map(::inteiro) },
                    abertas = d["d"]?.let { a -> lista(a).map(::numero) },
                )
            } catch (e: IllegalArgumentException) {
                throw FormatoInvalido("conteúdo do QR inválido: ${e.message}", e)
            } catch (e: ClassCastException) {
                throw FormatoInvalido("conteúdo do QR inválido: ${e.message}", e)
            }
            if (inteiroOuNulo(d["q"]) != folha.questoes) throw FormatoInvalido("campo q não confere com o gabarito")
            return folha
        }

        private fun lista(v: Any?): List<Any?> = v as? List<Any?> ?: throw IllegalArgumentException("esperava uma lista")

        private fun numero(v: Any?): Double = (v as? Number)?.toDouble() ?: throw IllegalArgumentException("esperava um número")

        private fun inteiro(v: Any?): Int {
            val n = v as? Number ?: throw IllegalArgumentException("esperava um inteiro")
            val i = n.toInt()
            require(i.toDouble() == n.toDouble()) { "esperava um inteiro" }
            return i
        }

        private fun inteiroOuNulo(v: Any?): Int? = try { inteiro(v) } catch (e: IllegalArgumentException) { null }
    }
}
