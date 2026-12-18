import { Plus, Search } from "lucide-react";

export function MaterialsSection({ data, rows, query, setQuery, openModal }) {
  return (
    <section className="panel">
      <div className="panel-head">
        <div>
          <h3>Catálogo de materiais</h3>
          <p>Consulta e cadastro de materiais</p>
        </div>
        <div className="panel-actions">
          <div className="search-box">
            <Search size={16} />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Buscar material..."
            />
          </div>
          <button
            className="primary compact"
            onClick={() => openModal("material")}
          >
            <Plus size={15} /> Novo material
          </button>
        </div>
      </div>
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
            {rows.map((m) => (
              <tr key={m.id}>
                <td>{m.codigo || "—"}</td>
                <td>
                  <b>{m.nome}</b>
                </td>
                <td>
                  {m.categoria?.nome ||
                    data.categorias.find((c) => c.id === m.categoria_id)
                      ?.nome ||
                    "—"}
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
            ))}
          </tbody>
        </table>
        {!rows.length && (
          <div className="empty">Nenhum material encontrado.</div>
        )}
      </div>
    </section>
  );
}

export function StockSection({ data, openModal }) {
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
          className="primary compact"
          onClick={() => openModal("movement")}
        >
          <Plus size={15} /> Registrar movimentação
        </button>
      </div>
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
              const critical =
                m && Number(item.quantidade) <= Number(m.estoque_minimo || 0);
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
        {!data.estoque.length && (
          <div className="empty">
            Nenhum saldo cadastrado. Registre uma entrada para iniciar o
            controle.
          </div>
        )}
      </div>
    </section>
  );
}

export function SuppliersSection({ data, openModal }) {
  return (
    <section className="panel">
      <div className="panel-head">
        <div>
          <h3>Fornecedores</h3>
          <p>Cadastro, contatos e situação cadastral</p>
        </div>
        <button
          className="primary compact"
          onClick={() => openModal("supplier")}
        >
          <Plus size={15} /> Novo fornecedor
        </button>
      </div>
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
        {!data.fornecedores.length && (
          <div className="empty">Nenhum fornecedor cadastrado.</div>
        )}
      </div>
    </section>
  );
}
