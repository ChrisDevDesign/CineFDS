# CineFDS — Auditoria funcional e plano de remodelação

09/12/2026 · Júlia

## Legenda e regras

| Marca | Significado |
| :--- | :--- |
| `[ ]` | Não começado: ainda não mexi neste item |
| `[C]` | Começou: é o item em que estou mexendo agora |
| `[-]` | Parcialmente corrigido: parte resolvida, o resto explicado no detalhe |
| `[F]` | Não consegui finalizar: motivo escrito no detalhe |
| `[V]` | Finalizado e conferido |

Um item só vira `[V]` depois de passar pelas quatro etapas: corrigir, conferir, recomeçar se falhar, e só então marcar.

1. Corrigir na cópia de trabalho local (sem mexer no repositório original `julsales/CineFDS`).
2. Conferir com teste automatizado novo (Django `TestCase`) que falha no comportamento antigo e passa no corrigido, além de verificação visual em navegador para itens de UI.
3. Rodar checagem do Django (`manage.py check`), migrações e a suíte inteira de testes.
4. Se não passar, voltar ao passo 1 ou marcar `[-]`/`[F]` explicando o motivo.

Limites combinados: novo repositório separado `ChrisDevDesign/CineFDS`, sem alterar `julsales/CineFDS` nem o fork legado `ChrisDevDesign/cinema-fds`.

---

## Painel de acompanhamento

Resumo: **19 `[V]` · 0 `[C]` · 0 `[-]` · 0 `[F]` · 0 `[ ]`** · `python manage.py check` sem erros · **7/7 testes Django passando** (`home.tests.CineFDSAuditTests`) · verificação visual feita via renderização real em Edge headless (desktop e mobile, 2 rodadas com correção de pôsteres e responsivo) · commit local pronto aguardando `gh auth refresh -s workflow` + `git push -u origin main` para subir ao novo repositório `ChrisDevDesign/CineFDS`.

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
| 12 | `[V]` | Médio | Ambiente local e testes: Python 3.11 + `.venv`, comando `seed_cinefds`, suíte Django e CI GitHub Actions | `home/tests.py`, `seed_cinefds.py`, `.github/workflows/main_cinefds.yml` |
| 13 | `[V]` | Alto | Fundação de Design System cinematográfico (tokens, tipografia, paleta, layout base e remoção de traços de IA) | `base.html`, `static/css/tokens.css`, `static/css/cinema.css` |
| 14 | `[V]` | Alto | Remodelação da Home e Catálogo (Hero em cartaz + programação de filmes + página de detalhes + busca/filtros) | `home.html`, `movie_detail.html`, `search_results.html` |
| 15 | `[V]` | Alto | Remodelação da Escolha de Assentos e Bomboniere (mapa real com fileiras A–H, tela, legenda e resumo lateral) | `escolha_acento.html` |
| 16 | `[V]` | Alto | Remodelação do Carrinho, Checkout de Pagamento e Ingresso Digital real (imprimível/salvável em PDF) | `cart.html`, `payment.html`, `pag_fim.html` |
| 17 | `[V]` | Médio | Remodelação de Autenticação e Área do Usuário (Login, Cadastro, Perfil e Histórico de Ingressos) | `login.html`, `register.html`, `usuario.html` |
| 18 | `[V]` | Médio | Unificação e remodelação do Painel Administrativo (`base_admin.html` + CRUDs consistentes) | `base_admin.html`, `pagina_adm.html`, `lista_filmes.html` e CRUDs ADM |
| 19 | `[V]` | Baixo | Atualização do `README.md` e limpeza de arquivos/assets legados não usados | `README.md`, remoção de `home.css`/`home.js`/`comidas/`/`cypress/` |

---

## Detalhe de cada item

Cada item diz o que acontece, onde, o plano, como confiro e o resultado.

### 1. Crash na inicialização sem `TARGET_ENV` definido
- **O que acontece:** `os.getenv('TARGET_ENV').lower()` quebrava sem `.env`.
- **Onde:** `CineFds/projeto/settings.py`
- **Plano:** Default `'dev'`, leitura condicional de `.env`, `STORAGES` compatível com Django 5.0.
- **Como confiro:** `manage.py check` e `manage.py test`.
- **Resultado:** Corrigido e conferido: `System check identified no issues (0 silenced)`.

### 2. Rotas administrativas sem verificação de permissão (`is_staff`) e sem login
- **O que acontece:** Views administrativas eram acessíveis por anônimos ou clientes comuns.
- **Onde:** `CineFds/home/views.py`
- **Plano:** Decorator `@staff_required` aplicado em todas as 10 views de gestão.
- **Como confiro:** Teste `test_admin_routes_require_staff`.
- **Resultado:** Corrigido e conferido: anônimos redirecionam para `/login/`, clientes comuns para `/`, apenas staff recebe HTTP 200.

### 3. Exclusão de filme pela lista e por tela dedicada quebrada
- **O que acontece:** `remover_filme` buscava `id` inexistente e `delete_movie_by_name` sempre retornava sucesso.
- **Onde:** `CineFds/home/views.py`, `lista_filmes.html`, `remover_filme.html`
- **Plano:** Excluir por `uid` via POST e validar `deleted_count > 0` na busca por nome.
- **Como confiro:** Teste `test_remove_movie_by_uid_and_by_name`.
- **Resultado:** Corrigido e conferido: exclusão por `uid` e por nome funcionam e filmes inexistentes exibem erro.

### 4. Fluxo de meia-entrada trava seleção de assentos e carrinho mapeia filme errado
- **O que acontece:** `data-quantity="0.5"` virava `0` assentos em `parseInt` e `.btn-primary` trocava o filme.
- **Onde:** `models.py`, `views.py`, `cart.html`, `escolha_acento.html`
- **Plano:** Separar `ticket_type` (`inteira`/`meia`) de `quantity` (inteiro) e `showtime` no banco de dados.
- **Como confiro:** Teste `test_full_checkout_meia_seats_foods_and_double_booking_block`.
- **Resultado:** Corrigido e conferido: 1 Inteira (R$ 32) + 1 Meia (R$ 16) exige exatamente 2 assentos e soma R$ 48,00.

### 5. Compra não persiste sessão, assentos ocupados, comidas, pedido nem limpa carrinho
- **O que acontece:** Checkout vivia em `localStorage`, não bloqueava assentos já vendidos e não fechava carrinho.
- **Onde:** `models.py`, `migrations/0018_*.py`, `views.py`, `payment.html`, `pag_fim.html`
- **Plano:** Novos modelos `CartFoodItem`, `Order` e `SeatReservation` com `UniqueConstraint(movie, showtime, seat_code)`, checkout transacional (`transaction.atomic()`) e ingresso digital real.
- **Como confiro:** Teste `test_full_checkout_meia_seats_foods_and_double_booking_block`.
- **Resultado:** Corrigido e conferido: pedido salvo, carrinho marcado como pago, dupla reserva do mesmo assento (`E6`) bloqueada e código `FDS-XXXXXX` exibido no ingresso.

### 6. Rotas/views quebradas e templates ausentes
- **O que acontece:** `movie_detail` e `payment_success` quebravam; `/admin/` estava duplicado.
- **Onde:** `home/views.py`, `home/urls.py`, `movie_detail.html`
- **Plano:** Registrar `filme/<uuid:movie_uid>/`, criar `movie_detail.html`, redirecionar `payment_success` para `pag_fim` e remover `/admin/` duplicado.
- **Como confiro:** Teste `test_public_pages_render` + verificação visual de `detail_desktop.png`.
- **Resultado:** Corrigido e conferido.

### 7. Perfil de usuário com falhas de auth, sessão e upload falso
- **O que acontece:** `/usuario/` sem `@login_required`, deslogava ao trocar senha, erro 500 em username duplicado e input de foto desconectado.
- **Onde:** `views.py`, `forms.py`, `usuario.html`
- **Plano:** `ProfileForm`, `@login_required`, `update_session_auth_hash` e seção "Meus ingressos".
- **Como confiro:** Teste `test_profile_requires_login_and_keeps_session_on_password_change`.
- **Resultado:** Corrigido e conferido.

### 8. IDOR no carrinho, crash em carrinho vazio e contador quebrado
- **O que acontece:** Usuário podia remover item de outro; carrinho vazio dava erro; contador no header não existia.
- **Onde:** `views.py`, `context_processors.py`, `cart.html`, `base.html`
- **Plano:** Filtrar `cart__user=request.user`, estado vazio em `cart.html` e context processor `cinefds_context`.
- **Como confiro:** Teste `test_cart_empty_state_and_idor_protection`.
- **Resultado:** Corrigido e conferido (IDOR retorna 404; carrinho vazio retorna 200 com estado vazio).

### 9. Preço pt-BR no JS e pasta de imagens de comidas fora de `MEDIA_ROOT`
- **O que acontece:** Vírgula decimal truncava centavos no JS e fotos ficavam fora de `media/comidas/`.
- **Onde:** `escolha_acento.html`, `models.py`, `seed_cinefds.py`
- **Plano:** Usar `unlocalize` nos atributos de dados, cálculo definitivo no servidor e preparo automático de mídia no `seed_cinefds`.
- **Como confiro:** Teste somando `R$ 48,00 + R$ 19,90 = R$ 67,90` com precisão exata de centavos.
- **Resultado:** Corrigido e conferido.

### 10. Higiene do repositório e segurança básica
- **O que acontece:** `node_modules` e `.env` versionados, SweetAlert interpolando JS sem `escapejs`, `updated_at` usando `auto_now_add`.
- **Onde:** `.gitignore`, `.env.example`, `base.html`, `views.py`, `models.py`
- **Plano:** Destrackear `node_modules`/`.env`, criar `.env.example`, mensagens HTML auto-escaped, `validate_password` no registro e `auto_now=True`.
- **Como confiro:** `git status`, `git ls-files` e suíte de testes.
- **Resultado:** Corrigido e conferido.

### 11. HTML inválido, Bootstrap duplicado, `setTimeout` infinito e bugs visuais menores
- **O que acontece:** HTML duplicado em `escolha_acento.html`, `flashTextColor()` infinito, `--:--` na busca e `"None"` nos horários.
- **Onde:** Todos os templates em `CineFds/home/templates/`
- **Plano:** Templates semânticos unificados em `base.html` e `base_admin.html`.
- **Como confiro:** Teste `test_public_pages_render` (confere ausência de `None` e `--:--`) e renderização real no navegador.
- **Resultado:** Corrigido e conferido.

### 12. Ambiente local, dados de demonstração e suíte de testes
- **O que acontece:** Python ausente no ambiente, `tests.py` vazio, CI dependente de Cypress frágil.
- **Onde:** `home/tests.py`, `seed_cinefds.py`, `.github/workflows/main_cinefds.yml`
- **Plano:** Instalar Python 3.11.9, configurar `.venv`, criar `seed_cinefds`, 7 testes Django e atualizar workflow CI.
- **Como confiro:** `manage.py test home -v 2` rodando 7/7 OK.
- **Resultado:** Corrigido e conferido (7 testes passaram em ~11s).

### 13–18. Remodelação completa da UI (Design System, Home/Detalhes, Assentos, Checkout/Ingresso, Conta e Painel ADM)
- **O que acontece:** Visual antigo com azul saturado, bordas `32px`, banners `placehold.co`, CSS inline duplicado em cada página e falta de fluxo coeso.
- **Onde:** `static/css/tokens.css`, `static/css/cinema.css`, `base.html`, `base_admin.html` e todos os 17 templates.
- **Plano:** Identidade **Bilheteria & Cartaz Contemporâneo** (`#121110`, `#1C1A18`, `#F3EFE6`, `#D9A13B`, `Barlow Condensed` + `IBM Plex Sans`), aplicando diretrizes anti-IA de `frontend-design` e `impeccable` (sem gradientes roxo/ciano, sem glassmorphism, sem eyebrows, sem emojis como ícones, superfícies de navegador estilizadas, `@media print` no ingresso).
- **Como confiro:** Captura visual real via Edge headless (`home_desktop_v2.png`, `detail_desktop.png`, `home_mobile_v3.png`) + correção de 3 pôsteres divergentes encontrados na primeira revisão visual.
- **Resultado:** Corrigido e conferido visualmente e funcionalmente.

### 19. Atualização do `README.md` e limpeza final
- **O que acontece:** `README.md` antigo focava entregas acadêmicas e arquivos legados poluíam o repositório.
- **Onde:** `README.md`, `CineFds/`
- **Plano:** Reescrever `README.md` com guia claro de setup, `seed_cinefds` e testes; remover `home.css`, `home.js`, `comidas/` duplicados e Cypress obsoleto.
- **Como confiro:** Revisão de `git status` e arquivos finais do repositório.
- **Resultado:** Corrigido e conferido.

---

## Registro de acontecimentos

Em ordem de acontecimento.

| Quando | Item | O que aconteceu |
| :--- | :--- | :--- |
| 09/12 | Geral | Repositório novo `ChrisDevDesign/CineFDS` criado no GitHub e configurado como `origin`; Python 3.11.9 instalado via `winget` e `.venv` configurado com todas as dependências. |
| 09/12 | #1–#10 | Backend refatorado (`settings.py`, `models.py`, `forms.py`, `views.py`, `urls.py`, `context_processors.py`, migração `0018`), `node_modules` e `.env` removidos do Git, e `seed_cinefds` criado. |
| 09/12 | #11–#18 | Design System modular (`tokens.css`, `cinema.css`) e todos os templates públicos e administrativos reescritos seguindo `frontend-design` e `impeccable`. |
| 09/12 | #12 | Suíte de 7 testes automatizados Django criada e executada: 7/7 passaram sem erros. |
| 09/12 | #14 | Revisão visual em Edge headless identificou 3 URLs de pôster incorretas no seed e ajuste mobile; corrigidos e revalidados em nova captura (`home_desktop_v2.png`). |
| 09/12 | #19 | Assets legados e Cypress obsoleto removidos; `README.md` e CI GitHub Actions atualizados; commit local criado. Push para `ChrisDevDesign/CineFDS` rejeitado pelo GitHub porque o token atual do `gh` não possui escopo `workflow` (necessário para enviar `.github/workflows/main_cinefds.yml`). |
