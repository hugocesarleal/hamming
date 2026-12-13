// Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
package br.com.hugoleal.hamming.nucleo

/**
 * Leitor de JSON mínimo, sem dependências, para o conteúdo do QR e os vetores de teste.
 *
 * Devolve `Map<String, Any?>`, `List<Any?>`, `String`, `Long` (inteiros), `Double`,
 * `Boolean` ou `null`.
 */
object Json {
    class Erro(mensagem: String) : IllegalArgumentException(mensagem)

    fun ler(texto: String): Any? {
        val leitor = Leitor(texto)
        leitor.espacos()
        val valor = leitor.valor()
        leitor.espacos()
        if (!leitor.fim()) throw Erro("conteúdo depois do fim do JSON (posição ${leitor.i})")
        return valor
    }

    private class Leitor(val s: String) {
        var i = 0

        fun fim() = i >= s.length

        fun espacos() {
            while (i < s.length && s[i] in " \t\r\n") i++
        }

        private fun esperar(c: Char) {
            if (i >= s.length || s[i] != c) throw Erro("esperava '$c' na posição $i")
            i++
        }

        fun valor(): Any? {
            if (fim()) throw Erro("JSON incompleto")
            return when (val c = s[i]) {
                '{' -> objeto()
                '[' -> lista()
                '"' -> texto()
                't' -> palavra("true", true)
                'f' -> palavra("false", false)
                'n' -> palavra("null", null)
                else -> if (c == '-' || c.isDigit()) numero() else throw Erro("caractere inesperado '$c' na posição $i")
            }
        }

        private fun palavra(p: String, v: Any?): Any? {
            if (!s.startsWith(p, i)) throw Erro("valor inválido na posição $i")
            i += p.length
            return v
        }

        private fun objeto(): Map<String, Any?> {
            esperar('{')
            val m = LinkedHashMap<String, Any?>()
            espacos()
            if (!fim() && s[i] == '}') { i++; return m }
            while (true) {
                espacos()
                val chave = texto()
                espacos()
                esperar(':')
                espacos()
                m[chave] = valor()
                espacos()
                if (fim()) throw Erro("objeto sem fim")
                if (s[i] == ',') { i++; continue }
                esperar('}')
                return m
            }
        }

        private fun lista(): List<Any?> {
            esperar('[')
            val l = ArrayList<Any?>()
            espacos()
            if (!fim() && s[i] == ']') { i++; return l }
            while (true) {
                espacos()
                l.add(valor())
                espacos()
                if (fim()) throw Erro("lista sem fim")
                if (s[i] == ',') { i++; continue }
                esperar(']')
                return l
            }
        }

        private fun texto(): String {
            esperar('"')
            val b = StringBuilder()
            while (true) {
                if (fim()) throw Erro("texto sem fim")
                val c = s[i++]
                when {
                    c == '"' -> return b.toString()
                    c == '\\' -> {
                        if (fim()) throw Erro("escape incompleto")
                        when (val e = s[i++]) {
                            '"' -> b.append('"')
                            '\\' -> b.append('\\')
                            '/' -> b.append('/')
                            'b' -> b.append('\b')
                            'f' -> b.append('\u000C')
                            'n' -> b.append('\n')
                            'r' -> b.append('\r')
                            't' -> b.append('\t')
                            'u' -> {
                                if (i + 4 > s.length) throw Erro("escape \\u incompleto")
                                b.append(s.substring(i, i + 4).toIntOrNull(16)?.toChar() ?: throw Erro("escape \\u inválido"))
                                i += 4
                            }
                            else -> throw Erro("escape inválido '\\$e'")
                        }
                    }
                    c < ' ' -> throw Erro("caractere de controle dentro de texto")
                    else -> b.append(c)
                }
            }
        }

        private fun numero(): Any {
            val inicio = i
            if (s[i] == '-') i++
            while (i < s.length && s[i].isDigit()) i++
            var inteiro = true
            if (i < s.length && s[i] == '.') { inteiro = false; i++; while (i < s.length && s[i].isDigit()) i++ }
            if (i < s.length && (s[i] == 'e' || s[i] == 'E')) {
                inteiro = false
                i++
                if (i < s.length && (s[i] == '+' || s[i] == '-')) i++
                while (i < s.length && s[i].isDigit()) i++
            }
            val t = s.substring(inicio, i)
            return (if (inteiro) t.toLongOrNull() else null) ?: t.toDoubleOrNull() ?: throw Erro("número inválido '$t'")
        }
    }
}
