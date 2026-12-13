// Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
package br.com.hugoleal.hamming

import android.content.Context
import android.content.SharedPreferences
import android.util.Base64
import java.util.concurrent.ConcurrentHashMap

/**
 * Chaves já digitadas, por prova. A derivação PBKDF2 leva ~1 s, então a chave derivada (não
 * o código digitado) fica guardada no armazenamento privado do app: a próxima folha da mesma
 * prova, mesmo depois de fechar o app, não pede o código de novo.
 */
object Chaves {
    private val porProva = ConcurrentHashMap<String, ByteArray>()
    private var preferencias: SharedPreferences? = null

    fun iniciar(contexto: Context) {
        if (preferencias != null) return
        val p = contexto.applicationContext.getSharedPreferences("chaves", Context.MODE_PRIVATE)
        for ((id, valor) in p.all) {
            (valor as? String)?.let { porProva[id] = Base64.decode(it, Base64.NO_WRAP) }
        }
        preferencias = p
    }

    fun id(provaId: ByteArray) = provaId.joinToString("") { "%02x".format(it) }

    fun da(provaId: ByteArray): ByteArray? = porProva[id(provaId)]

    fun guardar(provaId: ByteArray, chave: ByteArray) {
        porProva[id(provaId)] = chave
        preferencias?.edit()?.putString(id(provaId), Base64.encodeToString(chave, Base64.NO_WRAP))?.apply()
    }

    /** Todas as chaves guardadas (prova em hexadecimal → chave em Base64), para exportar. */
    fun todas(): Map<String, String> = porProva.mapValues { Base64.encodeToString(it.value, Base64.NO_WRAP) }

    /** Acrescenta as chaves que ainda não estão neste celular. */
    fun importar(chaves: Map<String, String>) {
        val edicao = preferencias?.edit()
        for ((id, b64) in chaves) {
            if (porProva.containsKey(id)) continue
            val chave = runCatching { Base64.decode(b64, Base64.NO_WRAP) }.getOrNull() ?: continue
            porProva[id] = chave
            edicao?.putString(id, b64)
        }
        edicao?.apply()
    }
}
