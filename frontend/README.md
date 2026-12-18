# Construction Inventory — Frontend

Painel administrativo dark em React + Vite, integrado à API FastAPI existente.

## Executar localmente

```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

Configure `VITE_API_BASE_URL` para a URL base da API (incluindo `/api/v1`).
O frontend autentica em `POST /auth/login` usando OAuth2 form-data e mantém o JWT
somente na sessão do navegador. Os dados são consultados nos endpoints existentes
de obras, materiais, estoque, solicitações e pedidos.

## Escopo atual

- Login JWT e encerramento de sessão.
- Dashboard com indicadores derivados das respostas da API.
- Alertas de estoque mínimo.
- Consulta de materiais, posição de estoque e solicitações.
- Layout responsivo com identidade visual dark.

O frontend não cria, edita ou exclui dados nesta entrega; operações de escrita
continuam protegidas pelas políticas RBAC do backend.
