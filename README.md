# CineFDS

<div align="center">

![Tamanho do repositório](https://img.shields.io/github/repo-size/ChrisDevDesign/CineFDS?style=for-the-badge&color=D9A13B)
![Linguagens](https://img.shields.io/github/languages/count/ChrisDevDesign/CineFDS?style=for-the-badge&color=1C1A18)
![Django](https://img.shields.io/badge/Django-5.2_LTS-092E20?style=for-the-badge&logo=django&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)

<br>

<a href="https://chrisdevdesign.github.io/CineFDS/" title="Abrir comparador interativo Antes e Depois">
  <img src="Imagens/antes-e-depois.gif" width="880" alt="Comparação animada entre a versão original de 2024 e a versão atual do CineFDS">
</a>

<sub>
  <strong>Comparador interativo:</strong> <a href="https://chrisdevdesign.github.io/CineFDS/">arraste manualmente a divisória entre 2024 e a versão atual</a>
</sub>

<br><br>

**Sistema de bilheteria de cinema em Django 5.2 LTS com reservas concorrentes, API REST, segurança aplicada e acessibilidade WCAG 2.2.**

</div>

---

## Sobre a evolução do projeto

O **CineFDS** começou em 2024 como um projeto acadêmico na CESAR School, escrito manualmente em Django no início da minha formação. Em vez de arquivar o código antigo, revisitei o projeto em etapas documentadas para mostrar minha evolução em produto, design de interface, acessibilidade e engenharia de back-end:

1. **Fase 1 (Remodelação Visual e Acessibilidade):** novo sistema visual de bilheteria (*Bilheteria e Cartaz Contemporâneo*), correção dos fluxos quebrados, marca vetorial própria e auditoria WCAG 2.2 AA/AAA.
2. **Fase 2 e 2.1 (Back-end Transacional, API REST, Segurança e Experiência Completa):** modelagem relacional de salas e sessões (2D, 3D, IMAX e VIP), reserva temporária de poltronas com controle de concorrência e proteção anti-DoS, checkout idempotente, API REST documentada em OpenAPI 3.1 (Swagger local), CSP sem scripts inline, rate limiting endurecido, ingresso com QR Code assinado, portaria anti-replay, auditoria somente leitura no painel, bomboniere completa com 8 itens fotografados e fluxo completo de compra com modalidades e cupons.

---

## Destaques técnicos

### 1. Modelagem SQL, concorrência e checkout idempotente
- **Salas (`Room`) e Sessões (`Session`):** agenda relacional com formatos (`2D Padrão`, `3D`, `IMAX`, `VIP`), preços diferenciados por formato, filtro estrito de sessões futuras, validação anti-sobreposição na sala (`duration_minutes + 15 min`) e fase expand concluída preservando o histórico de pedidos.
- **Reserva temporária (`SeatHold` com TTL de 10 min):** lock transacional (`transaction.atomic` + `select_for_update(of=('self',))` no PostgreSQL e retry controlado no SQLite), teto de 10 poltronas por usuário/sessão com vida máxima absoluta de 30 min (anti-DoS), barra de contagem regressiva acessível com botão de renovação (WCAG 2.2.1) e atualização ao vivo do mapa preservando o foco de teclado.
- **Checkout idempotente (`idempotency_key`):** proteção contra duplo clique, F5 no envio do pagamento e requisições simultâneas, com revalidação sob lock de sessão ativa/futura, hold próprio válido e contagem exata de assentos.

### 2. Bilheteria e Bomboniere completas
- **Modalidades de ingresso e cupons:** 3 modalidades de ingresso (**Inteira**, **Meia-entrada** com resumo acessível da Lei 12.933/2013 e **Clube CineFDS** com 20% off), filtros por data, formato de sala e gênero, além de cupons promocionais validados no servidor (`CINE10` e `ESTREIA15`).
- **Bomboniere:** 8 itens cadastrados com fotos exclusivas, categorias (`Combos`, `Pipocas`, `Salgados`, `Bebidas`), descrições, selos de destaque e filtros interativos na etapa de escolha de assentos.

### 3. API REST e OpenAPI 3.1 (Django puro)
- Endpoints JSON padronizados em `/api/v1/`:
  - `GET /api/v1/filmes/` (busca, filtro por gênero/data, ordenação por whitelist e paginação)
  - `GET /api/v1/sessoes/<uid>/assentos/` (estado ao vivo das poltronas: livre, ocupada ou em reserva)
  - `POST` e `DELETE /api/v1/sessoes/<uid>/holds/` (criação, renovação com limite e liberação de reserva temporária)
  - `GET /api/v1/reservas/` (histórico autenticado do usuário com isolamento anti-IDOR)
- Esquema em `/api/v1/openapi.json` e Swagger UI servido localmente em `/api/docs/` (zero dependência de CDN externo).

### 4. Segurança aplicada, rastreabilidade e qualidade
- **CSP sem scripts inline (`script-src 'self'`):** todo JavaScript organizado em módulos estáticos externos com `json_script`, Swagger UI local, `Permissions-Policy`, `Referrer-Policy`, `X-Content-Type-Options`, cookies endurecidos, settings fail-closed em produção e `POST` obrigatório em todas as rotas que alteram estado.
- **Rate limiting (HTTP 429):** proteção contra força bruta em `/login/` (sem penalizar logins válidos no bucket IP e com extração confiável da direita para a esquerda em `X-Forwarded-For`), `/register/` e escrita na API, com `Retry-After` e suporte a Redis em produção.
- **Ingresso com QR Code assinado:** geração offline de QR SVG (`segno`) com assinatura HMAC (`TimestampSigner` com expiração configurável) e tela de portaria (`/validar-ingresso/`) com check-in atômico que bloqueia adulteração, sessão cancelada/expirada e reentrada (`HTTP 409`).
- **AuditLog somente leitura no painel:** registro atômico com diff JSON de criação, edição, exclusão e eventos da portaria, filtrável e paginado em `/pagina_adm/auditoria/`.
- **Qualidade mensurável:** **37 testes automatizados em Django 5.2 LTS** (incluindo concorrência em múltiplas threads, anti-DoS, idempotência, rate limiting, QR/portaria, headers/CSP, API e acessibilidade) com **91% de cobertura** (`coverage report -m --fail-under=90`).

### Capturas da versão atual

#### Detalhes do filme, salas 2D/IMAX e 3 modalidades de ingresso
![Detalhes do filme com salas 2D e IMAX e 3 modalidades de ingresso](Imagens/fase2-detalhes.png)

#### Bomboniere CineFDS completa
![Bomboniere CineFDS com 8 itens fotografados, categorias e destaques](Imagens/fase2-bomboniere.png)

#### Documentação interativa da API REST (OpenAPI 3.1 local)
![Documentação interativa da API REST do CineFDS em OpenAPI 3.1](Imagens/fase2-api-docs.png)

Os relatórios completos de engenharia, segurança e acessibilidade estão em [AUDITORIA.md](AUDITORIA.md) e [AUDITORIA_A11Y_UX.md](AUDITORIA_A11Y_UX.md).

---

## Como rodar localmente

### Pré-requisitos
- Python 3.11+

### Instalação e execução

```bash
git clone https://github.com/ChrisDevDesign/CineFDS.git
cd CineFDS/CineFds
python -m venv .venv
```

Ative o ambiente virtual:
- **Windows (PowerShell):** `.\.venv\Scripts\Activate.ps1`
- **Linux / macOS:** `source .venv/bin/activate`

Instale as dependências, rode as migrações, popule os dados de demonstração e suba o servidor:

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_cinefds
python manage.py runserver
```

Acesse:
- **Site:** `http://127.0.0.1:8000/`
- **API Docs (OpenAPI 3.1):** `http://127.0.0.1:8000/api/docs/`
- **Painel ADM / Portaria / Auditoria:** `http://127.0.0.1:8000/pagina_adm/`

**Contas e cupons criados pelo `seed_cinefds`:**
- **Administrador (`/pagina_adm/`):** usuário `adm123`, senha `admin123`
- **Cliente (`/usuario/`):** usuário `cliente`, senha `cinema123`
- **Cupons no carrinho:** `CINE10` (10% off) e `ESTREIA15` (15% off acima de R$ 50,00)

### Testes e cobertura

```bash
pip install -r requirements-dev.txt
coverage run manage.py test home -v 2
coverage report -m --fail-under=90
```

---

## Histórico das fases anteriores

<details>
  <summary>Fase 1: Remodelação visual, identidade da marca e acessibilidade WCAG 2.2</summary>

  Nesta primeira revitalização, a interface original de 2024 foi substituída pela identidade **Bilheteria e Cartaz Contemporâneo** (`#121110`, `#1C1A18`, `#F3EFE6`, `#D9A13B`, `Barlow Condensed` + `IBM Plex Sans`) com marca vetorial própria, mantendo a stack Django.

  | Área | Versão original (2024) | Resultado da Fase 1 |
  | :--- | :--- | :--- |
  | **Interface e CSS** | Estilos inline repetidos, Bootstrap carregado duas vezes e banners `placehold.co` | Design system em `tokens.css` e `cinema.css`, grade de pôsteres `2:3` e painel ADM unificado |
  | **Acessibilidade (WCAG 2.2)** | HTML duplicado, `<button>` dentro de `<a>`, `SweetAlert2` travando o fluxo e foco sem destaque | Contraste AAA no texto (`7.28:1` a `16.44:1`), bordas ≥ `3:1`, skip link, teclado, `aria-live` e impressão limpa |
  | **Fluxo de compra e sala** | Estado em `localStorage`, meia-entrada zerava assentos (`parseInt("0.5") === 0`) e mapa estático | Persistência real no banco (`Order`, `CartFoodItem`, `SeatReservation`) e bloqueio de assento vendido |
  | **Segurança inicial** | Rotas ADM sem permissão, IDOR no carrinho, `node_modules` e `.env` versionados | `@staff_required`, isolamento por usuário e repositório limpo |

  **Capturas da Fase 1 e identidade visual:**

  ![Identidade da marca CineFDS](Imagens/marca-cinefds.jpg)

  ![Nova página inicial do CineFDS](Imagens/remodelacao-home.png)

  ![Página de detalhes e reserva de ingressos do CineFDS](Imagens/remodelacao-detalhes.png)
</details>

<details>
  <summary>Projeto original (2024): 1ª Entrega</summary>

  Registro preservado da origem acadêmica do projeto ([`julsales/CineFDS`](https://github.com/julsales/CineFDS)):

  - [Página no Jira](https://juliasales.atlassian.net/jira/software/projects/PCF/boards/2)
  - [Protótipo Lo-Fi](https://www.figma.com/file/Ms5aUXSnImGqW7S97h7m92/Wireframe-Template-(Community)?type=design&node-id=0%3A1&mode=design&t=v2NZ8sR463NZwdIk-1)
  - [Screencast](https://www.youtube.com/watch?v=KBGdFhLl5QU) *(abrir com e-mail institucional)*
  - **Backlog:**  
    ![Backlog](Imagens/Backlog.jpg)
  - **Quadro:**  
    ![Quadro](Imagens/Quadro.jpeg)
</details>

<details>
  <summary>Projeto original (2024): 2ª Entrega</summary>

  - **Instruções originais:**
    - Instale os pacotes do `requirements.txt`
    - Execute `python manage.py runserver`
    - Acesse `/admin/` para gerenciar o sistema
    - Crie um superusuário para realizar modificações
  - [Diagrama de Atividades](https://lucid.app/lucidchart/bb251b89-9408-4094-92cf-37d2f4fcab6e/edit?viewport_loc=-10415%2C-6050%2C12296%2C4880%2C0_0&invitationId=inv_963f026a-c0bd-4bdf-bbd2-693fe5ce399d)
  - **Diagrama:**  
    ![ImagemDiagrama](Imagens/Diagrama.jpg)
  - **Bug Tracker:**  
    ![Bugtracker](Imagens/BugTracker.jpg)
  - **Sprint e Histórias Implementadas:**  
    ![Sprint2](Imagens/Backlog2.jpg)
  - [Screencast 2ª Entrega](https://youtu.be/Rphdc2gDhM0)
</details>

<details>
  <summary>Projeto original (2024): 3ª Entrega</summary>

  - **Diagrama Atualizado:**  
    ![ImagemDiagrama](Imagens/Diagrama2.jpg)
  - **Sprint e Histórias Implementadas:**  
    ![Sprint3](https://github.com/ZiicoB/cinema-fds/assets/142419446/51bd463d-cfdc-44ec-90bf-f42b347a22a4)
  - **Bug Tracker:**  
    ![BugTracker](https://github.com/ZiicoB/cinema-fds/assets/142419446/f7a2ab06-753a-497f-a9de-0f1a946844b5)
    ![BugTracker2](https://github.com/ZiicoB/cinema-fds/assets/142419446/78ded062-67c2-4ae5-a6e5-841b89b77002)
  - **Screencasts:**
    - [Azure](https://youtu.be/guMPy21XEss)
    - [Testes e CI/CD](https://youtu.be/RwNLcXC-mfY)
  - **Programação em Par:**
    - Relato disponível [aqui](https://docs.google.com/document/d/19zGnUU6alP4K4-cIQ1aMZvmV7GqcnomqHvNyMZZcX0Q/edit?usp=sharing)
</details>

<details>
  <summary>Projeto original (2024): 4ª Entrega</summary>

  - [Slides Apresentação Final](https://www.canva.com/design/DAGGxFwmEOE/5HSkTcgglxai1-aF04BkgQ/edit?utm_content=DAGGxFwmEOE&utm_campaign=designshare&utm_medium=link2&utm_source=sharebutton)
  - [Protótipo Lo-Fi Atualizado](https://www.figma.com/file/Ms5aUXSnImGqW7S97h7m92/Wireframe-Template-(Community)?type=design&node-id=0%3A1&mode=design&t=v2NZ8sR463NZwdIk-1)
  - [Screencast Lo-Fi](https://www.youtube.com/watch?v=sNfzrNT9JnI)
  - **Screencasts:**
    - [Site](https://youtu.be/7zUDd9M8pe8)
    - [Testes e CI/CD](https://youtu.be/UoYZ18QsB14)
  - **Página no Jira:**  
    ![Jira](https://github.com/julsales/cinema-fds/assets/142419446/bfcc42e4-6e4e-4824-b5e1-6596ab5aa5e8)
  - **Bug Tracker:**  
    ![BugTracker](https://github.com/julsales/cinema-fds/assets/142419446/5fa89b17-7a07-40d4-9f38-042f687d1100)
    ![BugTracker2](https://github.com/julsales/cinema-fds/assets/142419446/ac62bd9d-64b7-4669-bca5-e87b8444622e)
  - **Diagrama da 4ª Entrega:**  
    ![Diagrama4](Imagens/Diagrama3.jpg)
  - **Resumo da 4ª Entrega:**
    - Correção e refinamento das histórias implementadas
    - Funcionalidades para usuários e administradores
</details>

---

## Colaboradores do projeto original

<table>
  <tr>
    <td align="center">
      <a href="https://github.com/CRAUDI0">
        <img src="https://avatars.githubusercontent.com/u/150556081?v=4" width="100px;" alt="Claudio"/><br>
        <sub>
          <b>Claudio</b>
        </sub>
      </a>
    </td>
    <td align="center">
      <a href="https://github.com/ChrisDevDesign">
        <img src="https://avatars.githubusercontent.com/u/161368150?v=4" width="100px;" alt="Christian"/><br>
        <sub>
          <b>Christian</b>
        </sub>
      </a>
    </td>
    <td align="center">
      <a href="https://github.com/julsales">
        <img src="https://avatars.githubusercontent.com/u/142419446?v=4" width="100px;" alt="Júlia Sales"/><br>
        <sub>
          <b>Júlia Sales</b>
        </sub>
      </a>
    </td>
  </tr>
</table>
