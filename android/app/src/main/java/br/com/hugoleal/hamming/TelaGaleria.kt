// Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
package br.com.hugoleal.hamming

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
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

private sealed interface EstadoGaleria {
    data object Vazio : EstadoGaleria
    data object Lendo : EstadoGaleria
    class Ok(val folha: FolhaCorrigida) : EstadoGaleria
    class Falha(val mensagem: String) : EstadoGaleria
}

/** Corrigir a partir de uma foto já tirada (galeria). */
@Composable
fun TelaGaleria() {
    val contexto = LocalContext.current
    var foto by remember { mutableStateOf<Uri?>(null) }
    var chave by remember { mutableStateOf("") }
    var estado by remember { mutableStateOf<EstadoGaleria>(EstadoGaleria.Vazio) }
    val escopo = rememberCoroutineScope()
    val foco = androidx.compose.ui.platform.LocalFocusManager.current
    val escolher = rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri ->
        if (uri != null) {
            foto = uri
            estado = EstadoGaleria.Vazio
        }
    }

    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(20.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        Text("Corrigir foto da galeria", style = MaterialTheme.typography.headlineSmall)
        Text(
            "Escolha a foto do gabarito, com os 4 quadrados pretos aparecendo. O código da prova só é pedido na primeira vez.",
            color = Cores.suave,
        )
        OutlinedButton(onClick = {
            foco.clearFocus()
            escolher.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly))
        }) { Text(if (foto == null) "Escolher foto" else "Trocar foto") }
        Text("Código da prova", color = Cores.suave, fontSize = 13.sp)
        CampoChave(chave, { chave = it }, Modifier.fillMaxWidth(), focar = false)
        Text("Pode deixar em branco se esta prova já foi corrigida neste celular.", color = Cores.suave, fontSize = 13.sp)
        Button(
            enabled = foto != null && (chave.isEmpty() || chave.length == Qr.TAMANHO_CHAVE) && estado != EstadoGaleria.Lendo,
            onClick = {
                val uri = foto ?: return@Button
                foco.clearFocus()
                estado = EstadoGaleria.Lendo
                escopo.launch { estado = withContext(Dispatchers.Default) { corrigirFoto(contexto, uri, chave) } }
            },
        ) { Text(if (estado == EstadoGaleria.Lendo) "Lendo a folha…" else "Corrigir") }

        when (val e = estado) {
            is EstadoGaleria.Ok -> {
                ResumoDaNota(e.folha)
                DetalhesDaFolha(e.folha)
            }
            is EstadoGaleria.Falha -> Surface(color = Cores.terracotaClaro, shape = MaterialTheme.shapes.small) {
                Text(e.mensagem, color = Cores.terracota, modifier = Modifier.padding(12.dp))
            }
            else -> {}
        }
        Text("© 2026 Hugo Leal", color = Cores.suave, fontSize = 12.sp, modifier = Modifier.padding(top = 8.dp))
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

private fun corrigirFoto(contexto: Context, uri: Uri, senha: String): EstadoGaleria = try {
    val bmp = abrirFoto(contexto, uri)
    val argb = IntArray(bmp.width * bmp.height)
    bmp.getPixels(argb, 0, bmp.width, 0, 0, bmp.width, bmp.height)
    val img = ImagemCinza.deArgb(bmp.width, bmp.height, argb)
    bmp.recycle()
    val folha = LeitorFolha.localizar(img)
    val pid = Qr.lerProvaId(folha.textoQr)
    val chave = if (senha.isEmpty()) {
        Chaves.da(pid) ?: throw FolhaNaoEncontrada("Prova nova neste celular: digite o código da prova.")
    } else {
        Qr.derivarChave(Qr.formatarChave(senha), pid)
    }
    val dados = Qr.decodificar(folha.textoQr, chave)
    Chaves.guardar(pid, chave)
    val corrigida = corrigirFolha(img, folha, dados, LeitorFolha.lerBolhas(folha, img, dados))
    Historico.registrar(corrigida)
    EstadoGaleria.Ok(corrigida)
} catch (e: FolhaNaoEncontrada) {
    EstadoGaleria.Falha(e.message ?: "Não achei a folha na foto.")
} catch (e: ChaveIncorreta) {
    EstadoGaleria.Falha("Código incorreto para esta prova.")
} catch (e: ErroQr) {
    EstadoGaleria.Falha("O QR desta folha não é do Hamming: ${e.message}")
} catch (e: IllegalArgumentException) {
    EstadoGaleria.Falha(e.message ?: "Não consegui ler a foto.")
}
