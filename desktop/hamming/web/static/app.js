// Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
// Comportamentos comuns a todas as telas.
(function () {
  'use strict';

  // Tema: claro → escuro → automático (segue o Windows). Guardado neste navegador.
  const raiz = document.documentElement;
  const sistemaEscuro = matchMedia('(prefers-color-scheme: dark)');
  const NOMES = { claro: 'Tema claro', escuro: 'Tema escuro', auto: 'Tema automático (segue o Windows)' };
  function aplicarTema(t) {
    raiz.dataset.temaEscolhido = t;
    raiz.dataset.tema = t === 'escuro' || (t === 'auto' && sistemaEscuro.matches) ? 'escuro' : 'claro';
    const b = document.getElementById('botao-tema');
    if (b) { b.title = NOMES[t] + ' — clique para trocar'; b.setAttribute('aria-label', b.title); }
  }
  aplicarTema(localStorage.getItem('hamming-tema') || 'auto');
  sistemaEscuro.addEventListener('change', () => aplicarTema(raiz.dataset.temaEscolhido));
  document.getElementById('botao-tema')?.addEventListener('click', () => {
    const proximo = { claro: 'escuro', escuro: 'auto', auto: 'claro' }[raiz.dataset.temaEscolhido] || 'claro';
    localStorage.setItem('hamming-tema', proximo);
    aplicarTema(proximo);
  });
  // a mesma escolha vale nas outras abas abertas
  window.addEventListener('storage', (e) => { if (e.key === 'hamming-tema') aplicarTema(e.newValue || 'auto'); });

  // Fechar avisos.
  document.addEventListener('click', (e) => {
    const botao = e.target.closest('.aviso-fechar');
    if (!botao) return;
    const versao = botao.closest('.aviso-versao');
    // "versão nova": fechado, só volta a aparecer quando o Hamming for aberto de novo
    if (versao) sessionStorage.setItem('hamming-versao-fechada', versao.dataset.versao);
    botao.closest('.aviso').remove();
  });

  // Aviso de versão nova: mostrado se não foi fechado nesta sessão.
  const avisoVersao = document.querySelector('.aviso-versao');
  if (avisoVersao && sessionStorage.getItem('hamming-versao-fechada') !== avisoVersao.dataset.versao) avisoVersao.hidden = false;

  // Confirmação antes de ações destrutivas: <form data-confirmar="Texto" data-titulo="..." data-botao="...">
  const dialogo = document.getElementById('confirmar');
  document.addEventListener('submit', (e) => {
    const form = e.target;
    if (!form.dataset.confirmar || form.dataset.confirmado === '1') return;
    e.preventDefault();
    if (!dialogo || typeof dialogo.showModal !== 'function') {
      if (window.confirm(form.dataset.confirmar)) { form.dataset.confirmado = '1'; form.submit(); }
      return;
    }
    document.getElementById('confirmar-titulo').textContent = form.dataset.titulo || 'Tem certeza?';
    document.getElementById('confirmar-texto').textContent = form.dataset.confirmar;
    document.getElementById('confirmar-sim').textContent = form.dataset.botao || 'Excluir';
    dialogo.returnValue = '';
    dialogo.onclose = () => {
      if (dialogo.returnValue === 'sim') { form.dataset.confirmado = '1'; form.submit(); }
    };
    dialogo.showModal();
    document.getElementById('confirmar-sim').focus();
  });

  // Campo de etiquetas: fichas coloridas. Enter, vírgula ou Tab põem a etiqueta escrita;
  // o × (ou Backspace com a caixa vazia) tira; clicar numa já usada põe. Cada etiqueta nova
  // ganha uma cor sorteada, que vai junto ao salvar (campo "tags_cores").
  const separar = (v) => v.split(',').map((t) => t.replace(/\s+/g, ' ').trim()).filter(Boolean);
  const chave = (t) => t.normalize('NFKD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/\s+/g, ' ').trim();
  const MARCADOR = '<svg class="marcador" width="12" height="12" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 3h12a2 2 0 012 2v16.5L12 15.6 4 21.5V5a2 2 0 012-2z" fill="currentColor" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/></svg>';

  document.querySelectorAll('[data-campo-etiquetas]').forEach((campo) => {
    const valor = campo.querySelector('input[name=tags]');
    const coresNovas = campo.querySelector('input[name=tags_cores]');
    const texto = campo.querySelector('input[type=text]');
    const fichas = campo.querySelector('.fichas');
    const paleta = campo.dataset.paleta.split(',');
    const cores = new Map();
    campo.querySelectorAll('[data-etiqueta]').forEach((b) => cores.set(chave(b.dataset.etiqueta), b.dataset.cor));
    fichas.querySelectorAll('.etiqueta').forEach((f) => cores.set(chave(f.textContent), f.style.getPropertyValue('--cor')));
    const sorteadas = {};

    function corDe(nome) {
      const k = chave(nome);
      if (!cores.has(k)) {
        const usadas = new Set(cores.values());
        const livres = paleta.filter((c) => !usadas.has(c));
        const opcoes = livres.length ? livres : paleta;
        const c = opcoes[Math.floor(Math.random() * opcoes.length)];
        cores.set(k, c); sorteadas[nome] = c;
      }
      return cores.get(k);
    }
    function desenhar() {
      const lista = separar(valor.value);
      fichas.textContent = '';
      lista.forEach((nome) => {
        const f = document.createElement('span');
        f.className = 'etiqueta etiqueta-cor';
        f.style.setProperty('--cor', corDe(nome));
        f.innerHTML = MARCADOR;
        f.append(nome);
        const x = document.createElement('button');
        x.type = 'button'; x.className = 'tirar-etiqueta'; x.textContent = '×';
        x.setAttribute('aria-label', 'Tirar a etiqueta ' + nome);
        x.addEventListener('click', () => { mudar(lista.filter((t) => t !== nome)); texto.focus(); });
        f.appendChild(x);
        fichas.appendChild(f);
      });
      const atuais = new Set(lista.map(chave));
      campo.querySelectorAll('[data-etiqueta]').forEach((b) => b.classList.toggle('oculto', atuais.has(chave(b.dataset.etiqueta))));
      const restantes = campo.querySelectorAll('[data-etiqueta]:not(.oculto)').length;
      campo.querySelector('.sugestoes-etiquetas')?.classList.toggle('oculto', !restantes);
      coresNovas.value = JSON.stringify(sorteadas);
    }
    function mudar(lista) {
      const vistas = new Set();
      valor.value = lista.filter((t) => { const k = chave(t); if (vistas.has(k)) return false; vistas.add(k); return true; }).join(', ');
      desenhar();
      valor.dispatchEvent(new Event('change', { bubbles: true }));
    }
    function por(nomes) {
      const novos = separar(nomes);
      if (!novos.length) return;
      // se já existe com outra grafia (acentos, maiúsculas), usa a existente
      const existentes = new Map([...campo.querySelectorAll('[data-etiqueta]')].map((b) => [chave(b.dataset.etiqueta), b.dataset.etiqueta]));
      mudar([...separar(valor.value), ...novos.map((t) => existentes.get(chave(t)) || t)]);
    }
    texto.addEventListener('keydown', (e) => {
      if ((e.key === 'Enter' || e.key === ',' || (e.key === 'Tab' && texto.value.trim())) && !e.isComposing) {
        if (!texto.value.trim()) { if (e.key === 'Enter') e.preventDefault(); return; }
        e.preventDefault();
        por(texto.value); texto.value = '';
      } else if (e.key === 'Backspace' && !texto.value) {
        const lista = separar(valor.value);
        if (lista.length) { e.preventDefault(); mudar(lista.slice(0, -1)); }
      }
    });
    // escolher da lista do navegador (datalist) ou colar "a, b, c"
    texto.addEventListener('input', (e) => {
      const v = texto.value;
      if (v.includes(',') || (e.inputType === 'insertReplacementText' || e.inputType === undefined) && v.trim()) {
        const opcoes = [...campo.querySelectorAll('datalist option')].map((o) => o.value);
        if (v.includes(',') || opcoes.includes(v)) { por(v); texto.value = ''; }
      }
    });
    // ao sair da caixa (ou enviar), o que ficou escrito também vira etiqueta
    texto.addEventListener('blur', () => { if (texto.value.trim()) { por(texto.value); texto.value = ''; } });
    texto.form?.addEventListener('submit', () => { if (texto.value.trim()) { por(texto.value); texto.value = ''; } }, true);
    campo.querySelector('.caixa-etiquetas').addEventListener('click', (e) => { if (e.target === e.currentTarget || e.target === fichas) texto.focus(); });
    campo.addEventListener('click', (e) => {
      const b = e.target.closest('[data-etiqueta]');
      if (b) { por(b.dataset.etiqueta); texto.focus(); }
    });
    desenhar();
  });
})();
