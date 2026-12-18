export const API = (
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1"
).replace(/\/$/, "");
const EMPTY = {
  obras: [],
  usuarios: [],
  materiais: [],
  estoque: [],
  solicitacoes: [],
  pedidos: [],
  fornecedores: [],
  categorias: [],
  unidades: [],
};

export async function request(path, token, options = {}) {
  const response = await fetch(`${API}${path}`, {
    ...options,
    headers: {
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...options.headers,
    },
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    const detail = payload.detail;
    throw new Error(
      Array.isArray(detail)
        ? detail.map((x) => x.msg).join("; ")
        : detail || `Falha na API (${response.status})`,
    );
  }
  if (response.status === 204) return null;
  return response.json();
}
