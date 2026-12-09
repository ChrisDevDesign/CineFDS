/* CineFDS · Contagem regressiva acessível para HTTP 429 no login */
(function () {
  'use strict';

  const configEl = document.getElementById('rate-limit-config');
  const alertEl = document.getElementById('login-rate-limit-alert');
  const secondsEl = document.getElementById('login-retry-seconds');
  const submitBtn = document.querySelector('[data-testid="btn-login-submit"]');
  const statusEl = document.getElementById('login-retry-status');

  if (!configEl || !secondsEl) return;

  const config = JSON.parse(configEl.textContent || '{}');
  let remaining = parseInt(config.retryAfter, 10) || 0;
  if (remaining <= 0) return;

  if (alertEl) alertEl.focus();
  const originalLabel = submitBtn ? submitBtn.textContent : 'Entrar';

  function update() {
    secondsEl.textContent = `${remaining}s`;
    if (submitBtn) {
      if (remaining > 0) {
        submitBtn.disabled = true;
        submitBtn.textContent = `Aguarde ${remaining}s…`;
      } else {
        submitBtn.disabled = false;
        submitBtn.textContent = originalLabel;
      }
    }
  }

  update();
  const timer = window.setInterval(function () {
    remaining -= 1;
    if (remaining <= 0) {
      remaining = 0;
      window.clearInterval(timer);
      update();
      if (statusEl) {
        statusEl.textContent =
          'Tempo de espera concluído. Você já pode tentar entrar novamente.';
      }
      return;
    }
    update();
  }, 1000);
})();
