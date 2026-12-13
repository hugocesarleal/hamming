// Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
package br.com.hugoleal.hamming

import android.content.Context
import android.content.Intent
import androidx.core.content.FileProvider
import java.io.File
import java.text.Collator
import java.text.Normalizer
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

private val BR = Locale("pt", "BR")

/** Ordem alfabética do português (acentos e maiúsculas não atrapalham); sem nome vai para o fim. */
fun emOrdemDeNome(lista: List<Registro>): List<Registro> {
    val colacao = Collator.getInstance(BR).apply { strength = Collator.PRIMARY }
    return lista.sortedWith(compareBy<Registro> { it.nome == null }.thenComparator { a, b ->
        colacao.compare(a.nome ?: "", b.nome ?: "")
    }.thenBy { it.dados.versao })
}

/** Chave para achar o mesmo aluno corrigido mais de uma vez (sem acentos nem maiúsculas). */
fun chaveDoNome(nome: String): String =
    Normalizer.normalize(nome, Normalizer.Form.NFD).replace(Regex("\\p{M}"), "").lowercase(BR).trim().replace(Regex("\\s+"), " ")

/** Nomes que aparecem em mais de uma correção da mesma prova. */
fun nomesRepetidos(lista: List<Registro>): Set<String> =
    lista.mapNotNull { it.nome?.let(::chaveDoNome) }.groupingBy { it }.eachCount().filterValues { it > 1 }.keys

/**
 * Planilha das notas de uma prova (CSV com ";" e vírgula decimal, como o Excel e o
 * Google Planilhas em português abrem direto).
 */
fun planilhaDeNotas(lista: List<Registro>): String {
    val dataHora = SimpleDateFormat("dd/MM/yyyy HH:mm", BR)
    fun campo(v: String) = if (v.any { it == ';' || it == '"' || it == '\n' }) "\"" + v.replace("\"", "\"\"") + "\"" else v
    fun num(v: Double) = "%.2f".format(BR, v)
    val linhas = mutableListOf(
        listOf("Aluno", "Turma", "Versão", "Nota", "Nota máxima", "Linhas certas", "Linhas", "Abertas sem nota", "Corrigida à mão", "Corrigida em"),
    )
    for (r in emOrdemDeNome(lista)) {
        val res = r.resultado
        linhas += listOf(
            r.nome ?: "(sem nome)", r.dados.turma ?: "", r.dados.versao.toString(), num(res.nota), num(r.dados.notaMaxima),
            res.acertos.toString(), r.dados.questoes.toString(), if (res.abertasPendentes) "sim" else "não",
            if (Historico.ajustes[r.id].isNullOrEmpty()) "não" else "sim", dataHora.format(Date(r.quando)),
        )
    }
    return linhas.joinToString("\r\n") { l -> l.joinToString(";") { campo(it) } } + "\r\n"
}

/** Grava a planilha e abre o "Compartilhar" do Android (e-mail, Drive, WhatsApp…). */
fun compartilharNotas(contexto: Context, nomeProva: String, lista: List<Registro>) {
    val pasta = File(contexto.cacheDir, "planilhas").apply { mkdirs() }
    val base = Normalizer.normalize(nomeProva, Normalizer.Form.NFD).replace(Regex("\\p{M}"), "")
        .replace(Regex("[^A-Za-z0-9]+"), "-").trim('-').take(60).ifEmpty { "prova" }
    val arquivo = File(pasta, "notas-$base.csv")
    // BOM: o Excel só reconhece os acentos com ele
    arquivo.writeBytes(byteArrayOf(0xEF.toByte(), 0xBB.toByte(), 0xBF.toByte()) + planilhaDeNotas(lista).toByteArray(Charsets.UTF_8))
    val uri = FileProvider.getUriForFile(contexto, "${contexto.packageName}.arquivos", arquivo)
    val envio = Intent(Intent.ACTION_SEND).apply {
        type = "text/csv"
        putExtra(Intent.EXTRA_STREAM, uri)
        putExtra(Intent.EXTRA_SUBJECT, "Notas — $nomeProva")
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    }
    contexto.startActivity(Intent.createChooser(envio, "Enviar planilha de notas"))
}
