import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity, AlertTriangle, ArrowDownToLine, ArrowUpRight, Boxes,
  Building2, ClipboardList, HardHat, LayoutDashboard, LogOut,
  Package, RefreshCw, Search, ShieldCheck, Truck
} from "lucide-react";

const API = (import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1").replace(/\/$/, "");

async function request(path, token, options = {}) {
  const response = await fetch(`${API}${path}`, {
    ...options,
    headers: {
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...options.headers,
    },
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    throw new Error(payload.detail || `Falha na API (${response.status})`);
  }
  if (response.status === 204) return null;
  return response.json();
}

function Login({ onLogin, busy, error }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  return <main className="login-shell">
    <section className="login-card">
      <div className="brand-mark"><HardHat size={25}/></div>
      <p className="eyebrow">INNOVAIDEIA · GESTÃO DE OBRAS</p>
      <h1>Construction<span>Inventory</span></h1>
      <p className="muted">Controle operacional de materiais, estoque e obras em um só lugar.</p>
      <form onSubmit={e => { e.preventDefault(); onLogin(username, password); }}>
        <label>E-mail ou usuário</label>
        <input autoComplete="username" value={username} onChange={e => setUsername(e.target.value)} required placeholder="seu@email.com"/>
        <label>Senha</label>
        <input type="password" autoComplete="current-password" value={password} onChange={e => setPassword(e.target.value)} required placeholder="Sua senha"/>
        {error && <div className="alert"><AlertTriangle size={16}/>{error}</div>}
        <button className="primary full" disabled={busy}>{busy ? "Autenticando..." : "Acessar painel"} <ArrowUpRight size={17}/></button>
      </form>
      <div className="login-foot"><ShieldCheck size={15}/> Acesso protegido por autenticação JWT</div>
    </section>
  </main>;
}

function Metric({ icon: Icon, label, value, detail, tone = "" }) {
  return <article className="metric">
    <div className={`metric-icon ${tone}`}><Icon size={19}/></div>
    <div className="metric-copy"><span>{label}</span><strong>{value}</strong><small>{detail}</small></div>
  </article>;
}

export default function App() {
  const [token, setToken] = useState(() => sessionStorage.getItem("ci_token") || "");
  const [user, setUser] = useState(() => sessionStorage.getItem("ci_user") || "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [data, setData] = useState({ obras: [], materiais: [], estoque: [], solicitacoes: [], pedidos: [] });
  const [loading, setLoading] = useState(false);
  const [query, setQuery] = useState("");
  const [section, setSection] = useState("overview");

  const loadData = useCallback(async currentToken => {
    setLoading(true); setError("");
    try {
      const endpoints = ["obras/", "materiais/", "estoque/", "solicitacoes/", "pedidos/"];
      const values = await Promise.all(endpoints.map(path => request(`/${path}`, currentToken)));
      setData({ obras: values[0], materiais: values[1], estoque: values[2], solicitacoes: values[3], pedidos: values[4] });
    } catch (err) {
      setError(err.message);
      if (/401|403|Credenciais|token/i.test(err.message)) logout();
    } finally { setLoading(false); }
  }, []);

  function logout() {
    sessionStorage.removeItem("ci_token"); sessionStorage.removeItem("ci_user");
    setToken(""); setUser(""); setData({ obras: [], materiais: [], estoque: [], solicitacoes: [], pedidos: [] });
  }

  async function login(username, password) {
    setBusy(true); setError("");
    try {
      const body = new URLSearchParams({ username, password });
      const response = await fetch(`${API}/auth/login`, { method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" }, body });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail || "Não foi possível autenticar.");
      sessionStorage.setItem("ci_token", payload.access_token);
      sessionStorage.setItem("ci_user", username);
      setToken(payload.access_token); setUser(username);
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }

  useEffect(() => { if (token) loadData(token); }, [token, loadData]);

  const lowStock = useMemo(() => data.estoque.filter(item => {
    const material = data.materiais.find(m => m.id === item.material_id);
    return material && Number(item.quantidade) <= Number(material.estoque_minimo || 0);
  }), [data.estoque, data.materiais]);

  const rows = useMemo(() => data.materiais.filter(m => `${m.nome} ${m.codigo || ""}`.toLowerCase().includes(query.toLowerCase())), [data.materiais, query]);

  if (!token) return <Login onLogin={login} busy={busy} error={error}/>;

  const nav = [
    { id: "overview", label: "Visão geral", icon: LayoutDashboard },
    { id: "materials", label: "Materiais", icon: Package },
    { id: "stock", label: "Estoque", icon: Boxes },
    { id: "requests", label: "Solicitações", icon: ClipboardList },
  ];

  return <div className="app-shell">
    <aside className="sidebar">
      <div className="side-brand"><div className="brand-mark"><HardHat size={22}/></div><div><b>Construction</b><span>INVENTORY</span></div></div>
      <div className="workspace"><span className="online-dot"/> AMBIENTE OPERACIONAL</div>
      <nav>{nav.map(item => <button key={item.id} className={section === item.id ? "nav-item active" : "nav-item"} onClick={() => setSection(item.id)}><item.icon size={18}/>{item.label}</button>)}</nav>
      <div className="side-bottom"><div className="user-chip"><div className="avatar">{(user[0] || "U").toUpperCase()}</div><div><b>{user}</b><span>Usuário autenticado</span></div></div><button className="logout" onClick={logout}><LogOut size={17}/> Sair</button></div>
    </aside>
    <main className="main-area">
      <header className="topbar"><div><span className="eyebrow">PAINEL DE CONTROLE</span><h2>{nav.find(n => n.id === section)?.label || "Visão geral"}</h2></div><div className="top-actions"><span className="status-pill"><span className="online-dot"/> API conectada</span><button className="icon-button" onClick={() => loadData(token)} title="Atualizar dados"><RefreshCw size={17}/></button></div></header>
      {error && <div className="alert page-alert"><AlertTriangle size={16}/>{error}</div>}
      {section === "overview" && <>
        <div className="welcome-row"><div><h1>Visão operacional</h1><p className="muted">Acompanhe os principais indicadores da sua operação.</p></div><button className="secondary" onClick={() => loadData(token)} disabled={loading}><RefreshCw size={16}/> Atualizar</button></div>
        <section className="metrics-grid">
          <Metric icon={Building2} label="Obras cadastradas" value={data.obras.length} detail="Obras no sistema" tone="cyan"/>
          <Metric icon={Package} label="Materiais" value={data.materiais.length} detail="Itens catalogados" tone="violet"/>
          <Metric icon={Boxes} label="Registros de estoque" value={data.estoque.length} detail="Saldos por obra e material" tone="green"/>
          <Metric icon={AlertTriangle} label="Estoque crítico" value={lowStock.length} detail="Itens no mínimo ou abaixo" tone="orange"/>
        </section>
        <section className="content-grid"><article className="panel"><div className="panel-head"><div><h3>Materiais em atenção</h3><p>Itens que atingiram o estoque mínimo</p></div><span className="count">{lowStock.length}</span></div>
          {lowStock.length ? <div className="table-wrap"><table><thead><tr><th>Material</th><th>Saldo atual</th><th>Mínimo</th><th>Status</th></tr></thead><tbody>{lowStock.slice(0, 8).map(item => {const m=data.materiais.find(x=>x.id===item.material_id);return <tr key={item.id}><td><b>{m?.nome || `Material #${item.material_id}`}</b><small>{m?.codigo || "—"}</small></td><td>{item.quantidade}</td><td>{m?.estoque_minimo ?? "—"}</td><td><span className="tag warning">Repor</span></td></tr>})}</tbody></table></div> : <div className="empty"><ShieldCheck size={24}/><b>Nenhum alerta de estoque</b><span>Os saldos estão acima dos mínimos cadastrados.</span></div>}
        </article><article className="panel summary-panel"><div className="panel-head"><div><h3>Fluxo operacional</h3><p>Resumo dos processos</p></div><Activity size={19}/></div><div className="summary-line"><span><ClipboardList size={17}/> Solicitações</span><b>{data.solicitacoes.length}</b></div><div className="summary-line"><span><Truck size={17}/> Pedidos de compra</span><b>{data.pedidos.length}</b></div><div className="summary-line"><span><Building2 size={17}/> Obras ativas</span><b>{data.obras.filter(o => String(o.status).toLowerCase().includes("ativa")).length}</b></div><div className="summary-note"><Activity size={16}/> Indicadores atualizados via API.</div></article></section>
      </>}
      {section === "materials" && <section className="panel"><div className="panel-head"><div><h3>Catálogo de materiais</h3><p>Consulta dos materiais cadastrados</p></div><div className="search-box"><Search size={16}/><input value={query} onChange={e=>setQuery(e.target.value)} placeholder="Buscar material..."/></div></div><div className="table-wrap"><table><thead><tr><th>Código</th><th>Material</th><th>Estoque mínimo</th><th>Status</th></tr></thead><tbody>{rows.map(m=><tr key={m.id}><td>{m.codigo || "—"}</td><td><b>{m.nome}</b></td><td>{m.estoque_minimo ?? "—"}</td><td><span className={m.ativo === false ? "tag muted-tag" : "tag success"}>{m.ativo === false ? "Inativo" : "Ativo"}</span></td></tr>)}</tbody></table>{!rows.length && <div className="empty">Nenhum material encontrado.</div>}</div></section>}
      {section === "stock" && <section className="panel"><div className="panel-head"><div><h3>Posição de estoque</h3><p>Saldo por obra e material</p></div></div><div className="table-wrap"><table><thead><tr><th>Obra</th><th>Material</th><th>Quantidade</th><th>Custo médio</th></tr></thead><tbody>{data.estoque.map(item=><tr key={item.id}><td>{data.obras.find(o=>o.id===item.obra_id)?.nome || `Obra #${item.obra_id}`}</td><td>{data.materiais.find(m=>m.id===item.material_id)?.nome || `Material #${item.material_id}`}</td><td><b>{item.quantidade}</b></td><td>{item.custo_medio == null ? "—" : Number(item.custo_medio).toLocaleString("pt-BR",{style:"currency",currency:"BRL"})}</td></tr>)}</tbody></table></div></section>}
      {section === "requests" && <section className="panel"><div className="panel-head"><div><h3>Solicitações de materiais</h3><p>Acompanhamento das solicitações registradas</p></div></div><div className="table-wrap"><table><thead><tr><th>Solicitação</th><th>Obra</th><th>Status</th><th>Data</th></tr></thead><tbody>{data.solicitacoes.map(item=><tr key={item.id}><td>#{item.id}</td><td>{data.obras.find(o=>o.id===item.obra_id)?.nome || `Obra #${item.obra_id}`}</td><td><span className="tag">{item.status || "Registrada"}</span></td><td>{item.created_at ? new Date(item.created_at).toLocaleDateString("pt-BR") : "—"}</td></tr>)}</tbody></table></div></section>}
      <footer>Construction Inventory <span>·</span> InNovaIdeia Assessoria em Tecnologia <span>·</span> v1.1</footer>
    </main>
  </div>;
}
