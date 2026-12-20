import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  Boxes,
  Building2,
  Check,
  ClipboardList,
  Factory,
  Download,
  LayoutDashboard,
  Loader2,
  Package,
  RefreshCw,
  Truck,
  Users,
  X,
} from "lucide-react";
import pkg from "../package.json";
import {
  API_CONFIG_MISSING,
  loginRequest,
  request,
  requestAll,
} from "./api/client.js";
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
import { UsersSection } from "./sections/Users.jsx";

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
  perfis: [],
};

const CONFIG_ERROR = API_CONFIG_MISSING
  ? "Configuração ausente: VITE_API_BASE_URL não foi definida neste build de produção, então o painel tentará falar com localhost e não alcançará a API. Defina a variável no provedor de hospedagem e faça um novo deploy."
  : "";

// ativos=false: inactive suppliers/categories/units/materials must be
// visible with their "Inativo" tag (selects filter them out). The API
// defaults to active-only, which made those tags dead code.
const LOAD_ENDPOINTS = [
  ["obras", "/obras/"],
  ["materiais", "/materiais/?ativos=false"],
  ["estoque", "/estoque/"],
  ["solicitacoes", "/solicitacoes/"],
  ["pedidos", "/pedidos/"],
  ["categorias", "/materiais/categorias?ativos=false"],
  ["unidades", "/materiais/unidades?ativos=false"],
  ["fornecedores", "/fornecedores/?ativos=false"],
  // Non-admins get 403 on /usuarios/: that only means "no user list for
  // selects" (team/responsible fall back to ID), not a section failure.
  ["usuarios", "/usuarios/", { forbiddenIsEmpty: true }],
  // Same admin-only rule for profiles (user form needs the list).
  ["perfis", "/perfis/", { forbiddenIsEmpty: true }],
];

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

export default function App() {
  const [token, setToken] = useState(
    () => sessionStorage.getItem("ci_token") || "",
  );
  const [user, setUser] = useState(
    () => sessionStorage.getItem("ci_user") || "",
  );
  const [busy, setBusy] = useState(false);
  const [waking, setWaking] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [data, setData] = useState(EMPTY);
  const [sectionErrors, setSectionErrors] = useState({});
  const [apiStatus, setApiStatus] = useState("idle"); // idle|loading|ok|partial|error
  const [loading, setLoading] = useState(false);
  const [queries, setQueries] = useState({ works: "", materials: "", users: "" });
  const [section, setSection] = useState("overview");
  const [installPrompt, setInstallPrompt] = useState(null);
  useEffect(() => {
    const onBeforeInstall = (event) => {
      event.preventDefault();
      setInstallPrompt(event);
    };
    const onInstalled = () => setInstallPrompt(null);
    window.addEventListener("beforeinstallprompt", onBeforeInstall);
    window.addEventListener("appinstalled", onInstalled);
    return () => {
      window.removeEventListener("beforeinstallprompt", onBeforeInstall);
      window.removeEventListener("appinstalled", onInstalled);
    };
  }, []);
  async function installApp() {
    if (!installPrompt) return;
    await installPrompt.prompt();
    const { outcome } = await installPrompt.userChoice;
    if (outcome === "accepted") setInstallPrompt(null);
  }
  const [modal, setModal] = useState("");
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState({});
  const [team, setTeam] = useState([]);
  const [teamWork, setTeamWork] = useState(null);
  const [teamLoading, setTeamLoading] = useState(false);
  const [pendingActions, setPendingActions] = useState({});

  const loadSeq = useRef(0);
  const loadAbort = useRef(null);
  const teamSeq = useRef(0);
  const savingRef = useRef(false);
  const pendingRef = useRef(new Set());
  const dataRef = useRef(data);
  dataRef.current = data;

  const setSavingBoth = useCallback((value) => {
    savingRef.current = value;
    setSaving(value);
  }, []);

  // Stable handler (Modal subscribes once): reads the saving ref so Esc
  // and backdrop clicks are refused while a save is in flight.
  const closeModal = useCallback(() => {
    if (!savingRef.current) setModal("");
  }, []);

  const logout = useCallback(() => {
    loadSeq.current += 1;
    teamSeq.current += 1;
    loadAbort.current?.abort();
    sessionStorage.removeItem("ci_token");
    sessionStorage.removeItem("ci_user");
    setToken("");
    setUser("");
    setData(EMPTY);
    setSectionErrors({});
    setApiStatus("idle");
    setNotice("");
    setModal("");
    setTeam([]);
    setTeamWork(null);
    setQueries({ works: "", materials: "", users: "" });
    setSection("overview");
  }, []);

  // Any 401 means the stored token is no longer accepted: drop the
  // session instead of leaving a dead panel behind a generic error.
  const handleAuthError = useCallback(
    (err) => {
      if (err?.status !== 401) return false;
      logout();
      setError("Sessão expirada. Faça login novamente.");
      return true;
    },
    [logout],
  );

  // Partial-failure tolerant load: one endpoint failing (e.g. visitante
  // gets 403 on estoque/fornecedores) must not zero the whole panel.
  // Failed sections keep their previous data and get a per-section
  // error; a 401 anywhere still forces logout. A sequence number +
  // AbortController make stale responses harmless (user switch, double
  // refresh).
  const loadData = useCallback(
    async (currentToken) => {
      const seq = ++loadSeq.current;
      loadAbort.current?.abort();
      const controller = new AbortController();
      loadAbort.current = controller;
      setLoading(true);
      setApiStatus("loading");
      const onSlow = () => {
        if (loadSeq.current === seq) setWaking(true);
      };
      try {
        const results = await Promise.allSettled(
          LOAD_ENDPOINTS.map(([, path]) =>
            requestAll(path, currentToken, {
              signal: controller.signal,
              onSlow,
            }),
          ),
        );
        if (loadSeq.current !== seq) return { stale: true };
        const authFailure = results.find(
          (r) => r.status === "rejected" && r.reason?.status === 401,
        );
        if (authFailure) {
          handleAuthError(authFailure.reason);
          return { auth: true };
        }
        const next = { ...dataRef.current };
        const errors = {};
        let failures = 0;
        results.forEach((result, index) => {
          const [key, , opts] = LOAD_ENDPOINTS[index];
          if (result.status === "fulfilled") {
            next[key] = Array.isArray(result.value) ? result.value : [];
          } else if (opts?.forbiddenIsEmpty && result.reason?.status === 403) {
            next[key] = [];
          } else {
            failures += 1;
            errors[key] =
              result.reason?.status === 403
                ? `Seu perfil não tem acesso a ${SECTION_LABELS[key].toLowerCase()}. As demais seções continuam disponíveis.`
                : `${SECTION_LABELS[key]} não pôde ser carregado: ${result.reason?.message || "erro inesperado."}`;
          }
        });
        setData(next);
        setSectionErrors(errors);
        setApiStatus(
          failures === 0
            ? "ok"
            : failures === LOAD_ENDPOINTS.length
              ? "error"
              : "partial",
        );
        return { failures };
      } finally {
        if (loadSeq.current === seq) {
          setLoading(false);
          setWaking(false);
        }
      }
    },
    [handleAuthError],
  );

  async function login(username, password) {
    if (busy) return;
    setBusy(true);
    setWaking(false);
    setError("");
    try {
      const payload = await loginRequest(username, password, {
        onSlow: () => setWaking(true),
      });
      sessionStorage.setItem("ci_token", payload.access_token);
      sessionStorage.setItem("ci_user", username);
      // Never flash the previous user's data under a new session.
      setData(EMPTY);
      setSectionErrors({});
      setNotice("");
      setSection("overview");
      setToken(payload.access_token);
      setUser(username);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
      setWaking(false);
    }
  }

  useEffect(() => {
    if (token) loadData(token);
  }, [token, loadData]);

  // Notices expire on their own instead of lingering over later errors.
  useEffect(() => {
    if (!notice) return undefined;
    const timer = setTimeout(() => setNotice(""), 6000);
    return () => clearTimeout(timer);
  }, [notice]);

  const lowStock = useMemo(
    () =>
      data.estoque.filter((item) => {
        const material = data.materiais.find((m) => m.id === item.material_id);
        const minimo = Number(material?.estoque_minimo || 0);
        // Minimum 0 means "no alert threshold", not "always critical".
        return (
          material && minimo > 0 && Number(item.quantidade) <= minimo
        );
      }),
    [data.estoque, data.materiais],
  );
  const rows = useMemo(
    () =>
      data.materiais.filter((m) =>
        `${m.nome} ${m.codigo || ""}`
          .toLowerCase()
          .includes(queries.materials.toLowerCase()),
      ),
    [data.materiais, queries.materials],
  );
  const workRows = useMemo(
    () =>
      data.obras.filter((o) =>
        `${o.nome} ${o.codigo} ${o.endereco || ""}`
          .toLowerCase()
          .includes(queries.works.toLowerCase()),
      ),
    [data.obras, queries.works],
  );

  function openModal(type, initial = {}) {
    setForm(initial);
    setError("");
    setModal(type);
  }

  // Runs a row action at most once per key until it settles (double
  // click guard); the key also drives the disabled/spinner UI state.
  async function runAction(key, action) {
    if (pendingRef.current.has(key)) return;
    pendingRef.current.add(key);
    setPendingActions((prev) => ({ ...prev, [key]: true }));
    try {
      await action();
    } finally {
      pendingRef.current.delete(key);
      setPendingActions((prev) => {
        const next = { ...prev };
        delete next[key];
        return next;
      });
    }
  }

  async function submit(path, payload, success, method = "POST", actionKey) {
    const run = async () => {
      if (savingRef.current && !actionKey) return;
      setSavingBoth(true);
      setError("");
      setNotice("");
      try {
        await request(path, token, { method, body: JSON.stringify(payload) });
        setModal("");
        const reload = await loadData(token);
        if (reload?.failures) {
          // Success + reload failure in ONE message, not a green notice
          // competing with a red banner.
          setNotice(
            `${success} Porém, parte da tela não pôde ser atualizada — use "Atualizar" para recarregar.`,
          );
        } else if (!reload?.auth && !reload?.stale) {
          setNotice(success);
        }
      } catch (err) {
        if (!handleAuthError(err)) setError(err.message);
      } finally {
        setSavingBoth(false);
      }
    };
    if (actionKey) return runAction(actionKey, run);
    return run();
  }

  async function openTeam(obra) {
    const seq = ++teamSeq.current;
    setTeamWork(obra);
    setTeam([]);
    setForm({ usuario_id: "", papel: "" });
    setError("");
    setModal("team");
    setTeamLoading(true);
    try {
      const members = await request(`/obras/${obra.id}/usuarios`, token);
      if (teamSeq.current === seq) setTeam(members);
    } catch (err) {
      if (teamSeq.current === seq && !handleAuthError(err))
        setError(err.message);
    } finally {
      if (teamSeq.current === seq) setTeamLoading(false);
    }
  }

  async function addTeamMember(e) {
    e.preventDefault();
    if (savingRef.current) return;
    setSavingBoth(true);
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
      setSavingBoth(false);
    }
  }

  function removeTeamMember(usuarioId) {
    return runAction(`team-remove-${usuarioId}`, async () => {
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
    });
  }

  function requestAction(id, action, label) {
    return runAction(`solicitacao-${id}-${action}`, async () => {
      setError("");
      setNotice("");
      try {
        await request(`/solicitacoes/${id}/${action}`, token, {
          method: "POST",
        });
        const reload = await loadData(token);
        if (reload?.failures)
          setNotice(
            `${label} Porém, parte da tela não pôde ser atualizada — use "Atualizar".`,
          );
        else if (!reload?.auth && !reload?.stale) setNotice(label);
      } catch (err) {
        if (!handleAuthError(err)) setError(err.message);
      }
    });
  }

  function refresh() {
    setError("");
    setNotice("");
    loadData(token);
  }

  if (!token)
    return (
      <Login
        onLogin={login}
        busy={busy}
        waking={waking}
        error={error}
        configError={CONFIG_ERROR}
      />
    );

  const nav = [
    { id: "overview", label: "Visão geral", icon: LayoutDashboard },
    { id: "works", label: "Obras", icon: Building2 },
    { id: "materials", label: "Materiais", icon: Package },
    { id: "stock", label: "Estoque", icon: Boxes },
    { id: "requests", label: "Solicitações", icon: ClipboardList },
    { id: "purchases", label: "Compras", icon: Truck },
    { id: "suppliers", label: "Fornecedores", icon: Factory },
    { id: "users", label: "Usuários", icon: Users },
  ];

  const pill = {
    idle: ["API não verificada", "idle"],
    loading: ["Conectando à API…", "loading"],
    ok: ["API conectada", "ok"],
    partial: ["API parcialmente indisponível", "partial"],
    error: ["API indisponível", "error"],
  }[apiStatus];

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
            <span className={`status-pill status-${pill[1]}`} role="status">
              <span className={`online-dot dot-${pill[1]}`} aria-hidden="true" />{" "}
              {pill[0]}
            </span>
            {installPrompt && (
              <button
                type="button"
                className="secondary compact-button"
                onClick={installApp}
                title="Instalar o aplicativo neste dispositivo"
              >
                <Download size={15} aria-hidden="true" /> Instalar app
              </button>
            )}
            <button
              type="button"
              className="icon-button"
              onClick={refresh}
              disabled={loading}
              title="Atualizar dados"
              aria-label="Atualizar dados"
            >
              <RefreshCw
                size={17}
                className={loading ? "spin" : ""}
                aria-hidden="true"
              />
            </button>
          </div>
        </header>
        {CONFIG_ERROR && (
          <div className="alert page-alert" role="alert">
            <AlertTriangle size={16} aria-hidden="true" />
            {CONFIG_ERROR}
          </div>
        )}
        {loading && waking && (
          <div className="notice page-alert" role="status">
            <Loader2 size={16} className="spin" aria-hidden="true" />
            Acordando o servidor… no primeiro acesso isso pode levar até um
            minuto.
          </div>
        )}
        {error && !modal && (
          <div className="alert page-alert" role="alert">
            <AlertTriangle size={16} aria-hidden="true" />
            <span>{error}</span>
            <button type="button" className="retry-button" onClick={refresh}>
              <RefreshCw size={13} aria-hidden="true" /> Tentar novamente
            </button>
          </div>
        )}
        {notice && (
          <div className="notice page-alert" role="status">
            <Check size={16} aria-hidden="true" />
            {notice}
            <button
              type="button"
              onClick={() => setNotice("")}
              aria-label="Fechar aviso"
            >
              <X size={14} aria-hidden="true" />
            </button>
          </div>
        )}
        {section === "overview" && (
          <OverviewSection
            data={data}
            lowStock={lowStock}
            loading={loading}
            onRefresh={refresh}
            sectionErrors={sectionErrors}
          />
        )}
        {section === "works" && (
          <WorksSection
            data={data}
            workRows={workRows}
            query={queries.works}
            setQuery={(value) =>
              setQueries((prev) => ({ ...prev, works: value }))
            }
            openModal={openModal}
            openTeam={openTeam}
            sectionError={sectionErrors.obras}
            onRetry={refresh}
          />
        )}
        {section === "materials" && (
          <MaterialsSection
            data={data}
            rows={rows}
            query={queries.materials}
            setQuery={(value) =>
              setQueries((prev) => ({ ...prev, materials: value }))
            }
            openModal={openModal}
            submit={submit}
            pendingActions={pendingActions}
            sectionError={sectionErrors.materiais}
            onRetry={refresh}
          />
        )}
        {section === "stock" && (
          <StockSection
            data={data}
            openModal={openModal}
            sectionError={sectionErrors.estoque}
            onRetry={refresh}
          />
        )}
        {section === "requests" && (
          <RequestsSection
            data={data}
            openModal={openModal}
            requestAction={requestAction}
            pendingActions={pendingActions}
            sectionError={sectionErrors.solicitacoes}
            onRetry={refresh}
          />
        )}
        {section === "purchases" && (
          <PurchasesSection
            data={data}
            openModal={openModal}
            submit={submit}
            pendingActions={pendingActions}
            sectionError={sectionErrors.pedidos}
            onRetry={refresh}
          />
        )}
        {section === "users" && (
          <UsersSection
            data={data}
            query={queries.users}
            setQuery={(value) =>
              setQueries((prev) => ({ ...prev, users: value }))
            }
            openModal={openModal}
            submit={submit}
            pendingActions={pendingActions}
            currentUserEmail={user}
            sectionError={sectionErrors.usuarios || sectionErrors.perfis}
            onRetry={refresh}
          />
        )}
        {section === "suppliers" && (
          <SuppliersSection
            data={data}
            openModal={openModal}
            sectionError={sectionErrors.fornecedores}
            onRetry={refresh}
          />
        )}
        <footer>
          Construction Inventory <span>·</span> InNovaIdeia Assessoria em
          Tecnologia <span>·</span> v{pkg.version}
        </footer>
      </main>
      <OperationModals
        modal={modal}
        closeModal={closeModal}
        form={form}
        setForm={setForm}
        data={data}
        error={error}
        setError={setError}
        saving={saving}
        submit={submit}
        team={team}
        teamWork={teamWork}
        teamLoading={teamLoading}
        addTeamMember={addTeamMember}
        removeTeamMember={removeTeamMember}
        pendingActions={pendingActions}
      />
    </div>
  );
}
