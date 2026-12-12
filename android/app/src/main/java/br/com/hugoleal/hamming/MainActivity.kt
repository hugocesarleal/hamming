// Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
package br.com.hugoleal.hamming

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import br.com.hugoleal.hamming.nucleo.ChaveIncorreta
import br.com.hugoleal.hamming.nucleo.Correcao
import br.com.hugoleal.hamming.nucleo.DadosFolha
import br.com.hugoleal.hamming.nucleo.ErroQr
import br.com.hugoleal.hamming.nucleo.Layout
import br.com.hugoleal.hamming.nucleo.Marca
import br.com.hugoleal.hamming.nucleo.Qr
import br.com.hugoleal.hamming.nucleo.Resultado
import br.com.hugoleal.hamming.nucleo.Situacao
import br.com.hugoleal.hamming.nucleo.leitura.FolhaNaoEncontrada
import br.com.hugoleal.hamming.nucleo.leitura.ImagemCinza
import br.com.hugoleal.hamming.nucleo.leitura.LeitorFolha
import br.com.hugoleal.hamming.nucleo.leitura.Ponto
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/**
 * Fase 4, primeira parte: corrigir a partir de uma foto da galeria.
 * A câmera ao vivo e a lista de notas vêm depois.
 */
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent { TemaHamming { TelaCorrigirFoto() } }
    }
}

/** Uma bolha a desenhar sobre a foto: posição em px da foto e se ficou marcada. */
private class BolhaNaFoto(val centro: Ponto, val raio: Double, val marcada: Boolean)

private sealed interface Estado {
    data object Vazio : Estado
    data object Lendo : Estado
    class Ok(
        val previa: Bitmap,
        val escalaPrevia: Double,
        val dados: DadosFolha,
        val respostas: String,
        val duvidosas: List<Int>,
        val resultado: Resultado,
        val bolhas: List<BolhaNaFoto>,
    ) : Estado
    class Falha(val mensagem: String) : Estado
}

@Composable
fun TelaCorrigirFoto() {
    val contexto = LocalContext.current
    var foto by remember { mutableStateOf<Uri?>(null) }
    var chave by remember { mutableStateOf("") }
    var estado by remember { mutableStateOf<Estado>(Estado.Vazio) }
    val escopo = rememberCoroutineScope()
    val escolher = rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri ->
        if (uri != null) {
            foto = uri
            estado = Estado.Vazio
        }
    }

    Column(Modifier.fillMaxSize().background(Cores.papel)) {
        Row(
            Modifier.fillMaxWidth().background(Cores.lousa).statusBarsPadding().padding(horizontal = 20.dp, vertical = 14.dp),
        ) {
            Text("hamming", color = Cores.giz, fontFamily = Serifa, fontWeight = FontWeight.SemiBold, fontSize = 22.sp)
        }
        Column(
            Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            Text("Corrigir folha", style = MaterialTheme.typography.headlineSmall)
            Text(
                "Escolha a foto da folha de respostas, com os 4 quadrados pretos aparecendo, e digite a chave da prova.",
                color = Cores.suave,
            )
            OutlinedButton(onClick = {
                escolher.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly))
            }) { Text(if (foto == null) "Escolher foto" else "Trocar foto") }
            OutlinedTextField(
                value = chave, onValueChange = { chave = it.uppercase() },
                label = { Text("Chave da prova") }, singleLine = true, modifier = Modifier.fillMaxWidth(),
                textStyle = MaterialTheme.typography.bodyLarge.copy(fontFamily = Mono),
            )
            Button(
                enabled = foto != null && chave.isNotBlank() && estado != Estado.Lendo,
                onClick = {
                    val uri = foto ?: return@Button
                    estado = Estado.Lendo
                    escopo.launch { estado = withContext(Dispatchers.Default) { corrigir(contexto, uri, chave) } }
                },
            ) { Text(if (estado == Estado.Lendo) "Lendo a folha…" else "Corrigir") }

            when (val e = estado) {
                is Estado.Ok -> TelaResultado(e)
                is Estado.Falha -> Surface(color = Cores.terracotaClaro, shape = MaterialTheme.shapes.small) {
                    Text(e.mensagem, color = Cores.terracota, modifier = Modifier.padding(12.dp))
                }
                else -> {}
            }
            Spacer(Modifier.height(8.dp))
            Text(Marca.ATRIBUICAO, color = Cores.suave, fontSize = 12.sp)
        }
    }
}

/** Maior lado da foto usada na leitura: 12 MP bastam para os QRs mais densos. */
private const val LADO_MAXIMO = 4000

/** Maior lado da prévia mostrada na tela. */
private const val LADO_PREVIA = 1200

private fun abrirFoto(contexto: Context, uri: Uri): Bitmap {
    val limites = BitmapFactory.Options().apply { inJustDecodeBounds = true }
    contexto.contentResolver.openInputStream(uri).use { BitmapFactory.decodeStream(it, null, limites) }
    var amostra = 1
    while (maxOf(limites.outWidth, limites.outHeight) / amostra > LADO_MAXIMO) amostra *= 2
    val opcoes = BitmapFactory.Options().apply { inSampleSize = amostra }
    return contexto.contentResolver.openInputStream(uri).use { BitmapFactory.decodeStream(it, null, opcoes) }
        ?: throw IllegalArgumentException("Não consegui abrir a foto.")
}

private fun corrigir(contexto: Context, uri: Uri, chave: String): Estado = try {
    val bmp = abrirFoto(contexto, uri)
    val argb = IntArray(bmp.width * bmp.height)
    bmp.getPixels(argb, 0, bmp.width, 0, 0, bmp.width, bmp.height)
    val img = ImagemCinza.deArgb(bmp.width, bmp.height, argb)
    val folha = LeitorFolha.localizar(img)
    val dados = Qr.decodificar(folha.textoQr, Qr.derivarChave(chave, Qr.lerProvaId(folha.textoQr)))
    val lidas = LeitorFolha.lerBolhas(folha, img, dados)
    val resultado = Correcao.corrigir(dados, lidas.respostas)

    val lay = Layout.layout(dados.questoes, dados.alternativas)
    val bolhas = lay.bolhasUsadas(dados).flatMapIndexed { i, linha ->
        linha.mapIndexed { j, b ->
            val c = folha.naFoto(b.x, b.y)
            val borda = folha.naFoto(b.x + Layout.DIAMETRO / 2, b.y)
            BolhaNaFoto(c, Math.hypot(borda.x - c.x, borda.y - c.y), lidas.escuridao[i][j] >= lidas.limiar)
        }
    }
    val escala = minOf(1.0, LADO_PREVIA.toDouble() / maxOf(bmp.width, bmp.height))
    val previa = Bitmap.createScaledBitmap(bmp, (bmp.width * escala).toInt(), (bmp.height * escala).toInt(), true)
    if (previa !== bmp) bmp.recycle()
    Estado.Ok(previa, escala, dados, lidas.respostas, lidas.duvidosas, resultado, bolhas)
} catch (e: FolhaNaoEncontrada) {
    Estado.Falha(e.message ?: "Não achei a folha na foto.")
} catch (e: ChaveIncorreta) {
    Estado.Falha("Chave incorreta para esta prova.")
} catch (e: ErroQr) {
    Estado.Falha("O QR desta folha não é do Hamming: ${e.message}")
} catch (e: IllegalArgumentException) {
    Estado.Falha(e.message ?: "Não consegui ler a foto.")
}

@Composable
private fun TelaResultado(e: Estado.Ok) {
    val d = e.dados
    val r = e.resultado
    Surface(
        color = Cores.cartao, shape = MaterialTheme.shapes.small,
        border = BorderStroke(1.dp, Cores.linha), modifier = Modifier.fillMaxWidth(),
    ) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text(d.nome ?: "Folha sem nome", style = MaterialTheme.typography.titleMedium)
            Text(listOfNotNull(d.turma, "versão ${d.versao}").joinToString(" · "), color = Cores.suave)
            Row(verticalAlignment = Alignment.Bottom) {
                Text("%.1f".format(r.nota), fontFamily = Serifa, fontWeight = FontWeight.SemiBold, fontSize = 40.sp, color = Cores.verdeEscuro)
                Text(" / %.1f".format(d.notaMaxima), color = Cores.suave, modifier = Modifier.padding(bottom = 8.dp))
            }
            Text("${r.acertos} de ${d.questoes} linhas certas")
            if (r.abertasPendentes) Text("Questões abertas ainda sem nota (contam 0).", color = Cores.terracota)
            if (e.duvidosas.isNotEmpty()) {
                Text("Confira na foto: ${e.duvidosas.joinToString(", ") { rotuloLinha(d, it) }}", color = Cores.terracota)
            }
        }
    }
    FotoComBolhas(e)
    Surface(
        color = Cores.cartao, shape = MaterialTheme.shapes.small,
        border = BorderStroke(1.dp, Cores.linha), modifier = Modifier.fillMaxWidth(),
    ) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Row { Cel("Linha", titulo = true); Cel("Lida", titulo = true); Cel("Gabarito", titulo = true) }
            for (i in 0 until d.questoes) {
                val cor = when (r.situacoes[i]) {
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
private fun FotoComBolhas(e: Estado.Ok) {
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
private fun rotuloLinha(d: DadosFolha, i: Int): String {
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
