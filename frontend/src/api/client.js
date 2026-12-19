import {
  friendlyApiMessage,
  friendlyNetworkMessage,
} from "../utils/errors.js";

const configuredBase = import.meta.env.VITE_API_BASE_URL;

// In a production build without VITE_API_BASE_URL the old silent fallback
// to localhost made the panel look broken with no explanation. Keep the
// fallback (so the error is visible in context) but flag it so the UI
// can show a clear configuration warning.
export const API_CONFIG_MISSING = Boolean(
  import.meta.env.PROD && !configuredBase,
);

export const API = (configuredBase || "http://localhost:8000/api/v1").replace(
  /\/$/,
  "",
);

// Free-tier cold starts took ~33s in the audit; allow a generous timeout
// and notify the caller (onSlow) after a few seconds so the UI can show
// "acordando o servidor…" instead of a frozen spinner.
const TIMEOUT_MS = 75000;
const SLOW_MS = 4000;

function apiError(message, status, code) {
  const error = new Error(message);
  error.status = status;
  if (code) error.code = code;
  return error;
}

export async function request(path, token, options = {}) {
  const {
    onSlow,
    signal: externalSignal,
    formEncoded,
    ...fetchOptions
  } = options;
  const controller = new AbortController();
  let timedOut = false;
  const timeout = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, TIMEOUT_MS);
  const slowTimer = onSlow ? setTimeout(onSlow, SLOW_MS) : null;
  const onExternalAbort = () => controller.abort();
  if (externalSignal) {
    if (externalSignal.aborted) controller.abort();
    else
      externalSignal.addEventListener("abort", onExternalAbort, {
        once: true,
      });
  }
  try {
    const response = await fetch(`${API}${path}`, {
      ...fetchOptions,
      signal: controller.signal,
      headers: {
        ...(fetchOptions.body && !formEncoded
          ? { "Content-Type": "application/json" }
          : {}),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...fetchOptions.headers,
      },
    });
    if (!response.ok) {
      // A 502 from a proxy is HTML, not JSON: never surface it raw.
      const payload = await response.json().catch(() => ({}));
      throw apiError(
        friendlyApiMessage(response.status, payload),
        response.status,
      );
    }
    if (response.status === 204) return null;
    return await response.json().catch(() => {
      throw apiError(friendlyApiMessage(502, {}), 502);
    });
  } catch (err) {
    if (err?.status) throw err;
    if (timedOut)
      throw apiError(friendlyNetworkMessage("timeout"), 0, "timeout");
    if (err?.name === "AbortError") {
      // Caller cancelled (stale load / logout): not a user-facing error.
      const aborted = apiError("Requisição cancelada.", 0, "aborted");
      aborted.name = "AbortError";
      throw aborted;
    }
    throw apiError(friendlyNetworkMessage("network"), 0, "network");
  } finally {
    clearTimeout(timeout);
    if (slowTimer) clearTimeout(slowTimer);
    if (externalSignal)
      externalSignal.removeEventListener("abort", onExternalAbort);
  }
}

export async function loginRequest(username, password, options = {}) {
  try {
    return await request("/auth/login", "", {
      method: "POST",
      formEncoded: true,
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({ username, password }),
      ...options,
    });
  } catch (err) {
    if (err.status === 401)
      throw apiError("E-mail ou senha inválidos.", 401);
    throw err;
  }
}

const PAGE_SIZE = 100;
const MAX_PAGES = 1000;

// Fetches every page of a list endpoint (skip/limit) until a page comes
// back shorter than the page size, so lists, search, selects and metrics
// never silently truncate at the API's default limit of 100.
export async function requestAll(path, token, options = {}) {
  const separator = path.includes("?") ? "&" : "?";
  const items = [];
  for (let page = 0; page < MAX_PAGES; page += 1) {
    const skip = page * PAGE_SIZE;
    const batch = await request(
      `${path}${separator}skip=${skip}&limit=${PAGE_SIZE}`,
      token,
      options,
    );
    if (!Array.isArray(batch)) return batch;
    items.push(...batch);
    if (batch.length < PAGE_SIZE) break;
  }
  return items;
}
