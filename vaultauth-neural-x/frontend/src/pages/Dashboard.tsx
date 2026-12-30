import { useEffect, useState } from "react";
import { useNavigate, useLocation, Link } from "react-router-dom";
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  BarChart,
  Bar,
  CartesianGrid,
  PieChart,
  Pie,
  Cell,
  Legend,
} from "recharts";
import { api, ApiError } from "../services/api";
import { PageTitle, ErrorState, Empty } from "../components/UI";
export default function Dashboard() {
  const [me, setMe] = useState<any>(null),
    [data, setData] = useState<any>(null),
    [error, setError] = useState(""),
    [filter, setFilter] = useState("ALL"),
    [confirmation, setConfirmation] = useState(""),
    [deleting, setDeleting] = useState(false),
    [busy, setBusy] = useState(false);
  const navigate = useNavigate(),
    location = useLocation();
  async function load() {
    setError("");
    try {
      const [identity, analytics] = await Promise.all([
        api("/sessions/me"),
        api("/analytics"),
      ]);
      setMe(identity);
      setData(analytics);
    } catch (e) {
      if (e instanceof ApiError && e.status === 401)
        navigate("/login", { replace: true });
      else if (e instanceof ApiError && e.status === 403)
        navigate("/login?stepup=1", { replace: true });
      else setError((e as Error).message);
    }
  }
  useEffect(() => {
    void load();
    const timer = setInterval(() => void load(), 30000);
    return () => clearInterval(timer);
  }, []);
  async function logout() {
    setBusy(true);
    try {
      await api("/sessions/logout", { method: "POST" });
      navigate("/login");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function remove() {
    setBusy(true);
    try {
      await api("/profile", {
        method: "DELETE",
        body: JSON.stringify({ confirmation }),
      });
      navigate("/");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  const analytics = location.pathname === "/analytics";
  return (
    <>
      <PageTitle
        eyebrow="SECURE WORKSPACE"
        title={
          analytics
            ? "Your security, in perspective."
            : me
              ? `Welcome, ${me.displayName}.`
              : "Verifying your session…"
        }
      >
        {analytics
          ? "Measured activity from your account. No simulated scores."
          : "A server-verified session protects this workspace."}
      </PageTitle>
      {error && <ErrorState message={error} onRetry={() => void load()} />}{" "}
      {me && data && (
        <>
          <div className="dashboard-tabs">
            <Link className={!analytics ? "selected" : ""} to="/dashboard">
              Overview
            </Link>
            <Link className={analytics ? "selected" : ""} to="/analytics">
              Security analytics
            </Link>
            <button className="quiet" disabled={busy} onClick={logout}>
              End secure session ↗
            </button>
          </div>
          <div className="stats">
            <div className="panel">
              <span className="eyebrow">AUTHENTICATION</span>
              <strong className="positive">Verified</strong>
              <small>Voice + gesture gates passed</small>
            </div>
            <div className="panel">
              <span className="eyebrow">SESSION RISK</span>
              <strong>{me.session.riskLevel}</strong>
              <small>At authentication time</small>
            </div>
            <div className="panel">
              <span className="eyebrow">ATTEMPTS</span>
              <strong>{data.total}</strong>
              <small>
                {data.successes} success · {data.failures} failed
              </small>
            </div>
            <div className="panel">
              <span className="eyebrow">SUCCESS RATE</span>
              <strong>
                {data.successRate === null
                  ? "—"
                  : `${(data.successRate * 100).toFixed(0)}%`}
              </strong>
              <small>{data.scope}</small>
            </div>
          </div>
          {!analytics && (
            <div className="panel session-panel">
              <h2>Active session</h2>
              <div className="review-grid">
                <div>
                  <span>Session ID</span>
                  <code>{me.sessionId.slice(0, 16)}…</code>
                </div>
                <div>
                  <span>Authenticated at</span>
                  <strong>
                    {new Date(me.session.createdAt).toLocaleString()}
                  </strong>
                </div>
                <div>
                  <span>Expires at</span>
                  <strong>
                    {new Date(me.session.expiresAt).toLocaleString()}
                  </strong>
                </div>
                <div>
                  <span>Template protection</span>
                  <strong>AES-256-GCM</strong>
                </div>
              </div>
            </div>
          )}
          <div className="chart-grid">
            <section className="panel">
              <h3>Authentication activity</h3>
              {data.daily.length ? (
                <ResponsiveContainer width="100%" height={230}>
                  <AreaChart data={data.daily}>
                    <CartesianGrid stroke="#21313d" vertical={false} />
                    <XAxis dataKey="day" stroke="#879aa8" />
                    <YAxis allowDecimals={false} stroke="#879aa8" />
                    <Tooltip
                      contentStyle={{
                        background: "#15202b",
                        borderColor: "#32424e",
                      }}
                    />
                    <Area
                      type="monotone"
                      dataKey="SUCCESS"
                      stroke="#62e7de"
                      fill="#62e7de22"
                    />
                    <Area
                      type="monotone"
                      dataKey="FAILED"
                      stroke="#f18d97"
                      fill="#f18d9711"
                    />
                  </AreaChart>
                </ResponsiveContainer>
              ) : (
                <Empty>No completed attempts yet.</Empty>
              )}
            </section>
            <section className="panel">
              <h3>Failure categories</h3>
              {Object.keys(data.failureCategories).length ? (
                <ResponsiveContainer width="100%" height={230}>
                  <BarChart
                    data={Object.entries(data.failureCategories).map(
                      ([name, count]) => ({ name, count }),
                    )}
                  >
                    <XAxis dataKey="name" stroke="#879aa8" />
                    <YAxis allowDecimals={false} stroke="#879aa8" />
                    <Tooltip contentStyle={{ background: "#15202b" }} />
                    <Bar dataKey="count" fill="#e6ae67" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              ) : (
                <Empty>No failed authentications in this history.</Empty>
              )}
            </section>
          </div>
          {analytics && (
            <div className="chart-grid">
              <section className="panel">
                <h3>Success vs failure</h3>
                {data.total ? (
                  <ResponsiveContainer width="100%" height={230}>
                    <PieChart>
                      <Pie
                        data={[
                          { name: "Success", value: data.successes },
                          { name: "Failed", value: data.failures },
                        ]}
                        dataKey="value"
                        innerRadius={55}
                        outerRadius={85}
                      >
                        <Cell fill="#62e7de" />
                        <Cell fill="#f18d97" />
                      </Pie>
                      <Tooltip />
                      <Legend />
                    </PieChart>
                  </ResponsiveContainer>
                ) : (
                  <Empty>No completed attempts yet.</Empty>
                )}
              </section>
              <section className="panel">
                <h3>Risk level distribution</h3>
                <ResponsiveContainer width="100%" height={230}>
                  <BarChart
                    data={Object.entries(data.riskDistribution).map(
                      ([name, count]) => ({ name, count }),
                    )}
                  >
                    <XAxis dataKey="name" stroke="#879aa8" />
                    <YAxis allowDecimals={false} stroke="#879aa8" />
                    <Tooltip contentStyle={{ background: "#15202b" }} />
                    <Bar dataKey="count" fill="#62e7de" />
                  </BarChart>
                </ResponsiveContainer>
              </section>
            </div>
          )}
          {analytics && (
            <div className="stats">
              {Object.entries(data.riskDistribution).map(([key, value]) => (
                <div className="panel" key={key}>
                  <span className="eyebrow">{key} RISK</span>
                  <strong>{String(value)}</strong>
                </div>
              ))}
            </div>
          )}
          <section className="panel">
            <div className="panel-heading">
              <h2>Authentication history</h2>
              <label className="filter-label">
                Filter
                <select
                  value={filter}
                  onChange={(e) => setFilter(e.target.value)}
                >
                  {[
                    "ALL",
                    "SUCCESS",
                    "FAILED",
                    "voice",
                    "gesture",
                    "phrase",
                    "voiceLiveness",
                    "gestureLiveness",
                  ].map((f) => (
                    <option key={f}>{f}</option>
                  ))}
                </select>
              </label>
            </div>
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    {[
                      "Time",
                      "Result",
                      "Voice",
                      "Gesture",
                      "Liveness",
                      "Risk",
                    ].map((s) => (
                      <th key={s}>{s}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {data.history
                    .filter(
                      (r: any) =>
                        filter === "ALL" ||
                        r.result === filter ||
                        r.failedStage === filter,
                    )
                    .map((r: any) => (
                      <tr key={r.attemptId}>
                        <td>{new Date(r.timestamp).toLocaleString()}</td>
                        <td
                          className={
                            r.result === "SUCCESS" ? "positive" : "muted"
                          }
                        >
                          {r.result}
                        </td>
                        <td>{r.gates.voice ? "PASS" : "—"}</td>
                        <td>{r.gates.gesture ? "PASS" : "—"}</td>
                        <td>
                          {r.gates.voiceLiveness && r.gates.gestureLiveness
                            ? "PASS"
                            : "—"}
                        </td>
                        <td>{r.riskLevel}</td>
                      </tr>
                    ))}
                </tbody>
              </table>
            </div>
          </section>
          <section className="panel audit">
            <h2>Security events</h2>
            {data.events.map((e: any, i: number) => (
              <div key={i}>
                <time>{new Date(e.timestamp).toLocaleTimeString()}</time>
                <code>{e.eventType}</code>
                <span>{e.result || "RECORDED"}</span>
              </div>
            ))}
          </section>
          <section className="panel settings">
            <div>
              <h2>Privacy & account controls</h2>
              <p>
                Delete your biometric templates, sessions, and personal
                authentication history.
              </p>
              <button className="danger" onClick={() => setDeleting(true)}>
                Delete biometric profile
              </button>
            </div>
            <div>
              <h3>Research diagnostics</h3>
              <p>Available only when explicitly enabled in development.</p>
              <Link className="button secondary" to="/research">
                Open research workspace →
              </Link>
            </div>
          </section>
        </>
      )}
      {deleting && (
        <div className="modal-backdrop">
          <section
            className="panel modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="delete-title"
            onKeyDown={(e) => {
              if (e.key === "Escape") setDeleting(false);
              if (e.key === "Tab") {
                const controls = Array.from(
                  e.currentTarget.querySelectorAll<HTMLElement>(
                    "input, button:not(:disabled)",
                  ),
                );
                const first = controls[0],
                  last = controls[controls.length - 1];
                if (e.shiftKey && document.activeElement === first) {
                  e.preventDefault();
                  last?.focus();
                } else if (!e.shiftKey && document.activeElement === last) {
                  e.preventDefault();
                  first?.focus();
                }
              }
            }}
          >
            <h2 id="delete-title">Delete your biometric profile?</h2>
            <p>
              This permanently removes your templates and ends all sessions.
            </p>
            <label>
              Type DELETE MY BIOMETRICS
              <input
                autoFocus
                value={confirmation}
                onChange={(e) => setConfirmation(e.target.value)}
              />
            </label>
            <div className="actions">
              <button className="secondary" onClick={() => setDeleting(false)}>
                Cancel
              </button>
              <button
                className="danger"
                disabled={confirmation !== "DELETE MY BIOMETRICS" || busy}
                onClick={remove}
              >
                Permanently delete
              </button>
            </div>
          </section>
        </div>
      )}
    </>
  );
}
