import {
  Activity,
  AlertTriangle,
  Boxes,
  Building2,
  CheckCircle2,
  ClipboardList,
  Hammer,
  Package,
  PauseCircle,
  RefreshCw,
  ShieldCheck,
  Truck,
} from "lucide-react";
import { Metric } from "../components/ui.jsx";

const SECTION_LABELS = {
  obras: "Obras",
  materiais: "Materiais",
  estoque: "Estoque",
  solicitacoes: "Solicitações",
  pedidos: "Compras",
  categorias: "Categorias",
  unidades: "Unidades",
  fornecedores: "Fornecedores",
  usuarios: "Usuários",
  perfis: "Perfis",
};

export function OverviewSection({
  data,
  lowStock,
  loading,
  onRefresh,
  sectionErrors = {},
}) {
  const unavailable = Object.keys(sectionErrors);
  return (
    <>
      <div className="welcome-row">
        <div>
          <h1>Visão operacional</h1>
          <p className="muted">
            Acompanhe os principais indicadores da sua operação.
          </p>
        </div>
        <button
          type="button"
          className="secondary"
          onClick={onRefresh}
          disabled={loading}
        >
          <RefreshCw
            size={16}
            className={loading ? "spin" : ""}
            aria-hidden="true"
          />{" "}
          Atualizar
        </button>
      </div>
      {unavailable.length > 0 && (
        <div className="alert page-alert" role="alert">
          <AlertTriangle size={16} aria-hidden="true" />
          <span>
            Algumas seções não puderam ser carregadas (
            {unavailable.map((key) => SECTION_LABELS[key] || key).join(", ")}
            ). Os indicadores abaixo podem estar incompletos.
          </span>
          <button type="button" className="retry-button" onClick={onRefresh}>
            <RefreshCw size={13} aria-hidden="true" /> Tentar novamente
          </button>
        </div>
      )}
      <section className="metrics-grid">
        <Metric
          icon={Building2}
          label="Obras cadastradas"
          value={data.obras.length}
          detail="Obras no sistema"
          tone="cyan"
        />
        <Metric
          icon={Package}
          label="Materiais"
          value={data.materiais.length}
          detail="Itens catalogados"
          tone="violet"
        />
        <Metric
          icon={Boxes}
          label="Registros de estoque"
          value={data.estoque.length}
          detail="Saldos por obra e material"
          tone="green"
        />
        <Metric
          icon={AlertTriangle}
          label="Estoque crítico"
          value={lowStock.length}
          detail="Itens no mínimo ou abaixo"
          tone="orange"
        />
      </section>
      <section className="metrics-grid metrics-grid-secondary">
        <Metric
          icon={Hammer}
          label="Obras ativas"
          value={data.obras.filter((o) => o.status === "ativa").length}
          detail="Frentes em execução"
          tone="cyan"
        />
        <Metric
          icon={PauseCircle}
          label="Obras paralisadas"
          value={data.obras.filter((o) => o.status === "paralisada").length}
          detail="Exigem acompanhamento"
          tone="orange"
        />
        <Metric
          icon={CheckCircle2}
          label="Obras concluídas"
          value={data.obras.filter((o) => o.status === "concluida").length}
          detail="Histórico preservado"
          tone="green"
        />
        <Metric
          icon={ClipboardList}
          label="Solicitações pendentes"
          value={
            data.solicitacoes.filter((x) => x.status === "pendente").length
          }
          detail="Aguardando análise"
          tone="violet"
        />
      </section>
      <section className="content-grid">
        <article className="panel">
          <div className="panel-head">
            <div>
              <h3>Materiais em atenção</h3>
              <p>Itens que atingiram o estoque mínimo</p>
            </div>
            <span className="count">{lowStock.length}</span>
          </div>
          {lowStock.length ? (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Material</th>
                    <th>Saldo atual</th>
                    <th>Mínimo</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {lowStock.slice(0, 8).map((item) => {
                    const m = data.materiais.find(
                      (x) => x.id === item.material_id,
                    );
                    return (
                      <tr key={item.id}>
                        <td>
                          <b>{m?.nome || `Material #${item.material_id}`}</b>
                          <small>{m?.codigo || "—"}</small>
                        </td>
                        <td>{item.quantidade}</td>
                        <td>{m?.estoque_minimo ?? "—"}</td>
                        <td>
                          <span className="tag warning">Repor</span>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="empty">
              <ShieldCheck size={24} aria-hidden="true" />
              <b>Nenhum alerta de estoque</b>
              <span>Os saldos estão acima dos mínimos cadastrados.</span>
            </div>
          )}
        </article>
        <article className="panel summary-panel">
          <div className="panel-head">
            <div>
              <h3>Fluxo operacional</h3>
              <p>Resumo dos processos</p>
            </div>
            <Activity size={19} aria-hidden="true" />
          </div>
          <div className="summary-line">
            <span>
              <ClipboardList size={17} aria-hidden="true" /> Solicitações
            </span>
            <b>{data.solicitacoes.length}</b>
          </div>
          <div className="summary-line">
            <span>
              <Truck size={17} aria-hidden="true" /> Pedidos de compra
            </span>
            <b>{data.pedidos.length}</b>
          </div>
          <div className="summary-line">
            <span>
              <Hammer size={17} aria-hidden="true" /> Obras ativas
            </span>
            <b>{data.obras.filter((o) => o.status === "ativa").length}</b>
          </div>
          <div className="summary-note">
            <Activity size={16} aria-hidden="true" /> Indicadores atualizados
            via API.
          </div>
        </article>
      </section>
    </>
  );
}
