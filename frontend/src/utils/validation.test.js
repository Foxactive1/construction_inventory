import assert from "node:assert/strict";
import { test } from "node:test";
import {
  hasAtMost2Decimals,
  isPositive2Decimals,
  isValidCnpj,
  isValidPassword,
  passwordProblem,
  isValidStockRange,
  maskCnpj,
  maskPhone,
  normalizeEmail,
} from "./validation.js";
import { friendlyApiMessage, friendlyNetworkMessage } from "./errors.js";

test("maskCnpj formats while typing", () => {
  assert.equal(maskCnpj("11222333000181"), "11.222.333/0001-81");
  assert.equal(maskCnpj("11222"), "11.222");
  assert.equal(maskCnpj(""), "");
});

test("isValidCnpj checks digits", () => {
  assert.equal(isValidCnpj("11.222.333/0001-81"), true);
  assert.equal(isValidCnpj("11.222.333/0001-82"), false);
  assert.equal(isValidCnpj("11.111.111/1111-11"), false);
  assert.equal(isValidCnpj("123"), false);
});

test("maskPhone formats landline and mobile", () => {
  assert.equal(maskPhone("1633334444"), "(16) 3333-4444");
  assert.equal(maskPhone("16999998888"), "(16) 99999-8888");
  assert.equal(maskPhone("16"), "(16");
});

test("decimal helpers enforce 2 places like Numeric(12,2)", () => {
  assert.equal(hasAtMost2Decimals("1.23"), true);
  assert.equal(hasAtMost2Decimals("1.234"), false);
  assert.equal(hasAtMost2Decimals(""), true);
  assert.equal(isPositive2Decimals("0.01"), true);
  assert.equal(isPositive2Decimals("0"), false);
  assert.equal(isPositive2Decimals(""), false);
});

test("stock range: max 0 = no ceiling, otherwise max >= min", () => {
  assert.equal(isValidStockRange(10, 0), true);
  assert.equal(isValidStockRange(10, 10), true);
  assert.equal(isValidStockRange(10, 5), false);
  assert.equal(isValidStockRange(-1, 0), false);
});

test("password mirrors backend rules and email is normalized", () => {
  assert.equal(isValidPassword("Abcdef1!ghij"), true);
  assert.equal(isValidPassword("Abc1!ghij"), false); // < 12
  assert.equal(isValidPassword("123456789012"), false); // no letters/special
  assert.equal(isValidPassword("abcdefghijkl"), false); // no upper/digit/special
  assert.equal(isValidPassword("Abcdefghijkl"), false); // no digit/special
  assert.equal(isValidPassword("Abcdefghijk1"), false); // no special
  assert.match(passwordProblem("curta"), /mínimo 12/);
  assert.equal(passwordProblem("Abcdef1!ghij"), "");
  assert.equal(normalizeEmail("  Foo@Bar.COM "), "foo@bar.com");
});

test("friendlyApiMessage never leaks HTML/5xx raw payloads", () => {
  assert.match(
    friendlyApiMessage(502, { detail: "<html>Bad Gateway</html>" }),
    /indisponível/,
  );
  assert.match(friendlyApiMessage(500, {}), /erro 500/);
  assert.match(friendlyApiMessage(403, {}), /permissão/);
});

test("friendlyApiMessage keeps pt-BR backend detail and translates 422", () => {
  assert.equal(
    friendlyApiMessage(400, {
      detail: "Entrada exige valor_unitario maior que zero.",
    }),
    "Entrada exige valor_unitario maior que zero.",
  );
  assert.match(
    friendlyApiMessage(422, {
      detail: [{ loc: ["body", "quantidade"], msg: "Field required" }],
    }),
    /obrigatório/,
  );
  assert.match(friendlyNetworkMessage("timeout"), /acordando/);
  assert.match(friendlyNetworkMessage("network"), /conectar/);
});
