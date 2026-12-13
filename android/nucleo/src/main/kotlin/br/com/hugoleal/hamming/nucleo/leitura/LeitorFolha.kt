// Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
package br.com.hugoleal.hamming.nucleo.leitura

import br.com.hugoleal.hamming.nucleo.Correcao
import br.com.hugoleal.hamming.nucleo.DadosFolha
import br.com.hugoleal.hamming.nucleo.Layout
import br.com.hugoleal.hamming.nucleo.Qr
import com.google.zxing.BarcodeFormat
import com.google.zxing.BinaryBitmap
import com.google.zxing.DecodeHintType
import com.google.zxing.ReaderException
import com.google.zxing.common.GlobalHistogramBinarizer
import com.google.zxing.common.HybridBinarizer
import com.google.zxing.PlanarYUVLuminanceSource
import com.google.zxing.qrcode.QRCodeReader
import kotlin.math.hypot

/** Bloco de respostas encontrado na foto: onde estão os cantos e o texto do QR. */
class FolhaLocalizada(
    /** Centros dos marcadores na foto: superior esquerdo, superior direito, inferior direito, inferior esquerdo. */
    val cantos: List<Ponto>,
    val textoQr: String,
    /**
     * Altura do bloco (mm entre os marcadores de cima e de baixo). Antes de decifrar o QR é
     * só uma estimativa feita pela foto; [paraProva] troca pela exata.
     */
    val altura: Double,
) {
    internal val homografia: Homografia = Homografia.de(LeitorFolha.referencial(altura), cantos)

    /** Leva um ponto do referencial do bloco (mm) para a foto (px). */
    fun naFoto(xMm: Double, yMm: Double): Ponto = homografia.aplicar(xMm, yMm)

    /** A mesma folha, com a altura exata do bloco desta prova (que só o QR decifrado diz). */
    fun paraProva(dados: DadosFolha): FolhaLocalizada {
        val exata = Layout.layout(dados.questoes, dados.alternativas, Qr.versaoLayout(textoQr)).altura
        return if (exata == altura) this else FolhaLocalizada(cantos, textoQr, exata)
    }
}

/** Respostas lidas das bolhas. */
class RespostasLidas(
    /** Um caractere por linha da folha: `A`… (bolha marcada), `-` (branco) ou `*` (várias). */
    val respostas: String,
    /** Escuridão (0 = papel, 1 = preto) de cada bolha usada, por linha. */
    val escuridao: List<List<Double>>,
    /**
     * Linhas (0-based) que vale conferir na tela: alguma bolha perto do limiar, ou linha em
     * branco com uma marca fraca (um X, por exemplo).
     */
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
    /** Cantos do bloco em mm, na mesma ordem de [FolhaLocalizada.cantos]. */
    internal fun referencial(altura: Double) = listOf(
        Ponto(0.0, 0.0), Ponto(Layout.QUADRO_LARGURA, 0.0),
        Ponto(Layout.QUADRO_LARGURA, altura), Ponto(0.0, altura),
    )

    /** Pixels por mm do recorte retificado do QR, em ordem de tentativa. */
    private val ESCALAS_QR = doubleArrayOf(12.0, 8.0, 16.0, 6.0)

    /**
     * @param textoConhecido texto do QR já lido num quadro anterior da câmera: pula o ZXing e
     *   escolhe a orientação pela região do QR (a mais "texturizada" das candidatas).
     * @param rapido para quadros da câmera: tenta o QR só do jeito mais barato; o próximo
     *   quadro é outra chance.
     * @param tentativa no modo rápido, cada quadro corrige a altura estimada do bloco de um
     *   jeito (0, −1, +1, −2, +2 degraus), para achar o QR mesmo quando a estimativa erra.
     */
    fun localizar(img: ImagemCinza, textoConhecido: String? = null, rapido: Boolean = false, tentativa: Int = 0): FolhaLocalizada {
        val pts = Marcadores.encontrar(img) ?: throw FolhaNaoEncontrada("Não achei os 4 quadrados pretos do gabarito.")
        // Em ordem convexa. Cada um dos 4 pode ser o superior esquerdo; a largura do bloco é
        // fixa (180 mm) e a altura sai da proporção dos lados na foto.
        val opcoes = (0 until 4).mapNotNull { giro ->
            val cantos = (0 until 4).map { pts[(giro + it) % 4] }
            val estimativa = Layout.QUADRO_LARGURA * proporcao(cantos, img.largura / 2.0, img.altura / 2.0)
            if (estimativa < Layout.ALTURA_MIN * 0.7 || estimativa > Layout.ALTURA_MAX * 1.3) null
            else FolhaLocalizada(cantos, "", Layout.alturaMaisProxima(estimativa))
        }.sortedByDescending { texturaDoQr(img, it) }
        if (opcoes.isEmpty()) throw FolhaNaoEncontrada("Não achei os 4 quadrados pretos do gabarito.")
        if (textoConhecido != null) {
            val f = opcoes[0]
            return FolhaLocalizada(f.cantos, textoConhecido, f.altura)
        }
        val ajuste = if (rapido) DEGRAUS[tentativa.mod(DEGRAUS.size)] else 0
        val primeiras = if (rapido) opcoes.take(1).map { comAjuste(it, ajuste) } else opcoes
        for (f in primeiras) {
            val texto = lerQr(img, f, rapido) ?: continue
            return FolhaLocalizada(f.cantos, texto, f.altura)
        }
        if (rapido) throw FolhaNaoEncontrada(MENSAGEM_SEM_QR, opcoes[0].cantos)
        // A altura estimada pode ter errado por um ou dois degraus (o QR fica no meio do bloco).
        for (f in opcoes) for (passo in DEGRAUS.drop(1)) {
            val g = comAjuste(f, passo)
            if (g.altura == f.altura) continue
            val texto = lerQr(img, g, rapido = true) ?: continue
            return FolhaLocalizada(g.cantos, texto, g.altura)
        }
        // Último recurso: procurar o QR na foto inteira e decidir a orientação pela posição dele.
        lerQrNaFotoInteira(img)?.let { (texto, centro) ->
            val f = opcoes.minBy {
                val r = Layout.regiaoQr(it.altura)
                val p = it.naFoto(r.x + r.largura / 2, r.y + r.altura / 2)
                hypot(p.x - centro.x, p.y - centro.y)
            }
            return FolhaLocalizada(f.cantos, texto, f.altura)
        }
        throw FolhaNaoEncontrada(MENSAGEM_SEM_QR, opcoes[0].cantos)
    }

    private fun d(a: Ponto, b: Ponto) = hypot(a.x - b.x, a.y - b.y)

    private val DEGRAUS = intArrayOf(0, -1, 1, -2, 2)

    private fun comAjuste(f: FolhaLocalizada, degraus: Int): FolhaLocalizada {
        if (degraus == 0) return f
        val outra = (f.altura + degraus * Layout.LINHA).coerceIn(Layout.ALTURA_MIN, Layout.ALTURA_MAX)
        return FolhaLocalizada(f.cantos, f.textoQr, Layout.alturaMaisProxima(outra))
    }

    /**
     * Altura ÷ largura do retângulo fotografado (cantos: sup. esq., sup. dir., inf. dir.,
     * inf. esq.). Usa o modelo de câmera pinhole com o centro óptico no meio da foto e acha a
     * distância focal pela própria perspectiva (Zhang e He, "Whiteboard scanning", 2007). Se
     * a foto é quase frontal e a focal não sai, cai na proporção sem perspectiva.
     */
    internal fun proporcao(cantos: List<Ponto>, u0: Double, v0: Double): Double {
        fun h(p: Ponto) = doubleArrayOf(p.x, p.y, 1.0)
        fun vetorial(a: DoubleArray, b: DoubleArray) =
            doubleArrayOf(a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
        fun escalar(a: DoubleArray, b: DoubleArray) = a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
        val m1 = h(cantos[0]); val m2 = h(cantos[1]); val m4 = h(cantos[2]); val m3 = h(cantos[3])
        val k2 = escalar(vetorial(m1, m4), m3) / escalar(vetorial(m2, m4), m3)
        val k3 = escalar(vetorial(m1, m4), m2) / escalar(vetorial(m3, m4), m2)
        val n2 = DoubleArray(3) { k2 * m2[it] - m1[it] } // direção da largura
        val n3 = DoubleArray(3) { k3 * m3[it] - m1[it] } // direção da altura
        val semPerspectiva = Math.sqrt((n3[0] * n3[0] + n3[1] * n3[1]) / (n2[0] * n2[0] + n2[1] * n2[1]))
        val zz = n2[2] * n3[2]
        if (Math.abs(zz) < 1e-12) return semPerspectiva
        val f2 = -((n2[0] * n3[0] - (n2[0] * n3[2] + n2[2] * n3[0]) * u0 + zz * u0 * u0) +
            (n2[1] * n3[1] - (n2[1] * n3[2] + n2[2] * n3[1]) * v0 + zz * v0 * v0)) / zz
        if (f2 <= 0 || f2.isNaN()) return semPerspectiva
        val f = Math.sqrt(f2)
        // A distância focal de um celular fica entre ~0,5 e ~3 vezes a largura da foto.
        if (f < u0 * 0.5 || f > u0 * 8) return semPerspectiva
        fun norma2(n: DoubleArray): Double {
            val x = (n[0] - u0 * n[2]) / f
            val y = (n[1] - v0 * n[2]) / f
            return x * x + y * y + n[2] * n[2]
        }
        return Math.sqrt(norma2(n3) / norma2(n2))
    }

    private const val MENSAGEM_SEM_QR = "Achei o gabarito, mas não consegui ler o QR Code. Aproxime o celular ou melhore a luz."

    /** Desvio padrão do cinza na região do QR, a 2 px/mm: alto no QR, baixo no papel. */
    private fun texturaDoQr(img: ImagemCinza, f: FolhaLocalizada): Double {
        val h = f.homografia
        val r = Layout.nucleoQr(f.altura)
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

    private fun lerQr(img: ImagemCinza, f: FolhaLocalizada, rapido: Boolean = false): String? {
        // Escalas diferentes ajudam o binarizador do ZXing com fotos borradas ou de longe.
        // px/mm da foto na região do QR: o recorte usa a mesma densidade (sem perder detalhe).
        val h = f.homografia
        val r = Layout.regiaoQr(f.altura)
        val a = h.aplicar(r.x, r.y)
        val b = h.aplicar(r.x + r.largura, r.y + r.altura)
        val densidade = hypot(b.x - a.x, b.y - a.y) / hypot(r.largura, r.altura)
        val escalas = (listOf(densidade.coerceIn(6.0, 16.0)) + ESCALAS_QR.toList()).distinct()
        for (escala in if (rapido) escalas.take(1) else escalas) {
            val (recorte, lado) = recorteQr(img, f, escala, densidade)
            decodificarQr(recorte, lado)?.let { return it }
            decodificarQr(realcar(recorte, lado, escala), lado)?.let { return it }
        }
        // A altura do bloco ainda é estimada: uma margem maior cobre o erro da estimativa.
        return lerQrSemReamostrar(img, f)
    }

    /**
     * QRs densos (muitas linhas) perdem módulos na reamostragem: aqui o ZXing recebe os
     * pixels originais do retângulo em volta do QR e corrige a perspectiva sozinho.
     */
    private fun lerQrSemReamostrar(img: ImagemCinza, f: FolhaLocalizada): String? {
        val h = f.homografia
        val r = Layout.regiaoQr(f.altura)
        val m = 5.0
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
    internal fun recorteQr(img: ImagemCinza, f: FolhaLocalizada, escala: Double = ESCALAS_QR[0], densidade: Double = escala): Pair<ByteArray, Int> {
        val h = f.homografia
        val r = Layout.regiaoQr(f.altura)
        val margem = 5.0 // cobre o erro da altura estimada (o QR fica a até 40 mm do topo)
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
    /**
     * Recorta um retângulo da página (mm no referencial dos marcadores, pode ficar fora do
     * bloco) já sem perspectiva. `null` se ele não estiver inteiro na foto.
     */
    fun recortar(img: ImagemCinza, folha: FolhaLocalizada, x: Double, y: Double, largura: Double, altura: Double, pxPorMm: Int = 6): ImagemCinza? {
        for ((cx, cy) in listOf(x to y, x + largura to y, x + largura to y + altura, x to y + altura)) {
            val p = folha.naFoto(cx, cy)
            if (p.x < 0 || p.y < 0 || p.x > img.largura - 1 || p.y > img.altura - 1) return null
        }
        val l = (largura * pxPorMm).toInt()
        val a = (altura * pxPorMm).toInt()
        val saida = ByteArray(l * a)
        for (j in 0 until a) for (i in 0 until l) {
            val p = folha.naFoto(x + (i + 0.5) / pxPorMm, y + (j + 0.5) / pxPorMm)
            val v = img.bilinear(p.x, p.y)
            saida[j * l + i] = (if (v < 0) 255 else v.toInt()).toByte()
        }
        return ImagemCinza(l, a, saida)
    }

    /**
     * O campo "Aluno:" do cabeçalho, para mostrar o nome escrito à mão. `null` se o campo
     * não estiver na foto (foto só do bloco): dentro da imagem, mas sem ser papel.
     */
    fun recortarNome(img: ImagemCinza, folha: FolhaLocalizada): ImagemCinza? {
        val v2 = Qr.versaoLayout(folha.textoQr) == 2
        val nome = recortar(
            img, folha, Layout.NOME_X, if (v2) Layout.V2.NOME_Y else Layout.NOME_Y, Layout.NOME_L,
            if (v2) Layout.V2.NOME_A else Layout.NOME_A,
        ) ?: return null
        val bloco = recortar(img, folha, 0.0, 0.0, Layout.QUADRO_LARGURA, folha.altura, pxPorMm = 1) ?: return nome
        // o papel é a maior parte do bloco e do campo: compara os tons mais claros de cada um
        fun claro(r: ImagemCinza, q: Double) = (0 until r.largura * r.altura).map { r.pixels[it].toInt() and 0xFF }.sorted()[((r.largura * r.altura - 1) * q).toInt()]
        return if (claro(nome, 0.5) >= 0.75 * claro(bloco, 0.9)) nome else null
    }

    fun lerBolhas(folha: FolhaLocalizada, img: ImagemCinza, dados: DadosFolha): RespostasLidas {
        val lay = Layout.layout(dados.questoes, dados.alternativas, Qr.versaoLayout(folha.textoQr))
        val h = folha.paraProva(dados).homografia
        val porLinha = lay.bolhasUsadas(dados).map { linha -> linha.map { escuridao(h, img, it.x, it.y) } }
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
            // Linha em branco com uma bolha bem mais escura que uma vazia: em geral um X ou um
            // risco. Não conta como resposta, mas fica para o professor conferir.
            else if (marcadas.isEmpty() && linha.max() >= vazia + MARCA_FRACA) duvidosas.add(i)
        }
        return RespostasLidas(respostas.toString(), porLinha, duvidosas, limiar)
    }

    private const val LIMIAR_MINIMO = 0.30
    private const val FOLGA = 0.22
    private const val ZONA_DUVIDA = 0.07
    private const val MARCA_FRACA = 0.09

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
