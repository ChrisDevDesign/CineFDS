# CineFDS

<div align="center">

![GitHub repo size](https://img.shields.io/github/repo-size/ChrisDevDesign/CineFDS?style=for-the-badge&color=D9A13B)
![GitHub language count](https://img.shields.io/github/languages/count/ChrisDevDesign/CineFDS?style=for-the-badge&color=1C1A18)
![Django](https://img.shields.io/badge/Django-5.0-092E20?style=for-the-badge&logo=django&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)

<br>

<a href="https://chrisdevdesign.github.io/CineFDS/" title="Abrir comparador interativo de arrastar (Antes × Depois)">
  <img src="Imagens/antes-e-depois.gif" width="880" alt="Comparação animada Antes (2024) e Depois (Remodelação) do CineFDS">
</a>

<sub>
  <strong>Comparação interativa:</strong> <a href="https://chrisdevdesign.github.io/CineFDS/">clique aqui para arrastar manualmente o slider Antes × Depois no navegador</a>
</sub>

<br><br>

**De um projeto acadêmico feito 100% na mão para uma bilheteria moderna, funcional e acessível.**

</div>

---

## Sobre esta remodelação

O **CineFDS** nasceu originalmente em 2024 como um projeto de faculdade em Django, construído manualmente linha por linha no início da minha trajetória como desenvolvedor. Alguns anos depois, revisitei o código com um objetivo claro: **mostrar na prática a evolução técnica, visual e de produto ao longo do tempo — sem jogar a base original fora.**

Esta versão prova que **modelos antigos e stacks clássicas** (Django server-side, templates HTML e banco relacional) não precisam ser reescritos do zero em frameworks complexos para entregar uma experiência atual. Com arquitetura bem pensada, design system sólido e atenção real à acessibilidade, uma base legada pode se transformar em uma interface contemporânea, fluida e confiável.

---

## Avanço visual

A interface antiga — com fundos azul-escuro saturados, bordas exageradas (`32px`), banners genéricos de placeholder e estilos inline duplicados em cada página — deu lugar à identidade **Bilheteria & Cartaz Contemporâneo**: sala escura quente (`#121110` / `#1C1A18`), contraste alto para leitura confortável (`#F3EFE6`), acento âmbar de letreiro (`#D9A13B`), tipografia editorial (`Barlow Condensed` + `IBM Plex Sans`) e pôsteres em proporção real de cinema (`2:3`).

### Programação e Hero em destaque
![Nova página inicial do CineFDS](Imagens/remodelacao-home.png)

### Página de detalhes, sessões e escolha de ingressos
![Página de detalhes e reserva de ingressos do CineFDS](Imagens/remodelacao-detalhes.png)

---

## Evolução: antes vs. agora

| Aspecto | Versão original (2024) | Versão remodelada |
| :--- | :--- | :--- |
| **Interface & Design System** | CSS inline repetido por página, Bootstrap carregado 2x, banners `placehold.co` | Tokens centralizados (`tokens.css` e `cinema.css`), pôsteres `2:3`, filtros por gênero e painel ADM unificado |
| **Acessibilidade & UX** | HTML duplicado, `<button>` dentro de `<a>`, `SweetAlert2` bloqueando o fluxo, foco padrão sem contraste | HTML semântico, foco de teclado visível (`:focus-visible`), contraste pensado para leitura confortável, `aria-live` em avisos, suporte a `prefers-reduced-motion` e ingresso pronto para impressão (`@media print`) |
| **Fluxo de compra & Sala** | Estado frágil em `localStorage`, meia-entrada zerava assentos (`parseInt("0.5") === 0`), assentos estáticos | Persistência real no banco (`Order`, `CartFoodItem`, `SeatReservation`), bloqueio de dupla reserva por sessão/poltrona e cálculo exato de Inteira + Meia + Bomboniere |
| **Ingresso final** | Download de uma imagem estática fixa (`ticket.png`) | Ingresso digital dinâmico com código único (`FDS-XXXXXX`), filme, horário, poltronas, combos e opção de imprimir / salvar PDF |
| **Segurança & Higiene** | Rotas ADM abertas, IDOR no carrinho, `node_modules` e `.env` versionados | `@staff_required` em todo o ADM, isolamento por usuário no carrinho, validação de pagamento/perfil e repositório limpo |
| **Qualidade & Testes** | `tests.py` vazio e dependências frágeis | Suíte Django automatizada (`7/7` testes passando) e comando `manage.py seed_cinefds` |

O registro detalhado de todos os 19 itens auditados e corrigidos está documentado em [AUDITORIA.md](AUDITORIA.md).

---

## Como rodar localmente

### Pré-requisitos
- Python 3.11+

### Passo a passo

```bash
git clone https://github.com/ChrisDevDesign/CineFDS.git
cd CineFDS/CineFds
python -m venv .venv
```

Ative o ambiente virtual:
- **Windows (PowerShell):** `.\.venv\Scripts\Activate.ps1`
- **Linux / macOS:** `source .venv/bin/activate`

Instale as dependências, aplique as migrações, popule os dados de demonstração e inicie o servidor:

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_cinefds
python manage.py runserver
```

Acesse `http://127.0.0.1:8000/`.

**Contas de demonstração criadas pelo `seed_cinefds`:**
- **Administrador (`/pagina_adm/`):** usuário `adm123` · senha `admin123`
- **Cliente (`/usuario/`):** usuário `cliente` · senha `cinema123`

### Rodar os testes automatizados

```bash
python manage.py test home -v 2
```

---

## Histórico do projeto original (2024)

Mantido abaixo como registro da origem do projeto ([`julsales/CineFDS`](https://github.com/julsales/CineFDS)) e ponto de comparação da evolução:

<details>
  <summary>1ª Entrega (original)</summary>

  - [Página no Jira](https://juliasales.atlassian.net/jira/software/projects/PCF/boards/2)
  - [Protótipo Lo-Fi](https://www.figma.com/file/Ms5aUXSnImGqW7S97h7m92/Wireframe-Template-(Community)?type=design&node-id=0%3A1&mode=design&t=v2NZ8sR463NZwdIk-1)
  - [Screencast](https://www.youtube.com/watch?v=KBGdFhLl5QU) *(Abrir com e-mail institucional)*
  - **Backlog:**  
    ![Backlog](Imagens/Backlog.jpg)
  - **Quadro:**  
    ![Quadro](Imagens/Quadro.jpeg)
</details>

<details>
  <summary>2ª Entrega (original)</summary>

  - **Instruções de Uso originais:**
    - Instale os pacotes do `requirements.txt`
    - Execute: `python manage.py runserver`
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
  <summary>3ª Entrega (original)</summary>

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
  <summary>4ª Entrega (original)</summary>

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
