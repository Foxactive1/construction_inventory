import { Pencil, Plus, Search, Users } from "lucide-react";
import { SectionError } from "../components/ui.jsx";

export function WorksSection({
  data,
  workRows,
  query,
  setQuery,
  openModal,
  openTeam,
  sectionError,
  onRetry,
}) {
  return (
    <section className="panel">
      <div className="panel-head">
        <div>
          <h3>Gestão de obras</h3>
          <p>Cadastro, responsáveis e acompanhamento do ciclo operacional</p>
        </div>
        <div className="panel-actions">
          <div className="search-box">
            <Search size={16} aria-hidden="true" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Buscar obra..."
              aria-label="Buscar obra"
            />
          </div>
          <button
            type="button"
            className="primary compact"
            onClick={() => openModal("work")}
          >
            <Plus size={15} aria-hidden="true" /> Nova obra
          </button>
        </div>
      </div>
      <SectionError message={sectionError} onRetry={onRetry} />
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Código</th>
              <th>Obra</th>
              <th>Endereço</th>
              <th>Responsável</th>
              <th>Status</th>
              <th>Ações</th>
            </tr>
          </thead>
          <tbody>
            {workRows.map((o) => (
              <tr key={o.id}>
                <td>
                  <b>{o.codigo}</b>
                </td>
                <td>
                  <b>{o.nome}</b>
                  <small>{o.descricao || "Sem descrição"}</small>
                </td>
                <td>{o.endereco || "—"}</td>
                <td>
                  {data.usuarios.find((u) => u.id === o.responsavel_id)?.nome ||
                    data.usuarios.find((u) => u.id === o.responsavel_id)
                      ?.email ||
                    (o.responsavel_id
                      ? "Usuário #" + o.responsavel_id
                      : "Não definido")}
                </td>
                <td>
                  <span
                    className={
                      o.status === "ativa"
                        ? "tag success"
                        : o.status === "paralisada"
                          ? "tag warning"
                          : "tag muted-tag"
                    }
                  >
                    {o.status === "ativa"
                      ? "Ativa"
                      : o.status === "paralisada"
                        ? "Paralisada"
                        : "Concluída"}
                  </span>
                </td>
                <td>
                  <div className="table-actions">
                    <button
                      type="button"
                      className="action-button"
                      title="Equipe da obra"
                      aria-label={`Equipe da obra ${o.nome}`}
                      onClick={() => openTeam(o)}
                    >
                      <Users size={14} aria-hidden="true" />
                    </button>
                    <button
                      type="button"
                      className="action-button"
                      title="Editar obra"
                      aria-label={`Editar obra ${o.nome}`}
                      onClick={() => openModal("work", o)}
                    >
                      <Pencil size={14} aria-hidden="true" />
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {!workRows.length && !sectionError && (
          <div className="empty">
            Nenhuma obra encontrada. Cadastre a primeira obra para iniciar o
            acompanhamento.
          </div>
        )}
      </div>
    </section>
  );
}
