/* CineFDS · Utilitários globais (CSP script-src 'self', zero handlers inline) */
(function () {
  'use strict';

  function handleBrokenImage(img) {
    if (!img || !img.dataset || !img.dataset.imgFallback) return;
    const mode = img.dataset.imgFallback;
    if (mode === 'next') {
      img.hidden = true;
      const next = img.nextElementSibling;
      if (next) {
        next.hidden = false;
        next.classList.add('is-visible');
      }
    } else if (mode === 'invisible') {
      img.classList.add('is-invisible');
    } else {
      img.hidden = true;
    }
  }

  document.addEventListener(
    'error',
    function (event) {
      if (event.target && event.target.tagName === 'IMG') {
        handleBrokenImage(event.target);
      }
    },
    true
  );

  document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('img[data-img-fallback]').forEach(function (img) {
      if (img.complete && img.naturalWidth === 0) {
        handleBrokenImage(img);
      }
    });

    document.addEventListener('click', function (event) {
      const dismissBtn = event.target.closest('[data-dismiss="flash"]');
      if (dismissBtn) {
        const item = dismissBtn.closest('.flash-item');
        if (item) item.remove();
        return;
      }

      const printBtn = event.target.closest('[data-action="print"]');
      if (printBtn) {
        window.print();
      }
    });

    document.addEventListener('change', function (event) {
      const autoEl = event.target.closest('[data-auto-submit="true"]');
      if (autoEl && autoEl.form) {
        autoEl.form.submit();
      }
    });

    document.addEventListener('submit', function (event) {
      const form = event.target;
      if (form && form.dataset && form.dataset.confirm) {
        if (!window.confirm(form.dataset.confirm)) {
          event.preventDefault();
        }
      }
    });
  });
})();
