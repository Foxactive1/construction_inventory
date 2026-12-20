# Construction Inventory

Plataforma de gestão de materiais e estoque por obra, desenvolvida pela **InNovaIdeia Assessoria em Tecnologia**.

O repositório contém uma API REST em FastAPI e um painel administrativo web em React/Vite, com identidade visual dark, instalável como **PWA** (ícone na tela inicial, abertura em tela cheia e shell offline).

## Produção

Sistema **no ar e em uso** (dezembro/2026):

| Componente | Onde | URL |
|---|---|---|
| Frontend (PWA) | Vercel | https://construction-inventory-ten.vercel.app |
| API | Render | https://construction-inventory-ztq5.onrender.com (`/health`) |
| Banco | Neon (PostgreSQL) | connection string só no painel do Render |

Deploy é automático a cada merge na `main`: a Vercel publica o frontend e o Render publica a API rodando `alembic upgrade head` antes de subir. Em produção, `/docs`, `/redoc` e `/openapi.json` ficam desligados (404) e o login tem rate limit. O plano Free do Render hiberna sem uso — o primeiro acesso pode levar até um minuto para acordar a API, e o painel avisa isso na tela.

Para instalar como app: no Android/Chrome, abra o site e toque em **Instalar app** (botão no topo do painel) ou menu ⋮ → *Instalar aplicativo*; no iPhone/Safari, *Compartilhar → Adicionar à Tela de Início*. O service worker cacheia apenas o app shell — dados de estoque nunca são cacheados e sempre vêm da API.

## Funcionalidades

- Cadastro e gestão de obras, materiais, categorias, unidades de medida e fornecedores — tudo pela interface, incluindo editar e desativar/reativar (soft delete).
- Administração de usuários e perfis pela interface (somente admin), com níveis de acesso conhecidos e proteções anti-lockout.
- Equipe por obra (vínculo de usuários com papel) e responsável da obra.
- Painel instalável como PWA, com botão de instalação quando o navegador permite.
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

**Frontend:** React 18, Vite, Lucide React, CSS responsivo dark e PWA (manifest + service worker; ícones gerados no build por script Node puro, sem binários no Git).

**Infraestrutura:** frontend na Vercel, API no Render e PostgreSQL no Neon.

## Backend — execução local

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt  # testes: pip install -r requirements-dev.txt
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

A migração baseline usa criação idempotente de tabelas ausentes e não remove tabelas ou registros existentes. A `0002_backend_hardening` é introspectiva/idempotente (FK `ondelete`, checks de negócio, uniques, índices, `ativo` em categorias/unidades, status NOT NULL): em banco novo ela confirma o schema-alvo; em banco existente aplica as alterações (SQLite via batch recreate, PostgreSQL via ALTER). Se dados existentes violarem um check/unique novo, ela falha e reverte — corrija os dados e rode de novo.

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

Configure `VITE_API_BASE_URL` para a URL da API, incluindo `/api/v1`. O painel autentica no endpoint OAuth2 de login e consome as rotas de obras, materiais (incl. categorias e unidades), estoque, movimentações, solicitações, fornecedores, pedidos, usuários e perfis.

O frontend cobre o ciclo operacional completo pela interface: dashboard com alertas, obras e equipe, catálogo (materiais, categorias e unidades), estoque e movimentações (incl. transferência entre obras), solicitações com aprovação/atendimento, pedidos de compra multi-item com recebimento, fornecedores e administração de usuários/perfis. A API permanece como autoridade para autenticação, RBAC e validação das regras de negócio. O build gera os ícones do PWA (`prebuild`) e o service worker só é registrado em build de produção.

## Segurança e perfis

- `visitante`: leitura básica das obras onde é membro, sem custos nem emails.
- `usuario`: próprias solicitações; estoque/fornecedores/materiais com custos e contatos mascarados.
- `operador` / `almoxarife`: operações de materiais, movimentações e atendimento, com custos e contatos.
- `gestor` / `gerente`: aprovação e gestão de processos de obra. Gerenciar equipe/responsável exige ser gestor **daquela obra** (papel `gestor` ou responsável) ou admin.
- `admin` / `administrador`: administração de usuários, perfis e configurações críticas (os dois nomes são equivalentes em todo o sistema).

Perfis desconhecidos ou ausentes são negados por padrão. O papel na obra (`obras_usuarios.papel`) limita o nível efetivo dentro dela: um almoxarife convidado como `visitante` só observa.

**Configuração fail-closed:** `ENVIRONMENT` inválido impede a subida; produção exige `DATABASE_URL` PostgreSQL explícita (sem SQLite efêmero), `SECRET_KEY` forte, `CORS_ORIGINS` explícito sem `*`, algoritmo JWT HS256/384/512 e TTL de token entre 1 e 1440 minutos. `/docs`, `/redoc` e `/openapi.json` ficam desligados em produção e as respostas levam headers de segurança (HSTS em produção, `nosniff`, `frame-ancestors 'none'`, `Referrer-Policy`). Login tem rate limit por (IP, email): 10 falhas em 5 minutos retornam 429 (`LOGIN_MAX_FAILURES`/`LOGIN_WINDOW_SECONDS`). Senhas novas exigem 12–128 caracteres com maiúscula, minúscula, número e especial; hashes PBKDF2-SHA256 usam 600 mil iterações (OWASP). Admin não inativa/rebaixa a si mesmo nem o último admin ativo.

**Estoque:** entrada manual exige `valor_unitario > 0` (não dilui o custo médio); `Material.custo_medio` é derivado das movimentações. Transferência é um único pedido `transferencia_saida` com `obra_destino_id`, gravando as duas pernas atomicamente pelo custo médio da origem. Material inativo e obra paralisada/concluída bloqueiam movimentação, solicitação e contagem.

**Isolamento por obra:** admin acessa todas as obras; qualquer outro usuário só acessa obras onde é membro da equipe (`obras_usuarios`) ou responsável designado. Isso vale para obras, estoque, movimentações, solicitações, pedidos vinculados a obra e inventário — listagens são filtradas e acesso direto a obra alheia retorna 403. Pedidos centrais sem obra continuam visíveis ao criador e ao admin; catálogos globais (materiais, fornecedores) não são isolados. Ao ativar em base existente, vincule cada usuário às suas obras antes, senão ele perde o acesso operacional (o admin mantém acesso total para fazer os vínculos). Quem cria uma obra entra automaticamente na equipe dela.

**Importante:** credenciais, tokens e chaves que já tenham sido versionados devem ser revogados/rotacionados. Remover um arquivo da branch atual não apaga seu histórico Git.

## Qualidade

```bash
pytest -q
cd frontend && npm install && npm test && npm run build
```

Suíte atual: 90 testes backend (pytest, incluindo fluxo E2E HTTP+JWT, isolamento por obra e hardening) e 8 testes frontend (`node --test`). O GitHub Actions executa os testes backend em Python 3.11/3.12 e a compilação do frontend.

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
- `/usuarios/` e `/perfis/` (somente admin)
- `/auditoria/`

Health check: `/health`. Readiness com verificação do banco: `/ready`.

## Autoria

Dione Castro Alves — InNovaIdeia Assessoria em Tecnologia.
