// Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
package br.com.hugoleal.hamming.nucleo.leitura

import br.com.hugoleal.hamming.nucleo.Layout
import kotlin.math.abs
import kotlin.math.atan2
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sqrt

/**
 * Encontra os 4 quadrados pretos dos cantos da folha (spec/layout-folha.md).
 *
 * 1. Reduz a foto para ~1000 px e binariza com limiar adaptativo (média local), que tolera
 *    sombra e luz desigual.
 * 2. Separa as manchas escuras (componentes conexos) e fica com as que parecem quadrados
 *    cheios: `área / (distância máxima do centro a um pixel)²` vale 2 num quadrado e π num
 *    círculo, em qualquer rotação. Assim as bolhas preenchidas não confundem.
 * 3. Entre os maiores candidatos, escolhe 4 de tamanho parecido que formem um quadrilátero
 *    convexo com a proporção da folha (267 / 180).
 * 4. Refina o centro de cada um na foto em resolução cheia.
 */
object Marcadores {
    private const val LADO_TRABALHO = 1000

    class Mancha(val area: Int, val cx: Double, val cy: Double, val x0: Int, val y0: Int, val x1: Int, val y1: Int, val dmax2: Double)

    /** Centros dos 4 marcadores na foto, em ordem convexa (sentido horário na tela), ou null. */
    fun encontrar(img: ImagemCinza): List<Ponto>? {
        val fator = max(1, max(img.largura, img.altura) / LADO_TRABALHO)
        val peq = img.reduzir(fator)
        val escuro = binarizar(peq)
        val candidatas = manchas(peq.largura, peq.altura, escuro).filter { pareceQuadrado(it, peq) }
            .sortedByDescending { it.area }.take(10)
        val quatro = melhorQuadrilatero(candidatas) ?: return null
        return quatro.map { refinar(img, it, fator) }
    }

    internal fun binarizar(img: ImagemCinza): BooleanArray {
        val l = img.largura
        val a = img.altura
        val integral = LongArray((l + 1) * (a + 1))
        for (y in 0 until a) {
            var linha = 0L
            for (x in 0 until l) {
                linha += img[x, y]
                integral[(y + 1) * (l + 1) + x + 1] = integral[y * (l + 1) + x + 1] + linha
            }
        }
        val r = max(l, a) / 16
        val saida = BooleanArray(l * a)
        for (y in 0 until a) for (x in 0 until l) {
            val xa = max(0, x - r); val xb = min(l, x + r + 1)
            val ya = max(0, y - r); val yb = min(a, y + r + 1)
            val soma = integral[yb * (l + 1) + xb] - integral[ya * (l + 1) + xb] - integral[yb * (l + 1) + xa] + integral[ya * (l + 1) + xa]
            val media = soma.toDouble() / ((xb - xa) * (yb - ya))
            saida[y * l + x] = img[x, y] < media * 0.72
        }
        return saida
    }

    internal fun manchas(l: Int, a: Int, escuro: BooleanArray): List<Mancha> {
        val visto = BooleanArray(l * a)
        val pilha = IntArray(l * a)
        val membros = IntArray(l * a)
        val saida = ArrayList<Mancha>()
        for (inicio in 0 until l * a) {
            if (!escuro[inicio] || visto[inicio]) continue
            var topo = 0
            pilha[topo++] = inicio
            visto[inicio] = true
            var area = 0; var sx = 0L; var sy = 0L
            var x0 = l; var y0 = a; var x1 = 0; var y1 = 0
            var borda = false
            while (topo > 0) {
                val p = pilha[--topo]
                val x = p % l; val y = p / l
                membros[area] = p
                area++; sx += x; sy += y
                if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y
                if (x == 0 || y == 0 || x == l - 1 || y == a - 1) borda = true
                if (x > 0 && escuro[p - 1] && !visto[p - 1]) { visto[p - 1] = true; pilha[topo++] = p - 1 }
                if (x < l - 1 && escuro[p + 1] && !visto[p + 1]) { visto[p + 1] = true; pilha[topo++] = p + 1 }
                if (y > 0 && escuro[p - l] && !visto[p - l]) { visto[p - l] = true; pilha[topo++] = p - l }
                if (y < a - 1 && escuro[p + l] && !visto[p + l]) { visto[p + l] = true; pilha[topo++] = p + l }
            }
            if (borda || area < 20) continue
            val cx = sx.toDouble() / area
            val cy = sy.toDouble() / area
            var dmax2 = 0.0
            for (k in 0 until area) {
                val dx = membros[k] % l - cx
                val dy = membros[k] / l - cy
                val d2 = dx * dx + dy * dy
                if (d2 > dmax2) dmax2 = d2
            }
            // + 0,5 px: o pixel é um quadradinho, não um ponto
            saida.add(Mancha(area, cx, cy, x0, y0, x1, y1, (Math.sqrt(dmax2) + 0.5).let { it * it }))
        }
        return saida
    }

    private fun pareceQuadrado(m: Mancha, img: ImagemCinza): Boolean {
        val w = m.x1 - m.x0 + 1
        val h = m.y1 - m.y0 + 1
        if (w < 5 || h < 5) return false
        if (m.area > img.largura * img.altura / 100) return false
        val proporcao = w.toDouble() / h
        if (proporcao < 0.5 || proporcao > 2.0) return false
        if (m.area.toDouble() / (w * h) < 0.45) return false
        // Quadrado: área / dmax² = s² / (s²/2) = 2. Círculo: π r² / r² ≈ 3,14.
        val k = m.area / m.dmax2
        return k in 1.6..2.3
    }

    /** Ordena por ângulo em volta do centro (sentido horário com y para baixo). */
    fun ordenarConvexo(p: List<Ponto>): List<Ponto> {
        val cx = p.sumOf { it.x } / p.size
        val cy = p.sumOf { it.y } / p.size
        return p.sortedBy { atan2(it.y - cy, it.x - cx) }
    }

    private fun melhorQuadrilatero(c: List<Mancha>): List<Ponto>? {
        // O bloco tem largura fixa (180 mm) e altura variável: aceita qualquer proporção
        // possível, nos dois sentidos (não se sabe ainda qual lado é a largura).
        val proporcaoMin = Layout.ALTURA_MIN / Layout.QUADRO_LARGURA * 0.7
        val proporcaoMax = Layout.ALTURA_MAX / Layout.QUADRO_LARGURA * 1.3
        var melhor: List<Ponto>? = null
        var melhorNota = Double.MAX_VALUE
        val n = c.size
        val maiorArea = c.maxOfOrNull { it.area }?.toDouble() ?: return null
        for (i in 0 until n) for (j in i + 1 until n) for (k in j + 1 until n) for (m in k + 1 until n) {
            val grupo = listOf(c[i], c[j], c[k], c[m])
            val areas = grupo.map { it.area.toDouble() }
            val variacao = areas.max() / areas.min()
            if (variacao > 3.0) continue
            val pts = ordenarConvexo(grupo.map { Ponto(it.cx, it.cy) })
            if (!convexo(pts)) continue
            val lados = (0 until 4).map { d(pts[it], pts[(it + 1) % 4]) }
            // Retângulo visto em perspectiva: lados opostos parecidos.
            val torto = max(lados[0], lados[2]) / min(lados[0], lados[2]) + max(lados[1], lados[3]) / min(lados[1], lados[3]) - 2
            if (torto > 1.0) continue
            val par1 = (lados[0] + lados[2]) / 2
            val par2 = (lados[1] + lados[3]) / 2
            // Um dos pares é a largura (180 mm): o marcador (8 mm) tem de ter tamanho compatível.
            val ladoMarcador = sqrt(areas.average())
            var erroEscala = Double.MAX_VALUE
            for ((largura, lateral) in listOf(par1 to par2, par2 to par1)) {
                val proporcao = lateral / largura
                if (proporcao < proporcaoMin || proporcao > proporcaoMax) continue
                val escala = ladoMarcador / (largura * Layout.MARCADOR_LADO / Layout.QUADRO_LARGURA)
                if (escala < 0.5 || escala > 2.0) continue
                erroEscala = min(erroEscala, abs(escala - 1))
            }
            if (erroEscala == Double.MAX_VALUE) continue
            // Os marcadores (8 mm) são as maiores manchas quadradas do bloco; bolhas
            // preenchidas também formam retângulos, então grupos menores perdem pontos.
            val nota = torto + (variacao - 1) + erroEscala * 2 + 3 * (1 - areas.average() / maiorArea)
            if (nota < melhorNota) { melhorNota = nota; melhor = pts }
        }
        return melhor
    }

    private fun d(a: Ponto, b: Ponto) = hypot(a.x - b.x, a.y - b.y)

    private fun convexo(p: List<Ponto>): Boolean {
        var sinal = 0
        for (i in 0 until 4) {
            val a = p[i]; val b = p[(i + 1) % 4]; val c = p[(i + 2) % 4]
            val z = (b.x - a.x) * (c.y - b.y) - (b.y - a.y) * (c.x - b.x)
            val s = if (z > 0) 1 else -1
            if (sinal == 0) sinal = s else if (s != sinal) return false
        }
        return true
    }

    /** Centro de massa da parte escura em volta do ponto, na imagem cheia. */
    private fun refinar(img: ImagemCinza, p: Ponto, fator: Int): Ponto {
        val cx = (p.x + 0.5) * fator
        val cy = (p.y + 0.5) * fator
        val raio = (fator * 14).coerceAtLeast(12)
        val x0 = max(0, (cx - raio).toInt()); val x1 = min(img.largura - 1, (cx + raio).toInt())
        val y0 = max(0, (cy - raio).toInt()); val y1 = min(img.altura - 1, (cy + raio).toInt())
        var mn = 255; var mx = 0
        for (y in y0..y1) for (x in x0..x1) { val v = img[x, y]; if (v < mn) mn = v; if (v > mx) mx = v }
        val limiar = (mn + mx) / 2
        // só a mancha escura conectada ao ponto de partida (evita pegar texto vizinho)
        var sx = 0.0; var sy = 0.0; var n = 0
        val l = x1 - x0 + 1
        val visto = BooleanArray(l * (y1 - y0 + 1))
        val fila = ArrayDeque<Int>()
        val ix = cx.toInt().coerceIn(x0, x1); val iy = cy.toInt().coerceIn(y0, y1)
        if (img[ix, iy] >= limiar) return Ponto(cx, cy)
        fila.add((iy - y0) * l + (ix - x0)); visto[(iy - y0) * l + (ix - x0)] = true
        while (fila.isNotEmpty()) {
            val q = fila.removeFirst()
            val x = q % l + x0; val y = q / l + y0
            sx += x; sy += y; n++
            for ((dx, dy) in VIZINHOS) {
                val nx = x + dx; val ny = y + dy
                if (nx < x0 || nx > x1 || ny < y0 || ny > y1) continue
                val k = (ny - y0) * l + (nx - x0)
                if (!visto[k] && img[nx, ny] < limiar) { visto[k] = true; fila.add(k) }
            }
        }
        return if (n > 0) Ponto(sx / n + 0.5, sy / n + 0.5) else Ponto(cx, cy)
    }

    private val VIZINHOS = listOf(1 to 0, -1 to 0, 0 to 1, 0 to -1)
}
