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
- Fase 2 (`#21` a `#30`) e Fase 2.1 (`#32` a `#41`): implementadas, endurecidas a partir da revisão independente do Claude Opus 5.5, testadas (**37/37 testes passando em Django 5.2 LTS**, **91% de cobertura**) e enviadas na branch `fase-2-backend-seguranca-api` aguardando revisão para merge na `main`.
- `README2.md` permanece apenas local (listado em `.git/info/exclude`) até a conclusão da Fase 2.

---

## Painel de acompanhamento

Resumo: **41 `[V]` · 0 `[C]` · 0 `[-]` · 0 `[F]` · 0 `[ ]`** · Fases 1, 2 e 2.1 concluídas (`#1`–`#41`) na branch `fase-2-backend-seguranca-api` · **37/37 testes passando em Django 5.2 LTS** com **91% de cobertura** (`coverage report -m --fail-under=90`) · todas as correções da revisão do **Claude Opus 5.5** aplicadas + Bomboniere completa (8 itens com fotos exclusivas) e Bilheteria completa (3 modalidades, preços por formato de sala e cupons).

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
| 32 | `[V]` | Crítico | **Fase 2.1 (Review Opus 5.5 · C1 + M4) ·** Bloquear criação de sessões/salas por cliente (`ensure=False`) e exigir `POST` em `add_cart`, `remove_cart_item` e `logout` | `home/views.py`, `home/services/scheduling.py`, `base.html`, `home.html`, `cart.html` |
| 33 | `[V]` | Crítico | **Fase 2.1 (Review Opus 5.5 · C2 + M1 + M11) ·** Bloquear venda de sessões passadas `(data, hora) > agora` e revalidar sessão ativa/hold/quantidade sob lock no `finalize` | `home/views.py`, `home/services/scheduling.py`, `home/services/reservations.py`, `home/api/views.py`, `seed_cinefds.py` |
| 34 | `[V]` | Alto | **Fase 2.1 (Review Opus 5.5 · A1 + M2 + M3) ·** `Session` como fonte única (editar filme não apaga sessões), validar sobreposição na sala e proteger filme com pedidos contra cascata | `home/views.py`, `home/forms.py`, `home/models.py`, `home/services/scheduling.py` |
| 35 | `[V]` | Alto | **Fase 2.1 (Review Opus 5.5 · A2 + M10 + API) ·** Anti-DoS de holds (teto total por usuário/sessão, `replace_existing` seguro, vida máxima), `select_for_update(of=('self',))` e higiene REST (`Allow`, `WWW-Authenticate`, CSRF JSON) | `home/services/reservations.py`, `home/api/views.py`, `home/api/errors.py`, `home/static/js/seat-map.js` |
| 36 | `[V]` | Alto | **Fase 2.1 (Review Opus 5.5 · A3) ·** Corrigir extração de IP confiável no `X-Forwarded-For`, não contar logins válidos no bucket IP e adicionar `redis` em `requirements.txt` | `home/ratelimit.py`, `home/views.py`, `projeto/settings.py`, `requirements.txt` |
| 37 | `[V]` | Alto | **Fase 2.1 (Review Opus 5.5 · A4 + M5 + M8) ·** Upgrade para Django 5.2 LTS, settings fail-closed + `SECURE_PROXY_SSL_HEADER`, Portaria validando data/sessão/expiração e `AuditLog` atômico | `requirements.txt`, `projeto/settings.py`, `home/views.py`, `home/tickets.py`, `home/audit.py` |
| 38 | `[V]` | Médio | **Fase 2.1 (Review Opus 5.5 · M7 + Baixos) ·** Swagger UI servido localmente (CSP sem `cdn.jsdelivr.net`), mascarar/limpar `numero_cartao` no erro, unificar `Order.code` e otimizar queries/índices | `home/static/vendor/swagger-ui/`, `api_docs.html`, `middleware.py`, `payment.html`, `models.py`, `views.py` |
| 39 | `[V]` | Alto | **Fase 2.1 (Bomboniere Rica) ·** Gerar imagens exclusivas para todos os itens de comida (zero itens sem foto) + categorias, descrições, badges e filtros interativos na bomboniere | `home/static/img/bomboniere/*`, `home/models.py`, `migrations/0021_*`, `seed_cinefds.py`, `escolha_acento.html`, `cinema.css` |
| 40 | `[V]` | Alto | **Fase 2.1 (Bilheteria Completa) ·** Sistema de compra de ingressos completo: modalidades (Inteira, Meia-entrada com aviso legal, Clube/Promo), preços por formato (2D/3D/IMAX/VIP), cupons de desconto e resumo detalhado | `home/models.py`, `home/views.py`, `home/forms.py`, `home.html`, `movie_detail.html`, `cart.html`, `payment.html`, `pag_fim.html` |
| 41 | `[V]` | Alto | **Fase 2.1 (QA + Documentação) ·** Testes de regressão para todos os achados do Opus 5.5, bomboniere e bilheteria (`coverage >= 90%`), conferência visual Edge headless e ajuste de `README2.md` | `home/tests.py`, `AUDITORIA.md`, `README2.md` |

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

### 32. Fase 2.1 · Bloquear criação de sessões por cliente (`C1`) e exigir `POST` em rotas mutáveis (`M4`)
- **O que acontece:** `add_cart` e `escolha_acento` chamam `resolve_session(..., ensure=True)`, permitindo que qualquer usuário logado crie sessões e salas públicas (inclusive via `GET /add_cart/<uuid>/?showtime=03:17`). Além disso, `add_cart`, `remove_cart_item` e `logout` alteram estado via `GET`, expostos a navegação externa com `SameSite=Lax`.
- **Onde:** `home/views.py`, `home/services/scheduling.py`, `base.html`, `home.html`, `cart.html`, `search_results.html`
- **Plano:** Travar `ensure=False` em todo fluxo de cliente (aceitando apenas sessões reais existentes), aplicar `@require_POST` em `add_cart`, `remove_cart_item`, `update_cart_item` e `logout`, e atualizar os links de "Compra rápida", "Remover" e "Sair" nos templates para `<form method="post">` com `{% csrf_token %}`.
- **Como confiro:** Testes verificando que `GET` em `add_cart`/`remove_cart_item`/`logout` retorna `405`, e que `POST` com horário inexistente nunca cria `Session` nem `Room`.
- **Resultado:** `[V]` conferido (`test_c1_m4_customer_cannot_create_sessions_and_mutating_routes_require_post` verde; `@require_POST` + `ensure=False` em todo fluxo de cliente e formulários POST com CSRF nos templates).

### 33. Fase 2.1 · Bloquear venda de sessões passadas (`C2`) e revalidar estado sob lock no checkout (`M1`, `M11`)
- **O que acontece:** Home, detalhes do filme, API e `resolve_session` listam e aceitam sessões com data/hora já passadas; `finalize_checkout_order` não revalida `session.is_active`, data/hora futura, hold ativo do usuário nem contagem exata de ingressos vs assentos dentro da transação.
- **Onde:** `home/views.py`, `home/services/scheduling.py`, `home/services/reservations.py`, `home/api/views.py`, `seed_cinefds.py`
- **Plano:** Criar filtro compartilhado `upcoming_sessions_qs()` aplicando piso `(session_date > hoje) OR (session_date == hoje AND start_time > hora_atual)` em listagens públicas, API e `resolve_session`; dentro de `finalize_checkout_order` (sob lock), validar sessão ativa e futura, hold próprio válido (quando aplicável), `cart.is_paid == False` e `len(ordered_seats) == cart_obj.total_tickets`. Ajustar `seed_cinefds` para garantir sessões futuras (hoje nos próximos horários + amanhã + depois de amanhã).
- **Como confiro:** Testes com sessões de ontem e de hoje já encerradas retornando bloqueio na compra/API, além de teste desativando sessão no meio do checkout.
- **Resultado:** `[V]` conferido (`upcoming_sessions_qs()` aplicado na Home, `movie_detail`, API e `resolve_session`; `finalize_checkout_order` revalida sessão ativa, data/hora futura, hold ativo do cliente e contagem de assentos sob lock; `test_c2_m1_past_sessions_not_sellable_and_checkout_revalidates_active_session` verde).

### 34. Fase 2.1 · `Session` como fonte única, anti-sobreposição de sala e proteção de exclusão de filme (`A1`, `M2`, `M3`)
- **O que acontece:** Editar qualquer dado de um filme chama `sync_movie_legacy_showtimes`, apagando/desativando sessões criadas manualmente em "Gerenciar sessões"; `SessionForm` permite cadastrar sessões sobrepostas na mesma sala (ex.: 14:00 e 14:05); excluir um filme dispara `CASCADE` em `Session -> SeatReservation`, deixando `Order` pago órfão.
- **Onde:** `home/views.py`, `home/forms.py`, `home/models.py`, `home/services/scheduling.py`
- **Plano:** Remover o sync destrutivo de `editar_filme` (usar sync apenas na criação inicial se `horario1..4` forem preenchidos, mantendo `Session` como fonte única de agenda); adicionar validação de conflito de janela `(start_time, duration_minutes + 15 min)` em `SessionForm.clean()`; impedir exclusão definitiva de filme que possua pedidos vinculados (exibindo mensagem clara no ADM e preservando `Order`/`SeatReservation`).
- **Como confiro:** Testes confirmando que editar sinopse/preço preserva sessões manuais, que sessões sobrepostas na mesma sala são rejeitadas no formulário e que filme com pedido pago não perde suas `SeatReservation`.
- **Resultado:** `[V]` conferido (`editar_filme` não apaga mais sessões manuais; `SessionForm.clean()` valida conflito com `duration_minutes + 15 min`; exclusão de filme com pedidos pagos bloqueada; `test_a1_m2_m3_edit_movie_preserves_sessions_overlap_blocked_and_movie_delete_protected` verde).

### 35. Fase 2.1 · Anti-DoS de holds, lock `of=('self',)` e contrato REST (`A2`, `M10`, API e JS)
- **O que acontece:** Na API `POST /holds/`, o cliente pode enviar `replace_existing: false` (e `bool("false")` vira `True`) e travar todas as poltronas da sala indefinidamente renovando o TTL; `select_for_update()` sem `of=('self',)` trava `Movie` e `Room` no Postgres; respostas `405`/`401` carecem de headers `Allow`/`WWW-Authenticate`, falhas CSRF na API voltam em HTML, e `seat-map.js` não cancela requisições antigas de hold.
- **Onde:** `home/services/reservations.py`, `home/api/views.py`, `home/api/errors.py`, `home/static/js/seat-map.js`
- **Plano:** Impor teto global de 10 poltronas ativas por usuário por sessão e vida absoluta máxima de 30 minutos a partir do `created_at` do hold; validar `replace_existing` estritamente como `bool` (ou sempre substituir por padrão na UI); alterar `lock_session` para `select_for_update(of=('self',))`; enviar `Allow` em `405` e `WWW-Authenticate` em `401`; adicionar `AbortController` / contador de sequência em `seat-map.js`.
- **Como confiro:** Testes de teto de 10 holds por usuário/sessão, limite de renovação, parsing de `replace_existing` inválido e headers `Allow`/`WWW-Authenticate`.
- **Resultado:** `[V]` conferido (`SEAT_HOLD_MAX_PER_USER=10`, `SEAT_HOLD_MAX_LIFETIME_SECONDS=1800`, `select_for_update(of=('self',))`, `replace_existing` booleano estrito, `Allow`/`WWW-Authenticate`, `csrf_failure_view` JSON em `/api/*`, `AbortController` em `seat-map.js`; `test_a2_hold_dos_protection_strict_bool_and_headers` verde).

### 36. Fase 2.1 · Rate limit confiável com proxy XFF, contagem só de falhas no login e Redis (`A3`)
- **O que acontece:** `get_client_ip()` usa o primeiro IP do `X-Forwarded-For` (falsificável pelo cliente quando confiado); o bucket `login_ip` conta logins bem-sucedidos (pode travar todo um escritório atrás de NAT/proxy); `settings.py` referencia `RedisCache` mas `redis` não está no `requirements.txt`.
- **Onde:** `home/ratelimit.py`, `home/views.py`, `projeto/settings.py`, `requirements.txt`, `requirements-dev.txt`
- **Plano:** Implementar extração da direita para a esquerda em `X-Forwarded-For` baseada em `RATELIMIT_TRUSTED_PROXY_COUNT` (default 1 quando `TRUST_XFF=True`); mover `record_rate_hit('login_ip', ...)` para registrar apenas tentativas inválidas (ou checar `is_rate_limited` antes e incrementar apenas na falha); adicionar `redis>=5.0,<6.0` ao `requirements.txt` e mover `coverage` para `requirements-dev.txt`.
- **Como confiro:** Testes simulando header `X-Forwarded-For` falsificado na esquerda, 25 logins bem-sucedidos sem disparar 429 e validação de dependências.
- **Resultado:** `[V]` conferido (XFF direita-para-esquerda via `RATELIMIT_TRUSTED_PROXY_COUNT`, bucket `login_ip` contabilizando apenas falhas, `redis>=5.0,<6.0` instalado em `requirements.txt` e `coverage` movido para `requirements-dev.txt`; `test_a3_valid_logins_do_not_exhaust_ip_bucket_and_m5_portaria_expiry` verde).

### 37. Fase 2.1 · Django 5.2 LTS, settings fail-closed, Portaria rigorosa e `AuditLog` atômico (`A4`, `M5`, `M8`)
- **O que acontece:** `Django==5.0.4` já atingiu EOL; sem `TARGET_ENV`, `settings.py` cai em `DEBUG=True` e `SECRET_KEY` hardcoded; sem `SECURE_PROXY_SSL_HEADER`, URLs do QR atrás de proxy TLS saem em `http://`; Portaria aceita ingresso de sessão passada/desativada e token nunca expira; `AuditLog` é gravado fora da transação da mutação.
- **Onde:** `requirements.txt`, `projeto/settings.py`, `home/views.py`, `home/tickets.py`, `home/audit.py`
- **Plano:** Atualizar para **Django 5.2 LTS** (`Django>=5.2,<5.3`); endurecer `settings.py` (produção exige `SECRET_KEY` explícita via env, `SECURE_PROXY_SSL_HEADER` habilitado em prod independente do redirect, `whitenoise.runserver_nostatic` acima de `staticfiles`); definir `TICKET_TOKEN_MAX_AGE` (ex.: 30 dias) e validar na Portaria se a sessão não foi encerrada há mais de 1 dia ou cancelada; envolver mutações ADM + `log_admin_action` em `transaction.atomic()`.
- **Como confiro:** `manage.py check`, suíte completa rodando em Django 5.2 LTS e testes da Portaria rejeitando ingresso expirado/cancelado e de settings de produção.
- **Resultado:** `[V]` conferido (**Django 5.2.20 LTS** instalado e testado, settings fail-closed sob WSGI/prod, `SECURE_PROXY_SSL_HEADER` ativo em prod, `whitenoise.runserver_nostatic` antes de `staticfiles`, `TICKET_TOKEN_MAX_AGE=30d`, Portaria bloqueando ingressos expirados/cancelados e `AuditLog` atômico).

### 38. Fase 2.1 · Swagger UI local sob CSP fechada e higiene de pagamento/banco (`M7`, Baixos)
- **O que acontece:** `/api/docs/` libera todo `cdn.jsdelivr.net` na CSP sem SRI e versão fixa; `payment.html` reexibe `numero_cartao` preenchido após erro de validação; geração de `Order.code` está duplicada; `SeatReservation` e `AuditLog` possuem índices redundantes; `home` faz duas consultas completas de filmes.
- **Onde:** `home/static/vendor/swagger-ui/`, `api_docs.html`, `middleware.py`, `payment.html`, `models.py`, `views.py`
- **Plano:** Baixar `swagger-ui-bundle.js` e `swagger-ui.css` (versão exata 5.x) para `home/static/vendor/swagger-ui/` e remover `https://cdn.jsdelivr.net` da `API_DOCS_CSP` (mantendo `script-src 'self'` em todo o site!); não devolver `numero_cartao` no contexto de erro em `payment.html`; centralizar geração de `Order.code`; enxugar queries duplicadas na `home` e remover índices redundantes na migração `0021`.
- **Como confiro:** Teste confirmando ausência de `cdn.jsdelivr.net` na CSP de `/api/docs/`, inspeção visual do Swagger local em Edge headless e teste garantindo que `numero_cartao` não retorna no HTML em erro de validação.
- **Resultado:** `[V]` conferido (Swagger UI 5.18.2 servido em `home/static/vendor/swagger-ui/`, `cdn.jsdelivr.net` removido da CSP, `numero_cartao` nunca reexibido em erro, `Order.code` unificado em `Order.save()`, query duplicada na Home e índices redundantes removidos na migração `0021`).

### 39. Fase 2.1 · Bomboniere completa com imagens exclusivas, categorias e descrições
- **O que acontece:** Apenas 2 dos 6 itens de bomboniere tinham foto (`pipoca-demo.jpg`) e os outros 4 exibiam um ícone genérico; o modelo `Comida` não possui categoria, descrição nem destaque visual, deixando a área da bomboniere pobre.
- **Onde:** `home/static/img/bomboniere/*`, `home/models.py`, `migrations/0021_*`, `seed_cinefds.py`, `home/forms.py`, `escolha_acento.html`, `adicionar_comida.html`, `cinema.css`
- **Plano:** Gerar fotos de estúdio coesas com a estética do cinema (fundo escuro quente, iluminação cinematográfica, sem visual genérico de IA) para **8 itens completos** da bomboniere (Pipoca Grande na Manteiga, Balde Caramelo Especial, Combo CineFDS, Combo Casal IMAX, Nachos com Cheddar Quente, Hot Dog Gourmet, Refrigerante 700ml, Água Mineral 500ml) salvos em `home/static/img/bomboniere/`. Adicionar campos `categoria`, `descricao`, `destaque` e `imagem_estatica` em `Comida` com propriedade `image_url` (prioriza upload `imagem.url` e usa fallback `static/img/bomboniere/...`). Enriquecer `escolha_acento.html` com filtros por categoria (`Todos`, `Combos`, `Pipocas`, `Salgados`, `Bebidas`), cards com foto maior (`88x88`), descrição, selo "Mais pedido" / "Combo" e feedback claro de seleção.
- **Como confiro:** Migração `0021` + `seed_cinefds` + testes verificando `image_url` preenchida em 100% dos itens + inspeção visual em Edge headless da tela de assentos e bomboniere.
- **Resultado:** `[V]` conferido (8 fotos de estúdio otimizadas em `home/static/img/bomboniere/`, modelo `Comida` enriquecido com `categoria`, `descricao`, `destaque` e `imagem_estatica`, filtros de categoria em `escolha_acento.html` e conferência visual aprovada em Edge headless com 100% dos 8 itens com imagem).

### 40. Fase 2.1 · Sistema de compra de ingressos mais completo (modalidades, preços por formato e cupons)
- **O que acontece:** A compra hoje oferece apenas Inteira/Meia com preço único por filme, sem diferenciar o valor por formato de sala (2D, 3D, IMAX, VIP), sem modalidade Clube/Promocional, sem cupom de desconto e com resumo simples.
- **Onde:** `home/models.py`, `home/views.py`, `home/forms.py`, `home/services/reservations.py`, `home.html`, `movie_detail.html`, `cart.html`, `payment.html`, `pag_fim.html`, `seed_cinefds.py`
- **Plano:**
  - Configurar preços diferenciados realistas por formato de sala (`price_override` no `seed_cinefds` para salas 3D, IMAX e VIP) e exibir badge de formato (`2D`, `3D`, `IMAX`, `VIP`) na programação, detalhes e ingresso.
  - Expandir `CartItems` com 3 modalidades de ingresso: **Inteira** (100%), **Meia-entrada** (50%, com aviso acessível da Lei da Meia-Entrada para estudante/idoso/PCD) e **Clube CineFDS** (80% / 20% off).
  - Criar modelo `Coupon` (código único, desconto percentual ou fixo, ativo, validade e limite de uso) com seed de cupons demonstrativos (`CINE10` 10% off, `ESTREIA15` 15% off), formulário de aplicação/remoção de cupom no carrinho (`cart.html`) e persistência do desconto em `Order` (`coupon_code`, `discount_amount`, `subtotal_amount`).
  - Exibir o detalhamento completo (ingressos por modalidade, bomboniere, desconto de cupom e total final) no carrinho, no pagamento e no ingresso digital.
- **Como confiro:** Testes ponta a ponta com Inteira + Meia + Clube + cupom válido/inválido/expirado + bomboniere + validação de valores exatos no `Order` e na tela do ingresso.
- **Resultado:** `[V]` conferido (preços diferenciados por formato 2D/3D/IMAX/VIP + filtros de formato na Home, 3 modalidades de ingresso com aviso da Lei da Meia-Entrada, modelo `Coupon` com `CINE10` e `ESTREIA15` no carrinho/pagamento/ingresso; `test_bomboniere_images_complete_and_full_ticketing_with_clube_and_coupon` verde e conferido em Edge headless).

### 41. Fase 2.1 · Regressão completa, cobertura `>= 90%`, validação visual e revisão de `README2.md`
- **O que acontece:** Novos fluxos e correções do review do Claude Opus 5.5 precisam de provas automatizadas, cobertura `>= 90%`, validação visual e alinhamento honesto do `README2.md`.
- **Onde:** `home/tests.py`, `AUDITORIA.md`, `README2.md`
- **Plano:** Escrever testes de regressão específicos para cada item `#32`–`#40`, rodar `coverage run manage.py test home -v 2` + `coverage report -m --fail-under=90`, validar telas renderizadas em Edge headless (Home, Detalhes com 3 modalidades e salas 2D/3D/IMAX/VIP, Assentos + Bomboniere com todas as fotos, Carrinho com cupom, Pagamento, Ingresso e `/api/docs/` local) e atualizar `AUDITORIA.md` + `README2.md`.
- **Como confiro:** 100% dos testes verdes, `coverage >= 90%`, capturas inspecionadas sem falhas e `git push` na branch `fase-2-backend-seguranca-api`.
- **Resultado:** `[V]` conferido (**37/37 testes passando** em Django 5.2.20 LTS com **91% de cobertura**, capturas em Edge headless aprovadas para Home/Bomboniere, Detalhes IMAX/3 modalidades e `/api/docs/` local, e `README2.md` atualizado com terminologia alinhada ao review).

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
| 09/12 | #32–#41 | Avaliação técnica independente concluída pelo **Claude Opus 5.5** (`antigravity/claude-opus-5-5`, nota 6,5/10), levantando achados críticos/altos/médios (`C1`, `C2`, `A1`–`A4`, `M1`–`M11`). Aberta a rodada **Fase 2.1 (`#32`–`#41`)** incorporando todas as correções do review + bomboniere completa com imagens exclusivas para todos os itens + sistema de compra de ingressos completo (modalidades, preços por formato de sala e cupons). |
| 09/12 | #32–#41 | **Fase 2.1 concluída** na branch `fase-2-backend-seguranca-api`: todas as correções críticas/altas/médias do review do Claude Opus 5.5 aplicadas, upgrade para **Django 5.2.20 LTS**, Swagger UI local sob CSP `script-src 'self'`, 8 fotos exclusivas na bomboniere (com categorias/descrições/filtros) e bilheteria completa (Inteira/Meia/Clube CineFDS, preços 2D/3D/IMAX/VIP e cupons `CINE10`/`ESTREIA15`). Validada com **37/37 testes OK**, **91% de cobertura** e capturas em Edge headless. |
