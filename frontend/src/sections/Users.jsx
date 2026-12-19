import { Plus, Search } from "lucide-react";
import { SectionError } from "../components/ui.jsx";
import { profileLevel } from "../utils/roles.js";

function levelLabel(nome) {
  const level = profileLevel(nome);
  return level === undefined
    ? "Sem nível conhecido (acesso negado)"
    : `Nível ${level}`;
}

export function UsersSection({
  data,
  query,
  setQuery,
  openModal,
  submit,
  pendingActions = {},
  currentUserEmail = "",
  sectionError,
  onRetry,
}) {
  const perfis = data.perfis || [];
  const perfilNome = (id) =>
    perfis.find((p) => p.id === id)?.nome || `Perfil #${id}`;
  const rows = data.usuarios.filter((u) =>
    `${u.nome} ${u.email} ${perfilNome(u.perfil_id)}`
      .toLowerCase()
      .includes(query.toLowerCase()),
  );
  // /usuarios/ and /perfis/ are admin-only; App loads them with
  // forbiddenIsEmpty, so a non-admin arrives here with both lists empty.
  // An admin always sees at least their own user and the admin profile,
  // so empty + empty (without a load error) means restricted access.
  const restricted = !sectionError && !data.usuarios.length && !perfis.length;

  if (restricted) {
    return (
      <section className="panel">
        <div className="panel-head">
          <div>
            <h3>Usuários</h3>
            <p>Administração de usuários e perfis de acesso</p>
          </div>
        </div>
        <div className="empty">
          Acesso restrito: somente administradores podem ver e gerenciar
          usuários e perfis.
        </div>
      </section>
    );
  }

  return (
    <>
      <section className="panel">
        <div className="panel-head">
          <div>
            <h3>Usuários</h3>
            <p>Cadastro, perfil de acesso e situação de cada usuário</p>
          </div>
          <div className="panel-actions">
            <div className="search-box">
              <Search size={16} aria-hidden="true" />
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Buscar usuário..."
                aria-label="Buscar usuário"
              />
            </div>
            <button
              type="button"
              className="primary compact"
              onClick={() => openModal("user")}
              disabled={!perfis.length}
              title={
                perfis.length
                  ? undefined
                  : "Cadastre um perfil antes de criar usuários"
              }
            >
              <Plus size={15} aria-hidden="true" /> Novo usuário
            </button>
          </div>
        </div>
        <SectionError message={sectionError} onRetry={onRetry} />
        {!perfis.length && !sectionError && (
          <div className="empty">
            Nenhum perfil cadastrado. Cadastre um perfil abaixo para poder
            criar usuários.
          </div>
        )}
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Nome</th>
                <th>E-mail</th>
                <th>Perfil</th>
                <th>Status</th>
                <th>Ações</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((u) => {
                const busy = Boolean(pendingActions[`user-${u.id}-toggle`]);
                const active = u.ativo !== false;
                const isSelf =
                  currentUserEmail &&
                  u.email?.toLowerCase() ===
                    currentUserEmail.trim().toLowerCase();
                return (
                  <tr key={u.id}>
                    <td>
                      <b>{u.nome}</b>
                      {isSelf ? " (você)" : ""}
                    </td>
                    <td>{u.email}</td>
                    <td>
                      {perfilNome(u.perfil_id)}{" "}
                      <span className="tag muted-tag">
                        {levelLabel(perfilNome(u.perfil_id))}
                      </span>
                    </td>
                    <td>
                      <span
                        className={active ? "tag success" : "tag muted-tag"}
                      >
                        {active ? "Ativo" : "Inativo"}
                      </span>
                    </td>
                    <td>
                      <div className="table-actions">
                        <button
                          type="button"
                          className="secondary compact-button"
                          onClick={() =>
                            openModal("user", { ...u, senha: "" })
                          }
                        >
                          Editar
                        </button>
                        <button
                          type="button"
                          className="secondary compact-button"
                          disabled={busy || (isSelf && active)}
                          title={
                            isSelf && active
                              ? "Você não pode inativar a própria conta"
                              : undefined
                          }
                          onClick={() =>
                            submit(
                              `/usuarios/${u.id}`,
                              { ativo: !active },
                              active
                                ? "Usuário desativado com sucesso."
                                : "Usuário reativado com sucesso.",
                              "PUT",
                              `user-${u.id}-toggle`,
                            )
                          }
                        >
                          {busy
                            ? "Salvando..."
                            : active
                              ? "Desativar"
                              : "Reativar"}
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          {!rows.length && !sectionError && (
            <div className="empty">Nenhum usuário encontrado.</div>
          )}
        </div>
      </section>

      <section className="panel">
        <div className="panel-head">
          <div>
            <h3>Perfis de acesso</h3>
            <p>
              O nome do perfil define o nível de acesso no sistema — use um
              dos nomes conhecidos
            </p>
          </div>
          <button
            type="button"
            className="primary compact"
            onClick={() => openModal("profile")}
          >
            <Plus size={15} aria-hidden="true" /> Novo perfil
          </button>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Perfil</th>
                <th>Descrição</th>
                <th>Nível</th>
                <th>Usuários</th>
                <th>Ações</th>
              </tr>
            </thead>
            <tbody>
              {perfis.map((p) => {
                const count = data.usuarios.filter(
                  (u) => u.perfil_id === p.id,
                ).length;
                const known = profileLevel(p.nome) !== undefined;
                return (
                  <tr key={p.id}>
                    <td>
                      <b>{p.nome}</b>
                    </td>
                    <td>{p.descricao || "—"}</td>
                    <td>
                      <span
                        className={known ? "tag success" : "tag warning"}
                      >
                        {levelLabel(p.nome)}
                      </span>
                    </td>
                    <td>{count}</td>
                    <td>
                      <div className="table-actions">
                        <button
                          type="button"
                          className="secondary compact-button"
                          onClick={() => openModal("profile", { ...p })}
                        >
                          Editar
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          {!perfis.length && (
            <div className="empty">Nenhum perfil cadastrado.</div>
          )}
        </div>
      </section>
    </>
  );
}
