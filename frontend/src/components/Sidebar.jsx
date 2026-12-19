import { HardHat, LogOut } from "lucide-react";

export function Sidebar({ nav, section, setSection, user, logout }) {
  return (
    <aside className="sidebar">
      <div className="side-brand">
        <div className="brand-mark">
          <HardHat size={22} aria-hidden="true" />
        </div>
        <div className="side-brand-text">
          <b>Construction</b>
          <span>INVENTORY</span>
        </div>
      </div>
      <div className="workspace">
        <span className="online-dot" aria-hidden="true" /> AMBIENTE
        OPERACIONAL
      </div>
      <nav aria-label="Seções do painel">
        {nav.map((item) => (
          <button
            key={item.id}
            type="button"
            className={section === item.id ? "nav-item active" : "nav-item"}
            onClick={() => setSection(item.id)}
            aria-label={item.label}
            aria-current={section === item.id ? "page" : undefined}
            title={item.label}
          >
            <item.icon size={18} aria-hidden="true" />
            <span className="nav-label">{item.label}</span>
          </button>
        ))}
      </nav>
      <div className="side-bottom">
        <div className="user-chip">
          <div className="avatar" aria-hidden="true">
            {(user[0] || "U").toUpperCase()}
          </div>
          <div className="user-chip-text">
            <b>{user}</b>
            <span>Usuário autenticado</span>
          </div>
        </div>
        <button
          type="button"
          className="logout"
          onClick={logout}
          aria-label="Sair"
          title="Sair"
        >
          <LogOut size={17} aria-hidden="true" />{" "}
          <span className="nav-label">Sair</span>
        </button>
      </div>
    </aside>
  );
}
