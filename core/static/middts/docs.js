(() => {
  'use strict';
  const status = document.getElementById('token-status');
  const input = document.getElementById('access-token');
  let accessToken = '';
  document.getElementById('token-form').addEventListener('submit', (event) => {
    event.preventDefault();
    accessToken = input.value.trim().replace(/^Bearer\s+/i, '');
    input.value = '';
    status.textContent = accessToken ? 'JWT configurado · não validado' : 'JWT não configurado';
    status.classList.toggle('configured', Boolean(accessToken));
  });
  document.getElementById('clear-token').addEventListener('click', () => {
    accessToken = '';
    input.value = '';
    status.textContent = 'JWT não configurado';
    status.classList.remove('configured');
  });
  if (typeof SwaggerUIBundle !== 'function') {
    document.getElementById('swagger-error').hidden = false;
    return;
  }
  const config = JSON.parse(document.getElementById('swagger-settings').textContent);
  const schemaURL = new URL(config.url, window.location.href);
  const apiPath = schemaURL.pathname.slice(0, schemaURL.pathname.lastIndexOf('/') + 1);
  config.dom_id = '#swagger-ui';
  config.presets = [SwaggerUIBundle.presets.apis];
  // Swagger's default filter only matches tags; also search paths and summaries.
  const opsFilter = (groups, phrase) => {
    const needle = phrase.toLowerCase();
    return groups.map((group, tag) => {
      if (tag.toLowerCase().includes(needle)) return group;
      return group.update('operations', (operations) => operations.filter((operation) => {
        const text = [operation.get('path'), operation.get('method'), operation.getIn(['operation', 'summary'])].join(' ');
        return text.toLowerCase().includes(needle);
      }));
    }).filter((group) => group.get('operations').size > 0);
  };
  config.plugins = [() => ({ fn: { opsFilter } })];
  let ui;
  let ready = false;
  let pendingTag;
  let navigationObserver;
  let navigationTimeout;
  const openModule = (tag) => {
    pendingTag = tag;
    if (!ready || !ui) return;
    // A tag hidden by the current search cannot be reached by a URL fragment.
    ui.layoutActions.updateFilter('');
    ui.layoutActions.show(['operations-tag', tag], true);
    history.replaceState(null, '', `#/${encodeURIComponent(tag)}`);
    if (navigationObserver) navigationObserver.disconnect();
    clearTimeout(navigationTimeout);
    const focusTag = () => {
      const heading = document.getElementById(`operations-tag-${tag}`);
      if (!heading) return false;
      heading.setAttribute('tabindex', '-1');
      heading.focus({ preventScroll: true });
      heading.scrollIntoView({
        behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth',
        block: 'start',
      });
      return true;
    };
    // Wait for React to render after clearing a filter or opening a closed tag.
    navigationObserver = new MutationObserver(() => {
      if (focusTag()) {
        navigationObserver.disconnect();
        clearTimeout(navigationTimeout);
      }
    });
    navigationObserver.observe(document.getElementById('swagger-ui'), { childList: true, subtree: true });
    requestAnimationFrame(() => {
      if (focusTag()) navigationObserver.disconnect();
    });
    navigationTimeout = setTimeout(() => navigationObserver.disconnect(), 3000);
  };
  config.onComplete = () => {
    ready = true;
    const filter = document.querySelector('.operation-filter-input');
    if (filter) {
      filter.placeholder = 'Buscar por rota, método, descrição ou módulo…';
      filter.setAttribute('aria-label', 'Buscar endpoints');
    }
    if (pendingTag) openModule(pendingTag);
  };
  config.requestInterceptor = (request) => {
    const target = new URL(request.url, window.location.href);
    // Never send credentials to servers outside this API, including OpenAPI servers overrides.
    if (target.origin === window.location.origin && target.pathname.startsWith(apiPath) && target.pathname !== schemaURL.pathname) {
      request.headers = request.headers || {};
      if (accessToken) request.headers.Authorization = `Bearer ${accessToken}`;
      const csrf = document.body.dataset;
      if (csrf.apiCsrf === 'true' && csrf.csrfToken) request.headers['X-CSRFToken'] = csrf.csrfToken;
    }
    return request;
  };
  ui = SwaggerUIBundle(config);
  document.querySelectorAll('.resource, #token-help a[href^="#/"]').forEach((link) => {
    link.addEventListener('click', (event) => {
      event.preventDefault();
      openModule(decodeURIComponent(link.hash.slice(2)));
    });
  });
})();
