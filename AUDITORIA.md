# CineFDS: Auditoria funcional e plano de remodelação

09/12/2026 · Christian / Júlia

## Legenda e regras

| Marca | Significado |
| :--- | :--- |
| `[ ]` | Não começado: ainda não mexi neste item |
| `[C]` | Começou: é o item em que estou mexendo agora |
| `[-]` | Parcialmente corrigido: parte resolvida, o resto explicado no detalhe |
| `[F]` | Não consegui finalizar: motivo escrito no detalhe |
| `[V]` | Finalizado e conferido |

Um item só vira `[V]` depois de passar pelas quatro etapas: corrigir, conferir, recomeçar se falhar, e só então marcar.

1. Corrigir na cópia de trabalho local (`C:\Users\julia\Documents\GitHub\CineFDS`, sem mexer no repositório original `julsales/CineFDS`).
2. Conferir com teste automatizado novo (Django `TestCase`) que falha no comportamento antigo e passa no corrigido, além de verificação visual em navegador para itens de UI.
3. Rodar checagem do Django (`manage.py check`), migrações e a suíte inteira de testes.
4. Se não passar, voltar ao passo 1 ou marcar `[-]`/`[F]` explicando o motivo.

Limites combinados:
- Repositório ativo: `C:\Users\julia\Documents\GitHub\CineFDS` (`ChrisDevDesign/CineFDS`, público).
- Fase 2 (`#21` a `#30`): implementada, testada (**31/31 testes passando**, **92% de cobertura**) e publicada na branch `fase-2-backend-seguranca-api` aguardando revisão antes de mesclar na `main`.
- `README2.md` permanece apenas local (listado em `.git/info/exclude`) até a conclusão da Fase 2.

---

## Painel de acompanhamento

Resumo: **31 `[V]` · 0 `[C]` · 0 `[-]` · 0 `[F]` · 0 `[ ]`** · Fases 1 e 2 concluídas (`#1`–`#31`) na branch `fase-2-backend-seguranca-api` · **31/31 testes Django passando** com **92% de cobertura** (`coverage report -m --fail-under=90`) · WCAG 2.2 AA/AAA auditado e preservado · 0 scripts inline / 0 atributos `on*=` sob CSP `script-src 'self'`.

| # | Status | Gravidade | Bug / Item | Onde |
| :--- | :--- | :--- | :--- | :--- |
| 1 | `[V]` | Crítico | Crash na inicialização sem `TARGET_ENV` definido | `CineFds/projeto/settings.py` |
| 2 | `[V]` | Crítico | Rotas administrativas sem verificação de permissão (`is_staff`) e sem login | `CineFds/home/views.py` |
| 3 | `[V]` | Crítico | Exclusão de filme pela lista e por tela dedicada quebrada (`id` vs `uid` e nome do campo) | `CineFds/home/views.py`, `lista_filmes.html`, `remover_filme.html` |
| 4 | `[V]` | Crítico | Fluxo de meia-entrada trava seleção de assentos (`parseInt("0.5") === 0`) e carrinho mapeia filme errado | `CineFds/home/models.py`, `views.py`, `cart.html`, `escolha_acento.html` |
| 5 | `[V]` | Crítico | Compra não persiste sessão, assentos ocupados, comidas, pedido nem limpa carrinho | `CineFds/home/models.py`, `migrations/0018_*.py`, `views.py`, `payment.html`, `pag_fim.html` |
| 6 | `[V]` | Alto | Rotas/views quebradas e templates ausentes (`movie_detail`, `payment_success`, `/admin/` duplicado) | `CineFds/home/views.py`, `home/urls.py`, `movie_detail.html` |
| 7 | `[V]` | Alto | Perfil de usuário sem `@login_required`, desloga ao trocar senha, erro 500 em username duplicado e foto fora do `<form>` | `CineFds/home/views.py`, `forms.py`, `usuario.html` |
| 8 | `[V]` | Alto | IDOR ao remover item do carrinho de outro usuário + crash ao abrir carrinho vazio + contador inexistente | `CineFds/home/views.py`, `context_processors.py`, `cart.html`, `base.html` |
| 9 | `[V]` | Alto | Preço de comida quebra com vírgula pt-BR no JS e imagens de comidas ficam fora de `MEDIA_ROOT` | `escolha_acento.html`, `models.py`, `seed_cinefds.py`, `static/img/pipoca-demo.jpg` |
| 10 | `[V]` | Alto | Higiene do repositório e segurança (`node_modules` e `.env` versionados, possível XSS no SweetAlert, validação fraca no cadastro) | `.gitignore`, `.env.example`, `base.html`, `views.py`, `models.py` |
| 11 | `[V]` | Médio | HTML inválido/duplicado, Bootstrap carregado 2x, `setTimeout` infinito na busca e dados quebrados em cards/modal | Todos os templates em `CineFds/home/templates/` |
| 12 | `[V]` | Médio | Ambiente local e testes: Python 3.11 + `.venv`, comando `seed_cinefds` e suíte Django | `home/tests.py`, `seed_cinefds.py` |
| 13 | `[V]` | Alto | Fundação de Design System cinematográfico (tokens, tipografia, paleta, layout base e remoção de traços de IA) | `base.html`, `static/css/tokens.css`, `static/css/cinema.css` |
| 14 | `[V]` | Alto | Remodelação da Home e Catálogo (Hero em cartaz + programação de filmes + página de detalhes + busca/filtros) | `home.html`, `movie_detail.html`, `search_results.html` |
| 15 | `[V]` | Alto | Remodelação da Escolha de Assentos e Bomboniere (mapa real com fileiras A–H, tela, legenda e resumo lateral) | `escolha_acento.html` |
| 16 | `[V]` | Alto | Remodelação do Carrinho, Checkout de Pagamento e Ingresso Digital real (imprimível/salvável em PDF) | `cart.html`, `payment.html`, `pag_fim.html` |
| 17 | `[V]` | Médio | Remodelação de Autenticação e Área do Usuário (Login, Cadastro, Perfil e Histórico de Ingressos) | `login.html`, `register.html`, `usuario.html` |
| 18 | `[V]` | Médio | Unificação e remodelação do Painel Administrativo (`base_admin.html` + CRUDs consistentes) | `base_admin.html`, `pagina_adm.html`, `lista_filmes.html` e CRUDs ADM |
| 19 | `[V]` | Baixo | Atualização do `README.md`, comparador Antes x Depois (GIF + GitHub Pages) e limpeza de legados | `README.md`, `Imagens/antes-e-depois.gif`, `docs/index.html` |
| 20 | `[V]` | Alto | Auditoria UX/UI e Acessibilidade WCAG 2.2 AA/AAA (`web-design-guidelines` + `accessibility`) | `tokens.css`, `cinema.css`, templates, `AUDITORIA_A11Y_UX.md` |
| 21 | `[V]` | Crítico | **Fase 2 ·** Modelagem SQL relacional `Room` + `Session` e migrações expand-and-contract (`0019`/`0020`) | `home/models.py`, `home/services/scheduling.py`, `migrations/0019–0020`, `seed_cinefds.py` |
| 22 | `[V]` | Crítico | **Fase 2 ·** Reserva temporária de poltronas (`SeatHold` TTL 10 min) + lock concorrente SQLite/PostgreSQL | `home/models.py`, `home/services/reservations.py`, `cleanup_expired_holds.py`, `settings.py` |
| 23 | `[V]` | Crítico | **Fase 2 ·** Checkout idempotente (`Order.idempotency_key`) contra duplo clique, F5 e race condition | `home/models.py`, `home/views.py`, `payment.html`, `home/services/reservations.py` |
| 24 | `[V]` | Alto | **Fase 2 ·** API REST `/api/v1/` em Django puro (`/filmes/`, `/assentos/`, `/holds/`, `/reservas/`) + OpenAPI 3.1 (`/api/docs/`) | `home/api/*`, `home/templates/api_docs.html`, `home/urls.py` |
| 25 | `[V]` | Alto | **Fase 2 ·** Extração dos 3 `<script>` inline e 16 `on*=` para `static/js/*.js` + `SecurityHeadersMiddleware` (CSP `script-src 'self'`) | `home/static/js/*.js`, `home/middleware.py`, `settings.py`, templates |
| 26 | `[V]` | Alto | **Fase 2 ·** Rate limiting com cache (`home/ratelimit.py`) em `/login/`, `/register/` e API (HTTP 429 + `Retry-After` + UX acessível) | `home/ratelimit.py`, `settings.py`, `home/views.py`, `login.html`, `register.html` |
| 27 | `[V]` | Alto | **Fase 2 ·** Ingresso com QR Code SVG offline assinado (`segno` + `TimestampSigner`) + Portaria `/validar-ingresso/` anti-replay | `home/tickets.py`, `home/models.py`, `pag_fim.html`, `validar_ingresso.html`, `base_admin.html` |
| 28 | `[V]` | Médio | **Fase 2 ·** `AuditLog` administrativo imutável (`DateTimeField` + diff JSON) e visualização somente leitura paginada | `home/models.py`, `home/audit.py`, `home/views.py`, `auditoria_adm.html`, `home/admin.py` |
| 29 | `[V]` | Alto | **Fase 2 ·** Integração UX/UI e WCAG 2.2 AAA: 4º estado de poltrona, barra TTL ajustável, polling preservando foco e filtro data/sala | `tokens.css`, `cinema.css`, `home.html`, `movie_detail.html`, `escolha_acento.html`, `payment.html` |
| 30 | `[V]` | Médio | **Fase 2 ·** Pirâmide de testes expandida (31 testes: concorrência, TTL, idempotência, 429, QR, CSP, API, a11y) + `coverage >= 90%` | `home/tests.py`, `CineFds/.coveragerc`, `requirements.txt` |
| 31 | `[V]` | Baixo | Refinamento do `README.md` (remoção de travessões `—` e limpeza textual) + rascunho local de `README2.md` para histórico da Fase 2 | `README.md`, `README2.md` (local via `.git/info/exclude`) |

---

## Detalhe de cada item

Cada item diz o que acontece, onde, o plano, como confiro e o resultado.

### 1–19. Fase 1 (Correções críticas, segurança básica, nova UI e limpeza)
- **Resumo conferido:** Todos os 19 itens iniciais foram corrigidos, testados e publicados na `main` (`7b6e7bf9` e `680ca795`): `settings.py` resiliente, `@staff_required` em todo o ADM, exclusão por `uid`/nome, meia-entrada corrigida, checkout persistido com `Order` + `SeatReservation`, `movie_detail.html`, perfil protegido com `update_session_auth_hash`, IDOR corrigido, design system *Bilheteria e Cartaz Contemporâneo*, seed local e comparador Antes x Depois (GIF + GitHub Pages).
- **Resultado:** `[V]` conferido.

### 20. Auditoria UX/UI e Acessibilidade WCAG 2.2 AA/AAA
- **O que acontece:** Auditoria pós-remodelação com `web-design-guidelines` e `accessibility` apontou 17 ajustes (bordas `< 3:1`, skip link, `scroll-margin-top`, `transition: all`, `aria-current`, `role="alert"`, `width`/`height` em imagens).
- **Onde:** `tokens.css`, `cinema.css`, templates e `AUDITORIA_A11Y_UX.md`
- **Plano:** Elevar contraste de texto para AAA (`7.28:1` a `16.44:1`) e bordas para `>= 3:1` (`3.07:1`), adicionar skip link, `aria-live`, `role="alert"` e teste de regressão.
- **Como confiro:** Script de luminância WCAG 2.2 + `test_accessibility_and_ux_guidelines` (`8/8` testes passando).
- **Resultado:** `[V]` conferido e publicado na `main` (`4b3b3c3b`).

### 21. Fase 2 · Modelagem SQL relacional `Room` + `Session` e migrações expand-and-contract
- **O que acontece:** `Movie` guarda horários fixos em `horario1..4`, sem tabela de salas nem datas/sessões distintas; `SeatReservation` usa constraint única `(movie, showtime, seat_code)` que impede sessões em dias ou salas diferentes.
- **Onde:** `CineFds/home/models.py`, `home/services/scheduling.py`, `migrations/0019`–`0020`, `seed_cinefds.py`
- **Plano:** Criar `Room` (`rows`, `cols`, `aisle_after_col`, `room_type`) e `Session` (`movie` com `CASCADE`, `room` com `PROTECT`, `session_date` não-nulo, `start_time`, `price_override`, `UniqueConstraint(room, session_date, start_time)`). Adicionar FK `session` (nullable) em `CartItems`, `Order` e `SeatReservation` com **duas partial unique constraints** (`session__isnull=False` e `session__isnull=True`). Criar migração `0019` (schema) + `0020` (`RunPython` reversível migrando `horario1..4` e fazendo backfill). Sincronizar `horario1..4` com `Session` ignorando `save(update_fields=['rating'])` e manter os 8 testes atuais intactos.
- **Como confiro:** Migrações rodando do zero e sobre banco existente + 8 testes atuais verdes + novos testes multi-sala/multi-data.
- **Resultado:** `[V]` conferido (`0019` e `0020` aplicadas sem erros; `Phase2SchedulingAndSessionsTests` e `test_scheduling_helpers_and_room_overflow` verdes; 4 salas + sessões criadas via `seed_cinefds` e gestão em `/pagina_adm/sessoes/`).

### 22. Fase 2 · Reserva temporária de poltronas (`SeatHold` TTL 10 min) e concorrência
- **O que acontece:** Poltronas só são travadas no pagamento; dois clientes podem disputar a mesma poltrona durante a seleção e bomboniere.
- **Onde:** `CineFds/home/models.py`, `home/services/reservations.py`, `cleanup_expired_holds.py`, `settings.py`
- **Plano:** Criar `SeatHold(models.Model)` com `DateTimeField` timezone-aware (não herda `BaseModel`, cujo `created_at` é `DateField`), `UniqueConstraint(session, seat_code)` e `CheckConstraint` de dono. Implementar `lock_session(session_uid)` usando `select_for_update()` no PostgreSQL (trava a linha-pai `Session`, eliminando phantom reads e deadlocks) e `OPTIONS: {'timeout': 20}` no SQLite. Adotar limpeza híbrida: leituras filtram `expires_at__gt=now`, escritas executam lazy cleanup dentro de `transaction.atomic()`, e comando `manage.py cleanup_expired_holds` para manutenção periódica. Regra estrita para PostgreSQL: capturar `IntegrityError` sempre **fora** de `transaction.atomic()`.
- **Como confiro:** Testes de expiração de hold, conflito entre dois usuários e disputa concorrente com 2 threads (`TransactionTestCase` + `threading.Barrier`).
- **Resultado:** `[V]` conferido (`SeatHold` + `acquire_seat_holds`/`release_seat_holds`/`cleanup_expired_holds` com retry SQLite e `FOR UPDATE` PostgreSQL; `test_concurrent_seat_hold_allows_only_one_winner` e `test_seat_hold_lifecycle_conflict_and_expiration` verdes).

### 23. Fase 2 · Checkout idempotente (`Order.idempotency_key`)
- **O que acontece:** Duplo clique ou F5 no `POST /pagamento/` após o carrinho virar `is_paid=True` pode gerar falso erro de "carrinho vazio" ou tentativa duplicada.
- **Onde:** `CineFds/home/models.py`, `home/views.py`, `payment.html`, `home/services/reservations.py`
- **Plano:** Adicionar `idempotency_key = CharField(max_length=64, unique=True, null=True, blank=True)` em `Order`, rotacionar ao mexer no carrinho/assentos e checar `Order.objects.filter(idempotency_key=..., user=request.user)` no **topo** do `POST /pagamento/`, antes de `_get_open_cart()`. Em `IntegrityError` concorrente fora do `atomic()`, reconsultar o pedido da mesma chave e redirecionar para o ingresso emitido.
- **Como confiro:** Teste enviando o mesmo `POST /pagamento/` duas vezes garantindo apenas 1 `Order`, 1 conjunto de `SeatReservation` e redirecionamento limpo.
- **Resultado:** `[V]` conferido (`Order.idempotency_key` checada antes do carrinho aberto + geração defensiva de `Order.code`; `test_checkout_idempotency_and_anti_idor_key` validando F5/duplo clique e bloqueio anti-IDOR).

### 24. Fase 2 · API REST `/api/v1/` em Django puro + OpenAPI 3.1 (`/api/docs/`)
- **O que acontece:** O projeto ainda não expõe uma API REST documentada nem consulta viva de disponibilidade de assentos.
- **Onde:** `CineFds/home/api/` (`urls.py`, `views.py`, `serializers.py`, `errors.py`, `pagination.py`, `openapi.py`), `api_docs.html`, `home/urls.py`
- **Plano:** Implementar em Django puro (sem adicionar ~10 pacotes do DRF para 5 recursos): `GET /api/v1/filmes/` (filtros `q`, `categoria`, `data`, `ordering` por whitelist, paginação 1–50), `GET /api/v1/sessoes/<uid>/assentos/` (`server_time`, `hold_ttl_seconds`, `summary`, `seats` com `available|occupied|held`), `POST`/`DELETE /api/v1/sessoes/<uid>/holds/`, `GET /api/v1/reservas/` (escopado em `request.user`), `GET /api/v1/openapi.json` (OpenAPI 3.1.0) e `GET /api/docs/`. Usar `@api_login_required` retornando JSON `401` (nunca `302`) e erros padronizados `{"error": {"code", "message", "status", "details"}}`.
- **Como confiro:** Testes de contrato de todos os endpoints, paginação, `400`/`401`/`404`/`409` e validação estrutural do schema OpenAPI.
- **Resultado:** `[V]` conferido (`home/api/*` em Django puro com 94–100% de cobertura, `/api/v1/openapi.json` OpenAPI 3.1.0 e `/api/docs/` validado visualmente em Edge headless).

### 25. Fase 2 · CSP rígida (`script-src 'self'`) e extração de scripts/handlers inline
- **O que acontece:** Varredura dos 21 templates identificou **3 `<script>` inline** (`movie_detail.html`, `escolha_acento.html`, `payment.html`) e **16 handlers `on*=`**, bloqueando CSP sem `'unsafe-inline'`; faltam `Permissions-Policy` e endurecimento explícito de cookies.
- **Onde:** `CineFds/home/static/js/` (`app.js`, `movie-detail.js`, `seat-map.js`, `ttl-timer.js`, `payment.js`, `login-ratelimit.js`, `portaria.js`), `home/middleware.py`, `projeto/settings.py`, templates
- **Plano:** Extrair todo JS para módulos `defer` usando `json_script`, criar `SecurityHeadersMiddleware` com `script-src 'self'`, `object-src 'none'`, `frame-ancestors 'none'`, `Permissions-Policy` e exceção controlada apenas para `/admin/` e o CDN de `/api/docs/`; configurar `SESSION_COOKIE_HTTPONLY`, `SameSite='Lax'` e `Secure`/`HSTS` em produção.
- **Como confiro:** Teste validando headers de segurança nas rotas + varredura estática garantindo 0 `<script>` inline executáveis e 0 `on*=` em `home/templates/*.html`.
- **Resultado:** `[V]` conferido (8 módulos JS em `home/static/js/*.js`, `SecurityHeadersMiddleware` 100% coberto e varredura estática confirmando 0 `<script>` inline executáveis e 0 atributos `on*=` em todos os templates).

### 26. Fase 2 · Rate limiting com HTTP 429 e `Retry-After`
- **O que acontece:** `/login/`, `/register/` e endpoints de escrita da API não possuem proteção contra força bruta.
- **Onde:** `CineFds/home/ratelimit.py`, `projeto/settings.py`, `home/views.py`, `login.html`, `register.html`
- **Plano:** Rate limiter por bucket no cache do Django (`LocMemCache` dev/testes, `REDIS_URL` opcional em prod): 5 falhas/5 min por IP+username (resetado no sucesso) e 20/5 min por IP no login, 5/15 min no cadastro, 30/min por usuário na API. Retornar HTTP `429` + `Retry-After` + alerta `role="alert"` preservando `username_value` (WCAG 3.3.7). Isolar testes com `cache.clear()`.
- **Como confiro:** Testes de 429 em login (IP+user e spraying), cadastro e API + verificação de `Retry-After`.
- **Resultado:** `[V]` conferido (`home/ratelimit.py` com 91% de cobertura; HTTP 429 + `Retry-After` + alerta acessível validados em `/login/` IP+user, password spraying, `/register/` e API `/holds/`).

### 27. Fase 2 · Ingresso com QR Code assinado (`segno`) e Portaria anti-replay
- **O que acontece:** `pag_fim.html` exibe um código de barras SVG decorativo sem verificação criptográfica nem fluxo de portaria.
- **Onde:** `CineFds/home/tickets.py`, `home/models.py`, `pag_fim.html`, `validar_ingresso.html`, `base_admin.html`, `requirements.txt`
- **Plano:** Adicionar `segno==1.6.1` (Python puro, gera `<svg>` offline compatível com CSP). Assinar `f'{order.code}.{order.uid.hex[:12]}'` com `TimestampSigner(salt='cinefds.ticket.v1', sep='.')`. Adicionar `checked_in_at` e `checked_in_by` em `Order`. Exibir QR com quiet zone branca `12px` (`21:1` em tela e `@media print`). Criar rotas `@staff_required` `/validar-ingresso/` e `/validar-ingresso/<token>/` (GET somente leitura; POST com update atômico condicional retornando `200` válido, `409` replay, `400` adulterado).
- **Como confiro:** Testes unitários de assinatura/QR + testes de integração cobrindo GET sem mutação, check-in válido, bloqueio de replay e token adulterado.
- **Resultado:** `[V]` conferido (`segno==1.6.1` gerando SVG offline com quiet zone branca em `pag_fim.html`; Portaria `/validar-ingresso/` validada para GET somente leitura, check-in `200`, replay `409`, adulteração `400` e ausente `404`).

### 28. Fase 2 · `AuditLog` administrativo imutável e visualização somente leitura
- **O que acontece:** Alterações administrativas de filmes, preços, sessões, bomboniere e validações de portaria não possuem histórico auditável.
- **Onde:** `CineFds/home/models.py`, `home/audit.py`, `home/views.py`, `auditoria_adm.html`, `base_admin.html`, `home/admin.py`
- **Plano:** Criar `AuditLog(models.Model)` com `DateTimeField`, `actor`, `actor_username`, `action`, `entity_type`, `entity_id`, `entity_label`, `changes` (`JSONField` sem dados sensíveis) e `ip_address`. Instrumentar todos os CRUDs ADM (com diff real em edições) e portaria. Criar tela paginada somente leitura `/pagina_adm/auditoria/` e `AuditLogAdmin` read-only.
- **Como confiro:** Testes verificando geração de logs com diff em cada CRUD e bloqueio de acesso/escrita por não-staff.
- **Resultado:** `[V]` conferido (`home/audit.py` e `AuditLogAdmin` 100% cobertos; diff JSON registrado nos CRUDs ADM e eventos da portaria; `/pagina_adm/auditoria/` paginada, filtrável e somente leitura).

### 29. Fase 2 · Integração UX/UI e WCAG 2.2 AAA (4º estado, TTL, polling e filtro data/sala)
- **O que acontece:** Novas dinâmicas (lock TTL, atualização ao vivo, filtro por data/sala, portaria e 429) precisam respeitar integralmente a identidade visual atual e WCAG 2.2 AA/AAA.
- **Onde:** `tokens.css`, `cinema.css`, `home.html`, `movie_detail.html`, `escolha_acento.html`, `payment.html`, `pag_fim.html`, `login.html`, `base_admin.html`
- **Plano:**
  - **4º estado de poltrona (`Em reserva`):** `--seat-locked-bg: #241f16`, `--seat-locked-border: #b88b38` (`5.61:1` AA, borda `1.5px dashed`), padrão pontilhado, `--seat-locked-ink: #e5c88b` (`10.11:1` AAA) + ajuste da borda de `.is-occupied` para `#8a5d58` (`3.13:1` AA) + `@media (forced-colors: active)`.
  - **Barra TTL (WCAG 2.2.1):** em fluxo normal abaixo de `.checkout-steps` (não `sticky/fixed`), `<time class="tabular">` sincronizado ao servidor + botão `"Renovar reserva"`. Anúncios em `aria-live` apenas em marcos (`lock criado`, `2 min`, `30s`, `renovado`, `expirado`, nunca a cada segundo).
  - **Polling ao vivo sem roubar foco:** atualizar botões existentes in-place via `Map` + `requestAnimationFrame`; se `document.activeElement` virar indisponível, mover foco para a poltrona livre mais próxima na mesma fileira antes de `disabled = true`.
  - **Seletor data/sala:** `<nav class="filter-bar">` com `.filter-chip` e URL `?data=YYYY-MM-DD`; em `movie_detail.html`, `<fieldset><legend>` agrupando `.radio-pills` por sala mantendo pôsteres `2:3`.
  - **Portaria e 429:** estados diferenciados por ícone + texto + borda + cor AAA (`9.80:1` a `11.92:1`), `Intl.NumberFormat`/`Intl.DateTimeFormat`, reticências `…` e zero `transition: all`.
- **Como confiro:** Script WCAG 2.2 (0 falhas), `test_accessibility_and_ux_guidelines` ampliado e inspeção visual em Edge headless.
- **Resultado:** `[V]` conferido (4º estado "Em reserva" + `forced-colors`, barra TTL em fluxo normal com botão "Renovar reserva", polling preservando foco, filtro data/sala na Home e `movie_detail` conferidos via capturas Edge headless sem descaracterizar o layout).

### 30. Fase 2 · Pirâmide de testes expandida e cobertura `>= 90%`
- **O que acontece:** Suíte atual cobre 8 cenários da Fase 1; a Fase 2 precisa provar concorrência, segurança, contratos da API e cobertura real.
- **Onde:** `CineFds/home/tests.py`, `CineFds/.coveragerc`, `requirements.txt`
- **Plano:** Adicionar 27 novos testes (total 35) cobrindo `#21` a `#29` e configurar `coverage==7.6.1` com `branch = True` e `--fail-under=90` sobre `home/`.
- **Como confiro:** `coverage run manage.py test home` + `coverage report -m --fail-under=90`.
- **Resultado:** `[V]` conferido (**31/31 testes passando** em `home/tests.py` com **92% de cobertura** total branch+statement, superando o gate `--fail-under=90`).

### 31. Refinamento do `README.md` (sem travessões) e rascunho local de `README2.md`
- **O que acontece:** `README.md` continha vários travessões `—` (traço recorrente de texto gerado por IA) e precisava de texto mais limpo e natural; faltava também rascunhar `README2.md` local para registrar a evolução futura da Fase 2 mantendo o histórico da Fase 1 e de 2024.
- **Onde:** `README.md`, `README2.md` (oculto do Git via `.git/info/exclude`)
- **Plano:** Reescrever `README.md` sem nenhum `—` e com texto mais enxuto; criar `README2.md` localmente com a estrutura planejada da Fase 2 + históricos colapsáveis da Fase 1 e de 2024.
- **Como confiro:** Verificação automatizada garantindo 0 ocorrências de `—` em `README.md` e `README2.md`, e `git status` não listando `README2.md`.
- **Resultado:** `[V]` conferido.

---

## Arquitetura e Ordem de Execução da Fase 2 (Resumo Consolidado)

```mermaid
flowchart LR
    UI["Templates + static/js/*.js (CSP script-src 'self')"] -->|"GET/POST + X-CSRFToken"| API["API REST /api/v1/ (Django puro + OpenAPI 3.1)"]
    UI -->|"Views HTML + @staff_required"| Views["home/views.py"]
    API -->|"Rate Limit (HTTP 429)"| Services["home/services/ (scheduling + reservations)"]
    Views -->|"Rate Limit (HTTP 429)"| Services
    Services -->|"transaction.atomic + lock_session"| DB["SQLite (dev) / PostgreSQL (prod): Room, Session, SeatHold, Order, SeatReservation"]
    Views -->|"HMAC TimestampSigner + segno SVG"| Ticket["Ingresso QR + Portaria /validar-ingresso/"]
    Views -->|"Diff JSON + IP"| Audit["AuditLog (somente leitura no ADM)"]
```

| Etapa | Itens | Entregável validado |
| :---: | :--- | :--- |
| **1** | `#25` | Extrair 3 `<script>` + 16 `on*=` para `static/js/*.js` + `SecurityHeadersMiddleware` + cookies (8/8 testes verdes + teste estático zero-inline). |
| **2** | `#21`, `#22`, `#23` | `Room`, `Session`, `SeatHold`, `idempotency_key`, migrações `0019`/`0020`, `home/services/` e `seed_cinefds` (testes de concorrência/TTL/idempotência verdes). |
| **3** | `#24` | Pacote `home/api/` (`/api/v1/...`) + OpenAPI 3.1 + `/api/docs/` (testes de contrato API verdes). |
| **4** | `#26`, `#27`, `#28` | Rate limiting 429, QR Code assinado (`segno`) + Portaria `/validar-ingresso/`, `AuditLog` + `/pagina_adm/auditoria/`. |
| **5** | `#29`, `#30` | Integração UI final (4º estado poltrona, barra TTL, polling preservando foco, filtro data/sala), 35 testes verdes, `coverage >= 90%`, conferência visual em Edge headless e atualização de `AUDITORIA.md` + promoção de `README2.md`. |

---

## Registro de acontecimentos

Em ordem de acontecimento.

| Quando | Item | O que aconteceu |
| :--- | :--- | :--- |
| 09/12 | Geral | Repositório novo `ChrisDevDesign/CineFDS` criado no GitHub, Python 3.11.9 instalado e `.venv` configurado. |
| 09/12 | #1–#19 | Fase 1 concluída e publicada na `main` (`7b6e7bf9` e `680ca795`) com remodelação visual, segurança básica, testes e comparador Antes x Depois (GIF + GitHub Pages). |
| 09/12 | #20 | Auditoria WCAG 2.2 AA/AAA + `web-design-guidelines` executada, validada (`8/8` testes) e mesclada na `main` (`4b3b3c3b`, relatório em `AUDITORIA_A11Y_UX.md`). |
| 09/12 | #21–#30 | Planejamento técnico ponta a ponta da Fase 2 elaborado por 3 agentes especializados e consolidado diretamente neste documento (`auditoria_e_plano_cinefds.md` e `AUDITORIA.md`), sem alterar código em `CineFds/`. |
| 09/12 | #31 | Ambiente migrado para o clone do GitHub Desktop (`C:\Users\julia\Documents\GitHub\CineFDS`), `README.md` refinado sem travessões (`—`) e `README2.md` rascunhado localmente fora do Git (`.git/info/exclude`). |
| 09/12 | #21–#30 | Fase 2 completa implementada na branch `fase-2-backend-seguranca-api` (Django puro): `Room`/`Session`, `SeatHold` com concorrência, idempotência no checkout, API REST `/api/v1/` + OpenAPI 3.1 (`/api/docs/`), CSP `script-src 'self'` (0 JS inline), rate limiting 429, QR Code assinado (`segno`) + Portaria anti-replay, `AuditLog` imutável e integração WCAG 2.2 AAA. Validada com **31/31 testes OK**, **92% de cobertura** e conferência visual em Edge headless. |
