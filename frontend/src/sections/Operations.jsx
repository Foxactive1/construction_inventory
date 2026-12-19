import {
  ArrowDownToLine,
  ArrowUpRight,
  Check,
  Loader2,
  Plus,
  X,
} from "lucide-react";
import { SectionError } from "../components/ui.jsx";

function ActionIcon({ pending, icon: Icon }) {
  return pending ? (
    <Loader2 size={14} className="spin" aria-hidden="true" />
  ) : (
    <Icon size={14} aria-hidden="true" />
  );
}

export function RequestsSection({
  data,
  openModal,
  requestAction,
  pendingActions = {},
  sectionError,
  onRetry,
}) {
  return (
    <section className="panel">
      <div className="panel-head">
        <div>
          <h3>Solicitações de materiais</h3>
          <p>Criação, aprovação e atendimento com controle de acesso na API</p>
        </div>
        <button
          type="button"
          className="primary compact"
          onClick={() => openModal("request")}
        >
          <Plus size={15} aria-hidden="true" /> Nova solicitação
        </button>
      </div>
      <SectionError message={sectionError} onRetry={onRetry} />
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
            {data.solicitacoes.map((item) => {
              const busy = (action) =>
                Boolean(pendingActions[`solicitacao-${item.id}-${action}`]);
              const anyBusy = busy("aprovar") || busy("recusar") || busy("atender");
              return (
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
                            type="button"
                            className="action-button approve"
                            title="Aprovar"
                            aria-label={`Aprovar solicitação ${item.id}`}
                            disabled={anyBusy}
                            onClick={() =>
                              requestAction(
                                item.id,
                                "aprovar",
                                "Solicitação aprovada.",
                              )
                            }
                          >
                            <ActionIcon pending={busy("aprovar")} icon={Check} />
                          </button>
                          <button
                            type="button"
                            className="action-button reject"
                            title="Recusar"
                            aria-label={`Recusar solicitação ${item.id}`}
                            disabled={anyBusy}
                            onClick={() =>
                              requestAction(
                                item.id,
                                "recusar",
                                "Solicitação recusada.",
                              )
                            }
                          >
                            <ActionIcon pending={busy("recusar")} icon={X} />
                          </button>
                        </>
                      )}
                      {item.status === "aprovada" && (
                        <button
                          type="button"
                          className="action-button approve"
                          title="Atender"
                          aria-label={`Atender solicitação ${item.id}`}
                          disabled={anyBusy}
                          onClick={() =>
                            requestAction(
                              item.id,
                              "atender",
                              "Solicitação atendida e saída de estoque registrada.",
                            )
                          }
                        >
                          <ActionIcon
                            pending={busy("atender")}
                            icon={ArrowDownToLine}
                          />
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
        {!data.solicitacoes.length && !sectionError && (
          <div className="empty">Nenhuma solicitação registrada.</div>
        )}
      </div>
    </section>
  );
}

export function PurchasesSection({
  data,
  openModal,
  submit,
  pendingActions = {},
  sectionError,
  onRetry,
}) {
  return (
    <section className="panel">
      <div className="panel-head">
        <div>
          <h3>Pedidos de compra</h3>
          <p>Pedidos, recebimento parcial e entrada rastreável no estoque</p>
        </div>
        <button
          type="button"
          className="primary compact"
          onClick={() => openModal("purchase", { itens: [{}] })}
        >
          <Plus size={15} aria-hidden="true" /> Novo pedido
        </button>
      </div>
      <SectionError message={sectionError} onRetry={onRetry} />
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
              const itens = p.itens || [];
              // Costs may be masked (null) for lower profiles.
              const hasMaskedCost = itens.some((i) => i.valor_unitario == null);
              const total = itens.reduce(
                (sum, i) =>
                  sum + Number(i.quantidade) * Number(i.valor_unitario || 0),
                0,
              );
              const sending = Boolean(
                pendingActions[`pedido-${p.id}-enviado`],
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
                    {itens.map((i) => (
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
                    {hasMaskedCost
                      ? "—"
                      : total.toLocaleString("pt-BR", {
                          style: "currency",
                          currency: "BRL",
                        })}
                  </td>
                  <td>
                    <div className="table-actions">
                      {p.status === "rascunho" && (
                        <button
                          type="button"
                          className="action-button approve"
                          title="Marcar como enviado"
                          aria-label={`Marcar pedido PC-${p.id} como enviado`}
                          disabled={sending}
                          onClick={() =>
                            submit(
                              `/pedidos/${p.id}/status`,
                              { novo_status: "enviado" },
                              "Pedido marcado como enviado.",
                              "PATCH",
                              `pedido-${p.id}-enviado`,
                            )
                          }
                        >
                          <ActionIcon pending={sending} icon={ArrowUpRight} />
                        </button>
                      )}
                      {["enviado", "recebido_parcial"].includes(p.status) &&
                        itens
                          .filter(
                            (i) =>
                              Number(i.quantidade_recebida) <
                              Number(i.quantidade),
                          )
                          .map((i) => {
                            const materialName =
                              data.materiais.find(
                                (m) => m.id === i.material_id,
                              )?.nome || "item";
                            return (
                              <button
                                key={i.id}
                                type="button"
                                className="action-button approve"
                                title={`Receber ${materialName}`}
                                aria-label={`Receber ${materialName} do pedido PC-${p.id}`}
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
                                <ArrowDownToLine
                                  size={14}
                                  aria-hidden="true"
                                />
                              </button>
                            );
                          })}
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
        {!data.pedidos.length && !sectionError && (
          <div className="empty">Nenhum pedido de compra cadastrado.</div>
        )}
      </div>
    </section>
  );
}
