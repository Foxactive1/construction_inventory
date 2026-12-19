// Friendly pt-BR API error messages. Raw network/HTML/5xx payloads must
// never leak to the screen; backend `detail` strings (already pt-BR) are
// preserved when they look like a plain message.

const STATUS_MESSAGES = {
  400: "Não foi possível concluir: verifique os dados informados.",
  401: "Sessão expirada. Faça login novamente.",
  403: "Seu perfil não tem permissão para esta ação ou seção.",
  404: "Registro não encontrado. Atualize a tela e tente novamente.",
  409: "Conflito com o estado atual do registro. Atualize a tela e tente novamente.",
  422: "Verifique os dados informados e tente novamente.",
  429: "Muitas tentativas em pouco tempo. Aguarde um instante e tente novamente.",
};

function looksLikePlainMessage(text) {
  return (
    typeof text === "string" &&
    text.trim().length > 0 &&
    text.length <= 300 &&
    !/[<>]/.test(text) &&
    !/traceback|internal server error|bad gateway|service unavailable/i.test(
      text,
    )
  );
}

// Translates the common pydantic validation messages; unknown ones fall
// back to a generic pt-BR sentence instead of leaking English.
function translateValidationItem(item) {
  const msg = String(item?.msg || "");
  const field = Array.isArray(item?.loc)
    ? item.loc.filter((p) => p !== "body").join(".")
    : "";
  const prefix = field ? `Campo "${field}": ` : "";
  if (/field required/i.test(msg)) return `${prefix}preenchimento obrigatório.`;
  if (/greater than 0/i.test(msg)) return `${prefix}deve ser maior que zero.`;
  if (/greater than or equal to 0/i.test(msg))
    return `${prefix}não pode ser negativo.`;
  if (/at least (\d+) characters/i.test(msg))
    return `${prefix}deve ter pelo menos ${msg.match(/at least (\d+)/i)[1]} caracteres.`;
  if (/valid email/i.test(msg)) return `${prefix}informe um e-mail válido.`;
  if (/decimal places|max_digits/i.test(msg))
    return `${prefix}use no máximo 2 casas decimais.`;
  if (/value error/i.test(msg)) {
    // Business ValueErrors from the backend are already pt-BR.
    const detail = msg.replace(/^value error,\s*/i, "");
    if (looksLikePlainMessage(detail)) return detail;
  }
  return `${prefix}valor inválido.`;
}

export function friendlyApiMessage(status, payload) {
  const detail = payload?.detail;
  if (Array.isArray(detail) && detail.length)
    return detail.map(translateValidationItem).join(" ");
  if (status >= 500)
    return `O servidor está indisponível no momento (erro ${status}). Aguarde alguns instantes e tente novamente.`;
  if (looksLikePlainMessage(detail)) return detail;
  return (
    STATUS_MESSAGES[status] ||
    `Não foi possível concluir a operação (erro ${status}). Tente novamente.`
  );
}

export function friendlyNetworkMessage(kind) {
  if (kind === "timeout")
    return "O servidor demorou demais para responder (pode estar acordando). Tente novamente.";
  return "Não foi possível conectar ao servidor. Verifique sua conexão e tente novamente.";
}
