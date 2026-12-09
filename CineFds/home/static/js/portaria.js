/* CineFDS · Portaria (foco acessível pós-validação e botão de próximo ingresso) */
(function () {
  'use strict';

  document.addEventListener('DOMContentLoaded', function () {
    const resultCard = document.getElementById('portaria-result-card');
    if (resultCard) {
      resultCard.focus();
    }

    const nextBtn = document.getElementById('btn-validate-next');
    const tokenInput = document.getElementById('portaria-token');
    if (nextBtn && tokenInput) {
      nextBtn.addEventListener('click', function () {
        tokenInput.value = '';
        tokenInput.focus();
      });
    }
  });
})();
