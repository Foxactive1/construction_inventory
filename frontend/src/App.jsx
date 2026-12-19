import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  Boxes,
  Building2,
  Check,
  ClipboardList,
  LayoutDashboard,
  Package,
  RefreshCw,
  Truck,
  X,
} from "lucide-react";
import { API, request, requestAll } from "./api/client.js";
import Login from "./components/Login.jsx";
import { OperationModals } from "./components/modals.jsx";
import { Sidebar } from "./components/Sidebar.jsx";
import {
  MaterialsSection,
  StockSection,
  SuppliersSection,
} from "./sections/Catalog.jsx";
import { PurchasesSection, RequestsSection } from "./sections/Operations.jsx";
import { OverviewSection } from "./sections/Overview.jsx";
import { WorksSection } from "./sections/Works.jsx";

const EMPTY = {
  obras: [],
  usuarios: [],
  materiais: [],
  estoque: [],
  solicitacoes: [],
  pedidos: [],
  fornecedores: [],
  categorias: [],
  unidades: [],
};

export default function App() {
  const [token, setToken] = useState(
    () => sessionStorage.getItem("ci_token") || "",
  );
  const [user, setUser] = useState(
    () => sessionStorage.getItem("ci_user") || "",
  );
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

  const loadData = useCallback(async (currentToken) => {
    setLoading(true);
    setError("");
    try {
      const endpoints = [
        "obras/",
        "materiais/",
        "estoque/",
        "solicitacoes/",
        "pedidos/",
        "materiais/categorias",
        "materiais/unidades",
        "fornecedores/",
      ];
      const values = await Promise.all(
        endpoints.map((path) => requestAll(`/${path}`, currentToken)),
      );
      const usuarios = await requestAll("/usuarios/", currentToken).catch(
        (err) => {
          // Non-admins get 403 here and simply see no user list; an
          // expired token (401) must still bubble up to force logout.
          if (err.status === 401) throw err;
          return [];
        },
      );
      setData({
        obras: values[0],
        usuarios,
        materiais: values[1],
        estoque: values[2],
        solicitacoes: values[3],
        pedidos: values[4],
        categorias: values[5],
        unidades: values[6],
        fornecedores: values[7],
      });
    } catch (err) {
      if (!handleAuthError(err)) setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  // Any 401 means the stored token is no longer accepted: drop the
  // session instead of leaving a dead panel behind a generic error.
  function handleAuthError(err) {
    if (err?.status !== 401) return false;
    logout();
    setError("Sessão expirada. Faça login novamente.");
    return true;
  }

  function logout() {
    sessionStorage.removeItem("ci_token");
    sessionStorage.removeItem("ci_user");
    setToken("");
    setUser("");
    setData(EMPTY);
  }

  async function login(username, password) {
    setBusy(true);
    setError("");
    try {
      const body = new URLSearchParams({ username, password });
      const response = await fetch(`${API}/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body,
      });
      const payload = await response.json();
      if (!response.ok)
        throw new Error(payload.detail || "Não foi possível autenticar.");
      sessionStorage.setItem("ci_token", payload.access_token);
      sessionStorage.setItem("ci_user", username);
      setToken(payload.access_token);
      setUser(username);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    if (token) loadData(token);
  }, [token, loadData]);

  const lowStock = useMemo(
    () =>
      data.estoque.filter((item) => {
        const material = data.materiais.find((m) => m.id === item.material_id);
        return (
          material &&
          Number(item.quantidade) <= Number(material.estoque_minimo || 0)
        );
      }),
    [data.estoque, data.materiais],
  );
  const rows = useMemo(
    () =>
      data.materiais.filter((m) =>
        `${m.nome} ${m.codigo || ""}`
          .toLowerCase()
          .includes(query.toLowerCase()),
      ),
    [data.materiais, query],
  );
  const workRows = useMemo(
    () =>
      data.obras.filter((o) =>
        `${o.nome} ${o.codigo} ${o.endereco || ""}`
          .toLowerCase()
          .includes(query.toLowerCase()),
      ),
    [data.obras, query],
  );

  function openModal(type, initial = {}) {
    setForm(initial);
    setError("");
    setModal(type);
  }
  function closeModal() {
    if (!saving) setModal("");
  }
  async function submit(path, payload, success, method = "POST") {
    setSaving(true);
    setError("");
    setNotice("");
    try {
      await request(path, token, { method, body: JSON.stringify(payload) });
      setModal("");
      setNotice(success);
      await loadData(token);
    } catch (err) {
      if (!handleAuthError(err)) setError(err.message);
    } finally {
      setSaving(false);
    }
  }
  async function openTeam(obra) {
    setTeamWork(obra);
    setTeam([]);
    setForm({ usuario_id: "", papel: "" });
    setError("");
    setModal("team");
    setTeamLoading(true);
    try {
      setTeam(await request(`/obras/${obra.id}/usuarios`, token));
    } catch (err) {
      if (!handleAuthError(err)) setError(err.message);
    } finally {
      setTeamLoading(false);
    }
  }
  async function addTeamMember(e) {
    e.preventDefault();
    setSaving(true);
    setError("");
    try {
      await request(`/obras/${teamWork.id}/usuarios`, token, {
        method: "POST",
        body: JSON.stringify({
          usuario_id: Number(form.usuario_id),
          papel: form.papel || null,
        }),
      });
      setTeam(await request(`/obras/${teamWork.id}/usuarios`, token));
      setForm({ usuario_id: "", papel: "" });
      setNotice("Colaborador vinculado à obra.");
    } catch (err) {
      if (!handleAuthError(err)) setError(err.message);
    } finally {
      setSaving(false);
    }
  }
  async function removeTeamMember(usuarioId) {
    setError("");
    try {
      await request(`/obras/${teamWork.id}/usuarios/${usuarioId}`, token, {
        method: "DELETE",
      });
      setTeam(await request(`/obras/${teamWork.id}/usuarios`, token));
      setNotice("Vínculo removido.");
    } catch (err) {
      if (!handleAuthError(err)) setError(err.message);
    }
  }
  async function requestAction(id, action, label) {
    setError("");
    setNotice("");
    try {
      await request(`/solicitacoes/${id}/${action}`, token, { method: "POST" });
      setNotice(label);
      await loadData(token);
    } catch (err) {
      if (!handleAuthError(err)) setError(err.message);
    }
  }

  if (!token) return <Login onLogin={login} busy={busy} error={error} />;

  const nav = [
    { id: "overview", label: "Visão geral", icon: LayoutDashboard },
    { id: "works", label: "Obras", icon: Building2 },
    { id: "materials", label: "Materiais", icon: Package },
    { id: "stock", label: "Estoque", icon: Boxes },
    { id: "requests", label: "Solicitações", icon: ClipboardList },
    { id: "purchases", label: "Compras", icon: Truck },
    { id: "suppliers", label: "Fornecedores", icon: Building2 },
  ];

  return (
    <div className="app-shell">
      <Sidebar
        nav={nav}
        section={section}
        setSection={setSection}
        user={user}
        logout={logout}
      />
      <main className="main-area">
        <header className="topbar">
          <div>
            <span className="eyebrow">PAINEL DE CONTROLE</span>
            <h2>{nav.find((n) => n.id === section)?.label || "Visão geral"}</h2>
          </div>
          <div className="top-actions">
            <span className="status-pill">
              <span className="online-dot" /> API conectada
            </span>
            <button
              className="icon-button"
              onClick={() => loadData(token)}
              title="Atualizar dados"
            >
              <RefreshCw size={17} />
            </button>
          </div>
        </header>
        {error && !modal && (
          <div className="alert page-alert">
            <AlertTriangle size={16} />
            {error}
          </div>
        )}
        {notice && (
          <div className="notice page-alert">
            <Check size={16} />
            {notice}
            <button onClick={() => setNotice("")} aria-label="Fechar">
              <X size={14} />
            </button>
          </div>
        )}
        {section === "overview" && (
          <OverviewSection
            data={data}
            lowStock={lowStock}
            loading={loading}
            onRefresh={() => loadData(token)}
          />
        )}
        {section === "works" && (
          <WorksSection
            data={data}
            workRows={workRows}
            query={query}
            setQuery={setQuery}
            openModal={openModal}
            openTeam={openTeam}
          />
        )}
        {section === "materials" && (
          <MaterialsSection
            data={data}
            rows={rows}
            query={query}
            setQuery={setQuery}
            openModal={openModal}
          />
        )}
        {section === "stock" && (
          <StockSection data={data} openModal={openModal} />
        )}
        {section === "requests" && (
          <RequestsSection
            data={data}
            openModal={openModal}
            requestAction={requestAction}
          />
        )}
        {section === "purchases" && (
          <PurchasesSection data={data} openModal={openModal} submit={submit} />
        )}
        {section === "suppliers" && (
          <SuppliersSection data={data} openModal={openModal} />
        )}
        <footer>
          Construction Inventory <span>·</span> InNovaIdeia Assessoria em
          Tecnologia <span>·</span> v1.2
        </footer>
      </main>
      <OperationModals
        modal={modal}
        closeModal={closeModal}
        form={form}
        setForm={setForm}
        data={data}
        error={error}
        saving={saving}
        submit={submit}
        team={team}
        teamWork={teamWork}
        teamLoading={teamLoading}
        addTeamMember={addTeamMember}
        removeTeamMember={removeTeamMember}
      />
    </div>
  );
}
