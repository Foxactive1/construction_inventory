import { HardHat, LogOut } from "lucide-react";

export function Sidebar({ nav, section, setSection, user, logout }) {
  return (
    <aside className="sidebar">
      <div className="side-brand">
        <div className="brand-mark">
          <HardHat size={22} />
        </div>
        <div>
          <b>Construction</b>
          <span>INVENTORY</span>
        </div>
      </div>
      <div className="workspace">
        <span className="online-dot" /> AMBIENTE OPERACIONAL
      </div>
      <nav>
        {nav.map((item) => (
          <button
            key={item.id}
            className={section === item.id ? "nav-item active" : "nav-item"}
            onClick={() => setSection(item.id)}
          >
            <item.icon size={18} />
            {item.label}
          </button>
        ))}
      </nav>
      <div className="side-bottom">
        <div className="user-chip">
          <div className="avatar">{(user[0] || "U").toUpperCase()}</div>
          <div>
            <b>{user}</b>
            <span>Usuário autenticado</span>
          </div>
        </div>
        <button className="logout" onClick={logout}>
          <LogOut size={17} /> Sair
        </button>
      </div>
    </aside>
  );
}
