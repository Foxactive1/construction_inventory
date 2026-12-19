# Construction Inventory

Plataforma de gestão de materiais e estoque por obra, desenvolvida pela **InNovaIdeia Assessoria em Tecnologia**.

O repositório contém uma API REST em FastAPI e um painel administrativo web em React/Vite, com identidade visual dark.

## Funcionalidades

- Cadastro e gestão de obras, materiais, fornecedores e unidades.
- Estoque individualizado por obra e material.
- Movimentações de entrada, saída e transferências.
- Custo médio ponderado nas entradas.
- Solicitações de materiais com aprovação e atendimento.
- Pedidos de compra e recebimento.
- Contagens de inventário com ajustes rastreáveis.
- Auditoria e autorização por perfil (RBAC).
- Dashboard com indicadores operacionais e alertas de estoque mínimo.

## Stack

**Backend:** Python, FastAPI, SQLAlchemy 2, Pydantic 2, JWT, Alembic, SQLite (desenvolvimento) e PostgreSQL (produção).

**Frontend:** React 18, Vite, Lucide React e CSS responsivo dark.

## Backend — execução local

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Gere uma chave forte para `SECRET_KEY` e configure `DATABASE_URL`. Inicie:

```bash
uvicorn app.main:app --reload
```

Documentação OpenAPI: `http://localhost:8000/docs`.

### Banco de dados e migrações

Em desenvolvimento, a inicialização mantém a criação de tabelas existente. Em produção, o schema é gerenciado por Alembic:

```bash
alembic upgrade head
```

A migração baseline usa criação idempotente de tabelas ausentes e não remove tabelas ou registros existentes. Ela não altera colunas preexistentes; alterações futuras devem ser entregues em migrações incrementais revisadas.

### Seed e administrador inicial

Não há email nem senha padrão. O seed é idempotente e transacional
(falha não grava nada): usuário existente é promovido a admin e
reativado com a senha preservada; redefinir a senha exige a flag
explícita `SEED_ADMIN_RESET_PASSWORD=true` (senha com pelo menos 12
caracteres).

**Produção no Render (plano Free, sem Shell)** — caminho principal é o
bootstrap no startup da API:

1. No painel do Render, defina `SEED_ADMIN_ON_STARTUP=true`,
   `SEED_ADMIN_EMAIL` e `SEED_ADMIN_PASSWORD` (exclusivos e fortes).
2. Faça redeploy e confirme o login do administrador.
3. Desligue `SEED_ADMIN_ON_STARTUP` (remova ou ponha `false`) e apague
   `SEED_ADMIN_PASSWORD` do painel.

Se o bootstrap falhar (ex.: senha curta), a API continua no ar e o erro
aparece no log — corrija as variáveis e redeploy.

**Execução manual** (local/desenvolvimento):

```bash
SEED_ADMIN_EMAIL=... SEED_ADMIN_PASSWORD=... python seed.py
```

Dados de demonstração (obras, materiais, estoque etc.) só são criados
com a flag explícita `SEED_DEMO=true`; sem ela, o seed garante apenas
perfis base e o administrador. O demo nunca sobrescreve saldo ou
registro pré-existente. Rodar o seed local apontando para o Neon de
produção é apenas alternativa ao bootstrap, não o caminho principal.

## Frontend — execução local

```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

Configure `VITE_API_BASE_URL` para a URL da API, incluindo `/api/v1`. O painel autentica no endpoint OAuth2 de login e consome as rotas de obras, materiais, estoque, solicitações, fornecedores e pedidos.

O frontend oferece indicadores e fluxos operacionais para cadastro de materiais, movimentações de estoque, solicitações, fornecedores, pedidos de compra e recebimentos. A API permanece como autoridade para autenticação, RBAC e validação das regras de negócio.

## Segurança e perfis

- `usuario`: consulta e gestão das próprias solicitações.
- `operador` / `almoxarife`: operações de materiais, movimentações e atendimento.
- `gestor` / `gerente`: aprovação e gestão de processos de obra.
- `admin` / `administrador`: administração de usuários, perfis e configurações críticas.

Perfis desconhecidos ou ausentes são negados por padrão. Em produção, configure `SECRET_KEY` com pelo menos 32 caracteres e `CORS_ORIGINS` com os domínios exatos do frontend.

**Isolamento por obra:** admin acessa todas as obras; qualquer outro usuário só acessa obras onde é membro da equipe (`obras_usuarios`) ou responsável designado. Isso vale para obras, estoque, movimentações, solicitações, pedidos vinculados a obra e inventário — listagens são filtradas e acesso direto a obra alheia retorna 403. Pedidos centrais sem obra continuam visíveis ao criador e ao admin; catálogos globais (materiais, fornecedores) não são isolados. Ao ativar em base existente, vincule cada usuário às suas obras antes, senão ele perde o acesso operacional (o admin mantém acesso total para fazer os vínculos). Quem cria uma obra entra automaticamente na equipe dela.

**Importante:** credenciais, tokens e chaves que já tenham sido versionados devem ser revogados/rotacionados. Remover um arquivo da branch atual não apaga seu histórico Git.

## Qualidade

```bash
pytest -q
cd frontend && npm install && npm run build
```

O GitHub Actions executa os testes backend em Python 3.11/3.12 e a compilação do frontend.

## Endpoints principais

Prefixo: `/api/v1`

- `/auth/login`
- `/obras/`
- `/materiais/`
- `/estoque/`
- `/movimentacoes/`
- `/solicitacoes/`
- `/pedidos/` (criação, status e recebimento parcial/total)\n- `/fornecedores/`
- `/inventario/`
- `/auditoria/`

Health check: `/health`. Readiness com verificação do banco: `/ready`.

## Autoria

Dione Castro Alves — InNovaIdeia Assessoria em Tecnologia.
