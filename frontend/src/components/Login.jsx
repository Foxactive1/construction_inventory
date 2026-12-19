import { useId, useState } from "react";
import {
  AlertTriangle,
  ArrowUpRight,
  HardHat,
  Loader2,
  ShieldCheck,
} from "lucide-react";

export default function Login({ onLogin, busy, waking, error, configError }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const usernameId = useId();
  const passwordId = useId();
  return (
    <main className="login-shell">
      <section className="login-card">
        <div className="brand-mark">
          <HardHat size={25} aria-hidden="true" />
        </div>
        <p className="eyebrow">INNOVAIDEIA · GESTÃO DE OBRAS</p>
        <h1>
          Construction<span>Inventory</span>
        </h1>
        <p className="muted">
          Controle operacional de materiais, estoque e obras em um só lugar.
        </p>
        {configError && (
          <div className="alert login-config-alert" role="alert">
            <AlertTriangle size={16} aria-hidden="true" />
            {configError}
          </div>
        )}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            onLogin(username, password);
          }}
        >
          <label htmlFor={usernameId}>E-mail ou usuário</label>
          <input
            id={usernameId}
            autoComplete="username"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            required
            placeholder="seu@email.com"
          />
          <label htmlFor={passwordId}>Senha</label>
          <input
            id={passwordId}
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            placeholder="Sua senha"
          />
          {error && (
            <div className="alert" role="alert">
              <AlertTriangle size={16} aria-hidden="true" />
              {error}
            </div>
          )}
          {busy && waking && (
            <div className="notice" role="status">
              <Loader2 size={16} className="spin" aria-hidden="true" />
              Acordando o servidor… no primeiro acesso isso pode levar até um
              minuto.
            </div>
          )}
          <button className="primary full" disabled={busy}>
            {busy ? "Autenticando..." : "Acessar painel"}{" "}
            <ArrowUpRight size={17} aria-hidden="true" />
          </button>
        </form>
        <div className="login-foot">
          <ShieldCheck size={15} aria-hidden="true" /> Acesso protegido por
          autenticação JWT
        </div>
      </section>
    </main>
  );
}
