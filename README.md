# Construction Inventory API

API REST de gestão de estoque para construção civil, desenvolvida pela
**InNovaIdeia Assessoria em Tecnologia**. Controla obras, materiais, estoque
por obra, movimentações, solicitações com aprovação, pedidos de compra,
contagem de inventário, usuários/perfis e auditoria.

## Destaques

- Estoque por obra × material, com **custo médio ponderado** nas entradas
- Bloqueio de saída com saldo insuficiente e movimentação transacional
- Solicitações de material com fluxo de aprovação e atendimento
- Autenticação JWT com perfis de acesso e usuário recarregado do banco a
  cada requisição (desativar um usuário corta o acesso imediatamente)
- Arquitetura em camadas: endpoints → services → models → schemas
- Auditoria de operações e seed para ambiente de demonstração

## Stack

- Python · FastAPI · SQLAlchemy 2 · Pydantic 2
- JWT (python-jose) · passlib/bcrypt
- SQLite por padrão; PostgreSQL via `DATABASE_URL`
- Alembic para migrações

## Como rodar localmente

```bash
python -m venv .venv
# Windows (PowerShell): .venv\Scripts\Activate.ps1
# Linux/macOS:          source .venv/bin/activate
pip install -r requirements.txt
```

Crie um arquivo `.env` local (nunca versionado) com, no mínimo:

```env
SECRET_KEY=<gere uma chave longa e aleatória, exclusiva deste ambiente>
DATABASE_URL=sqlite:///./construction_inventory.db
```

Suba a API:

```bash
uvicorn app.main:app --reload
```

Documentação interativa em `http://127.0.0.1:8000/docs`.

Para popular um ambiente de demonstração local, rode o seed e troque a
senha do usuário administrador criado por ele antes de qualquer uso real:

```bash
python seed.py
```

> Nunca versione `.env`, banco de dados local, tokens ou arquivos de login.
> Credenciais de demonstração servem apenas para ambiente local descartável.

## Estrutura

```text
app/
  api/v1/endpoints/   # rotas REST por recurso
  services/           # regras de negócio (estoque, solicitações, ...)
  models/             # entidades SQLAlchemy
  schemas/            # contratos Pydantic de entrada/saída
  core/               # configuração e banco de dados
seed.py               # dados de demonstração
requirements.txt
```

## Recursos da API

- Autenticação e perfis de usuário
- Obras e materiais (categorias, unidades e fornecedores)
- Estoque e movimentações por obra
- Solicitações de material com aprovação
- Pedidos de compra
- Contagem de inventário
- Auditoria

## Roadmap

- Testes automatizados (auth, saldo insuficiente, custo médio, aprovação)
- Autorização consistente por perfil em todos os recursos
- Deploy com PostgreSQL e `SECRET_KEY` forte por ambiente

## Autor

Dione Castro Alves — InNovaIdeia Assessoria em Tecnologia (desde 2009).
Backend Python, APIs e IA aplicada a negócios.
