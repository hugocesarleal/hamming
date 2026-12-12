// Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
package br.com.hugoleal.hamming.nucleo.leitura

import br.com.hugoleal.hamming.nucleo.Correcao
import br.com.hugoleal.hamming.nucleo.DadosFolha
import br.com.hugoleal.hamming.nucleo.Layout
import com.google.zxing.BarcodeFormat
import com.google.zxing.BinaryBitmap
import com.google.zxing.DecodeHintType
import com.google.zxing.ReaderException
import com.google.zxing.common.GlobalHistogramBinarizer
import com.google.zxing.common.HybridBinarizer
import com.google.zxing.PlanarYUVLuminanceSource
import com.google.zxing.qrcode.QRCodeReader
import kotlin.math.hypot

/** Folha encontrada na foto: onde estão os cantos e o texto do QR. */
class FolhaLocalizada(
    /** Centros dos marcadores na foto: superior esquerdo, superior direito, inferior direito, inferior esquerdo. */
    val cantos: List<Ponto>,
    val textoQr: String,
    internal val homografia: Homografia,
) {
    /** Leva um ponto do referencial da folha (mm) para a foto (px). */
    fun naFoto(xMm: Double, yMm: Double): Ponto = homografia.aplicar(xMm, yMm)
}

/** Respostas lidas das bolhas. */
class RespostasLidas(
    /** Um caractere por linha da folha: `A`… (bolha marcada), `-` (branco) ou `*` (várias). */
    val respostas: String,
    /** Escuridão (0 = papel, 1 = preto) de cada bolha usada, por linha. */
    val escuridao: List<List<Double>>,
    /** Linhas (0-based) em que alguma bolha ficou perto do limiar: vale conferir na tela. */
    val duvidosas: List<Int>,
    /** Limiar usado nesta folha. */
    val limiar: Double,
)

class FolhaNaoEncontrada(
    mensagem: String,
    /** Centros dos marcadores, quando eles foram achados mas o QR não. */
    val marcadores: List<Ponto>? = null,
) : Exception(mensagem)

/**
 * Lê uma foto da folha de respostas (spec/layout-folha.md, seção Leitura).
 *
 * Em duas etapas, porque as bolhas só fazem sentido depois de decifrar o QR com a chave
 * da prova: [localizar] acha a folha e lê o QR; [lerBolhas] mede as bolhas de cada linha.
 */
object LeitorFolha {
    private val REFERENCIAL = listOf(
        Ponto(0.0, 0.0), Ponto(Layout.QUADRO_LARGURA, 0.0),
        Ponto(Layout.QUADRO_LARGURA, Layout.QUADRO_ALTURA), Ponto(0.0, Layout.QUADRO_ALTURA),
    )

    /** Pixels por mm do recorte retificado do QR, em ordem de tentativa. */
    private val ESCALAS_QR = doubleArrayOf(12.0, 8.0, 16.0, 6.0)

    /**
     * @param textoConhecido texto do QR já lido num quadro anterior da câmera: pula o ZXing e
     *   escolhe a orientação pela região do QR (a mais "texturizada" das duas candidatas).
     * @param rapido para quadros da câmera: tenta o QR só do jeito mais barato; o próximo
     *   quadro é outra chance.
     */
    fun localizar(img: ImagemCinza, textoConhecido: String? = null, rapido: Boolean = false): FolhaLocalizada {
        val pts = Marcadores.encontrar(img) ?: throw FolhaNaoEncontrada("Não achei os 4 quadrados pretos dos cantos da folha.")
        // Em ordem convexa; o lado curto da folha (180 mm) liga o canto superior esquerdo ao direito.
        val curtoPrimeiro = hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y) + hypot(pts[2].x - pts[3].x, pts[2].y - pts[3].y) <
            hypot(pts[1].x - pts[2].x, pts[1].y - pts[2].y) + hypot(pts[3].x - pts[0].x, pts[3].y - pts[0].y)
        val inicio = if (curtoPrimeiro) 0 else 1
        // Duas orientações possíveis (folha em pé ou de cabeça para baixo): vale a que tem o QR.
        val opcoes = listOf(0, 2).map { giro ->
            val cantos = (0 until 4).map { pts[(inicio + giro + it) % 4] }
            cantos to Homografia.de(REFERENCIAL, cantos)
        }
        if (textoConhecido != null) {
            val (cantos, h) = opcoes.maxBy { (_, h) -> texturaDoQr(img, h) }
            return FolhaLocalizada(cantos, textoConhecido, h)
        }
        for ((cantos, h) in opcoes) {
            val texto = lerQr(img, h, rapido) ?: continue
            return FolhaLocalizada(cantos, texto, h)
        }
        if (rapido) throw FolhaNaoEncontrada(MENSAGEM_SEM_QR, opcoes[0].first)
        // Último recurso: procurar o QR na foto inteira e decidir a orientação pela posição dele.
        lerQrNaFotoInteira(img)?.let { (texto, centro) ->
            val r = Layout.REGIAO_QR
            val (cantos, h) = opcoes.minBy { (_, h) ->
                val p = h.aplicar(r.x + r.largura / 2, r.y + r.altura / 2)
                hypot(p.x - centro.x, p.y - centro.y)
            }
            return FolhaLocalizada(cantos, texto, h)
        }
        throw FolhaNaoEncontrada(MENSAGEM_SEM_QR, opcoes[0].first)
    }

    private const val MENSAGEM_SEM_QR = "Achei a folha, mas não consegui ler o QR Code. Aproxime o celular ou melhore a luz."

    /** Desvio padrão do cinza na região do QR, a 2 px/mm: alto no QR, baixo no papel. */
    private fun texturaDoQr(img: ImagemCinza, h: Homografia): Double {
        val r = Layout.REGIAO_QR
        var soma = 0.0
        var soma2 = 0.0
        var n = 0
        var y = r.y + 0.25
        while (y < r.y + r.altura) {
            var x = r.x + 0.25
            while (x < r.x + r.largura) {
                val p = h.aplicar(x, y)
                val v = img.bilinear(p.x, p.y)
                if (v >= 0) { soma += v; soma2 += v * v; n++ }
                x += 0.5
            }
            y += 0.5
        }
        if (n == 0) return 0.0
        val media = soma / n
        return Math.sqrt((soma2 / n - media * media).coerceAtLeast(0.0))
    }

    private fun lerQr(img: ImagemCinza, h: Homografia, rapido: Boolean = false): String? {
        // Escalas diferentes ajudam o binarizador do ZXing com fotos borradas ou de longe.
        // px/mm da foto na região do QR: o recorte usa a mesma densidade (sem perder detalhe).
        val r = Layout.REGIAO_QR
        val a = h.aplicar(r.x, r.y)
        val b = h.aplicar(r.x + r.largura, r.y + r.altura)
        val densidade = hypot(b.x - a.x, b.y - a.y) / hypot(r.largura, r.altura)
        val escalas = (listOf(densidade.coerceIn(6.0, 16.0)) + ESCALAS_QR.toList()).distinct()
        for (escala in if (rapido) escalas.take(1) else escalas) {
            val (recorte, lado) = recorteQr(img, h, escala, densidade)
            decodificarQr(recorte, lado)?.let { return it }
            if (!rapido) decodificarQr(realcar(recorte, lado, escala), lado)?.let { return it }
        }
        return lerQrSemReamostrar(img, h)
    }

    /**
     * QRs densos (muitas linhas) perdem módulos na reamostragem: aqui o ZXing recebe os
     * pixels originais do retângulo em volta do QR e corrige a perspectiva sozinho.
     */
    private fun lerQrSemReamostrar(img: ImagemCinza, h: Homografia): String? {
        val r = Layout.REGIAO_QR
        val m = 4.0
        val cantos = listOf(
            h.aplicar(r.x - m, r.y - m), h.aplicar(r.x + r.largura + m, r.y - m),
            h.aplicar(r.x - m, r.y + r.altura + m), h.aplicar(r.x + r.largura + m, r.y + r.altura + m),
        )
        val x0 = cantos.minOf { it.x }.toInt().coerceIn(0, img.largura - 1)
        val x1 = cantos.maxOf { it.x }.toInt().coerceIn(0, img.largura - 1)
        val y0 = cantos.minOf { it.y }.toInt().coerceIn(0, img.altura - 1)
        val y1 = cantos.maxOf { it.y }.toInt().coerceIn(0, img.altura - 1)
        if (x1 - x0 < 40 || y1 - y0 < 40) return null
        val fonte = PlanarYUVLuminanceSource(img.pixels, img.largura, img.altura, x0, y0, x1 - x0 + 1, y1 - y0 + 1, false)
        for (binarizador in listOf(HybridBinarizer(fonte), GlobalHistogramBinarizer(fonte))) {
            try {
                return QRCodeReader().decode(BinaryBitmap(binarizador), DICAS_QR).text
            } catch (_: ReaderException) {
            }
        }
        return null
    }

    /** Região do QR "desentortada", a `escala` px/mm. */
    internal fun recorteQr(img: ImagemCinza, h: Homografia, escala: Double = ESCALAS_QR[0], densidade: Double = escala): Pair<ByteArray, Int> {
        val r = Layout.REGIAO_QR
        val margem = 3.0
        val x0 = r.x - margem
        val y0 = r.y - margem
        val lado = ((r.largura + 2 * margem) * escala).toInt()
        val recorte = ByteArray(lado * lado)
        // Se a foto é mais densa que o recorte, cada pixel é a média de n × n pontos.
        val n = Math.ceil(densidade / escala).toInt().coerceIn(1, 4)
        for (py in 0 until lado) for (px in 0 until lado) {
            var soma = 0.0
            for (sy in 0 until n) for (sx in 0 until n) {
                val p = h.aplicar(x0 + (px + (sx + 0.5) / n) / escala, y0 + (py + (sy + 0.5) / n) / escala)
                val v = img.bilinear(p.x, p.y)
                soma += if (v < 0) 255.0 else v
            }
            recorte[py * lado + px] = (soma / (n * n)).toInt().toByte()
        }
        return recorte to lado
    }

    /**
     * Estica o contraste (percentis 2–98) e aplica uma máscara de nitidez com raio de
     * ~0,25 mm, o tamanho de meio módulo do QR: devolve as bordas que o desfoque apagou.
     */
    private fun realcar(recorte: ByteArray, lado: Int, escala: Double): ByteArray {
        val v = IntArray(recorte.size) { recorte[it].toInt() and 0xFF }
        val ordenados = v.sorted()
        val lo = ordenados[ordenados.size / 50]
        val hi = ordenados[ordenados.size - 1 - ordenados.size / 50].coerceAtLeast(lo + 1)
        val esticado = DoubleArray(v.size) { ((v[it] - lo) * 255.0 / (hi - lo)).coerceIn(0.0, 255.0) }
        val raio = maxOf(1, (escala * 0.25).toInt())
        // média em caixa separável
        val tmp = DoubleArray(v.size)
        val borrado = DoubleArray(v.size)
        for (y in 0 until lado) for (x in 0 until lado) {
            var soma = 0.0; var n = 0
            for (dx in -raio..raio) { val xx = x + dx; if (xx in 0 until lado) { soma += esticado[y * lado + xx]; n++ } }
            tmp[y * lado + x] = soma / n
        }
        for (y in 0 until lado) for (x in 0 until lado) {
            var soma = 0.0; var n = 0
            for (dy in -raio..raio) { val yy = y + dy; if (yy in 0 until lado) { soma += tmp[yy * lado + x]; n++ } }
            borrado[y * lado + x] = soma / n
        }
        return ByteArray(v.size) { (esticado[it] + 1.5 * (esticado[it] - borrado[it])).coerceIn(0.0, 255.0).toInt().toByte() }
    }

    private fun lerQrNaFotoInteira(img: ImagemCinza): Pair<String, Ponto>? {
        val fonte = PlanarYUVLuminanceSource(img.pixels, img.largura, img.altura, 0, 0, img.largura, img.altura, false)
        for (binarizador in listOf(HybridBinarizer(fonte), GlobalHistogramBinarizer(fonte))) {
            try {
                val res = QRCodeReader().decode(BinaryBitmap(binarizador), DICAS_QR)
                val pts = res.resultPoints
                return res.text to Ponto(pts.map { it.x.toDouble() }.average(), pts.map { it.y.toDouble() }.average())
            } catch (_: ReaderException) {
            }
        }
        return null
    }

    private val DICAS_QR = mapOf(
        DecodeHintType.TRY_HARDER to true,
        DecodeHintType.POSSIBLE_FORMATS to listOf(BarcodeFormat.QR_CODE),
        DecodeHintType.CHARACTER_SET to "UTF-8",
    )

    private fun decodificarQr(recorte: ByteArray, lado: Int): String? {
        val fonte = PlanarYUVLuminanceSource(recorte, lado, lado, 0, 0, lado, lado, false)
        val dicas = DICAS_QR
        for (binarizador in listOf(HybridBinarizer(fonte), GlobalHistogramBinarizer(fonte))) {
            try {
                return QRCodeReader().decode(BinaryBitmap(binarizador), dicas).text
            } catch (_: ReaderException) {
            }
        }
        return null
    }

    /**
     * Mede as bolhas de cada linha.
     *
     * A escuridão de uma bolha é `1 − (média dentro de um círculo de raio 0,7 × r) / papel`,
     * onde "papel" é a mediana de 4 pontos entre as bolhas vizinhas: assim sombra e luz
     * desigual se cancelam. A marca precisa passar de um limiar que leva em conta a
     * escuridão típica de uma bolha vazia nesta folha (a letra impressa dentro dela).
     */
    fun lerBolhas(folha: FolhaLocalizada, img: ImagemCinza, dados: DadosFolha): RespostasLidas {
        val lay = Layout.layout(dados.questoes, dados.alternativas)
        val porLinha = lay.bolhasUsadas(dados).map { linha -> linha.map { escuridao(folha.homografia, img, it.x, it.y) } }
        val todas = porLinha.flatten().sorted()
        val vazia = todas[todas.size / 4] // a maioria das bolhas está vazia
        val limiar = maxOf(LIMIAR_MINIMO, vazia + FOLGA)
        val duvidosas = ArrayList<Int>()
        val respostas = StringBuilder()
        for ((i, linha) in porLinha.withIndex()) {
            val marcadas = linha.withIndex().filter { it.value >= limiar }.map { it.index }
            respostas.append(
                when (marcadas.size) {
                    0 -> Correcao.BRANCO
                    1 -> "ABCDEF"[marcadas[0]]
                    else -> Correcao.MULTIPLA
                },
            )
            if (linha.any { Math.abs(it - limiar) < ZONA_DUVIDA }) duvidosas.add(i)
        }
        return RespostasLidas(respostas.toString(), porLinha, duvidosas, limiar)
    }

    private const val LIMIAR_MINIMO = 0.30
    private const val FOLGA = 0.22
    private const val ZONA_DUVIDA = 0.07

    private val PONTOS_DENTRO: List<Pair<Double, Double>> = run {
        val r = 0.7 * Layout.DIAMETRO / 2
        val passo = 0.2
        val l = ArrayList<Pair<Double, Double>>()
        var y = -r
        while (y <= r) {
            var x = -r
            while (x <= r) { if (x * x + y * y <= r * r) l.add(x to y); x += passo }
            y += passo
        }
        l
    }

    private val PONTOS_PAPEL: List<Pair<Double, Double>> = run {
        val l = ArrayList<Pair<Double, Double>>()
        for (dy in listOf(-0.3, 0.0, 0.3)) for (dx in listOf(-0.3, 0.0, 0.3)) l.add(dx to dy)
        l
    }

    private fun media(h: Homografia, img: ImagemCinza, cx: Double, cy: Double, pontos: List<Pair<Double, Double>>): Double {
        var soma = 0.0
        var n = 0
        for ((dx, dy) in pontos) {
            val p = h.aplicar(cx + dx, cy + dy)
            val v = img.bilinear(p.x, p.y)
            if (v >= 0) { soma += v; n++ }
        }
        return if (n == 0) 255.0 else soma / n
    }

    private fun escuridao(h: Homografia, img: ImagemCinza, x: Double, y: Double): Double {
        val dentro = media(h, img, x, y, PONTOS_DENTRO)
        val px = Layout.PASSO / 2
        val py = Layout.LINHA / 2
        val papel = listOf(
            media(h, img, x - px, y - py, PONTOS_PAPEL), media(h, img, x + px, y - py, PONTOS_PAPEL),
            media(h, img, x - px, y + py, PONTOS_PAPEL), media(h, img, x + px, y + py, PONTOS_PAPEL),
        ).sorted().let { (it[1] + it[2]) / 2 }
        return (1.0 - dentro / papel.coerceAtLeast(1.0)).coerceIn(0.0, 1.0)
    }
}
