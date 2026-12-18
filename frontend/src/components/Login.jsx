import { useState } from "react";
import {
  AlertTriangle,
  ArrowUpRight,
  HardHat,
  ShieldCheck,
} from "lucide-react";

export default function Login({ onLogin, busy, error }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  return (
    <main className="login-shell">
      <section className="login-card">
        <div className="brand-mark">
          <HardHat size={25} />
        </div>
        <p className="eyebrow">INNOVAIDEIA · GESTÃO DE OBRAS</p>
        <h1>
          Construction<span>Inventory</span>
        </h1>
        <p className="muted">
          Controle operacional de materiais, estoque e obras em um só lugar.
        </p>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            onLogin(username, password);
          }}
        >
          <label>E-mail ou usuário</label>
          <input
            autoComplete="username"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            required
            placeholder="seu@email.com"
          />
          <label>Senha</label>
          <input
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            placeholder="Sua senha"
          />
          {error && (
            <div className="alert">
              <AlertTriangle size={16} />
              {error}
            </div>
          )}
          <button className="primary full" disabled={busy}>
            {busy ? "Autenticando..." : "Acessar painel"}{" "}
            <ArrowUpRight size={17} />
          </button>
        </form>
        <div className="login-foot">
          <ShieldCheck size={15} /> Acesso protegido por autenticação JWT
        </div>
      </section>
    </main>
  );
}
