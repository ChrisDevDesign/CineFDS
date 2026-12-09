/* CineFDS · Inicialização Swagger UI externa (compatível com CSP sem script inline) */
(function () {
  'use strict';

  document.addEventListener('DOMContentLoaded', function () {
    const container = document.getElementById('swagger-ui');
    if (!container || typeof window.SwaggerUIBundle !== 'function') return;

    window.SwaggerUIBundle({
      url: container.dataset.schemaUrl || '/api/v1/openapi.json',
      dom_id: '#swagger-ui',
      deepLinking: true,
      layout: 'BaseLayout',
    });
  });
})();
