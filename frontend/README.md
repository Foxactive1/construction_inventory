# Construction Inventory — Frontend

Painel administrativo dark em React + Vite, integrado à API FastAPI, instalável como **PWA**.

Produção: https://construction-inventory-ten.vercel.app (Vercel, deploy automático a cada merge na `main`).

## Executar localmente

```bash
cp .env.example .env
npm install
npm run dev
```

Configure `VITE_API_BASE_URL` para a URL base da API (incluindo `/api/v1`).
O frontend autentica em `POST /auth/login` usando OAuth2 form-data e mantém o JWT
somente na sessão do navegador.

## Escopo atual

- Login JWT, encerramento de sessão e logout automático ao expirar o token.
- Dashboard com indicadores e alertas de estoque mínimo.
- Obras com equipe (papéis por obra) e responsável.
- Catálogo completo: materiais, categorias e unidades de medida
  (criar, editar, desativar/reativar).
- Estoque por obra e movimentações (entrada, saída e transferência).
- Solicitações com aprovação e atendimento; pedidos de compra
  multi-item com recebimento parcial/total.
- Fornecedores (cadastro com validação de CNPJ).
- Administração de usuários e perfis (somente admin).
- PWA instalável: manifest, ícones gerados no build
  (`scripts/generate-icons.mjs`, roda no `prebuild`) e service worker
  que cacheia só o app shell — dados da API nunca são cacheados.
  Botão **Instalar app** aparece quando o navegador permite.
- Layout responsivo com identidade visual dark, erros em pt-BR e
  aviso de cold start da API.

A API permanece como autoridade para autenticação, RBAC e validação
das regras de negócio; o frontend apenas reflete essas regras.

## Testes e build

```bash
npm test
npm run build
```
