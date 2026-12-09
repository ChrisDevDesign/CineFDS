# Auditoria de Acessibilidade (WCAG 2.2) & Web Interface Guidelines

Auditoria executada na branch `acessibilidade-ux-ui` utilizando as duas skills instaladas:
- **`web-design-guidelines`** (`vercel-labs/agent-skills`) — checklist de 100+ regras de UX/UI, foco, formulários, tipografia, imagens e performance.
- **`accessibility`** (`addyosmani/web-quality-skills`) — diretrizes WCAG 2.2 (níveis A, AA e AAA).

---

## Verificação de Contraste (Antes → Depois)

| Par de cores | Antes | Depois | Nível WCAG |
| :--- | :---: | :---: | :--- |
| `--ink-primary` sobre `--bg-auditorium` (`#f3efe6` / `#121110`) | 16.44:1 | 16.44:1 | **AAA** |
| `--ink-secondary` sobre `--bg-surface` (`#d4cdc2` / `#1c1a18`) | 10.02:1 | **11.00:1** | **AAA** |
| `--ink-muted` sobre `--bg-auditorium` (`#b8b0a3` / `#121110`) | 6.37:1 (AA) | **8.78:1** | **AAA** |
| `--ink-muted` sobre `--bg-surface` (`#b8b0a3` / `#1c1a18`) | 5.86:1 (AA) | **8.08:1** | **AAA** |
| `--ink-muted` sobre `--bg-elevated` (`#b8b0a3` / `#262320`) | 5.28:1 (AA) | **7.28:1** | **AAA** |
| `--ink-on-accent` sobre `--accent-marquee` (`#15120d` / `#d9a13b`) | 8.10:1 | 8.10:1 | **AAA** |
| `--ink-primary` sobre `--accent-curtain` (`#f3efe6` / `#a92a22`) | 4.56:1 (AA limite) | **6.02:1** | **AA / AAA texto grande** |
| `--border-strong` sobre `--bg-surface` (`#6e665c` / `#1c1a18`) | 1.70:1 (**FAIL**) | **3.07:1** | **AA (WCAG 1.4.11 UI ≥ 3:1)** |
| Poltrona ocupada (texto `#bfa09c` + padrão hachurado sobre `#211918`) | 2.26:1 | **7.17:1 + padrão visual** | **AAA + não depende só de cor** |
| Rótulo no ingresso (`#4a433a` sobre papel `#f3efe6`) | 6.21:1 (AA) | **8.49:1** | **AAA** |

---

## Achados no formato `web-design-guidelines` (`file:line`) — todos corrigidos

### `CineFds/home/static/css/tokens.css`
- `tokens.css:15` — `--border-strong` (`#46403a`) abaixo de 3:1 sobre `#1c1a18` (WCAG 1.4.11) → ajustado para `#6e665c` (`3.07:1`).
- `tokens.css:20` — `--ink-muted` (`#9d9589`) em AA → elevado para `#b8b0a3` (`7.28:1–8.78:1` AAA).
- `tokens.css:27` — `--accent-curtain` (`#c43b31`) no limite AA (`4.56:1`) → ajustado para `#a92a22` (`6.02:1`).

### `CineFds/home/static/css/cinema.css`
- `cinema.css:33` — Faltava `.skip-link` para pular a navegação (WCAG 2.4.1) → adicionado.
- `cinema.css:52` — Faltava `scroll-margin-top` em `:focus` e `:target` para não serem cobertos pelo header sticky (WCAG 2.4.11) → adicionado `scroll-margin-top: 88px`.
- `cinema.css:58` — Faltava `touch-action: manipulation` nos controles interativos → adicionado.
- `cinema.css:359` — `:focus` em inputs removia `outline` sem anel equivalente → adicionado `outline: 2px solid var(--accent-marquee)` + `select option` dark mode Windows.
- `cinema.css:730, 773, 1082` — 3 ocorrências do anti-pattern `transition: all` → substituídas por propriedades explícitas (`background-color, border-color, color`).
- `cinema.css:437, 682` — Alvos de toque `.flash-close` e `.qty-btn` ampliados para `32×32px` e `36×36px`.
- `cinema.css:980` — Poltronas ocupadas com baixo contraste e dependentes apenas de cor → padrão diagonal hachurado + contraste `7.17:1`.

### `CineFds/home/templates/base.html` & `base_admin.html`
- `base.html:6` — Faltava `<meta name="theme-color" content="#121110">` → adicionado.
- `base.html:14` — Faltava skip link `<a href="#main-content" class="skip-link">` e `id="main-content"` no `<main>` → adicionados.
- `base.html:23` — Marca `CineFDS` sem `translate="no"` e SVGs decorativos sem `aria-hidden="true"` → corrigidos.
- `base.html:32` — Reticências ASCII `...` no placeholder de busca → tipográfica `…`.
- `base.html:43–55` & `base_admin.html:8–15` — Links ativos de navegação sem `aria-current="page"` → adicionados.
- `base.html:72` — Mensagens de erro usando `role="status"` em vez de `role="alert"` → corrigido.

### `CineFds/home/templates/home.html`, `movie_detail.html`, `search_results.html`, `lista_filmes.html`
- `home.html:72` — Ao filtrar por gênero (sem hero), a página ficava sem `<h1>` → corrigido para renderizar `<h1>` quando filtrada ou sem destaque.
- `home.html:82` — Filtro de gênero usando `<div role="navigation">` sem `aria-current="true"` → trocado por `<nav>` nativo com `aria-current="true"`.
- `home.html`, `movie_detail.html`, `search_results.html`, `lista_filmes.html` — Imagens `<img>` sem `width`/`height` (risco de CLS) e pôster principal sem `fetchpriority="high"` → corrigidos.
- `movie_detail.html:92` — Subtotal dinâmico sem `aria-live="polite"` → adicionado.

### `CineFds/home/templates/cart.html`, `escolha_acento.html`, `payment.html`, `pag_fim.html`, `login.html`, `register.html`
- `cart.html`, `escolha_acento.html`, `payment.html`, `pag_fim.html` — Stepper sem `aria-current="step"` na etapa atual → adicionado.
- `escolha_acento.html:124` — Aviso dinâmico `#seat-status-hint` sem `role="status" aria-live="polite"` → adicionado.
- `payment.html:38–54` — Campos de nome, cartão e endereço sem `autocomplete` e `spellcheck="false"` nos campos numéricos → adicionados.
- `login.html:18` & `register.html:18` — `autofocus` removido (evita abrir teclado inesperadamente no mobile) e `spellcheck="false"` adicionado em usuário/e-mail.

---

## Evidência de verificação
- Contraste recalculado por script Python (WCAG 2.2): **0 falhas**, texto principal e secundário em **AAA (7.28:1–16.44:1)** e bordas de controles em **AA (3.07:1)**.
- Suíte automatizada Django: **8/8 testes passando** (`python manage.py test home -v 2`), incluindo novo teste de regressão `test_accessibility_and_ux_guidelines`.
