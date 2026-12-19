// Mirrors app/core/roles.py (ROLE_LEVELS): the profile NAME decides the
// access level; unknown names are denied by default (level -1).
export const PROFILE_LEVELS = {
  visitante: 0,
  usuario: 1,
  operador: 2,
  almoxarife: 2,
  gerente: 3,
  gestor: 3,
  admin: 4,
  administrador: 4,
};

export function profileLevel(nome) {
  return PROFILE_LEVELS[String(nome || "").trim().toLowerCase()];
}
