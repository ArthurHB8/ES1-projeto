# ERP Rentbrella RB-03: Grupo 5

Protótipo do trabalho de **Engenharia de Software 1**. Cada integrante implementa uma user story seguindo a arquitetura **MVC**, com persistência em **SQLite**. O código precisa seguir os diagramas de classe e de sequência que estão em [`Docs/`](Docs/).

**Stack:** Python 3.12+ · Streamlit · SQLite (módulo `sqlite3` da biblioteca padrão)

## Configuração

```bash
git clone <url-deste-repositorio>
cd <pasta-do-repositorio>

python -m venv .venv
```

Ative o ambiente virtual com o comando do seu shell:

| Shell                | Comando                          |
| -------------------- | -------------------------------- |
| bash / zsh           | `source .venv/bin/activate`      |
| fish                 | `source .venv/bin/activate.fish` |
| Windows (PowerShell) | `.venv\Scripts\Activate.ps1`     |

Depois instale as dependências:

```bash
pip install -r requirements.txt
```

## Como rodar

```bash
streamlit run src/main.py
```

No **Painel Principal**, use o seletor de perfil para alternar entre `COMPRAS` (**UC04**), `PRODUCAO` (**UC08**) e `ENGENHARIA` durante a demonstração.

Testes:

```bash
pytest
```

## Estrutura (MVC)

```
Docs/          diagramas (DSS, classes de projeto, sequência) e modelo conceitual
src/
  main.py      ponto de entrada do Streamlit
  view/        telas (Streamlit)
  controller/  controladores de cada caso de uso
  model/       entidades, enums, exceções e DAOs
  database/    schema, conexão e dados de exemplo
tests/         testes da lógica de domínio
```
