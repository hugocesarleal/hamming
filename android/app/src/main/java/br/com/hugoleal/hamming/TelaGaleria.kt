// Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
package br.com.hugoleal.hamming

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.width
import androidx.compose.material3.HorizontalDivider
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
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
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import br.com.hugoleal.hamming.nucleo.ChaveIncorreta
import br.com.hugoleal.hamming.nucleo.ErroQr
import br.com.hugoleal.hamming.nucleo.Marca
import br.com.hugoleal.hamming.nucleo.Qr
import br.com.hugoleal.hamming.nucleo.leitura.FolhaNaoEncontrada
import br.com.hugoleal.hamming.nucleo.leitura.ImagemCinza
import br.com.hugoleal.hamming.nucleo.leitura.LeitorFolha
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/** Resultado de uma foto do lote. */
private sealed interface ItemLote {
    val uri: Uri
    class Esperando(override val uri: Uri) : ItemLote
    class Lendo(override val uri: Uri) : ItemLote
    class Ok(override val uri: Uri, val id: String, val nome: String?, val nota: Double) : ItemLote
    class Falha(override val uri: Uri, val mensagem: String) : ItemLote
}

/** Mais que isso de uma vez pesa no celular; o resto vai num segundo lote. */
private const val MAXIMO_FOTOS = 60

/**
 * Corrigir a partir de fotos já tiradas (galeria): uma ou várias de uma vez (a turma inteira).
 * Cada folha corrigida vai para o histórico; tocando numa linha, vê-se a correção dela.
 */
@Composable
fun TelaGaleria() {
    val contexto = LocalContext.current
    val itens = remember { mutableStateListOf<ItemLote>() }
    var chave by remember { mutableStateOf("") }
    var lendo by remember { mutableStateOf(false) }
    var aberto by remember { mutableStateOf<String?>(null) }
    val escopo = rememberCoroutineScope()
    val foco = androidx.compose.ui.platform.LocalFocusManager.current
    val escolher = rememberLauncherForActivityResult(ActivityResultContracts.PickMultipleVisualMedia(MAXIMO_FOTOS)) { uris ->
        if (uris.isNotEmpty()) {
            itens.clear()
            itens.addAll(uris.map { ItemLote.Esperando(it) })
        }
    }

    // uma folha do lote aberta: a mesma tela do histórico
    val registro = aberto?.let { id -> Historico.registros.firstOrNull { it.id == id } }
    if (registro != null) {
        BackHandler { aberto = null }
        DetalheDoHistorico(registro, voltar = { aberto = null }, volta = "‹ Fotos")
        return
    }

    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(20.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        Text("Corrigir fotos da galeria", style = MaterialTheme.typography.headlineSmall)
        Text(
            "Escolha uma foto ou várias (a turma inteira, até $MAXIMO_FOTOS de uma vez), com os 4 quadrados pretos aparecendo. " +
                "O código da prova só é pedido na primeira vez.",
            color = Cores.suave,
        )
        OutlinedButton(enabled = !lendo, onClick = {
            foco.clearFocus()
            escolher.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly))
        }) { Text(if (itens.isEmpty()) "Escolher fotos" else "Trocar fotos") }
        Text("Código da prova", color = Cores.suave, fontSize = 13.sp)
        CampoChave(chave, { chave = it }, Modifier.fillMaxWidth(), focar = false)
        Text("Pode deixar em branco se esta prova já foi corrigida neste celular.", color = Cores.suave, fontSize = 13.sp)
        val prontos = itens.count { it is ItemLote.Ok || it is ItemLote.Falha }
        Button(
            enabled = itens.isNotEmpty() && (chave.isEmpty() || chave.length == Qr.TAMANHO_CHAVE) && !lendo,
            onClick = {
                foco.clearFocus()
                lendo = true
                val senha = chave
                escopo.launch {
                    for (i in itens.indices) {
                        val uri = itens[i].uri
                        itens[i] = ItemLote.Lendo(uri)
                        itens[i] = withContext(Dispatchers.Default) { corrigirFoto(contexto, uri, senha) }
                    }
                    lendo = false
                }
            },
        ) {
            Text(
                when {
                    lendo -> "Lendo ${prontos + 1} de ${itens.size}…"
                    itens.size > 1 -> "Corrigir ${itens.size} fotos"
                    else -> "Corrigir"
                },
            )
        }

        if (prontos > 0) {
            val ok = itens.filterIsInstance<ItemLote.Ok>()
            val falhas = itens.count { it is ItemLote.Falha }
            if (itens.size > 1) {
                Text(
                    buildString {
                        append("${ok.size} ${if (ok.size == 1) "folha corrigida" else "folhas corrigidas"}")
                        if (falhas > 0) append(" · $falhas ${if (falhas == 1) "foto não deu" else "fotos não deram"}")
                        if (ok.isNotEmpty()) append(" · média ${"%.1f".format(java.util.Locale("pt", "BR"), ok.map { it.nota }.average())}")
                    },
                    fontWeight = FontWeight.SemiBold,
                )
            }
            Surface(color = Cores.cartao, shape = MaterialTheme.shapes.small, border = BorderStroke(1.dp, Cores.linha)) {
                Column {
                    for ((i, item) in itens.withIndex()) {
                        if (i > 0) HorizontalDivider(color = Cores.linha)
                        LinhaDoLote(i + 1, item) { if (item is ItemLote.Ok) aberto = item.id }
                    }
                }
            }
            if (itens.size == 1 && itens[0] is ItemLote.Ok) {
                Text("Toque na linha para ver a correção.", color = Cores.suave, fontSize = 13.sp)
            }
        }
        Text("© 2026 Hugo Leal", color = Cores.suave, fontSize = 12.sp, modifier = Modifier.padding(top = 8.dp))
    }
}

@Composable
private fun LinhaDoLote(numero: Int, item: ItemLote, abrir: () -> Unit) {
    Row(
        Modifier.fillMaxWidth().clickable(enabled = item is ItemLote.Ok, onClick = abrir).padding(horizontal = 14.dp, vertical = 12.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Text("$numero", color = Cores.suave, fontFamily = Mono, fontSize = 13.sp, modifier = Modifier.width(24.dp))
        Column(Modifier.weight(1f)) {
            when (item) {
                is ItemLote.Esperando -> Text("Na fila", color = Cores.suave)
                is ItemLote.Lendo -> Text("Lendo…", color = Cores.suave)
                is ItemLote.Ok -> {
                    Text(Historico.nomeDoAluno(item.id, item.nome) ?: "Sem nome", maxLines = 1, overflow = TextOverflow.Ellipsis)
                    Text("ver correção ›", color = Cores.suave, fontSize = 12.sp)
                }
                is ItemLote.Falha -> Text(item.mensagem, color = Cores.terracota, fontSize = 14.sp)
            }
        }
        if (item is ItemLote.Ok) {
            val r = Historico.registros.firstOrNull { it.id == item.id }
            Text(
                "%.1f".format(java.util.Locale("pt", "BR"), r?.resultado?.nota ?: item.nota),
                fontFamily = Serifa, fontWeight = FontWeight.SemiBold, fontSize = 20.sp, color = Cores.verdeEscuro,
            )
        }
    }
}

/** Maior lado da foto usada na leitura: 12 MP bastam para os QRs mais densos. */
private const val LADO_MAXIMO = 4000

private fun abrirFoto(contexto: Context, uri: Uri): Bitmap {
    val limites = BitmapFactory.Options().apply { inJustDecodeBounds = true }
    contexto.contentResolver.openInputStream(uri).use { BitmapFactory.decodeStream(it, null, limites) }
    var amostra = 1
    while (maxOf(limites.outWidth, limites.outHeight) / amostra > LADO_MAXIMO) amostra *= 2
    val opcoes = BitmapFactory.Options().apply { inSampleSize = amostra }
    return contexto.contentResolver.openInputStream(uri).use { BitmapFactory.decodeStream(it, null, opcoes) }
        ?: throw IllegalArgumentException("Não consegui abrir a foto.")
}

private fun corrigirFoto(contexto: Context, uri: Uri, senha: String): ItemLote = try {
    val bmp = abrirFoto(contexto, uri)
    val argb = IntArray(bmp.width * bmp.height)
    bmp.getPixels(argb, 0, bmp.width, 0, 0, bmp.width, bmp.height)
    val img = ImagemCinza.deArgb(bmp.width, bmp.height, argb)
    bmp.recycle()
    val folha = LeitorFolha.localizar(img)
    val pid = Qr.lerProvaId(folha.textoQr)
    val guardada = Chaves.da(pid)
    // o código digitado vale para a prova nova; folhas de provas já conhecidas usam o guardado
    val (dados, chave) = when {
        senha.isEmpty() && guardada == null -> throw FolhaNaoEncontrada("Prova nova neste celular: digite o código da prova.")
        senha.isEmpty() -> Qr.decodificar(folha.textoQr, guardada!!) to guardada
        else -> {
            val digitada = Qr.derivarChave(Qr.formatarChave(senha), pid)
            try {
                Qr.decodificar(folha.textoQr, digitada) to digitada
            } catch (e: ChaveIncorreta) {
                if (guardada == null) throw e
                Qr.decodificar(folha.textoQr, guardada) to guardada
            }
        }
    }
    Chaves.guardar(pid, chave)
    val corrigida = corrigirFolha(img, folha, dados, LeitorFolha.lerBolhas(folha, img, dados))
    Historico.registrar(corrigida)
    ItemLote.Ok(uri, corrigida.idFolha, dados.nome, corrigida.resultado.nota)
} catch (e: FolhaNaoEncontrada) {
    ItemLote.Falha(uri, e.message ?: "Não achei a folha na foto.")
} catch (e: ChaveIncorreta) {
    ItemLote.Falha(uri, "Código incorreto para esta prova.")
} catch (e: ErroQr) {
    ItemLote.Falha(uri, "O QR desta folha não é do Hamming: ${e.message}")
} catch (e: IllegalArgumentException) {
    ItemLote.Falha(uri, e.message ?: "Não consegui ler a foto.")
} catch (e: OutOfMemoryError) {
    ItemLote.Falha(uri, "Foto grande demais para a memória do celular.")
}
