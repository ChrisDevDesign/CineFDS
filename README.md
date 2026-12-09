# CineFDS

<div align="center">

![Tamanho do repositório](https://img.shields.io/github/repo-size/ChrisDevDesign/CineFDS?style=for-the-badge&color=D9A13B)
![Linguagens](https://img.shields.io/github/languages/count/ChrisDevDesign/CineFDS?style=for-the-badge&color=1C1A18)
![Django](https://img.shields.io/badge/Django-5.0-092E20?style=for-the-badge&logo=django&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)

<br>

<a href="https://chrisdevdesign.github.io/CineFDS/" title="Abrir comparador interativo Antes e Depois">
  <img src="Imagens/antes-e-depois.gif" width="880" alt="Comparação animada entre a versão de 2024 e a versão remodelada do CineFDS">
</a>

<sub>
  <strong>Comparador interativo:</strong> <a href="https://chrisdevdesign.github.io/CineFDS/">arraste manualmente a divisória entre 2024 e a versão atual</a>
</sub>

<br><br>

**Sistema web de bilheteria e gestão de cinema em Django, revisitado alguns anos depois da versão acadêmica original.**

</div>

---

## Sobre a remodelação

O **CineFDS** começou em 2024 como um trabalho de faculdade na CESAR School, escrito manualmente em Django no início da minha formação. Alguns anos depois, voltei ao repositório original com uma ideia simples: usar o mesmo projeto para registrar minha evolução em design de interface, acessibilidade e engenharia de software.

Em vez de descartar a stack antiga, mantive a base em Django, templates server-side e banco relacional para mostrar que arquiteturas clássicas continuam capazes de entregar interfaces rápidas, legíveis e bem estruturadas.

---

## Evolução visual

A primeira versão tinha fundo azul saturado, cantos arredondados em excesso (`32px`), banners de placeholder e CSS duplicado dentro de cada template.

Na remodelação, o site ganhou uma direção própria de bilheteria de cinema: superfícies em carvão quente (`#121110` e `#1C1A18`), contraste alto para leitura (`#F3EFE6`), acento âmbar inspirado em letreiros (`#D9A13B`), tipografia `Barlow Condensed` combinada com `IBM Plex Sans` e pôsteres na proporção real `2:3`.

### Programação e destaque principal
![Nova página inicial do CineFDS](Imagens/remodelacao-home.png)

### Detalhes do filme, sessões e reserva de ingressos
![Página de detalhes e reserva de ingressos do CineFDS](Imagens/remodelacao-detalhes.png)

---

## O que mudou (2024 vs. atual)

| Área | Versão original (2024) | Versão atual |
| :--- | :--- | :--- |
| **Interface e CSS** | Estilos inline repetidos em cada arquivo, Bootstrap carregado duas vezes e banners `placehold.co` | Design system em `tokens.css` e `cinema.css`, grade de pôsteres `2:3`, filtros por gênero e painel ADM unificado |
| **Acessibilidade (WCAG 2.2)** | HTML duplicado, `<button>` dentro de `<a>`, `SweetAlert2` travando o fluxo e foco sem destaque | Contraste AAA no texto (`7.28:1` a `16.44:1`), bordas ≥ `3:1`, skip link, navegação por teclado, `aria-live`, `prefers-reduced-motion` e impressão limpa |
| **Fluxo de compra e sala** | Estado preso em `localStorage`, meia-entrada zerava assentos (`parseInt("0.5") === 0`) e mapa estático | Persistência real no banco (`Order`, `CartFoodItem`, `SeatReservation`), bloqueio de assento já vendido e cálculo correto de Inteira, Meia e Bomboniere |
| **Ingresso digital** | Download de uma imagem fixa (`ticket.png`) igual para todas as compras | Comprovante dinâmico com código único (`FDS-XXXXXX`), filme, horário, poltronas, combos e suporte a imprimir ou salvar em PDF |
| **Segurança e repositório** | Rotas ADM sem checagem de permissão, IDOR no carrinho, `node_modules` e `.env` versionados | `@staff_required` em todo o ADM, isolamento por usuário no carrinho, validação no servidor e repositório limpo |
| **Testes e dados locais** | `tests.py` vazio e setup manual | Suíte automatizada em Django (`8/8` testes passando) e comando `manage.py seed_cinefds` |

Os relatórios completos estão documentados em [AUDITORIA.md](AUDITORIA.md) e [AUDITORIA_A11Y_UX.md](AUDITORIA_A11Y_UX.md).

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

Instale as dependências, rode as migrações, popule o banco de demonstração e suba o servidor:

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_cinefds
python manage.py runserver
```

Acesse `http://127.0.0.1:8000/`.

**Contas criadas pelo `seed_cinefds`:**
- **Administrador (`/pagina_adm/`):** usuário `adm123`, senha `admin123`
- **Cliente (`/usuario/`):** usuário `cliente`, senha `cinema123`

### Testes automatizados

```bash
python manage.py test home -v 2
```

---

## Histórico do projeto original (2024)

Registro preservado da origem acadêmica do projeto ([`julsales/CineFDS`](https://github.com/julsales/CineFDS)):

<details>
  <summary>1ª Entrega (original)</summary>

  - [Página no Jira](https://juliasales.atlassian.net/jira/software/projects/PCF/boards/2)
  - [Protótipo Lo-Fi](https://www.figma.com/file/Ms5aUXSnImGqW7S97h7m92/Wireframe-Template-(Community)?type=design&node-id=0%3A1&mode=design&t=v2NZ8sR463NZwdIk-1)
  - [Screencast](https://www.youtube.com/watch?v=KBGdFhLl5QU) *(abrir com e-mail institucional)*
  - **Backlog:**  
    ![Backlog](Imagens/Backlog.jpg)
  - **Quadro:**  
    ![Quadro](Imagens/Quadro.jpeg)
</details>

<details>
  <summary>2ª Entrega (original)</summary>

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
