// Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
package br.com.hugoleal.hamming.nucleo.leitura

import br.com.hugoleal.hamming.nucleo.ChaveIncorreta
import br.com.hugoleal.hamming.nucleo.DadosFolha
import br.com.hugoleal.hamming.nucleo.Qr

/**
 * Leitura quadro a quadro, para a câmera ao vivo.
 *
 * Cada quadro passa por [processar]. A folha só é dada como lida quando as mesmas respostas
 * saem em [quadrosIguais] quadros seguidos: isso descarta quadros tremidos ou com a mão
 * ainda passando sobre a folha. O QR é lido uma vez; nos quadros seguintes da mesma folha
 * o texto já conhecido é reaproveitado (bem mais rápido).
 *
 * Não é thread-safe: use de uma thread só (o analisador da câmera já é sequencial).
 */
class LeituraContinua(
    /** Devolve a chave derivada para esta prova, ou null se o professor ainda não a digitou. */
    private val chaveDaProva: (provaId: ByteArray) -> ByteArray?,
    private val quadrosIguais: Int = 3,
) {
    sealed interface Passo {
        /** Nada parecido com a folha no quadro. */
        data object SemFolha : Passo

        /** Marcadores vistos, QR ainda não. */
        class SemQr(val marcadores: List<Ponto>) : Passo

        /** A folha que acabou de ser lida continua na frente da câmera. */
        class JaLida(val cantos: List<Ponto>) : Passo

        /** QR lido, mas falta a chave desta prova. */
        class FaltaChave(val cantos: List<Ponto>, val textoQr: String, val provaId: ByteArray) : Passo

        /** A chave informada não abre este QR. */
        class ChaveErrada(val cantos: List<Ponto>, val provaId: ByteArray) : Passo

        /** Lendo: `iguais` de `quadrosIguais` quadros concordam. */
        class Lendo(val cantos: List<Ponto>, val iguais: Int, val total: Int) : Passo

        /** Leitura estável. */
        class Pronta(
            val imagem: ImagemCinza,
            val folha: FolhaLocalizada,
            val dados: DadosFolha,
            val lidas: RespostasLidas,
        ) : Passo
    }

    private var textoQr: String? = null
    private var ultimas: String? = null
    private var iguais = 0
    private var ignorado: String? = null

    /** Esquece a folha atual. */
    fun reiniciar() {
        textoQr = null
        ultimas = null
        iguais = 0
    }

    /**
     * Passa para a próxima folha: a que acabou de ser lida é ignorada até sair do quadro,
     * para não ser corrigida de novo enquanto o professor troca o papel.
     */
    fun proxima() {
        ignorado = textoQr
        reiniciar()
    }

    /** Quadros seguidos sem ler o QR: cada um tenta a altura do bloco de um jeito. */
    private var tentativas = 0

    fun processar(img: ImagemCinza): Passo {
        val folha = try {
            LeitorFolha.localizar(img, textoConhecido = textoQr, rapido = true, tentativa = tentativas)
        } catch (e: FolhaNaoEncontrada) {
            iguais = 0
            tentativas++
            if (e.marcadores == null) ignorado = null
            return e.marcadores?.let { Passo.SemQr(it) } ?: Passo.SemFolha
        }
        val texto = folha.textoQr
        tentativas = 0
        if (texto == ignorado) return Passo.JaLida(folha.cantos)
        ignorado = null
        val provaId = try {
            Qr.lerProvaId(texto)
        } catch (e: Exception) {
            return Passo.SemQr(folha.cantos)
        }
        val chave = chaveDaProva(provaId) ?: return Passo.FaltaChave(folha.cantos, texto, provaId)
        val dados = try {
            Qr.decodificar(texto, chave)
        } catch (e: ChaveIncorreta) {
            return Passo.ChaveErrada(folha.cantos, provaId)
        } catch (e: Exception) {
            // QR de outro sistema: esquece e tenta de novo no próximo quadro
            textoQr = null
            return Passo.SemQr(folha.cantos)
        }
        if (texto != textoQr) {
            textoQr = texto
            ultimas = null
            iguais = 0
        }
        val lidas = LeitorFolha.lerBolhas(folha, img, dados)
        iguais = if (lidas.respostas == ultimas) iguais + 1 else 1
        ultimas = lidas.respostas
        return if (iguais >= quadrosIguais) Passo.Pronta(img, folha, dados, lidas) else Passo.Lendo(folha.cantos, iguais, quadrosIguais)
    }
}
