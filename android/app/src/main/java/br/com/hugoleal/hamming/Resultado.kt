// Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
package br.com.hugoleal.hamming

import android.graphics.Bitmap
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.height
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.ui.text.input.KeyboardCapitalization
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
import br.com.hugoleal.hamming.nucleo.leitura.LeitorFolha
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.TextButton
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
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
    /** Campo "Aluno:" recortado da foto, se o cabeçalho apareceu nela. */
    val fotoNome: Bitmap? = null,
)

fun paraBitmap(img: ImagemCinza): Bitmap {
    val argb = IntArray(img.largura * img.altura) {
        val v = img.pixels[it].toInt() and 0xFF
        (0xFF shl 24) or (v shl 16) or (v shl 8) or v
    }
    return Bitmap.createBitmap(argb, img.largura, img.altura, Bitmap.Config.ARGB_8888)
}

/** Maior lado da prévia mostrada na tela. */
// Lado maior da foto guardada: o bastante para ampliar e ler as bolhas e o nome.
private const val LADO_PREVIA = 2000

fun corrigirFolha(img: ImagemCinza, folha: FolhaLocalizada, dados: DadosFolha, lidas: RespostasLidas): FolhaCorrigida {
    val prova = Chaves.id(Qr.lerProvaId(folha.textoQr))
    val resultado = Correcao.corrigir(dados, lidas.respostas, Historico.anuladas[prova].orEmpty())
    val lay = Layout.layout(dados.questoes, dados.alternativas, Qr.versaoLayout(folha.textoQr))
    val exata = folha.paraProva(dados)
    val bolhas = lay.bolhasUsadas(dados).flatMapIndexed { i, linha ->
        linha.mapIndexed { j, b ->
            val c = exata.naFoto(b.x, b.y)
            val borda = exata.naFoto(b.x + Layout.DIAMETRO / 2, b.y)
            BolhaNaFoto(c, Math.hypot(borda.x - c.x, borda.y - c.y), lidas.escuridao[i][j] >= lidas.limiar)
        }
    }
    val fator = Math.ceil(maxOf(img.largura, img.altura).toDouble() / LADO_PREVIA).toInt().coerceAtLeast(1)
    val previa = paraBitmap(img.reduzir(fator))
    val fotoNome = LeitorFolha.recortarNome(img, exata)?.let { paraBitmap(it) }
    return FolhaCorrigida(previa, 1.0 / fator, dados, lidas.respostas, lidas.duvidosas, resultado, bolhas, prova, Historico.idDaFolha(folha.textoQr, dados, img.pixels), fotoNome)
}

@Composable
fun ResumoDaNota(e: FolhaCorrigida) {
    val d = e.dados
    val r = Historico.resultado(e.idFolha, e.prova, d, e.respostas)
    Surface(
        color = Cores.cartao, shape = MaterialTheme.shapes.small,
        border = BorderStroke(1.dp, Cores.linha), modifier = Modifier.fillMaxWidth(),
    ) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            val nome = Historico.nomeDoAluno(e.idFolha, d.nome)
            var editando by remember { mutableStateOf(false) }
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(nome ?: "Folha sem nome", style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f))
                TextButton(onClick = { editando = true }) { Text(if (nome == null) "Escrever nome" else "Editar nome") }
            }
            val fotoNome = e.fotoNome ?: Historico.fotoDoNome(e.idFolha)
            if (fotoNome != null && d.nome == null) {
                Image(
                    fotoNome.asImageBitmap(), contentDescription = "Nome escrito pelo aluno",
                    contentScale = ContentScale.FillWidth,
                    modifier = Modifier.fillMaxWidth().border(1.dp, Cores.linha),
                )
            }
            Text(listOfNotNull(d.turma, "versão ${d.versao}").joinToString(" · "), color = Cores.suave)
            if (editando) {
                var texto by remember { mutableStateOf(nome ?: "") }
                AlertDialog(
                    onDismissRequest = { editando = false },
                    title = { Text("Nome do aluno") },
                    text = { OutlinedTextField(
                            texto, { texto = it }, singleLine = true, placeholder = { Text("Conforme escrito na folha") },
                            keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.Words),
                        ) },
                    confirmButton = { TextButton(onClick = { Historico.renomearAluno(e.idFolha, texto); editando = false }) { Text("Salvar") } },
                    dismissButton = { TextButton(onClick = { editando = false }) { Text("Cancelar") } },
                )
            }
            Row(verticalAlignment = Alignment.Bottom) {
                Text("%.1f".format(java.util.Locale("pt", "BR"), r.nota), fontFamily = Serifa, fontWeight = FontWeight.SemiBold, fontSize = 40.sp, color = Cores.verdeEscuro)
                Text(" / %.1f".format(java.util.Locale("pt", "BR"), d.notaMaxima), color = Cores.suave, modifier = Modifier.padding(bottom = 8.dp))
            }
            Text("${r.acertos} de ${d.questoes} linhas certas")
            val conferir = e.duvidosas.filter { it !in (Historico.ajustes[e.idFolha] ?: emptyMap()) }
            if (conferir.isNotEmpty()) {
                Text("Verifique na foto: ${conferir.joinToString(", ") { rotuloLinha(d, it) }}. Toque na linha para ajustar.", color = Cores.terracota)
            }
            if (!Historico.ajustes[e.idFolha].isNullOrEmpty()) {
                Text("Ajustada manualmente: ${Historico.ajustes[e.idFolha]!!.keys.sorted().joinToString(", ") { rotuloLinha(d, it) }}", color = Cores.suave, fontSize = 14.sp)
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
                if (faltam == 0) "Notas lançadas." else
                    "Lance a nota de cada questão. Questões sem nota valem 0.",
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
                                color = if (escolhida) Cores.verdeFundo else Cores.cartao,
                                contentColor = if (escolhida) Color.White else Cores.verdeEscuro,
                                shape = MaterialTheme.shapes.small,
                                border = BorderStroke(1.dp, if (escolhida) Cores.verdeFundo else Cores.linha),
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
    val respostas = Historico.respostas(e.idFolha, e.respostas)
    val resultado = Historico.resultado(e.idFolha, e.prova, d, e.respostas)
    val ajustadas = Historico.ajustes[e.idFolha] ?: emptyMap()
    var corrigindo by remember { mutableStateOf<Int?>(null) }
    Surface(
        color = Cores.cartao, shape = MaterialTheme.shapes.small,
        border = BorderStroke(1.dp, Cores.linha), modifier = Modifier.fillMaxWidth(),
    ) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text("Toque em uma linha para ajustar a leitura.", color = Cores.suave, fontSize = 13.sp, modifier = Modifier.padding(bottom = 6.dp))
            Row { Cel("Linha", titulo = true); Cel("Lida", titulo = true); Cel("Gabarito", titulo = true) }
            for (i in 0 until d.questoes) {
                val cor = when (resultado.situacoes[i]) {
                    Situacao.CERTA, Situacao.ANULADA -> Cores.verde
                    else -> Cores.terracota
                }
                val duvidosa = i in e.duvidosas && i !in ajustadas
                Row(
                    Modifier.fillMaxWidth()
                        .background(if (duvidosa) Cores.terracotaClaro else Color.Transparent)
                        .clickable { corrigindo = i }
                        .padding(vertical = 2.dp),
                ) {
                    Cel(rotuloLinha(d, i))
                    Cel(legivel(d, i, respostas[i]) + if (i in ajustadas) " ✎" else "", cor = cor)
                    Cel(if (resultado.situacoes[i] == Situacao.ANULADA) "anulada" else legivel(d, i, d.gabarito[i]))
                }
            }
        }
    }
    corrigindo?.let { i ->
        val rotulos = Qr.rotulosDoTipo(d.tipoDaLinha(i), d.alternativas)
        val opcoes = rotulos.indices.map { "ABCDEF"[it] to rotulos[it].toString() } + (Correcao.BRANCO to "Em branco")
        AlertDialog(
            onDismissRequest = { corrigindo = null },
            title = { Text("Linha ${rotuloLinha(d, i)}") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("Leitura: ${legivel(d, i, e.respostas[i])}. Selecione a resposta marcada.", color = Cores.suave)
                    for ((valor, rotulo) in opcoes) {
                        val atual = respostas[i] == valor
                        Surface(
                            color = if (atual) Cores.verdeFundo else Cores.cartao,
                            contentColor = if (atual) Color.White else Cores.verdeEscuro,
                            shape = MaterialTheme.shapes.small, border = BorderStroke(1.dp, Cores.linha),
                            modifier = Modifier.fillMaxWidth().clickable {
                                Historico.ajustar(e.idFolha, e.respostas, i, valor); corrigindo = null
                            },
                        ) { Text(rotulo, modifier = Modifier.padding(12.dp), fontSize = 16.sp) }
                    }
                }
            },
            confirmButton = { TextButton(onClick = { corrigindo = null }) { Text("Cancelar") } },
        )
    }
}

@Composable
private fun Cel(texto: String, titulo: Boolean = false, cor: Color = Color.Unspecified) {
    Text(
        texto, modifier = Modifier.width(90.dp), color = if (titulo) Cores.suave else cor,
        fontFamily = if (titulo) null else Mono, fontSize = if (titulo) 12.sp else 15.sp,
    )
}

/** Foto da folha com as bolhas lidas; um toque abre a foto em tela cheia, com zoom. */
@Composable
private fun FotoComBolhas(e: FolhaCorrigida) {
    var ampliada by remember { mutableStateOf(false) }
    Box(Modifier.fillMaxWidth().clickable(onClickLabel = "Ampliar a foto") { ampliada = true }) {
        FolhaDesenhada(e, Modifier.fillMaxWidth())
        Text(
            "Toque para ampliar", color = Color.White, fontSize = 12.sp,
            modifier = Modifier.align(Alignment.BottomEnd).padding(8.dp)
                .background(Color(0x99000000), MaterialTheme.shapes.small).padding(horizontal = 8.dp, vertical = 4.dp),
        )
    }
    if (ampliada) FotoAmpliada(e) { ampliada = false }
}

/** Desenha cada bolha lida sobre a foto: verde cheio se marcada, contorno fino se vazia. */
@Composable
fun FolhaDesenhada(e: FolhaCorrigida, modifier: Modifier) {
    val bmp = e.previa
    Box(modifier.aspectRatio(bmp.width.toFloat() / bmp.height)) {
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
