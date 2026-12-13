// Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
// Comportamentos comuns a todas as telas.
(function () {
  'use strict';

  // Fechar avisos.
  document.addEventListener('click', (e) => {
    const botao = e.target.closest('.aviso-fechar');
    if (botao) botao.closest('.aviso').remove();
  });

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

  // Campo de etiquetas: clicar numa etiqueta já usada põe ou tira do campo.
  const separar = (v) => v.split(',').map((t) => t.trim()).filter(Boolean);
  const chave = (t) => t.normalize('NFKD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/\s+/g, ' ');
  function marcarEtiquetas(caixa) {
    const campo = document.getElementById(caixa.dataset.campo);
    const atuais = new Set(separar(campo.value).map(chave));
    caixa.querySelectorAll('[data-etiqueta]').forEach((b) => b.setAttribute('aria-pressed', atuais.has(chave(b.dataset.etiqueta))));
  }
  document.querySelectorAll('.sugestoes-etiquetas').forEach((caixa) => {
    const campo = document.getElementById(caixa.dataset.campo);
    campo.addEventListener('input', () => marcarEtiquetas(caixa));
    caixa.addEventListener('click', (e) => {
      const botao = e.target.closest('[data-etiqueta]');
      if (!botao) return;
      const lista = separar(campo.value);
      const alvo = chave(botao.dataset.etiqueta);
      const sem = lista.filter((t) => chave(t) !== alvo);
      campo.value = (sem.length < lista.length ? sem : [...lista, botao.dataset.etiqueta]).join(', ');
      campo.dispatchEvent(new Event('change', { bubbles: true }));
      marcarEtiquetas(caixa);
    });
    marcarEtiquetas(caixa);
  });
})();
