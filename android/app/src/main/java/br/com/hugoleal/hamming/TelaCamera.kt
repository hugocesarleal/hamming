// Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
package br.com.hugoleal.hamming

import android.Manifest
import android.content.pm.PackageManager
import android.util.Size
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.ImageProxy
import androidx.camera.core.Preview
import androidx.camera.core.resolutionselector.AspectRatioStrategy
import androidx.camera.core.resolutionselector.ResolutionSelector
import androidx.camera.core.resolutionselector.ResolutionStrategy
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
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
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalLifecycleOwner
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.core.content.ContextCompat
import br.com.hugoleal.hamming.nucleo.ChaveIncorreta
import br.com.hugoleal.hamming.nucleo.Qr
import br.com.hugoleal.hamming.nucleo.leitura.ImagemCinza
import br.com.hugoleal.hamming.nucleo.leitura.LeituraContinua
import br.com.hugoleal.hamming.nucleo.leitura.LeituraContinua.Passo
import br.com.hugoleal.hamming.nucleo.leitura.Ponto
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicBoolean
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/**
 * Câmera ao vivo: cada quadro vai para [LeituraContinua]. O contorno da folha aparece sobre
 * a imagem; quando a leitura fica estável, a câmera pausa e mostra a nota.
 *
 * Quadros de até 1920 × 1440 (4:3): o bastante para o QR e as bolhas de perto e leve
 * para analisar várias vezes por segundo. A folha precisa ocupar boa parte da tela.
 */
@Composable
fun TelaCamera() {
    val contexto = LocalContext.current
    var permitida by remember {
        mutableStateOf(ContextCompat.checkSelfPermission(contexto, Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED)
    }
    val pedir = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { permitida = it }
    LaunchedEffect(Unit) { if (!permitida) pedir.launch(Manifest.permission.CAMERA) }

    if (!permitida) {
        Column(Modifier.fillMaxSize().padding(20.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
            Text("Corrigir com a câmera", style = MaterialTheme.typography.headlineSmall)
            Text("O Hamming precisa da câmera para ler as folhas. Nada sai do celular.", color = Cores.suave)
            Button(onClick = { pedir.launch(Manifest.permission.CAMERA) }) { Text("Permitir câmera") }
        }
        return
    }
    CameraAoVivo()
}

/** Tudo o que o analisador manda para a tela (sempre trocado na thread principal). */
private class Quadro(val passo: Passo, val largura: Int, val altura: Int)

@Composable
private fun CameraAoVivo() {
    val contexto = LocalContext.current
    val dono = LocalLifecycleOwner.current
    val principal = remember { ContextCompat.getMainExecutor(contexto) }
    val analisador = remember { Executors.newSingleThreadExecutor() }
    val pausada = remember { AtomicBoolean(false) }
    val leitura = remember { LeituraContinua({ pid -> Chaves.da(pid) }) }
    var quadro by remember { mutableStateOf<Quadro?>(null) }
    var corrigida by remember { mutableStateOf<FolhaCorrigida?>(null) }

    DisposableEffect(Unit) {
        onDispose {
            ProcessCameraProvider.getInstance(contexto).get().unbindAll()
            analisador.shutdown()
        }
    }

    fun analisar(imagem: ImageProxy) {
        try {
            if (pausada.get()) return
            val y = imagem.planes[0]
            val img = ImagemCinza.doPlanoY(y.buffer, imagem.width, imagem.height, y.rowStride, y.pixelStride)
                .girar(imagem.imageInfo.rotationDegrees)
            val passo = leitura.processar(img)
            var folha: FolhaCorrigida? = null
            when (passo) {
                is Passo.Pronta -> {
                    pausada.set(true)
                    folha = corrigirFolha(passo.imagem, passo.folha, passo.dados, passo.lidas)
                }
                is Passo.FaltaChave -> pausada.set(true)
                else -> {}
            }
            principal.execute {
                quadro = Quadro(passo, img.largura, img.altura)
                if (folha != null) corrigida = folha
            }
        } catch (e: Exception) {
            android.util.Log.w("Hamming", "quadro descartado", e)
        } finally {
            imagem.close()
        }
    }

    Box(Modifier.fillMaxSize().background(Cores.lousa)) {
        AndroidView(
            modifier = Modifier.fillMaxSize(),
            factory = { ctx ->
                val vista = PreviewView(ctx).apply {
                    scaleType = PreviewView.ScaleType.FIT_CENTER
                    implementationMode = PreviewView.ImplementationMode.COMPATIBLE
                }
                val futuro = ProcessCameraProvider.getInstance(ctx)
                futuro.addListener({
                    val provedor = futuro.get()
                    val quatroPorTres = AspectRatioStrategy(androidx.camera.core.AspectRatio.RATIO_4_3, AspectRatioStrategy.FALLBACK_RULE_AUTO)
                    val previa = Preview.Builder()
                        .setResolutionSelector(ResolutionSelector.Builder().setAspectRatioStrategy(quatroPorTres).build())
                        .build()
                    previa.setSurfaceProvider(vista.surfaceProvider)
                    val analise = ImageAnalysis.Builder()
                        .setResolutionSelector(
                            ResolutionSelector.Builder()
                                .setAspectRatioStrategy(quatroPorTres)
                                .setResolutionStrategy(
                                    ResolutionStrategy(Size(1920, 1440), ResolutionStrategy.FALLBACK_RULE_CLOSEST_LOWER_THEN_HIGHER),
                                )
                                .build(),
                        )
                        .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST)
                        .build()
                    analise.setAnalyzer(analisador, ::analisar)
                    try {
                        provedor.unbindAll()
                        provedor.bindToLifecycle(dono, CameraSelector.DEFAULT_BACK_CAMERA, previa, analise)
                    } catch (e: Exception) {
                        android.util.Log.e("Hamming", "câmera indisponível", e)
                    }
                }, principal)
                vista
            },
        )
        quadro?.let { Contorno(it) }

        val q = quadro
        val passo = q?.passo
        Column(Modifier.align(Alignment.BottomCenter).fillMaxWidth().padding(16.dp)) {
            when (passo) {
                is Passo.FaltaChave -> PedirChave(passo) { chave ->
                    Chaves.guardar(passo.provaId, chave)
                    pausada.set(false)
                }
                else -> Aviso(textoDoPasso(passo))
            }
        }

        corrigida?.let { folha ->
            Surface(color = Cores.papel, modifier = Modifier.fillMaxSize()) {
                Column(
                    Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(20.dp),
                    verticalArrangement = Arrangement.spacedBy(14.dp),
                ) {
                    ResumoDaNota(folha)
                    Button(onClick = {
                        corrigida = null
                        quadro = null
                        leitura.proxima()
                        pausada.set(false)
                    }, modifier = Modifier.fillMaxWidth()) { Text("Próxima folha") }
                    DetalhesDaFolha(folha)
                }
            }
        }
    }
}

private fun textoDoPasso(p: Passo?): String = when (p) {
    null, Passo.SemFolha -> "Enquadre a folha de respostas inteira, com os 4 quadrados pretos."
    is Passo.SemQr -> "Achei a folha. Aproxime um pouco para ler o QR Code."
    is Passo.JaLida -> "Folha já corrigida. Coloque a próxima."
    is Passo.ChaveErrada -> "A chave digitada não abre esta prova."
    is Passo.Lendo -> "Lendo… segure firme (${p.iguais}/${p.total})"
    is Passo.Pronta -> "Pronto!"
    is Passo.FaltaChave -> ""
}

@Composable
private fun Aviso(texto: String) {
    Surface(color = Cores.lousa.copy(alpha = 0.85f), shape = MaterialTheme.shapes.small, modifier = Modifier.fillMaxWidth()) {
        Text(texto, color = Cores.giz, modifier = Modifier.padding(14.dp))
    }
}

@Composable
private fun PedirChave(passo: Passo.FaltaChave, aoConfirmar: (ByteArray) -> Unit) {
    var senha by remember(passo.textoQr) { mutableStateOf("") }
    var erro by remember(passo.textoQr) { mutableStateOf<String?>(null) }
    var testando by remember(passo.textoQr) { mutableStateOf(false) }
    val escopo = rememberCoroutineScope()
    Surface(color = Cores.cartao, shape = MaterialTheme.shapes.small, modifier = Modifier.fillMaxWidth()) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Text("Folha de uma prova nova", style = MaterialTheme.typography.titleMedium)
            Text("Digite a chave da prova (está no PDF do professor). Só é pedida uma vez.", color = Cores.suave)
            OutlinedTextField(
                value = senha, onValueChange = { senha = it.uppercase(); erro = null },
                label = { Text("Chave da prova") }, singleLine = true, modifier = Modifier.fillMaxWidth(),
                textStyle = MaterialTheme.typography.bodyLarge.copy(fontFamily = Mono),
                isError = erro != null,
                supportingText = erro?.let { { Text(it) } },
            )
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                Button(enabled = senha.isNotBlank() && !testando, onClick = {
                    testando = true
                    escopo.launch {
                        val chave = withContext(Dispatchers.Default) {
                            val k = Qr.derivarChave(senha, passo.provaId)
                            try {
                                Qr.decodificar(passo.textoQr, k)
                                k
                            } catch (e: ChaveIncorreta) {
                                null
                            }
                        }
                        testando = false
                        if (chave == null) erro = "Chave incorreta para esta prova." else aoConfirmar(chave)
                    }
                }) { Text(if (testando) "Conferindo…" else "Usar chave") }
            }
        }
    }
}

/** Contorno da folha sobre a prévia (que usa FIT_CENTER: imagem inteira, centrada). */
@Composable
private fun Contorno(q: Quadro) {
    val cantos: List<Ponto> = when (val p = q.passo) {
        is Passo.SemQr -> p.marcadores
        is Passo.FaltaChave -> p.cantos
        is Passo.ChaveErrada -> p.cantos
        is Passo.Lendo -> p.cantos
        is Passo.JaLida -> p.cantos
        is Passo.Pronta -> p.folha.cantos
        else -> return
    }
    val cor = when (q.passo) {
        is Passo.Lendo, is Passo.Pronta -> Color(0xFF7BD389)
        is Passo.ChaveErrada -> Cores.terracota
        else -> Cores.giz
    }
    Canvas(Modifier.fillMaxSize()) {
        val s = minOf(size.width / q.largura, size.height / q.altura)
        val ox = (size.width - q.largura * s) / 2
        val oy = (size.height - q.altura * s) / 2
        val pts = cantos.map { Offset(ox + it.x.toFloat() * s, oy + it.y.toFloat() * s) }
        val caminho = Path().apply {
            moveTo(pts[0].x, pts[0].y)
            for (p in pts.drop(1)) lineTo(p.x, p.y)
            close()
        }
        drawPath(caminho, cor, style = Stroke(width = 4.dp.toPx()))
        for (p in pts) drawCircle(cor, 6.dp.toPx(), p)
    }
}
