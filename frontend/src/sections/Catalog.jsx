import { Plus, Search } from "lucide-react";
import { SectionError } from "../components/ui.jsx";

function ReferencePanel({
  title,
  singular,
  description,
  items,
  nameLabel,
  nameOf,
  newLabel,
  emptyLabel,
  modalType,
  path,
  openModal,
  submit,
  pendingActions,
}) {
  return (
    <section className="panel">
      <div className="panel-head">
        <div>
          <h3>{title}</h3>
          <p>{description}</p>
        </div>
        <button
          type="button"
          className="primary compact"
          onClick={() => openModal(modalType)}
        >
          <Plus size={15} aria-hidden="true" /> {newLabel}
        </button>
      </div>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>{nameLabel}</th>
              <th>Descrição</th>
              <th>Status</th>
              <th>Ações</th>
            </tr>
          </thead>
          <tbody>
            {items.map((item) => {
              const busy = Boolean(
                pendingActions[`${modalType}-${item.id}-toggle`],
              );
              const active = item.ativo !== false;
              return (
                <tr key={item.id}>
                  <td>
                    <b>{nameOf(item)}</b>
                  </td>
                  <td>{item.descricao || "—"}</td>
                  <td>
                    <span
                      className={active ? "tag success" : "tag muted-tag"}
                    >
                      {active ? "Ativa" : "Inativa"}
                    </span>
                  </td>
                  <td>
                    <div className="table-actions">
                      <button
                        type="button"
                        className="secondary compact-button"
                        onClick={() => openModal(modalType, { ...item })}
                      >
                        Editar
                      </button>
                      <button
                        type="button"
                        className="secondary compact-button"
                        disabled={busy}
                        onClick={() =>
                          submit(
                            `${path}/${item.id}`,
                            { ativo: !active },
                            active
                              ? `${singular} desativada com sucesso.`
                              : `${singular} reativada com sucesso.`,
                            "PUT",
                            `${modalType}-${item.id}-toggle`,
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
        {!items.length && <div className="empty">{emptyLabel}</div>}
      </div>
    </section>
  );
}

export function MaterialsSection({
  data,
  rows,
  query,
  setQuery,
  openModal,
  submit,
  pendingActions = {},
  sectionError,
  onRetry,
}) {
  return (
    <>
    <section className="panel">
      <div className="panel-head">
        <div>
          <h3>Catálogo de materiais</h3>
          <p>Consulta e cadastro de materiais</p>
        </div>
        <div className="panel-actions">
          <div className="search-box">
            <Search size={16} aria-hidden="true" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Buscar material..."
              aria-label="Buscar material"
            />
          </div>
          <button
            type="button"
            className="primary compact"
            onClick={() => openModal("material")}
          >
            <Plus size={15} aria-hidden="true" /> Novo material
          </button>
        </div>
      </div>
      <SectionError message={sectionError} onRetry={onRetry} />
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Código</th>
              <th>Material</th>
              <th>Categoria</th>
              <th>Estoque mínimo</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((m) => {
              const categoria =
                m.categoria ||
                data.categorias.find((c) => c.id === m.categoria_id);
              return (
                <tr key={m.id}>
                  <td>{m.codigo || "—"}</td>
                  <td>
                    <b>{m.nome}</b>
                  </td>
                  <td>
                    {categoria
                      ? `${categoria.nome}${categoria.ativo === false ? " (inativa)" : ""}`
                      : "—"}
                  </td>
                  <td>{m.estoque_minimo ?? "—"}</td>
                  <td>
                    <span
                      className={
                        m.ativo === false ? "tag muted-tag" : "tag success"
                      }
                    >
                      {m.ativo === false ? "Inativo" : "Ativo"}
                    </span>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
        {!rows.length && !sectionError && (
          <div className="empty">Nenhum material encontrado.</div>
        )}
      </div>
    </section>
    <ReferencePanel
      title="Categorias"
      singular="Categoria"
      description="Agrupamento dos materiais do catálogo"
      items={data.categorias}
      nameLabel="Categoria"
      nameOf={(c) => c.nome}
      newLabel="Nova categoria"
      emptyLabel="Nenhuma categoria cadastrada. Cadastre uma para poder criar materiais."
      modalType="category"
      path="/materiais/categorias"
      openModal={openModal}
      submit={submit}
      pendingActions={pendingActions}
    />
    <ReferencePanel
      title="Unidades de medida"
      singular="Unidade de medida"
      description="Unidades usadas no estoque e nas movimentações"
      items={data.unidades}
      nameLabel="Sigla"
      nameOf={(u) => u.sigla}
      newLabel="Nova unidade"
      emptyLabel="Nenhuma unidade cadastrada. Cadastre uma para poder criar materiais."
      modalType="unit"
      path="/materiais/unidades"
      openModal={openModal}
      submit={submit}
      pendingActions={pendingActions}
    />
    </>
  );
}

export function StockSection({ data, openModal, sectionError, onRetry }) {
  return (
    <section className="panel">
      <div className="panel-head">
        <div>
          <h3>Posição de estoque</h3>
          <p>
            Saldo por obra e material — alterações via razão de movimentações
          </p>
        </div>
        <button
          type="button"
          className="primary compact"
          onClick={() => openModal("movement")}
        >
          <Plus size={15} aria-hidden="true" /> Registrar movimentação
        </button>
      </div>
      <SectionError message={sectionError} onRetry={onRetry} />
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Obra</th>
              <th>Material</th>
              <th>Quantidade</th>
              <th>Custo médio</th>
              <th>Condição</th>
            </tr>
          </thead>
          <tbody>
            {data.estoque.map((item) => {
              const m = data.materiais.find((x) => x.id === item.material_id);
              const minimo = Number(m?.estoque_minimo || 0);
              // Minimum 0 = no alert threshold, not permanently critical.
              const critical =
                m && minimo > 0 && Number(item.quantidade) <= minimo;
              return (
                <tr key={item.id}>
                  <td>
                    {data.obras.find((o) => o.id === item.obra_id)?.nome ||
                      `Obra #${item.obra_id}`}
                  </td>
                  <td>{m?.nome || `Material #${item.material_id}`}</td>
                  <td>
                    <b>{item.quantidade}</b>
                  </td>
                  <td>
                    {item.custo_medio == null
                      ? "—"
                      : Number(item.custo_medio).toLocaleString("pt-BR", {
                          style: "currency",
                          currency: "BRL",
                        })}
                  </td>
                  <td>
                    <span className={critical ? "tag warning" : "tag success"}>
                      {critical ? "Estoque crítico" : "Normal"}
                    </span>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
        {!data.estoque.length && !sectionError && (
          <div className="empty">
            Nenhum saldo cadastrado. Registre uma entrada para iniciar o
            controle.
          </div>
        )}
      </div>
    </section>
  );
}

export function SuppliersSection({ data, openModal, sectionError, onRetry }) {
  return (
    <section className="panel">
      <div className="panel-head">
        <div>
          <h3>Fornecedores</h3>
          <p>Cadastro, contatos e situação cadastral</p>
        </div>
        <button
          type="button"
          className="primary compact"
          onClick={() => openModal("supplier")}
        >
          <Plus size={15} aria-hidden="true" /> Novo fornecedor
        </button>
      </div>
      <SectionError message={sectionError} onRetry={onRetry} />
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Razão social</th>
              <th>CNPJ</th>
              <th>Contato</th>
              <th>Telefone</th>
              <th>E-mail</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {data.fornecedores.map((f) => (
              <tr key={f.id}>
                <td>
                  <b>{f.razao_social}</b>
                </td>
                <td>{f.cnpj}</td>
                <td>{f.contato || "—"}</td>
                <td>{f.telefone || "—"}</td>
                <td>{f.email || "—"}</td>
                <td>
                  <span className={f.ativo ? "tag success" : "tag muted-tag"}>
                    {f.ativo ? "Ativo" : "Inativo"}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {!data.fornecedores.length && !sectionError && (
          <div className="empty">Nenhum fornecedor cadastrado.</div>
        )}
      </div>
    </section>
  );
}
