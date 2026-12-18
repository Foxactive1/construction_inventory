import { ArrowDownToLine, ArrowUpRight, Check, Plus, X } from "lucide-react";

export function RequestsSection({ data, openModal, requestAction }) {
  return (
    <section className="panel">
      <div className="panel-head">
        <div>
          <h3>Solicitações de materiais</h3>
          <p>Criação, aprovação e atendimento com controle de acesso na API</p>
        </div>
        <button
          className="primary compact"
          onClick={() => openModal("request")}
        >
          <Plus size={15} /> Nova solicitação
        </button>
      </div>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Solicitação</th>
              <th>Material</th>
              <th>Obra</th>
              <th>Qtd.</th>
              <th>Status</th>
              <th>Data</th>
              <th>Ações</th>
            </tr>
          </thead>
          <tbody>
            {data.solicitacoes.map((item) => (
              <tr key={item.id}>
                <td>#{item.id}</td>
                <td>
                  {data.materiais.find((m) => m.id === item.material_id)
                    ?.nome || `Material #${item.material_id}`}
                </td>
                <td>
                  {data.obras.find((o) => o.id === item.obra_id)?.nome ||
                    `Obra #${item.obra_id}`}
                </td>
                <td>{item.quantidade}</td>
                <td>
                  <span className="tag">{item.status || "Registrada"}</span>
                </td>
                <td>
                  {item.created_at
                    ? new Date(item.created_at).toLocaleDateString("pt-BR")
                    : "—"}
                </td>
                <td>
                  <div className="table-actions">
                    {item.status === "pendente" && (
                      <>
                        <button
                          className="action-button approve"
                          title="Aprovar"
                          onClick={() =>
                            requestAction(
                              item.id,
                              "aprovar",
                              "Solicitação aprovada.",
                            )
                          }
                        >
                          <Check size={14} />
                        </button>
                        <button
                          className="action-button reject"
                          title="Recusar"
                          onClick={() =>
                            requestAction(
                              item.id,
                              "recusar",
                              "Solicitação recusada.",
                            )
                          }
                        >
                          <X size={14} />
                        </button>
                      </>
                    )}
                    {item.status === "aprovada" && (
                      <button
                        className="action-button approve"
                        title="Atender"
                        onClick={() =>
                          requestAction(
                            item.id,
                            "atender",
                            "Solicitação atendida e saída de estoque registrada.",
                          )
                        }
                      >
                        <ArrowDownToLine size={14} />
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {!data.solicitacoes.length && (
          <div className="empty">Nenhuma solicitação registrada.</div>
        )}
      </div>
    </section>
  );
}

export function PurchasesSection({ data, openModal, submit }) {
  return (
    <section className="panel">
      <div className="panel-head">
        <div>
          <h3>Pedidos de compra</h3>
          <p>Pedidos, recebimento parcial e entrada rastreável no estoque</p>
        </div>
        <button
          className="primary compact"
          onClick={() => openModal("purchase")}
        >
          <Plus size={15} /> Novo pedido
        </button>
      </div>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Pedido</th>
              <th>Fornecedor</th>
              <th>Obra destino</th>
              <th>Itens / recebimento</th>
              <th>Status</th>
              <th>Valor</th>
              <th>Ações</th>
            </tr>
          </thead>
          <tbody>
            {data.pedidos.map((p) => {
              const total = (p.itens || []).reduce(
                (sum, i) =>
                  sum + Number(i.quantidade) * Number(i.valor_unitario),
                0,
              );
              return (
                <tr key={p.id}>
                  <td>
                    <b>PC-{p.id}</b>
                    <small>
                      {p.data_pedido
                        ? new Date(p.data_pedido).toLocaleDateString("pt-BR")
                        : "—"}
                    </small>
                  </td>
                  <td>
                    {data.fornecedores.find((f) => f.id === p.fornecedor_id)
                      ?.razao_social || `Fornecedor #${p.fornecedor_id}`}
                  </td>
                  <td>
                    {data.obras.find((o) => o.id === p.obra_id)?.nome || "—"}
                  </td>
                  <td>
                    {(p.itens || []).map((i) => (
                      <div key={i.id} className="purchase-item">
                        <span>
                          {data.materiais.find((m) => m.id === i.material_id)
                            ?.nome || `Material #${i.material_id}`}
                        </span>
                        <small>
                          {i.quantidade_recebida} / {i.quantidade} recebidos
                        </small>
                      </div>
                    ))}
                  </td>
                  <td>
                    <span
                      className={
                        p.status === "recebido_total"
                          ? "tag success"
                          : p.status === "recebido_parcial"
                            ? "tag warning"
                            : "tag"
                      }
                    >
                      {String(p.status || "").replaceAll("_", " ")}
                    </span>
                  </td>
                  <td>
                    {total.toLocaleString("pt-BR", {
                      style: "currency",
                      currency: "BRL",
                    })}
                  </td>
                  <td>
                    <div className="table-actions">
                      {p.status === "rascunho" && (
                        <button
                          className="action-button approve"
                          title="Marcar como enviado"
                          onClick={() =>
                            submit(
                              `/pedidos/${p.id}/status`,
                              { novo_status: "enviado" },
                              "Pedido marcado como enviado.",
                              "PATCH",
                            )
                          }
                        >
                          <ArrowUpRight size={14} />
                        </button>
                      )}
                      {["enviado", "recebido_parcial"].includes(p.status) &&
                        (p.itens || [])
                          .filter(
                            (i) =>
                              Number(i.quantidade_recebida) <
                              Number(i.quantidade),
                          )
                          .map((i) => (
                            <button
                              key={i.id}
                              className="action-button approve"
                              title={`Receber ${data.materiais.find((m) => m.id === i.material_id)?.nome || "item"}`}
                              onClick={() =>
                                openModal("receive", {
                                  item_id: i.id,
                                  pedido_id: p.id,
                                  material_id: i.material_id,
                                  pendente:
                                    Number(i.quantidade) -
                                    Number(i.quantidade_recebida),
                                })
                              }
                            >
                              <ArrowDownToLine size={14} />
                            </button>
                          ))}
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
        {!data.pedidos.length && (
          <div className="empty">Nenhum pedido de compra cadastrado.</div>
        )}
      </div>
    </section>
  );
}
