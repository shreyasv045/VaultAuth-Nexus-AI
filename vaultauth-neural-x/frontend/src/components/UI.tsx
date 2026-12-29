import { Link } from "react-router-dom";
import { ArrowUpRight, Check, ShieldCheck, AlertTriangle } from "lucide-react";
import type { ReactNode } from "react";
export function PageTitle({
  eyebrow,
  title,
  children,
}: {
  eyebrow: string;
  title: string;
  children?: ReactNode;
}) {
  return (
    <header className="page-title">
      <span className="eyebrow">{eyebrow}</span>
      <h1>{title}</h1>
      {children && <p>{children}</p>}
    </header>
  );
}
export function ErrorState({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div className="error" role="alert">
      <AlertTriangle size={18} />
      <span>{message}</span>
      {onRetry && (
        <button className="quiet" onClick={onRetry}>
          Retry
        </button>
      )}
    </div>
  );
}
export function ActionLink({
  to,
  children,
  secondary = false,
}: {
  to: string;
  children: ReactNode;
  secondary?: boolean;
}) {
  return (
    <Link className={"button " + (secondary ? "secondary" : "")} to={to}>
      {children}
      <ArrowUpRight size={17} />
    </Link>
  );
}
export function StepIndicator({
  steps,
  current,
}: {
  steps: string[];
  current: number;
}) {
  return (
    <ol className="steps">
      {steps.map((s, i) => (
        <li
          className={i === current ? "active" : i < current ? "done" : ""}
          key={s}
        >
          <span>
            {i < current ? <Check size={13} /> : String(i + 1).padStart(2, "0")}
          </span>
          {s}
        </li>
      ))}
    </ol>
  );
}
export function VerificationGate({
  name,
  passed,
}: {
  name: string;
  passed?: boolean;
}) {
  return (
    <div className="gate">
      <span>{name}</span>
      <span className={passed ? "positive" : "muted"}>
        {passed ? "PASS" : "PENDING"} {passed && <Check size={14} />}
      </span>
    </div>
  );
}
export function SecurityTerminal({ events }: { events: string[] }) {
  return (
    <div className="terminal">
      <div>
        <span className="dot" /> ACTIVITY STREAM{" "}
        <span className="muted">/ ACTUAL EVENTS</span>
      </div>
      <section aria-live="polite">
        {events.length ? (
          events.map((e, i) => (
            <p key={i}>
              <span>{String(i + 1).padStart(2, "0")}</span>
              {e}
            </p>
          ))
        ) : (
          <p>Waiting for an authentication attempt.</p>
        )}
      </section>
    </div>
  );
}
export function Empty({ children }: { children: ReactNode }) {
  return (
    <div className="empty">
      <ShieldCheck size={30} />
      <p>{children}</p>
    </div>
  );
}
