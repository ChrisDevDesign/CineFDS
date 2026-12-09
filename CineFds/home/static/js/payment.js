/* CineFDS · Formulário de pagamento (toggle de método + proteção anti-duplo clique + TTL) */
(function () {
  'use strict';

  const radios = document.querySelectorAll('input[name="payment_method"]');
  const cpfGroup = document.getElementById('cpf-group');
  const cartaoGroup = document.getElementById('cartao-group');
  const pixHint = document.getElementById('pix-hint');
  const form = document.getElementById('payment-form');
  const submitBtn = document.getElementById('btn_pagar');

  function syncFields() {
    const checked = document.querySelector('input[name="payment_method"]:checked');
    const method = checked ? checked.value : 'pix';

    if (cpfGroup) cpfGroup.hidden = !(method === 'boleto' || method === 'cartao');
    if (cartaoGroup) cartaoGroup.hidden = method !== 'cartao';
    if (pixHint) pixHint.hidden = method !== 'pix';
  }

  radios.forEach(function (r) {
    r.addEventListener('change', syncFields);
  });
  syncFields();

  if (form && submitBtn) {
    form.addEventListener('submit', function () {
      if (submitBtn.disabled) return;
      submitBtn.disabled = true;
      submitBtn.setAttribute('aria-busy', 'true');
      submitBtn.textContent = 'Processando…';
    });
  }

  const configEl = document.getElementById('payment-config');
  if (configEl && typeof window.CineFDSTTL === 'function') {
    const config = JSON.parse(configEl.textContent || '{}');
    window.CineFDSTTL({
      serverTime: config.serverTime,
      holdExpiresAt: config.holdExpiresAt,
      holdsApiUrl: config.holdsApiUrl,
      seats: config.selectedSeats || [],
      onExpire: function () {
        if (submitBtn) submitBtn.disabled = true;
      },
      onRenew: function () {
        if (submitBtn) submitBtn.disabled = false;
      },
    });
  }
})();
