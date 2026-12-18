import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity, AlertTriangle, ArrowDownToLine, ArrowUpRight, Boxes, Building2,
  Check, ClipboardList, HardHat, LayoutDashboard, LogOut, Package, Pencil, Plus,
  RefreshCw, Search, ShieldCheck, Truck, Users, X
} from "lucide-react";

const API = (import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1").replace(/\/$/, "");
const EMPTY = { obras: [], usuarios: [], materiais: [], estoque: [], solicitacoes: [], pedidos: [], fornecedores: [], categorias: [], unidades: [] };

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
    const detail = payload.detail;
    throw new Error(Array.isArray(detail) ? detail.map(x => x.msg).join("; ") : detail || `Falha na API (${response.status})`);
  }
  if (response.status === 204) return null;
  return response.json();
}

function Login({ onLogin, busy, error }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  return <main className="login-shell"><section className="login-card">
    <div className="brand-mark"><HardHat size={25}/></div>
    <p className="eyebrow">INNOVAIDEIA · GESTÃO DE OBRAS</p>
    <h1>Construction<span>Inventory</span></h1>
    <p className="muted">Controle operacional de materiais, estoque e obras em um só lugar.</p>
    <form onSubmit={e => { e.preventDefault(); onLogin(username, password); }}>
      <label>E-mail ou usuário</label><input autoComplete="username" value={username} onChange={e => setUsername(e.target.value)} required placeholder="seu@email.com"/>
      <label>Senha</label><input type="password" autoComplete="current-password" value={password} onChange={e => setPassword(e.target.value)} required placeholder="Sua senha"/>
      {error && <div className="alert"><AlertTriangle size={16}/>{error}</div>}
      <button className="primary full" disabled={busy}>{busy ? "Autenticando..." : "Acessar painel"} <ArrowUpRight size={17}/></button>
    </form>
    <div className="login-foot"><ShieldCheck size={15}/> Acesso protegido por autenticação JWT</div>
  </section></main>;
}

function Metric({ icon: Icon, label, value, detail, tone = "" }) {
  return <article className="metric"><div className={`metric-icon ${tone}`}><Icon size={19}/></div><div className="metric-copy"><span>{label}</span><strong>{value}</strong><small>{detail}</small></div></article>;
}

function Modal({ title, onClose, children }) {
  return <div className="modal-backdrop" onMouseDown={e => { if (e.target === e.currentTarget) onClose(); }}>
    <section className="modal-card"><div className="modal-head"><div><span className="eyebrow">OPERAÇÃO</span><h3>{title}</h3></div><button className="icon-button" onClick={onClose} aria-label="Fechar"><X size={18}/></button></div>{children}</section>
  </div>;
}

function Field({ label, children }) { return <label className="form-field"><span>{label}</span>{children}</label>; }

export default function App() {
  const [token, setToken] = useState(() => sessionStorage.getItem("ci_token") || "");
  const [user, setUser] = useState(() => sessionStorage.getItem("ci_user") || "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [data, setData] = useState(EMPTY);
  const [loading, setLoading] = useState(false);
  const [query, setQuery] = useState("");
  const [section, setSection] = useState("overview");
  const [modal, setModal] = useState("");
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState({});
  const [team, setTeam] = useState([]);
  const [teamWork, setTeamWork] = useState(null);
  const [teamLoading, setTeamLoading] = useState(false);

  const loadData = useCallback(async currentToken => {
    setLoading(true); setError("");
    try {
      const endpoints = ["obras/", "materiais/", "estoque/", "solicitacoes/", "pedidos/", "materiais/categorias", "materiais/unidades", "fornecedores/"];
      const values = await Promise.all(endpoints.map(path => request(`/${path}`, currentToken)));
      const usuarios = await request("/usuarios/", currentToken).catch(() => []);
      setData({ obras: values[0], usuarios, materiais: values[1], estoque: values[2], solicitacoes: values[3], pedidos: values[4], categorias: values[5], unidades: values[6], fornecedores: values[7] });
    } catch (err) {
      setError(err.message);
      if (/401|token expirado/i.test(err.message)) logout();
    } finally { setLoading(false); }
  }, []);

  function logout() {
    sessionStorage.removeItem("ci_token"); sessionStorage.removeItem("ci_user");
    setToken(""); setUser(""); setData(EMPTY);
  }

  async function login(username, password) {
    setBusy(true); setError("");
    try {
      const body = new URLSearchParams({ username, password });
      const response = await fetch(`${API}/auth/login`, { method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" }, body });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail || "Não foi possível autenticar.");
      sessionStorage.setItem("ci_token", payload.access_token); sessionStorage.setItem("ci_user", username);
      setToken(payload.access_token); setUser(username);
    } catch (err) { setError(err.message); } finally { setBusy(false); }
  }

  useEffect(() => { if (token) loadData(token); }, [token, loadData]);

  const lowStock = useMemo(() => data.estoque.filter(item => {
    const material = data.materiais.find(m => m.id === item.material_id);
    return material && Number(item.quantidade) <= Number(material.estoque_minimo || 0);
  }), [data.estoque, data.materiais]);
  const rows = useMemo(() => data.materiais.filter(m => `${m.nome} ${m.codigo || ""}`.toLowerCase().includes(query.toLowerCase())), [data.materiais, query]);
  const workRows = useMemo(() => data.obras.filter(o => `${o.nome} ${o.codigo} ${o.endereco || ""}`.toLowerCase().includes(query.toLowerCase())), [data.obras, query]);

  function openModal(type, initial = {}) { setForm(initial); setError(""); setModal(type); }
  function closeModal() { if (!saving) setModal(""); }
  async function submit(path, payload, success, method = "POST") {
    setSaving(true); setError(""); setNotice("");
    try {
      await request(path, token, { method, body: JSON.stringify(payload) });
      setModal(""); setNotice(success); await loadData(token);
    } catch (err) { setError(err.message); }
    finally { setSaving(false); }
  }
  async function openTeam(obra) {
    setTeamWork(obra); setTeam([]); setForm({ usuario_id: "", papel: "" }); setError(""); setModal("team"); setTeamLoading(true);
    try { setTeam(await request(`/obras/${obra.id}/usuarios`, token)); }
    catch (err) { setError(err.message); }
    finally { setTeamLoading(false); }
  }
  async function addTeamMember(e) {
    e.preventDefault(); setSaving(true); setError("");
    try {
      await request(`/obras/${teamWork.id}/usuarios`, token, { method: "POST", body: JSON.stringify({ usuario_id: Number(form.usuario_id), papel: form.papel || null }) });
      setTeam(await request(`/obras/${teamWork.id}/usuarios`, token)); setForm({ usuario_id: "", papel: "" }); setNotice("Colaborador vinculado à obra.");
    } catch (err) { setError(err.message); }
    finally { setSaving(false); }
  }
  async function removeTeamMember(usuarioId) {
    setError("");
    try {
      await request(`/obras/${teamWork.id}/usuarios/${usuarioId}`, token, { method: "DELETE" });
      setTeam(await request(`/obras/${teamWork.id}/usuarios`, token)); setNotice("Vínculo removido.");
    } catch (err) { setError(err.message); }
  }
  async function requestAction(id, action, label) {
    setError(""); setNotice("");
    try { await request(`/solicitacoes/${id}/${action}`, token, { method: "POST" }); setNotice(label); await loadData(token); }
    catch (err) { setError(err.message); }
  }

  if (!token) return <Login onLogin={login} busy={busy} error={error}/>;

  const nav = [
    { id: "overview", label: "Visão geral", icon: LayoutDashboard },
    { id: "works", label: "Obras", icon: Building2 },
    { id: "materials", label: "Materiais", icon: Package },
    { id: "stock", label: "Estoque", icon: Boxes },
    { id: "requests", label: "Solicitações", icon: ClipboardList },
    { id: "purchases", label: "Compras", icon: Truck },
    { id: "suppliers", label: "Fornecedores", icon: Building2 },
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
      {error && !modal && <div className="alert page-alert"><AlertTriangle size={16}/>{error}</div>}
      {notice && <div className="notice page-alert"><Check size={16}/>{notice}<button onClick={() => setNotice("")} aria-label="Fechar"><X size={14}/></button></div>}
      {section === "overview" && <>
        <div className="welcome-row"><div><h1>Visão operacional</h1><p className="muted">Acompanhe os principais indicadores da sua operação.</p></div><button className="secondary" onClick={() => loadData(token)} disabled={loading}><RefreshCw size={16}/> Atualizar</button></div>
        <section className="metrics-grid">
          <Metric icon={Building2} label="Obras cadastradas" value={data.obras.length} detail="Obras no sistema" tone="cyan"/>
          <Metric icon={Package} label="Materiais" value={data.materiais.length} detail="Itens catalogados" tone="violet"/>
          <Metric icon={Boxes} label="Registros de estoque" value={data.estoque.length} detail="Saldos por obra e material" tone="green"/>
          <Metric icon={AlertTriangle} label="Estoque crítico" value={lowStock.length} detail="Itens no mínimo ou abaixo" tone="orange"/>
        </section>
        <section className="metrics-grid metrics-grid-secondary">
          <Metric icon={Building2} label="Obras ativas" value={data.obras.filter(o => o.status === "ativa").length} detail="Frentes em execução" tone="cyan"/>
          <Metric icon={Activity} label="Obras paralisadas" value={data.obras.filter(o => o.status === "paralisada").length} detail="Exigem acompanhamento" tone="orange"/>
          <Metric icon={Check} label="Obras concluídas" value={data.obras.filter(o => o.status === "concluida").length} detail="Histórico preservado" tone="green"/>
          <Metric icon={ClipboardList} label="Solicitações pendentes" value={data.solicitacoes.filter(x => x.status === "pendente").length} detail="Aguardando análise" tone="violet"/>
        </section>
        <section className="content-grid"><article className="panel"><div className="panel-head"><div><h3>Materiais em atenção</h3><p>Itens que atingiram o estoque mínimo</p></div><span className="count">{lowStock.length}</span></div>
          {lowStock.length ? <div className="table-wrap"><table><thead><tr><th>Material</th><th>Saldo atual</th><th>Mínimo</th><th>Status</th></tr></thead><tbody>{lowStock.slice(0, 8).map(item => {const m=data.materiais.find(x=>x.id===item.material_id);return <tr key={item.id}><td><b>{m?.nome || `Material #${item.material_id}`}</b><small>{m?.codigo || "—"}</small></td><td>{item.quantidade}</td><td>{m?.estoque_minimo ?? "—"}</td><td><span className="tag warning">Repor</span></td></tr>})}</tbody></table></div> : <div className="empty"><ShieldCheck size={24}/><b>Nenhum alerta de estoque</b><span>Os saldos estão acima dos mínimos cadastrados.</span></div>}
        </article><article className="panel summary-panel"><div className="panel-head"><div><h3>Fluxo operacional</h3><p>Resumo dos processos</p></div><Activity size={19}/></div><div className="summary-line"><span><ClipboardList size={17}/> Solicitações</span><b>{data.solicitacoes.length}</b></div><div className="summary-line"><span><Truck size={17}/> Pedidos de compra</span><b>{data.pedidos.length}</b></div><div className="summary-line"><span><Building2 size={17}/> Obras ativas</span><b>{data.obras.filter(o => String(o.status).toLowerCase().includes("ativa")).length}</b></div><div className="summary-note"><Activity size={16}/> Indicadores atualizados via API.</div></article></section>
      </>}
      {section === "works" && <section className="panel">
        <div className="panel-head"><div><h3>Gestão de obras</h3><p>Cadastro, responsáveis e acompanhamento do ciclo operacional</p></div>
          <div className="panel-actions"><div className="search-box"><Search size={16}/><input value={query} onChange={e=>setQuery(e.target.value)} placeholder="Buscar obra..."/></div>
          <button className="primary compact" onClick={() => openModal("work")}><Plus size={15}/> Nova obra</button></div>
        </div>
        <div className="table-wrap"><table><thead><tr><th>Código</th><th>Obra</th><th>Endereço</th><th>Responsável</th><th>Status</th><th>Ações</th></tr></thead>
          <tbody>{workRows.map(o=><tr key={o.id}><td><b>{o.codigo}</b></td><td><b>{o.nome}</b><small>{o.descricao || "Sem descrição"}</small></td><td>{o.endereco || "—"}</td>
            <td>{data.usuarios.find(u=>u.id===o.responsavel_id)?.nome || data.usuarios.find(u=>u.id===o.responsavel_id)?.email || (o.responsavel_id ? "Usuário #" + o.responsavel_id : "Não definido")}</td>
            <td><span className={o.status==="ativa"?"tag success":o.status==="paralisada"?"tag warning":"tag muted-tag"}>{o.status==="ativa"?"Ativa":o.status==="paralisada"?"Paralisada":"Concluída"}</span></td>
            <td><div className="table-actions"><button className="action-button" title="Equipe da obra" onClick={()=>openTeam(o)}><Users size={14}/></button><button className="action-button" title="Editar obra" onClick={()=>openModal("work",o)}><Pencil size={14}/></button></div></td>
          </tr>)}</tbody></table>{!workRows.length && <div className="empty">Nenhuma obra encontrada. Cadastre a primeira obra para iniciar o acompanhamento.</div>}</div>
      </section>}
      {section === "materials" && <section className="panel"><div className="panel-head"><div><h3>Catálogo de materiais</h3><p>Consulta e cadastro de materiais</p></div><div className="panel-actions"><div className="search-box"><Search size={16}/><input value={query} onChange={e=>setQuery(e.target.value)} placeholder="Buscar material..."/></div><button className="primary compact" onClick={() => openModal("material")}><Plus size={15}/> Novo material</button></div></div><div className="table-wrap"><table><thead><tr><th>Código</th><th>Material</th><th>Categoria</th><th>Estoque mínimo</th><th>Status</th></tr></thead><tbody>{rows.map(m=><tr key={m.id}><td>{m.codigo || "—"}</td><td><b>{m.nome}</b></td><td>{m.categoria?.nome || data.categorias.find(c=>c.id===m.categoria_id)?.nome || "—"}</td><td>{m.estoque_minimo ?? "—"}</td><td><span className={m.ativo === false ? "tag muted-tag" : "tag success"}>{m.ativo === false ? "Inativo" : "Ativo"}</span></td></tr>)}</tbody></table>{!rows.length && <div className="empty">Nenhum material encontrado.</div>}</div></section>}
      {section === "stock" && <section className="panel"><div className="panel-head"><div><h3>Posição de estoque</h3><p>Saldo por obra e material — alterações via razão de movimentações</p></div><button className="primary compact" onClick={() => openModal("movement")}><Plus size={15}/> Registrar movimentação</button></div><div className="table-wrap"><table><thead><tr><th>Obra</th><th>Material</th><th>Quantidade</th><th>Custo médio</th><th>Condição</th></tr></thead><tbody>{data.estoque.map(item=>{const m=data.materiais.find(x=>x.id===item.material_id);const critical=m && Number(item.quantidade)<=Number(m.estoque_minimo||0);return <tr key={item.id}><td>{data.obras.find(o=>o.id===item.obra_id)?.nome || `Obra #${item.obra_id}`}</td><td>{m?.nome || `Material #${item.material_id}`}</td><td><b>{item.quantidade}</b></td><td>{item.custo_medio == null ? "—" : Number(item.custo_medio).toLocaleString("pt-BR",{style:"currency",currency:"BRL"})}</td><td><span className={critical?"tag warning":"tag success"}>{critical?"Estoque crítico":"Normal"}</span></td></tr>})}</tbody></table>{!data.estoque.length && <div className="empty">Nenhum saldo cadastrado. Registre uma entrada para iniciar o controle.</div>}</div></section>}
      {section === "requests" && <section className="panel"><div className="panel-head"><div><h3>Solicitações de materiais</h3><p>Criação, aprovação e atendimento com controle de acesso na API</p></div><button className="primary compact" onClick={() => openModal("request")}><Plus size={15}/> Nova solicitação</button></div><div className="table-wrap"><table><thead><tr><th>Solicitação</th><th>Material</th><th>Obra</th><th>Qtd.</th><th>Status</th><th>Data</th><th>Ações</th></tr></thead><tbody>{data.solicitacoes.map(item=><tr key={item.id}><td>#{item.id}</td><td>{data.materiais.find(m=>m.id===item.material_id)?.nome || `Material #${item.material_id}`}</td><td>{data.obras.find(o=>o.id===item.obra_id)?.nome || `Obra #${item.obra_id}`}</td><td>{item.quantidade}</td><td><span className="tag">{item.status || "Registrada"}</span></td><td>{item.created_at ? new Date(item.created_at).toLocaleDateString("pt-BR") : "—"}</td><td><div className="table-actions">{item.status==="pendente" && <><button className="action-button approve" title="Aprovar" onClick={()=>requestAction(item.id,"aprovar","Solicitação aprovada.")}><Check size={14}/></button><button className="action-button reject" title="Recusar" onClick={()=>requestAction(item.id,"recusar","Solicitação recusada.")}><X size={14}/></button></>}{item.status==="aprovada" && <button className="action-button approve" title="Atender" onClick={()=>requestAction(item.id,"atender","Solicitação atendida e saída de estoque registrada.")}><ArrowDownToLine size={14}/></button>}</div></td></tr>)}</tbody></table>{!data.solicitacoes.length && <div className="empty">Nenhuma solicitação registrada.</div>}</div></section>}

      {section === "purchases" && <section className="panel"><div className="panel-head"><div><h3>Pedidos de compra</h3><p>Pedidos, recebimento parcial e entrada rastreável no estoque</p></div><button className="primary compact" onClick={() => openModal("purchase")}><Plus size={15}/> Novo pedido</button></div><div className="table-wrap"><table><thead><tr><th>Pedido</th><th>Fornecedor</th><th>Obra destino</th><th>Itens / recebimento</th><th>Status</th><th>Valor</th><th>Ações</th></tr></thead><tbody>{data.pedidos.map(p=>{const total=(p.itens||[]).reduce((sum,i)=>sum+Number(i.quantidade)*Number(i.valor_unitario),0);return <tr key={p.id}><td><b>PC-{p.id}</b><small>{p.data_pedido?new Date(p.data_pedido).toLocaleDateString("pt-BR"):"—"}</small></td><td>{data.fornecedores.find(f=>f.id===p.fornecedor_id)?.razao_social || `Fornecedor #${p.fornecedor_id}`}</td><td>{data.obras.find(o=>o.id===p.obra_id)?.nome || "—"}</td><td>{(p.itens||[]).map(i=><div key={i.id} className="purchase-item"><span>{data.materiais.find(m=>m.id===i.material_id)?.nome || `Material #${i.material_id}`}</span><small>{i.quantidade_recebida} / {i.quantidade} recebidos</small></div>)}</td><td><span className={p.status==="recebido_total"?"tag success":p.status==="recebido_parcial"?"tag warning":"tag"}>{String(p.status||"").replaceAll("_"," ")}</span></td><td>{total.toLocaleString("pt-BR",{style:"currency",currency:"BRL"})}</td><td><div className="table-actions">{p.status==="rascunho" && <button className="action-button approve" title="Marcar como enviado" onClick={()=>submit(`/pedidos/${p.id}/status`,{novo_status:"enviado"},"Pedido marcado como enviado.","PATCH")}><ArrowUpRight size={14}/></button>}{["enviado","recebido_parcial"].includes(p.status) && (p.itens||[]).filter(i=>Number(i.quantidade_recebida)<Number(i.quantidade)).map(i=><button key={i.id} className="action-button approve" title={`Receber ${data.materiais.find(m=>m.id===i.material_id)?.nome||"item"}`} onClick={()=>openModal("receive",{item_id:i.id,pedido_id:p.id,material_id:i.material_id,pendente:Number(i.quantidade)-Number(i.quantidade_recebida)})}><ArrowDownToLine size={14}/></button>)}</div></td></tr>})}</tbody></table>{!data.pedidos.length && <div className="empty">Nenhum pedido de compra cadastrado.</div>}</div></section>}
      {section === "suppliers" && <section className="panel"><div className="panel-head"><div><h3>Fornecedores</h3><p>Cadastro, contatos e situação cadastral</p></div><button className="primary compact" onClick={() => openModal("supplier")}><Plus size={15}/> Novo fornecedor</button></div><div className="table-wrap"><table><thead><tr><th>Razão social</th><th>CNPJ</th><th>Contato</th><th>Telefone</th><th>E-mail</th><th>Status</th></tr></thead><tbody>{data.fornecedores.map(f=><tr key={f.id}><td><b>{f.razao_social}</b></td><td>{f.cnpj}</td><td>{f.contato||"—"}</td><td>{f.telefone||"—"}</td><td>{f.email||"—"}</td><td><span className={f.ativo?"tag success":"tag muted-tag"}>{f.ativo?"Ativo":"Inativo"}</span></td></tr>)}</tbody></table>{!data.fornecedores.length && <div className="empty">Nenhum fornecedor cadastrado.</div>}</div></section>}
      <footer>Construction Inventory <span>·</span> InNovaIdeia Assessoria em Tecnologia <span>·</span> v1.2</footer>
    </main>

    {modal === "supplier" && <Modal title="Cadastrar fornecedor" onClose={closeModal}><form className="operation-form" onSubmit={e=>{e.preventDefault();submit("/fornecedores/",{razao_social:form.razao_social,cnpj:form.cnpj,contato:form.contato||null,telefone:form.telefone||null,email:form.email||null,endereco:form.endereco||null,ativo:true},"Fornecedor cadastrado com sucesso.");}}>
      <Field label="Razão social"><input required maxLength="150" value={form.razao_social||""} onChange={e=>setForm({...form,razao_social:e.target.value})}/></Field>
      <div className="form-grid"><Field label="CNPJ"><input required maxLength="18" placeholder="00.000.000/0000-00" value={form.cnpj||""} onChange={e=>setForm({...form,cnpj:e.target.value})}/></Field><Field label="Contato"><input maxLength="100" value={form.contato||""} onChange={e=>setForm({...form,contato:e.target.value})}/></Field><Field label="Telefone"><input maxLength="20" value={form.telefone||""} onChange={e=>setForm({...form,telefone:e.target.value})}/></Field><Field label="E-mail"><input type="email" maxLength="150" value={form.email||""} onChange={e=>setForm({...form,email:e.target.value})}/></Field></div>
      <Field label="Endereço"><input maxLength="200" value={form.endereco||""} onChange={e=>setForm({...form,endereco:e.target.value})}/></Field>
      {error && <div className="alert"><AlertTriangle size={15}/>{error}</div>}<div className="modal-actions"><button type="button" className="secondary" onClick={closeModal}>Cancelar</button><button className="primary" disabled={saving}>{saving?"Salvando...":"Salvar fornecedor"}</button></div>
    </form></Modal>}
    {modal === "purchase" && <Modal title="Criar pedido de compra" onClose={closeModal}><form className="operation-form" onSubmit={e=>{e.preventDefault();submit("/pedidos/",{fornecedor_id:Number(form.fornecedor_id),obra_id:Number(form.obra_id),observacao:form.observacao||null,itens:[{material_id:Number(form.material_id),quantidade:Number(form.quantidade),valor_unitario:Number(form.valor_unitario)}]},"Pedido criado como rascunho.");}}>
      <div className="form-grid"><Field label="Fornecedor"><select required value={form.fornecedor_id||""} onChange={e=>setForm({...form,fornecedor_id:e.target.value})}><option value="">Selecione</option>{data.fornecedores.filter(f=>f.ativo).map(f=><option key={f.id} value={f.id}>{f.razao_social}</option>)}</select></Field><Field label="Obra de destino"><select required value={form.obra_id||""} onChange={e=>setForm({...form,obra_id:e.target.value})}><option value="">Selecione</option>{data.obras.map(o=><option key={o.id} value={o.id}>{o.codigo} · {o.nome}</option>)}</select></Field><Field label="Material"><select required value={form.material_id||""} onChange={e=>setForm({...form,material_id:e.target.value})}><option value="">Selecione</option>{data.materiais.filter(m=>m.ativo).map(m=><option key={m.id} value={m.id}>{m.codigo} · {m.nome}</option>)}</select></Field><Field label="Quantidade"><input required type="number" min="0.01" step="0.01" value={form.quantidade||""} onChange={e=>setForm({...form,quantidade:e.target.value})}/></Field><Field label="Valor unitário (R$)"><input required type="number" min="0" step="0.01" value={form.valor_unitario||""} onChange={e=>setForm({...form,valor_unitario:e.target.value})}/></Field></div>
      <Field label="Observação"><textarea rows="3" value={form.observacao||""} onChange={e=>setForm({...form,observacao:e.target.value})}/></Field><p className="form-hint">O pedido é criado em rascunho. Após conferência, marque-o como enviado. O recebimento gera a movimentação de entrada e atualiza o saldo na mesma transação.</p>
      {error && <div className="alert"><AlertTriangle size={15}/>{error}</div>}<div className="modal-actions"><button type="button" className="secondary" onClick={closeModal}>Cancelar</button><button className="primary" disabled={saving||!data.fornecedores.some(f=>f.ativo)||!data.materiais.length||!data.obras.length}>{saving?"Criando...":"Criar pedido"}</button></div>
    </form></Modal>}
    {modal === "receive" && <Modal title="Registrar recebimento" onClose={closeModal}><form className="operation-form" onSubmit={e=>{e.preventDefault();submit(`/pedidos/itens/${form.item_id}/receber`,{quantidade:Number(form.quantidade)},"Recebimento registrado e estoque atualizado.");}}>
      <p className="form-hint">Pedido PC-{form.pedido_id} · {data.materiais.find(m=>m.id===form.material_id)?.nome||"Material"} · Quantidade pendente: {form.pendente}</p>
      <Field label="Quantidade recebida nesta entrega"><input required type="number" min="0.01" max={form.pendente} step="0.01" value={form.quantidade||""} onChange={e=>setForm({...form,quantidade:e.target.value})}/></Field>
      {error && <div className="alert"><AlertTriangle size={15}/>{error}</div>}<div className="modal-actions"><button type="button" className="secondary" onClick={closeModal}>Cancelar</button><button className="primary" disabled={saving||!form.quantidade||Number(form.quantidade)>form.pendente}>{saving?"Registrando...":"Confirmar recebimento"}</button></div>
    </form></Modal>}
    {modal === "team" && <Modal title={"Equipe · " + (teamWork?.nome || "Obra")} onClose={closeModal}>
      <div className="team-list">{teamLoading ? <div className="empty">Carregando equipe...</div> : team.length ? team.map(member=><div className="team-member" key={member.id}><div><b>{member.usuario_nome}</b><small>{member.usuario_email} · {member.papel || "Colaborador"}</small></div><button type="button" className="action-button reject" title="Remover vínculo" onClick={()=>removeTeamMember(member.usuario_id)}><X size={14}/></button></div>) : <div className="empty">Nenhum colaborador vinculado a esta obra.</div>}</div>
      <form className="operation-form team-form" onSubmit={addTeamMember}>
        <div className="form-grid"><Field label="ID do usuário"><input required type="number" min="1" value={form.usuario_id||""} onChange={e=>setForm({...form,usuario_id:e.target.value})} placeholder="ID cadastrado"/></Field><Field label="Papel na obra"><input maxLength="50" value={form.papel||""} onChange={e=>setForm({...form,papel:e.target.value})} placeholder="Ex.: Engenheiro, almoxarife"/></Field></div>
        {error && <div className="alert"><AlertTriangle size={15}/>{error}</div>}
        <div className="modal-actions"><button type="button" className="secondary" onClick={closeModal}>Fechar</button><button className="primary" disabled={saving||teamLoading}>{saving?"Vinculando...":"Adicionar colaborador"}</button></div>
      </form>
    </Modal>}
    {modal === "work" && <Modal title={form.id ? "Editar obra" : "Cadastrar obra"} onClose={closeModal}><form className="operation-form" onSubmit={e=>{e.preventDefault();const payload={codigo:form.codigo.trim(),nome:form.nome.trim(),descricao:form.descricao||null,endereco:form.endereco||null,responsavel_id:form.responsavel_id?Number(form.responsavel_id):null,status:form.status||"ativa"};submit(form.id?"/obras/"+form.id:"/obras/",payload,form.id?"Obra atualizada com sucesso.":"Obra cadastrada com sucesso.",form.id?"PUT":"POST");}}>
      <div className="form-grid"><Field label="Código"><input required maxLength="30" value={form.codigo||""} onChange={e=>setForm({...form,codigo:e.target.value})} placeholder="OBR-001"/></Field>
      <Field label="Nome da obra"><input required maxLength="100" value={form.nome||""} onChange={e=>setForm({...form,nome:e.target.value})} placeholder="Ex.: Residencial Horizonte"/></Field>
      {data.usuarios.length ? <Field label="Responsável"><select value={form.responsavel_id||""} onChange={e=>setForm({...form,responsavel_id:e.target.value})}><option value="">Não definido</option>{data.usuarios.filter(u=>u.ativo!==false).map(u=><option key={u.id} value={u.id}>{u.nome || u.email || "Usuário #"+u.id}</option>)}</select></Field> : <Field label="ID do responsável (opcional)"><input type="number" min="1" value={form.responsavel_id||""} onChange={e=>setForm({...form,responsavel_id:e.target.value})} placeholder="Informe o ID cadastrado"/></Field>}
      <Field label="Status"><select value={form.status||"ativa"} onChange={e=>setForm({...form,status:e.target.value})}><option value="ativa">Ativa</option><option value="paralisada">Paralisada</option><option value="concluida">Concluída</option></select></Field></div>
      <Field label="Endereço"><input maxLength="200" value={form.endereco||""} onChange={e=>setForm({...form,endereco:e.target.value})} placeholder="Endereço da obra"/></Field>
      <Field label="Descrição"><textarea rows="3" value={form.descricao||""} onChange={e=>setForm({...form,descricao:e.target.value})} placeholder="Escopo ou observações da obra"/></Field>
      {!data.usuarios.length && <p className="form-hint">A API valida se o responsável informado existe. O vínculo é opcional e pode ser definido posteriormente.</p>}
      {error && <div className="alert"><AlertTriangle size={15}/>{error}</div>}<div className="modal-actions"><button type="button" className="secondary" onClick={closeModal}>Cancelar</button><button className="primary" disabled={saving}>{saving?"Salvando...":form.id?"Salvar alterações":"Cadastrar obra"}</button></div>
    </form></Modal>}
    {modal === "material" && <Modal title="Cadastrar material" onClose={closeModal}><form className="operation-form" onSubmit={e=>{e.preventDefault();submit("/materiais/",{codigo:form.codigo,nome:form.nome,descricao:form.descricao||null,categoria_id:Number(form.categoria_id),unidade_id:Number(form.unidade_id),estoque_minimo:Number(form.estoque_minimo||0),estoque_maximo:Number(form.estoque_maximo||0),custo_medio:0,ativo:true},"Material cadastrado com sucesso.");}}>
      <div className="form-grid"><Field label="Código"><input required maxLength="30" value={form.codigo||""} onChange={e=>setForm({...form,codigo:e.target.value})}/></Field><Field label="Nome do material"><input required maxLength="100" value={form.nome||""} onChange={e=>setForm({...form,nome:e.target.value})}/></Field>
      <Field label="Categoria"><select required value={form.categoria_id||""} onChange={e=>setForm({...form,categoria_id:e.target.value})}><option value="">Selecione</option>{data.categorias.map(c=><option key={c.id} value={c.id}>{c.nome}</option>)}</select></Field><Field label="Unidade de medida"><select required value={form.unidade_id||""} onChange={e=>setForm({...form,unidade_id:e.target.value})}><option value="">Selecione</option>{data.unidades.map(u=><option key={u.id} value={u.id}>{u.sigla} · {u.descricao}</option>)}</select></Field>
      <Field label="Estoque mínimo"><input type="number" min="0" step="0.01" value={form.estoque_minimo||"0"} onChange={e=>setForm({...form,estoque_minimo:e.target.value})}/></Field><Field label="Estoque máximo"><input type="number" min="0" step="0.01" value={form.estoque_maximo||"0"} onChange={e=>setForm({...form,estoque_maximo:e.target.value})}/></Field></div>
      <Field label="Descrição"><textarea rows="3" value={form.descricao||""} onChange={e=>setForm({...form,descricao:e.target.value})}/></Field>
      {!data.categorias.length || !data.unidades.length ? <p className="form-hint">Cadastre categorias e unidades de medida pela API antes de criar materiais.</p>:null}
      {error && <div className="alert"><AlertTriangle size={15}/>{error}</div>}<div className="modal-actions"><button type="button" className="secondary" onClick={closeModal}>Cancelar</button><button className="primary" disabled={saving||!data.categorias.length||!data.unidades.length}>{saving?"Salvando...":"Salvar material"}</button></div>
    </form></Modal>}

    {modal === "movement" && <Modal title="Registrar movimentação" onClose={closeModal}><form className="operation-form" onSubmit={e=>{e.preventDefault();submit("/movimentacoes/",{obra_id:Number(form.obra_id),material_id:Number(form.material_id),tipo:form.tipo,quantidade:Number(form.quantidade),valor_unitario:form.valor_unitario===""?null:Number(form.valor_unitario),documento:form.documento||null,observacao:form.observacao||null},"Movimentação registrada; saldo atualizado pelo razão de estoque.");}}>
      <div className="form-grid"><Field label="Obra"><select required value={form.obra_id||""} onChange={e=>setForm({...form,obra_id:e.target.value})}><option value="">Selecione</option>{data.obras.map(o=><option key={o.id} value={o.id}>{o.codigo} · {o.nome}</option>)}</select></Field><Field label="Material"><select required value={form.material_id||""} onChange={e=>setForm({...form,material_id:e.target.value})}><option value="">Selecione</option>{data.materiais.filter(m=>m.ativo!==false).map(m=><option key={m.id} value={m.id}>{m.codigo} · {m.nome}</option>)}</select></Field>
      <Field label="Tipo de movimentação"><select required value={form.tipo||"entrada"} onChange={e=>setForm({...form,tipo:e.target.value})}><option value="entrada">Entrada</option><option value="saida">Saída</option></select></Field><Field label="Quantidade"><input required type="number" min="0.01" step="0.01" value={form.quantidade||""} onChange={e=>setForm({...form,quantidade:e.target.value})}/></Field>
      <Field label="Valor unitário (R$)"><input type="number" min="0" step="0.01" value={form.valor_unitario??""} onChange={e=>setForm({...form,valor_unitario:e.target.value})}/></Field><Field label="Documento / NF"><input maxLength="100" value={form.documento||""} onChange={e=>setForm({...form,documento:e.target.value})}/></Field></div>
      <Field label="Observação"><textarea rows="3" value={form.observacao||""} onChange={e=>setForm({...form,observacao:e.target.value})}/></Field>
      <p className="form-hint">O saldo não é editado diretamente. A API valida disponibilidade e registra a movimentação para manter a trilha de auditoria.</p>
      {error && <div className="alert"><AlertTriangle size={15}/>{error}</div>}<div className="modal-actions"><button type="button" className="secondary" onClick={closeModal}>Cancelar</button><button className="primary" disabled={saving}>{saving?"Registrando...":"Registrar movimentação"}</button></div>
    </form></Modal>}

    {modal === "request" && <Modal title="Nova solicitação de material" onClose={closeModal}><form className="operation-form" onSubmit={e=>{e.preventDefault();submit("/solicitacoes/",{obra_id:Number(form.obra_id),material_id:Number(form.material_id),quantidade:Number(form.quantidade),justificativa:form.justificativa||null},"Solicitação enviada para análise.");}}>
      <div className="form-grid"><Field label="Obra"><select required value={form.obra_id||""} onChange={e=>setForm({...form,obra_id:e.target.value})}><option value="">Selecione</option>{data.obras.map(o=><option key={o.id} value={o.id}>{o.codigo} · {o.nome}</option>)}</select></Field><Field label="Material"><select required value={form.material_id||""} onChange={e=>setForm({...form,material_id:e.target.value})}><option value="">Selecione</option>{data.materiais.filter(m=>m.ativo!==false).map(m=><option key={m.id} value={m.id}>{m.codigo} · {m.nome}</option>)}</select></Field></div>
      <Field label="Quantidade solicitada"><input required type="number" min="0.01" step="0.01" value={form.quantidade||""} onChange={e=>setForm({...form,quantidade:e.target.value})}/></Field><Field label="Justificativa"><textarea rows="3" value={form.justificativa||""} onChange={e=>setForm({...form,justificativa:e.target.value})}/></Field>
      {error && <div className="alert"><AlertTriangle size={15}/>{error}</div>}<div className="modal-actions"><button type="button" className="secondary" onClick={closeModal}>Cancelar</button><button className="primary" disabled={saving}>{saving?"Enviando...":"Enviar solicitação"}</button></div>
    </form></Modal>}
  </div>;
}
