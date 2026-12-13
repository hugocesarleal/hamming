// Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
package br.com.hugoleal.hamming.nucleo.leitura

/**
 * Imagem em tons de cinza, 1 byte por pixel (0 = preto, 255 = branco), linha a linha.
 * No Android vem do plano Y da câmera ou de um Bitmap; nos testes, de um JPEG.
 */
class ImagemCinza(val largura: Int, val altura: Int, val pixels: ByteArray) {
    init {
        require(largura > 0 && altura > 0 && pixels.size >= largura * altura) { "imagem inválida" }
    }

    operator fun get(x: Int, y: Int): Int = pixels[y * largura + x].toInt() and 0xFF

    /** Valor interpolado; fora da imagem devolve -1. */
    fun bilinear(x: Double, y: Double): Double {
        if (x < 0 || y < 0 || x > largura - 1 || y > altura - 1) return -1.0
        val x0 = x.toInt().coerceAtMost(largura - 2).coerceAtLeast(0)
        val y0 = y.toInt().coerceAtMost(altura - 2).coerceAtLeast(0)
        val fx = x - x0
        val fy = y - y0
        val a = this[x0, y0]
        val b = this[x0 + 1, y0]
        val c = this[x0, y0 + 1]
        val d = this[x0 + 1, y0 + 1]
        return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy
    }

    /** Gira no sentido horário por 0, 90, 180 ou 270 graus (como o `rotationDegrees` da câmera). */
    fun girar(graus: Int): ImagemCinza {
        val l = largura
        val a = altura
        return when (((graus % 360) + 360) % 360) {
            0 -> this
            180 -> ImagemCinza(l, a, ByteArray(l * a) { pixels[l * a - 1 - it] })
            90 -> {
                // novo (x', y') = (a - 1 - y, x); largura nova = a
                val saida = ByteArray(l * a)
                for (y in 0 until a) {
                    val base = y * l
                    val xn = a - 1 - y
                    for (x in 0 until l) saida[x * a + xn] = pixels[base + x]
                }
                ImagemCinza(a, l, saida)
            }
            270 -> {
                // novo (x', y') = (y, l - 1 - x)
                val saida = ByteArray(l * a)
                for (y in 0 until a) {
                    val base = y * l
                    for (x in 0 until l) saida[(l - 1 - x) * a + y] = pixels[base + x]
                }
                ImagemCinza(a, l, saida)
            }
            else -> throw IllegalArgumentException("giro de $graus graus")
        }
    }

    /** Reduz pela média de blocos `fator × fator`. */
    fun reduzir(fator: Int): ImagemCinza {
        if (fator <= 1) return this
        val l = largura / fator
        val a = altura / fator
        val saida = ByteArray(l * a)
        val n = fator * fator
        for (y in 0 until a) for (x in 0 until l) {
            var soma = 0
            for (dy in 0 until fator) {
                val base = (y * fator + dy) * largura + x * fator
                for (dx in 0 until fator) soma += pixels[base + dx].toInt() and 0xFF
            }
            saida[y * l + x] = (soma / n).toByte()
        }
        return ImagemCinza(l, a, saida)
    }

    companion object {
        /**
         * A partir do plano Y de um quadro YUV da câmera, que pode ter bytes de sobra no fim
         * de cada linha (`rowStride`) ou entre pixels (`pixelStride`).
         */
        fun doPlanoY(buffer: java.nio.ByteBuffer, largura: Int, altura: Int, rowStride: Int, pixelStride: Int = 1): ImagemCinza {
            val saida = ByteArray(largura * altura)
            val b = buffer.duplicate()
            if (pixelStride == 1) {
                for (y in 0 until altura) {
                    b.position(y * rowStride)
                    b.get(saida, y * largura, largura)
                }
            } else {
                for (y in 0 until altura) for (x in 0 until largura) saida[y * largura + x] = b.get(y * rowStride + x * pixelStride)
            }
            return ImagemCinza(largura, altura, saida)
        }

        /** A partir de pixels ARGB (ex.: `Bitmap.getPixels`), com o peso de luminância BT.601. */
        fun deArgb(largura: Int, altura: Int, argb: IntArray): ImagemCinza {
            val saida = ByteArray(largura * altura)
            for (i in 0 until largura * altura) {
                val p = argb[i]
                val r = (p shr 16) and 0xFF
                val g = (p shr 8) and 0xFF
                val b = p and 0xFF
                saida[i] = ((r * 299 + g * 587 + b * 114) / 1000).toByte()
            }
            return ImagemCinza(largura, altura, saida)
        }
    }
}

/** Ponto em pixels da foto. */
data class Ponto(val x: Double, val y: Double)

/**
 * Transformação projetiva do referencial da folha (mm, marcadores em (0,0)–(180,267)) para
 * pixels da foto: `x' = (a x + b y + c) / (g x + h y + 1)`, idem para y'.
 */
class Homografia private constructor(private val m: DoubleArray) {
    fun aplicar(x: Double, y: Double): Ponto {
        val w = m[6] * x + m[7] * y + 1.0
        return Ponto((m[0] * x + m[1] * y + m[2]) / w, (m[3] * x + m[4] * y + m[5]) / w)
    }

    companion object {
        /** A partir de 4 pares (origem → destino). */
        fun de(origem: List<Ponto>, destino: List<Ponto>): Homografia {
            require(origem.size == 4 && destino.size == 4)
            val a = Array(8) { DoubleArray(9) }
            for (k in 0 until 4) {
                val (x, y) = origem[k]
                val (u, v) = destino[k]
                a[2 * k] = doubleArrayOf(x, y, 1.0, 0.0, 0.0, 0.0, -u * x, -u * y, u)
                a[2 * k + 1] = doubleArrayOf(0.0, 0.0, 0.0, x, y, 1.0, -v * x, -v * y, v)
            }
            for (c in 0 until 8) {
                val p = (c until 8).maxBy { Math.abs(a[it][c]) }
                val t = a[c]; a[c] = a[p]; a[p] = t
                require(Math.abs(a[c][c]) > 1e-12) { "pontos degenerados" }
                for (r in 0 until 8) if (r != c) {
                    val f = a[r][c] / a[c][c]
                    if (f != 0.0) for (k in c until 9) a[r][k] -= f * a[c][k]
                }
            }
            return Homografia(DoubleArray(8) { a[it][8] / a[it][it] })
        }
    }
}
