// Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
package br.com.hugoleal.hamming

import android.graphics.Bitmap
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.height
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import br.com.hugoleal.hamming.nucleo.Correcao
import br.com.hugoleal.hamming.nucleo.DadosFolha
import br.com.hugoleal.hamming.nucleo.Layout
import br.com.hugoleal.hamming.nucleo.Qr
import br.com.hugoleal.hamming.nucleo.Resultado
import br.com.hugoleal.hamming.nucleo.Situacao
import br.com.hugoleal.hamming.nucleo.leitura.FolhaLocalizada
import br.com.hugoleal.hamming.nucleo.leitura.ImagemCinza
import br.com.hugoleal.hamming.nucleo.leitura.Ponto
import br.com.hugoleal.hamming.nucleo.leitura.RespostasLidas

/** Uma bolha a desenhar sobre a foto: posição em px da imagem lida e se ficou marcada. */
class BolhaNaFoto(val centro: Ponto, val raio: Double, val marcada: Boolean)

/** Uma folha corrigida, pronta para mostrar. */
class FolhaCorrigida(
    val previa: Bitmap,
    /** px da prévia por px da imagem lida. */
    val escalaPrevia: Double,
    val dados: DadosFolha,
    val respostas: String,
    val duvidosas: List<Int>,
    val resultado: Resultado,
    val bolhas: List<BolhaNaFoto>,
    /** `prova_id` em hexadecimal. */
    val prova: String,
    /** Identifica a folha impressa no histórico ([Historico.idDaFolha]). */
    val idFolha: String,
)

/** Maior lado da prévia mostrada na tela. */
private const val LADO_PREVIA = 1200

fun corrigirFolha(img: ImagemCinza, folha: FolhaLocalizada, dados: DadosFolha, lidas: RespostasLidas): FolhaCorrigida {
    val resultado = Correcao.corrigir(dados, lidas.respostas)
    val lay = Layout.layout(dados.questoes, dados.alternativas)
    val exata = folha.paraProva(dados)
    val bolhas = lay.bolhasUsadas(dados).flatMapIndexed { i, linha ->
        linha.mapIndexed { j, b ->
            val c = exata.naFoto(b.x, b.y)
            val borda = exata.naFoto(b.x + Layout.DIAMETRO / 2, b.y)
            BolhaNaFoto(c, Math.hypot(borda.x - c.x, borda.y - c.y), lidas.escuridao[i][j] >= lidas.limiar)
        }
    }
    val fator = Math.ceil(maxOf(img.largura, img.altura).toDouble() / LADO_PREVIA).toInt().coerceAtLeast(1)
    val pequena = img.reduzir(fator)
    val argb = IntArray(pequena.largura * pequena.altura) {
        val v = pequena.pixels[it].toInt() and 0xFF
        (0xFF shl 24) or (v shl 16) or (v shl 8) or v
    }
    val previa = Bitmap.createBitmap(argb, pequena.largura, pequena.altura, Bitmap.Config.ARGB_8888)
    val prova = Chaves.id(Qr.lerProvaId(folha.textoQr))
    return FolhaCorrigida(previa, 1.0 / fator, dados, lidas.respostas, lidas.duvidosas, resultado, bolhas, prova, Historico.idDaFolha(folha.textoQr))
}

@Composable
fun ResumoDaNota(e: FolhaCorrigida) {
    val d = e.dados
    val r = Historico.resultado(e.idFolha, d, e.respostas)
    Surface(
        color = Cores.cartao, shape = MaterialTheme.shapes.small,
        border = BorderStroke(1.dp, Cores.linha), modifier = Modifier.fillMaxWidth(),
    ) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text(d.nome ?: "Folha sem nome", style = MaterialTheme.typography.titleMedium)
            Text(listOfNotNull(d.turma, "versão ${d.versao}").joinToString(" · "), color = Cores.suave)
            Row(verticalAlignment = Alignment.Bottom) {
                Text("%.1f".format(java.util.Locale("pt", "BR"), r.nota), fontFamily = Serifa, fontWeight = FontWeight.SemiBold, fontSize = 40.sp, color = Cores.verdeEscuro)
                Text(" / %.1f".format(java.util.Locale("pt", "BR"), d.notaMaxima), color = Cores.suave, modifier = Modifier.padding(bottom = 8.dp))
            }
            Text("${r.acertos} de ${d.questoes} linhas certas")
            if (e.duvidosas.isNotEmpty()) {
                Text("Confira na foto: ${e.duvidosas.joinToString(", ") { rotuloLinha(d, it) }}", color = Cores.terracota)
            }
        }
    }
    if (!d.abertas.isNullOrEmpty()) NotasDasAbertas(e, r)
}

private val BR = java.util.Locale("pt", "BR")
private fun pontos(v: Double) = if (v == Math.floor(v)) "%.0f".format(BR, v) else "%.2f".format(BR, v).trimEnd('0').trimEnd(',')

/** As opções de nota de uma questão aberta: fração da questão e o rótulo do botão. */
private val FRACOES = listOf(0.0 to "0", 0.25 to "¼", 0.5 to "½", 0.75 to "¾", 1.0 to "Inteira")

/**
 * Nota das questões abertas, corrigidas à mão no caderno: um toque por questão.
 * Fica guardada no histórico junto da folha; tocar de novo na mesma opção tira a nota.
 */
@Composable
private fun NotasDasAbertas(e: FolhaCorrigida, r: Resultado) {
    val d = e.dados
    val pesos = d.abertas ?: return
    val notas = Historico.notasAbertas[e.idFolha]?.takeIf { it.size == pesos.size } ?: List(pesos.size) { null }
    val escala = d.notaMaxima / r.total
    val faltam = notas.count { it == null }
    Surface(
        color = Cores.cartao, shape = MaterialTheme.shapes.small,
        border = BorderStroke(1.dp, if (faltam > 0) Cores.terracota else Cores.linha), modifier = Modifier.fillMaxWidth(),
    ) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Text("Questões abertas", style = MaterialTheme.typography.titleMedium)
            Text(
                if (faltam == 0) "Notas lançadas. Toque para mudar." else
                    "Corrija no caderno e toque na nota de cada uma. Sem nota, a questão conta 0.",
                color = if (faltam == 0) Cores.suave else Cores.terracota, fontSize = 14.sp,
            )
            for (j in pesos.indices) {
                val vale = pesos[j] * escala
                val nota = notas[j]
                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Row(verticalAlignment = Alignment.Bottom) {
                        Text("Questão ${j + 1}", fontWeight = FontWeight.Medium, modifier = Modifier.weight(1f))
                        Text(
                            if (nota == null) "vale ${pontos(vale)}" else "${pontos(nota * vale)} de ${pontos(vale)}",
                            color = if (nota == null) Cores.suave else Cores.verdeEscuro, fontFamily = Mono, fontSize = 14.sp,
                        )
                    }
                    Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        for ((fracao, rotulo) in FRACOES) {
                            val escolhida = nota == fracao
                            Surface(
                                color = if (escolhida) Cores.verdeEscuro else Cores.cartao,
                                contentColor = if (escolhida) Color.White else Cores.verdeEscuro,
                                shape = MaterialTheme.shapes.small,
                                border = BorderStroke(1.dp, if (escolhida) Cores.verdeEscuro else Cores.linha),
                                modifier = Modifier
                                    .weight(if (rotulo.length > 1) 1.8f else 1f)
                                    .height(40.dp)
                                    .semantics { contentDescription = "Questão ${j + 1}: nota $rotulo" }
                                    .clickable(role = Role.RadioButton) {
                                        Historico.lancarAberta(e.idFolha, pesos.size, j, if (escolhida) null else fracao)
                                    },
                            ) {
                                Box(contentAlignment = Alignment.Center) {
                                    Text(rotulo, fontSize = if (rotulo.length > 1) 14.sp else 18.sp, textAlign = TextAlign.Center)
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
fun DetalhesDaFolha(e: FolhaCorrigida) {
    FotoComBolhas(e)
    val d = e.dados
    Surface(
        color = Cores.cartao, shape = MaterialTheme.shapes.small,
        border = BorderStroke(1.dp, Cores.linha), modifier = Modifier.fillMaxWidth(),
    ) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Row { Cel("Linha", titulo = true); Cel("Lida", titulo = true); Cel("Gabarito", titulo = true) }
            for (i in 0 until d.questoes) {
                val cor = when (e.resultado.situacoes[i]) {
                    Situacao.CERTA, Situacao.ANULADA -> Cores.verde
                    else -> Cores.terracota
                }
                Row {
                    Cel(rotuloLinha(d, i))
                    Cel(legivel(d, i, e.respostas[i]), cor = cor)
                    Cel(legivel(d, i, d.gabarito[i]))
                }
            }
        }
    }
}

@Composable
private fun Cel(texto: String, titulo: Boolean = false, cor: Color = Color.Unspecified) {
    Text(
        texto, modifier = Modifier.width(90.dp), color = if (titulo) Cores.suave else cor,
        fontFamily = if (titulo) null else Mono, fontSize = if (titulo) 12.sp else 15.sp,
    )
}

/** Desenha cada bolha lida sobre a foto: verde cheio se marcada, contorno fino se vazia. */
@Composable
private fun FotoComBolhas(e: FolhaCorrigida) {
    val bmp = e.previa
    Box(Modifier.fillMaxWidth().aspectRatio(bmp.width.toFloat() / bmp.height)) {
        Image(
            bmp.asImageBitmap(), contentDescription = "Foto da folha",
            contentScale = ContentScale.FillBounds, modifier = Modifier.fillMaxSize(),
        )
        Canvas(Modifier.fillMaxSize()) {
            val k = (size.width / bmp.width) * e.escalaPrevia.toFloat()
            for (b in e.bolhas) {
                val c = Offset(b.centro.x.toFloat() * k, b.centro.y.toFloat() * k)
                val raio = b.raio.toFloat() * k
                if (b.marcada) {
                    drawCircle(Color(0x8C2E8B57), raio * 1.15f, c)
                } else {
                    drawCircle(Color(0x66B8502A), raio, c, style = Stroke(width = 1.5f))
                }
            }
        }
    }
}

/**
 * Como na folha: "7" ou, em questões de várias linhas, "7a", "7b"… As abertas vêm antes,
 * então a k-ésima fechada é a questão `abertas + k + 1` do caderno.
 */
fun rotuloLinha(d: DadosFolha, i: Int): String {
    val questao = d.questaoDaLinha()
    val k = questao[i]
    val numero = (d.abertas?.size ?: 0) + k + 1
    val linhas = d.linhasPorQuestao?.getOrNull(k) ?: 1
    if (linhas == 1) return "$numero"
    return "$numero${'a' + (i - questao.indexOf(k))}"
}

private fun legivel(d: DadosFolha, i: Int, c: Char): String = when (c) {
    Correcao.BRANCO -> "—"
    Correcao.MULTIPLA -> "várias"
    'X' -> "anulada"
    else -> Qr.rotulosDoTipo(d.tipoDaLinha(i), d.alternativas).getOrNull("ABCDEF".indexOf(c))?.toString() ?: c.toString()
}
