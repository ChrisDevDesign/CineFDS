/* CineFDS · Mapa de assentos ao vivo (polling in-place preservando foco + TTL) */
(function () {
  'use strict';

  const configEl = document.getElementById('seat-map-config');
  if (!configEl) return;

  const config = JSON.parse(configEl.textContent || '{}');
  const maxSeats = parseInt(config.maxSeats, 10) || 1;
  const ticketsSubtotal = Number(config.ticketsSubtotal) || 0;
  const seatsApiUrl = config.seatsApiUrl || '';
  const holdsApiUrl = config.holdsApiUrl || '';
  const pollIntervalMs = Number(config.pollIntervalMs) || 6000;

  const selectedInput = document.getElementById('selected-seats-input');
  const chosenListEl = document.getElementById('chosen-seats-list');
  const counterEl = document.getElementById('seat-counter');
  const hintEl = document.getElementById('seat-status-hint');
  const foodSubEl = document.getElementById('food-subtotal-display');
  const grandTotalEl = document.getElementById('grand-total-display');
  const submitBtn = document.getElementById('btn-go-payment');
  const syncWarningEl = document.getElementById('seat-sync-warning');
  const syncRetryBtn = document.getElementById('btn-sync-retry');
  const mapHeading = document.getElementById('seat-map-heading');
  const seatLivePolite = document.getElementById('seat-live-polite');
  const seatLiveAlert = document.getElementById('seat-live-alert');

  const brl = new Intl.NumberFormat('pt-BR', {
    style: 'currency',
    currency: 'BRL',
  });

  function getCsrfToken() {
    const input = document.querySelector('input[name="csrfmiddlewaretoken"]');
    return input ? input.value : '';
  }

  function announcePolite(msg) {
    if (!seatLivePolite) return;
    seatLivePolite.textContent = '';
    window.setTimeout(function () {
      seatLivePolite.textContent = msg;
    }, 30);
  }

  function announceAlert(msg) {
    if (!seatLiveAlert) return;
    seatLiveAlert.textContent = '';
    window.setTimeout(function () {
      seatLiveAlert.textContent = msg;
    }, 30);
  }

  const seatButtons = new Map();
  const seatOrder = [];
  document.querySelectorAll('.seat-btn[data-seat-code]').forEach(function (btn) {
    const code = btn.dataset.seatCode;
    seatButtons.set(code, btn);
    seatOrder.push(code);
  });

  let selectedSeats = selectedInput.value
    ? selectedInput.value
        .split(',')
        .map(function (s) {
          return s.trim();
        })
        .filter(Boolean)
    : [];

  let ttlController = null;
  if (typeof window.CineFDSTTL === 'function' && config.holdsApiUrl) {
    ttlController = window.CineFDSTTL({
      serverTime: config.serverTime,
      holdExpiresAt: config.holdExpiresAt,
      holdsApiUrl: holdsApiUrl,
      getSeats: function () {
        return selectedSeats.slice();
      },
      onExpire: function () {
        selectedSeats.forEach(function (code) {
          const btn = seatButtons.get(code);
          if (btn && btn.dataset.seatState === 'selected') {
            applySeatState(btn, 'available');
          }
        });
        selectedSeats = [];
        updateSummary();
        pollSeats();
      },
    });
  }

  function labelForState(code, state) {
    if (state === 'occupied') return `Poltrona ${code} — ocupada`;
    if (state === 'locked') return `Poltrona ${code} — em reserva por outro cliente`;
    if (state === 'selected') return `Poltrona ${code} — selecionada`;
    return `Poltrona ${code} — disponível`;
  }

  function applySeatState(btn, state) {
    const code = btn.dataset.seatCode;
    btn.dataset.seatState = state;
    btn.classList.remove('is-selected', 'is-occupied', 'is-locked');

    if (state === 'selected') {
      btn.classList.add('is-selected');
      btn.disabled = false;
      btn.setAttribute('aria-pressed', 'true');
    } else if (state === 'occupied') {
      btn.classList.add('is-occupied');
      btn.disabled = true;
      btn.setAttribute('aria-pressed', 'false');
    } else if (state === 'locked') {
      btn.classList.add('is-locked');
      btn.disabled = true;
      btn.setAttribute('aria-pressed', 'false');
    } else {
      btn.disabled = false;
      btn.setAttribute('aria-pressed', 'false');
    }
    btn.setAttribute('aria-label', labelForState(code, state));
  }

  function findNearestAvailableSeat(lostCode) {
    const lostBtn = seatButtons.get(lostCode);
    const lostRow = lostBtn ? lostBtn.dataset.seatRow : '';
    const lostCol = lostBtn ? parseInt(lostBtn.dataset.seatCol, 10) : 0;

    // 1) Procura na mesma fileira (col+1, col-1, col+2, col-2...)
    for (let offset = 1; offset <= 24; offset++) {
      const right = seatButtons.get(`${lostRow}${lostCol + offset}`);
      if (right && right.dataset.seatState === 'available' && !right.disabled) {
        return right;
      }
      const left = seatButtons.get(`${lostRow}${lostCol - offset}`);
      if (left && left.dataset.seatState === 'available' && !left.disabled) {
        return left;
      }
    }

    // 2) Qualquer poltrona disponível próxima na sala
    for (let i = 0; i < seatOrder.length; i++) {
      const candidate = seatButtons.get(seatOrder[i]);
      if (candidate && candidate.dataset.seatState === 'available' && !candidate.disabled) {
        return candidate;
      }
    }
    return mapHeading;
  }

  function updateSummary() {
    selectedInput.value = selectedSeats.join(',');
    counterEl.textContent = `${selectedSeats.length}/${maxSeats}`;

    chosenListEl.innerHTML = '';
    selectedSeats.forEach(function (code) {
      const chip = document.createElement('span');
      chip.className = 'seat-chip';
      chip.textContent = code;
      chosenListEl.appendChild(chip);
    });

    const remaining = maxSeats - selectedSeats.length;
    if (remaining > 0) {
      hintEl.textContent =
        remaining === 1
          ? 'Selecione mais 1 poltrona no mapa.'
          : `Selecione mais ${remaining} poltronas no mapa.`;
      submitBtn.disabled = true;
    } else {
      hintEl.textContent = 'Todos os assentos selecionados.';
      submitBtn.disabled = false;
    }

    let foodTotal = 0;
    document.querySelectorAll('.snack-qty-input').forEach(function (input) {
      const qty = parseInt(input.value, 10) || 0;
      const price = parseFloat(input.dataset.price) || 0;
      foodTotal += qty * price;
    });

    foodSubEl.textContent = brl.format(foodTotal);
    grandTotalEl.textContent = brl.format(ticketsSubtotal + foodTotal);
  }

  let holdSeq = 0;
  let holdController = null;

  function syncHoldWithServer() {
    if (!holdsApiUrl) return;
    holdSeq += 1;
    const seq = holdSeq;
    if (holdController && typeof holdController.abort === 'function') {
      holdController.abort();
    }
    holdController = typeof window.AbortController === 'function' ? new window.AbortController() : null;
    const signal = holdController ? holdController.signal : undefined;

    if (selectedSeats.length === 0) {
      window
        .fetch(holdsApiUrl, {
          method: 'DELETE',
          credentials: 'same-origin',
          headers: { 'X-CSRFToken': getCsrfToken() },
          signal: signal,
        })
        .then(function () {
          if (seq !== holdSeq) return;
          if (ttlController) ttlController.setExpiry(null);
        })
        .catch(function () {});
      return;
    }

    window
      .fetch(holdsApiUrl, {
        method: 'POST',
        credentials: 'same-origin',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': getCsrfToken(),
        },
        body: JSON.stringify({ seats: selectedSeats, replace_existing: true }),
        signal: signal,
      })
      .then(function (resp) {
        return resp.json().then(function (data) {
          return { ok: resp.ok, status: resp.status, data: data };
        });
      })
      .then(function (res) {
        if (seq !== holdSeq) return;
        if (res.ok && res.data && res.data.expires_at) {
          if (ttlController) {
            const firstTime = !config.holdExpiresAt;
            config.holdExpiresAt = res.data.expires_at;
            ttlController.setExpiry(
              res.data.expires_at,
              firstTime
                ? 'Reserva temporária ativa. Você tem 10 minutos para concluir a compra.'
                : null
            );
          }
        } else if (res.status === 409) {
          const msg =
            (res.data && res.data.error && res.data.error.message) ||
            'Um dos assentos não está mais disponível.';
          announceAlert(msg);
          pollSeats();
        }
      })
      .catch(function () {});
  }

  seatButtons.forEach(function (btn) {
    btn.addEventListener('click', function () {
      if (btn.disabled) return;
      const code = btn.dataset.seatCode;
      const idx = selectedSeats.indexOf(code);

      if (idx >= 0) {
        selectedSeats.splice(idx, 1);
        applySeatState(btn, 'available');
      } else {
        if (selectedSeats.length >= maxSeats) {
          hintEl.textContent = `Limite de ${maxSeats} ${
            maxSeats === 1 ? 'poltrona' : 'poltronas'
          } atingido. Desmarque uma para trocar.`;
          return;
        }
        selectedSeats.push(code);
        applySeatState(btn, 'selected');
      }
      updateSummary();
      syncHoldWithServer();
    });
  });

  document.querySelectorAll('.snack-qty-btn').forEach(function (btn) {
    btn.addEventListener('click', function () {
      const id = btn.dataset.foodId;
      const delta = parseInt(btn.dataset.delta, 10) || 0;
      const input = document.getElementById(`snack-input-${id}`);
      const display = document.getElementById(`snack-display-${id}`);
      if (!input || !display) return;
      const next = Math.max(0, Math.min(20, (parseInt(input.value, 10) || 0) + delta));
      input.value = String(next);
      display.textContent = String(next);
      updateSummary();
    });
  });

  // Filtro de categorias da Bomboniere
  const snackFilterBtns = document.querySelectorAll('.snack-filter-btn[data-snack-cat]');
  const snackItems = document.querySelectorAll('[data-snack-category]');
  snackFilterBtns.forEach(function (btn) {
    btn.addEventListener('click', function () {
      const cat = btn.dataset.snackCat;
      snackFilterBtns.forEach(function (b) {
        const active = b === btn;
        b.classList.toggle('is-active', active);
        b.setAttribute('aria-pressed', active ? 'true' : 'false');
      });
      snackItems.forEach(function (item) {
        item.hidden = cat !== 'all' && item.dataset.snackCategory !== cat;
      });
    });
  });

  let consecutiveErrors = 0;

  function pollSeats() {
    if (!seatsApiUrl || document.hidden) return;
    window
      .fetch(seatsApiUrl, { credentials: 'same-origin' })
      .then(function (resp) {
        if (!resp.ok) throw new Error('HTTP ' + resp.status);
        return resp.json();
      })
      .then(function (data) {
        consecutiveErrors = 0;
        if (syncWarningEl) syncWarningEl.hidden = true;
        if (!data || !Array.isArray(data.seats)) return;

        window.requestAnimationFrame(function () {
          let selectionChanged = false;
          data.seats.forEach(function (item) {
            const btn = seatButtons.get(item.code);
            if (!btn) return;

            let nextState = 'available';
            if (item.status === 'occupied') {
              nextState = 'occupied';
            } else if (item.status === 'held') {
              nextState = item.held_by_me ? 'selected' : 'locked';
            } else if (selectedSeats.includes(item.code)) {
              nextState = 'selected';
            }

            if (btn.dataset.seatState === nextState) return;

            const wasFocused = document.activeElement === btn;
            const wasSelectedByMe = selectedSeats.includes(item.code);

            if (nextState === 'occupied' || nextState === 'locked') {
              if (wasFocused) {
                const fallback = findNearestAvailableSeat(item.code);
                if (fallback) fallback.focus();
                const fallbackCode =
                  fallback && fallback.dataset ? fallback.dataset.seatCode : null;
                announcePolite(
                  fallbackCode
                    ? `A poltrona ${item.code} ficou indisponível. Foco movido para a poltrona ${fallbackCode}, disponível.`
                    : `A poltrona ${item.code} ficou indisponível.`
                );
              }
              if (wasSelectedByMe) {
                selectedSeats = selectedSeats.filter(function (c) {
                  return c !== item.code;
                });
                selectionChanged = true;
                announceAlert(
                  `A poltrona ${item.code} não está mais disponível e foi removida da sua seleção. Selecione outra poltrona.`
                );
              }
            }

            applySeatState(btn, nextState);
          });

          if (selectionChanged) {
            updateSummary();
          }
        });
      })
      .catch(function () {
        consecutiveErrors += 1;
        if (consecutiveErrors >= 3 && syncWarningEl) {
          syncWarningEl.hidden = false;
        }
      });
  }

  if (syncRetryBtn) {
    syncRetryBtn.addEventListener('click', function () {
      consecutiveErrors = 0;
      pollSeats();
    });
  }

  if (seatsApiUrl) {
    window.setInterval(pollSeats, pollIntervalMs);
    document.addEventListener('visibilitychange', function () {
      if (!document.hidden) pollSeats();
    });
  }

  updateSummary();
})();
