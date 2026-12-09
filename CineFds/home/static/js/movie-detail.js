/* CineFDS · Calculadora de ingressos (Inteira, Meia-entrada e Clube CineFDS) */
(function () {
  'use strict';

  const configEl = document.getElementById('detail-config');
  if (!configEl) return;

  const config = JSON.parse(configEl.textContent || '{}');
  let unitPrice = Number(config.unitPrice) || 0;
  const sessionPrices = config.sessionPrices || {};

  const inteiraInput = document.getElementById('inteira_qty');
  const meiaInput = document.getElementById('meia_qty');
  const clubeInput = document.getElementById('clube_qty');
  if (!inteiraInput || !meiaInput) return;

  const displayInteira = document.getElementById('display_inteira_qty');
  const displayMeia = document.getElementById('display_meia_qty');
  const displayClube = document.getElementById('display_clube_qty');
  const displayUnitInteira = document.getElementById('display_unit_inteira');
  const displayUnitMeia = document.getElementById('display_unit_meia');
  const displayUnitClube = document.getElementById('display_unit_clube');
  const subtotalEl = document.getElementById('detail-subtotal');
  const countEl = document.getElementById('detail-ticket-count');
  const submitBtn = document.getElementById('detail-submit-btn');

  const brl = new Intl.NumberFormat('pt-BR', {
    style: 'currency',
    currency: 'BRL',
  });

  function getTotals() {
    const i = parseInt(inteiraInput.value, 10) || 0;
    const m = parseInt(meiaInput.value, 10) || 0;
    const c = clubeInput ? parseInt(clubeInput.value, 10) || 0 : 0;
    return { i, m, c, totalQty: i + m + c };
  }

  function refresh() {
    const { i, m, c, totalQty } = getTotals();
    const total = i * unitPrice + m * (unitPrice * 0.5) + c * (unitPrice * 0.8);

    if (displayInteira) displayInteira.textContent = String(i);
    if (displayMeia) displayMeia.textContent = String(m);
    if (displayClube) displayClube.textContent = String(c);
    if (displayUnitInteira) displayUnitInteira.textContent = brl.format(unitPrice);
    if (displayUnitMeia) displayUnitMeia.textContent = brl.format(unitPrice * 0.5);
    if (displayUnitClube) displayUnitClube.textContent = brl.format(unitPrice * 0.8);
    if (subtotalEl) subtotalEl.textContent = brl.format(total);
    if (countEl) {
      countEl.textContent =
        totalQty === 1 ? '1 ingresso selecionado' : `${totalQty} ingressos selecionados`;
    }
    if (submitBtn) submitBtn.disabled = totalQty === 0;
  }

  document.querySelectorAll('.qty-btn[data-target]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      const input = document.getElementById(btn.dataset.target);
      if (!input) return;
      const delta = parseInt(btn.dataset.delta, 10) || 0;
      const cur = parseInt(input.value, 10) || 0;
      const { totalQty } = getTotals();
      if (delta > 0 && totalQty >= 10) return;
      const next = Math.max(0, Math.min(10, cur + delta));
      input.value = String(next);
      refresh();
    });
  });

  document.querySelectorAll('input[name="session_uid"]').forEach(function (radio) {
    radio.addEventListener('change', function () {
      if (radio.checked && sessionPrices[radio.value] !== undefined) {
        unitPrice = Number(sessionPrices[radio.value]);
        refresh();
      }
    });
  });

  refresh();
})();
