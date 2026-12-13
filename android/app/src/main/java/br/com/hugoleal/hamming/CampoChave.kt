// Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
package br.com.hugoleal.hamming

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import br.com.hugoleal.hamming.nucleo.Qr

/** Só os caracteres que podem estar no código da prova, em maiúsculas. */
fun limparCodigo(texto: String): String =
    texto.uppercase().filter { it in Qr.ALFABETO_CHAVE }.take(Qr.TAMANHO_CHAVE)

/**
 * Código da prova em 12 caixinhas (3 grupos de 4), como um código de verificação: o teclado
 * já abre em maiúsculas, caracteres que não existem no código (0, O, 1, I, L, símbolos) são
 * ignorados e colar `K7QM-2XPA-9TRD` funciona. Quando as 12 estão cheias, chama [aoCompletar].
 */
@Composable
fun CampoChave(
    codigo: String,
    aoMudar: (String) -> Unit,
    modifier: Modifier = Modifier,
    erro: Boolean = false,
    habilitado: Boolean = true,
    focar: Boolean = true,
    aoCompletar: (String) -> Unit = {},
) {
    val foco = remember { FocusRequester() }
    LaunchedEffect(Unit) { if (focar) foco.requestFocus() }
    BasicTextField(
        value = codigo,
        onValueChange = { novo ->
            val limpo = limparCodigo(novo)
            if (limpo != codigo) {
                aoMudar(limpo)
                if (limpo.length == Qr.TAMANHO_CHAVE) aoCompletar(limpo)
            }
        },
        enabled = habilitado,
        singleLine = true,
        keyboardOptions = KeyboardOptions(
            capitalization = KeyboardCapitalization.Characters,
            autoCorrectEnabled = false,
            // "Senha" desliga sugestões e composição de palavras do teclado, que engolem letras
            // num código; o texto continua visível (sem máscara).
            keyboardType = KeyboardType.Password,
            imeAction = ImeAction.Done,
        ),
        keyboardActions = KeyboardActions(onDone = { if (codigo.length == Qr.TAMANHO_CHAVE) aoCompletar(codigo) }),
        modifier = modifier.focusRequester(foco),
        decorationBox = { _ ->
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(3.dp), verticalAlignment = Alignment.CenterVertically) {
                for (i in 0 until Qr.TAMANHO_CHAVE) {
                    if (i > 0 && i % 4 == 0) {
                        Text("–", color = Cores.suave, fontSize = 18.sp, modifier = Modifier.padding(horizontal = 1.dp))
                    }
                    val atual = i == codigo.length && habilitado
                    val cor = when {
                        erro -> Cores.terracota
                        atual -> Cores.verde
                        i < codigo.length -> Cores.linhaForte
                        else -> Cores.linha
                    }
                    Surface(
                        color = if (i < codigo.length) Cores.cartao else Cores.papel,
                        shape = MaterialTheme.shapes.small,
                        border = BorderStroke(if (atual) 2.dp else 1.dp, cor),
                        modifier = Modifier.weight(1f).aspectRatio(0.78f),
                    ) {
                        Box(contentAlignment = Alignment.Center) {
                            Text(
                                codigo.getOrNull(i)?.toString() ?: "",
                                fontFamily = Mono, fontWeight = FontWeight.SemiBold, fontSize = 19.sp,
                                color = if (erro) Cores.terracota else Cores.tinta,
                            )
                        }
                    }
                }
            }
        },
    )
}
