// Pure form-validation helpers (no DOM/React), unit-tested with node --test.

export function onlyDigits(value) {
  return String(value ?? "").replace(/\D/g, "");
}

// Formats a CNPJ as 00.000.000/0000-00 while typing.
export function maskCnpj(value) {
  const d = onlyDigits(value).slice(0, 14);
  return d
    .replace(/^(\d{2})(\d)/, "$1.$2")
    .replace(/^(\d{2})\.(\d{3})(\d)/, "$1.$2.$3")
    .replace(/\.(\d{3})(\d)/, ".$1/$2")
    .replace(/(\d{4})(\d)/, "$1-$2");
}

// Standard CNPJ check digits (mod 11, weights 5..2 then 6..2).
export function isValidCnpj(value) {
  const d = onlyDigits(value);
  if (d.length !== 14 || /^(\d)\1{13}$/.test(d)) return false;
  const digit = (length) => {
    let sum = 0;
    let weight = length - 7;
    for (let i = 0; i < length; i += 1) {
      sum += Number(d[i]) * weight;
      weight = weight === 2 ? 9 : weight - 1;
    }
    const rest = sum % 11;
    return rest < 2 ? 0 : 11 - rest;
  };
  return digit(12) === Number(d[12]) && digit(13) === Number(d[13]);
}

// Simple BR phone mask: (00) 0000-0000 or (00) 00000-0000.
export function maskPhone(value) {
  const d = onlyDigits(value).slice(0, 11);
  if (d.length <= 2) return d ? `(${d}` : "";
  if (d.length <= 6) return `(${d.slice(0, 2)}) ${d.slice(2)}`;
  if (d.length <= 10)
    return `(${d.slice(0, 2)}) ${d.slice(2, 6)}-${d.slice(6)}`;
  return `(${d.slice(0, 2)}) ${d.slice(2, 7)}-${d.slice(7)}`;
}

// Backend quantities/money are Numeric(12,2): at most 2 decimal places.
export function hasAtMost2Decimals(value) {
  if (value === "" || value === null || value === undefined) return true;
  const text = String(value).trim().replace(",", ".");
  if (!/^-?\d+(\.\d+)?$/.test(text)) return false;
  const decimals = text.split(".")[1] || "";
  return decimals.length <= 2;
}

export function isPositive2Decimals(value) {
  return (
    value !== "" &&
    value !== null &&
    value !== undefined &&
    Number(value) > 0 &&
    hasAtMost2Decimals(value)
  );
}

// estoque_maximo 0 means "no ceiling"; otherwise it must be >= minimo.
export function isValidStockRange(minimo, maximo) {
  const min = Number(minimo || 0);
  const max = Number(maximo || 0);
  if (!hasAtMost2Decimals(minimo) || !hasAtMost2Decimals(maximo))
    return false;
  if (min < 0 || max < 0) return false;
  return max === 0 || max >= min;
}

// Mirrors the backend minimum for user passwords (no user form in the UI
// yet; kept here so a future form shares the same rule).
export const MIN_PASSWORD_LENGTH = 12;
export function isValidPassword(value) {
  return String(value ?? "").length >= MIN_PASSWORD_LENGTH;
}

export function normalizeEmail(value) {
  return String(value ?? "")
    .trim()
    .toLowerCase();
}
