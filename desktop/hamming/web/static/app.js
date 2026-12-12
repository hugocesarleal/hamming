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
})();
