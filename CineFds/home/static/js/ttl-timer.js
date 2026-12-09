/* CineFDS · Cronômetro TTL acessível (WCAG 2.2.1 Timing Adjustable) */
(function () {
  'use strict';

  function getCsrfToken() {
    const input = document.querySelector('input[name="csrfmiddlewaretoken"]');
    return input ? input.value : '';
  }

  function formatMMSS(totalSeconds) {
    const clamped = Math.max(0, Math.floor(totalSeconds));
    const mins = Math.floor(clamped / 60);
    const secs = clamped % 60;
    return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
  }

  window.CineFDSTTL = function initTTL(options) {
    const bar = document.getElementById('ttl-bar');
    const timeEl = document.getElementById('ttl-display');
    const renewBtn = document.getElementById('btn-renew-lock');
    const politeEl = document.getElementById('ttl-live-polite');
    const alertEl = document.getElementById('ttl-live-alert');
    const expiredBanner = document.getElementById('ttl-expired-banner');

    if (!bar || !timeEl) return null;

    let serverOffsetMs = 0;
    if (options.serverTime) {
      const parsedServer = Date.parse(options.serverTime);
      if (!Number.isNaN(parsedServer)) {
        serverOffsetMs = parsedServer - Date.now();
      }
    }

    let expiresAtMs = options.holdExpiresAt ? Date.parse(options.holdExpiresAt) : null;
    let announced = new Set();
    let timerId = null;

    function announcePolite(msg) {
      if (politeEl) {
        politeEl.textContent = '';
        window.setTimeout(function () {
          politeEl.textContent = msg;
        }, 30);
      }
    }

    function announceAlert(msg) {
      if (alertEl) {
        alertEl.textContent = '';
        window.setTimeout(function () {
          alertEl.textContent = msg;
        }, 30);
      }
    }

    function setVisualState(state) {
      bar.classList.remove('is-warn', 'is-critical', 'is-expired');
      if (state) bar.classList.add(state);
    }

    function tick() {
      if (!expiresAtMs || Number.isNaN(expiresAtMs)) {
        bar.hidden = true;
        return;
      }
      bar.hidden = false;
      const remainingSec = Math.ceil((expiresAtMs - (Date.now() + serverOffsetMs)) / 1000);
      timeEl.textContent = formatMMSS(remainingSec);
      timeEl.setAttribute('datetime', `PT${Math.max(0, remainingSec)}S`);

      if (remainingSec <= 0) {
        setVisualState('is-expired');
        if (!announced.has('expired')) {
          announced.add('expired');
          announceAlert('O tempo da sua reserva expirou e os assentos foram liberados.');
          if (expiredBanner) {
            expiredBanner.hidden = false;
            expiredBanner.focus();
          }
          if (typeof options.onExpire === 'function') {
            options.onExpire();
          }
        }
        return;
      }

      if (expiredBanner) expiredBanner.hidden = true;

      if (remainingSec <= 30) {
        setVisualState('is-critical');
        if (!announced.has('30s')) {
          announced.add('30s');
          announcePolite(
            'Atenção: restam 30 segundos para sua reserva expirar. Acione Renovar reserva para estender o prazo.'
          );
        }
      } else if (remainingSec <= 120) {
        setVisualState('is-warn');
        if (!announced.has('2m')) {
          announced.add('2m');
          announcePolite(
            'Atenção: restam 2 minutos para sua reserva expirar. Acione o botão Renovar reserva para estender o prazo.'
          );
        }
      } else {
        setVisualState('');
      }
    }

    function setExpiry(isoString, announceNew) {
      if (!isoString) {
        expiresAtMs = null;
        bar.hidden = true;
        return;
      }
      expiresAtMs = Date.parse(isoString);
      announced = new Set();
      if (expiredBanner) expiredBanner.hidden = true;
      tick();
      if (announceNew) {
        announcePolite(announceNew);
      }
    }

    if (renewBtn && options.holdsApiUrl) {
      renewBtn.addEventListener('click', function () {
        const seats =
          typeof options.getSeats === 'function' ? options.getSeats() : options.seats || [];
        if (!seats.length) return;

        renewBtn.disabled = true;
        renewBtn.setAttribute('aria-busy', 'true');
        const originalText = renewBtn.textContent;
        renewBtn.textContent = 'Renovando…';

        window
          .fetch(options.holdsApiUrl, {
            method: 'POST',
            credentials: 'same-origin',
            headers: {
              'Content-Type': 'application/json',
              'X-CSRFToken': getCsrfToken(),
            },
            body: JSON.stringify({ seats: seats, replace_existing: true }),
          })
          .then(function (resp) {
            return resp.json().then(function (data) {
              return { ok: resp.ok, data: data };
            });
          })
          .then(function (res) {
            if (res.ok && res.data && res.data.expires_at) {
              setExpiry(
                res.data.expires_at,
                'Reserva renovada. Novo prazo: 10 minutos.'
              );
              if (typeof options.onRenew === 'function') {
                options.onRenew(res.data);
              }
            } else {
              const msg =
                (res.data && res.data.error && res.data.error.message) ||
                'Não foi possível renovar a reserva.';
              announceAlert(msg);
            }
          })
          .catch(function () {
            announceAlert('Falha de conexão ao renovar a reserva. Tente novamente.');
          })
          .finally(function () {
            renewBtn.disabled = false;
            renewBtn.removeAttribute('aria-busy');
            renewBtn.textContent = originalText;
          });
      });
    }

    tick();
    timerId = window.setInterval(tick, 1000);

    return {
      setExpiry: setExpiry,
      stop: function () {
        if (timerId) window.clearInterval(timerId);
      },
    };
  };
})();
