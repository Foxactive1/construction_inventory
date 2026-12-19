export const API = (
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1"
).replace(/\/$/, "");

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
    const error = new Error(
      Array.isArray(detail)
        ? detail.map((x) => x.msg).join("; ")
        : detail || `Falha na API (${response.status})`,
    );
    // Callers must be able to tell an expired token (401) apart from a
    // business error; the detail text alone ("Credenciais inválidas")
    // does not carry the status.
    error.status = response.status;
    throw error;
  }
  if (response.status === 204) return null;
  return response.json();
}

const PAGE_SIZE = 100;
const MAX_PAGES = 1000;

// Fetches every page of a list endpoint (skip/limit) until a page comes
// back shorter than the page size, so lists, search, selects and metrics
// never silently truncate at the API's default limit of 100.
export async function requestAll(path, token) {
  const separator = path.includes("?") ? "&" : "?";
  const items = [];
  for (let page = 0; page < MAX_PAGES; page += 1) {
    const skip = page * PAGE_SIZE;
    const batch = await request(
      `${path}${separator}skip=${skip}&limit=${PAGE_SIZE}`,
      token,
    );
    if (!Array.isArray(batch)) return batch;
    items.push(...batch);
    if (batch.length < PAGE_SIZE) break;
  }
  return items;
}
