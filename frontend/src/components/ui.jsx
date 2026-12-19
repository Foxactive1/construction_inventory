import {
  Children,
  cloneElement,
  isValidElement,
  useEffect,
  useId,
  useRef,
} from "react";
import { AlertTriangle, RefreshCw, X } from "lucide-react";

export function Metric({ icon: Icon, label, value, detail, tone = "" }) {
  return (
    <article className="metric">
      <div className={`metric-icon ${tone}`}>
        <Icon size={19} aria-hidden="true" />
      </div>
      <div className="metric-copy">
        <span>{label}</span>
        <strong>{value}</strong>
        <small>{detail}</small>
      </div>
    </article>
  );
}

const FOCUSABLE =
  'button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), a[href], [tabindex]:not([tabindex="-1"])';

export function Modal({ title, onClose, children }) {
  const cardRef = useRef(null);
  const titleId = useId();

  // Focus the first field on open, return focus to the opener on close,
  // close on Esc (onClose itself refuses while saving) and keep Tab
  // inside the dialog.
  useEffect(() => {
    const opener = document.activeElement;
    const card = cardRef.current;
    const first = card?.querySelector(
      "input:not([disabled]), select:not([disabled]), textarea:not([disabled])",
    );
    (first || card)?.focus();
    function onKeyDown(event) {
      if (event.key === "Escape") {
        event.preventDefault();
        onClose();
      } else if (event.key === "Tab" && card) {
        const items = [...card.querySelectorAll(FOCUSABLE)];
        if (!items.length) return;
        const firstItem = items[0];
        const lastItem = items[items.length - 1];
        if (event.shiftKey && document.activeElement === firstItem) {
          event.preventDefault();
          lastItem.focus();
        } else if (!event.shiftKey && document.activeElement === lastItem) {
          event.preventDefault();
          firstItem.focus();
        }
      }
    }
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("keydown", onKeyDown);
      if (opener && typeof opener.focus === "function") opener.focus();
    };
    // App's closeModal is a stable useCallback that reads a saving ref,
    // so subscribing once still respects "do not close while saving".
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div
      className="modal-backdrop"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <section
        className="modal-card"
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        ref={cardRef}
        tabIndex={-1}
      >
        <div className="modal-head">
          <div>
            <span className="eyebrow">OPERAÇÃO</span>
            <h3 id={titleId}>{title}</h3>
          </div>
          <button
            type="button"
            className="icon-button"
            onClick={onClose}
            aria-label="Fechar"
          >
            <X size={18} aria-hidden="true" />
          </button>
        </div>
        {children}
      </section>
    </div>
  );
}

// Label + control wired with htmlFor/id; optional hint under the control.
export function Field({ label, hint, children }) {
  const id = useId();
  const hintId = useId();
  const child = Children.only(children);
  const control = isValidElement(child)
    ? cloneElement(child, {
        id: child.props.id || id,
        ...(hint ? { "aria-describedby": hintId } : {}),
      })
    : child;
  return (
    <div className="form-field">
      <label htmlFor={child?.props?.id || id}>{label}</label>
      {control}
      {hint && (
        <small className="field-hint" id={hintId}>
          {hint}
        </small>
      )}
    </div>
  );
}

// Per-section load failure (e.g. visitante sem acesso ao estoque): the
// rest of the panel keeps working and the user can retry manually.
export function SectionError({ message, onRetry }) {
  if (!message) return null;
  return (
    <div className="alert section-error" role="alert">
      <AlertTriangle size={15} aria-hidden="true" />
      <span>{message}</span>
      {onRetry && (
        <button type="button" className="retry-button" onClick={onRetry}>
          <RefreshCw size={13} aria-hidden="true" /> Tentar novamente
        </button>
      )}
    </div>
  );
}

export function FormError({ message }) {
  if (!message) return null;
  return (
    <div className="alert" role="alert">
      <AlertTriangle size={15} aria-hidden="true" />
      {message}
    </div>
  );
}
