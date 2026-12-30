import { useEffect, useState, useRef } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from "recharts";
import { api, ApiError, type Challenge } from "../services/api";
import { FaceCapture, type FaceFrame } from "../components/FaceCapture";
import { FacePresence } from "../components/FacePresence";
import { useBehavior } from "../hooks/useBehavior";
import { PageTitle, ErrorState } from "../components/UI";
const destinations = [
  ["/security-dashboard", "Security overview"],
  ["/continuous-auth", "Continuous authentication"],
  ["/model-monitoring", "AI model health"],
  ["/identity-graph", "Identity graph"],
  ["/explainability", "Decision explanations"],
  ["/security-lab", "Security lab"],
  ["/settings/privacy", "Privacy & enrollment"],
];
export default function Intelligence() {
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const active = useRef(false);
  const activation = useRef<string | null>(null);
  const [intervalSeconds, setIntervalSeconds] = useState(30);
  function releaseMonitoring() {
    const id = activation.current;
    if (!id) return;
    activation.current = null;
    void api("/session/monitoring", {
      method: "POST",
      keepalive: true,
      body: JSON.stringify({ enabled: false, activation: id }),
    }).catch(() => {});
  }
  function handleError(e: unknown) {
    if (!active.current) return;
    if (e instanceof ApiError && e.status === 401) {
      navigate("/login", { replace: true });
      return;
    }
    if (e instanceof ApiError && e.status === 403) {
      setMonitor(false);
      setEnrolling(false);
      void api("/session/current")
        .then((r) => {
          if (active.current && r.session.stepUpRequired)
            navigate("/login?stepup=1", { replace: true });
        })
        .catch(() => {});
    }
    setError((e as Error).message);
  }
  const [presence, setPresence] = useState(false);
  const [labInput, setLabInput] = useState<any>(null);
  const [threshold, setThreshold] = useState(0.5);
  const [session, setSession] = useState<any>(null),
    [stats, setStats] = useState<any>(null),
    [privacy, setPrivacy] = useState<any>(null),
    [models, setModels] = useState<any[]>([]),
    [history, setHistory] = useState<any[]>([]),
    [events, setEvents] = useState<any[]>([]),
    [decisions, setDecisions] = useState<any[]>([]);
  const [error, setError] = useState(""),
    [notice, setNotice] = useState(""),
    [monitor, setMonitor] = useState(false),
    [enrolling, setEnrolling] = useState(false),
    [challenge, setChallenge] = useState<Challenge | null>(null),
    [busy, setBusy] = useState(false),
    [lab, setLab] = useState<any>(null);
  function applyObservation(result: any) {
    if (result.recommendedAction === "TERMINATE_SESSION") {
      setMonitor(false);
      navigate("/login", { replace: true });
      return;
    }
    if (result.recommendedAction === "STEP_UP") setMonitor(false);
    setSession((s: any) => ({ ...s, ...result }));
  }
  async function refresh() {
    try {
      const model = await api("/model-health");
      setModels(model.models);
      if (pathname === "/model-monitoring") {
        setError("");
        return;
      }
      const current = await api("/session/current");
      setSession(current.session);
      if (current.session.stepUpRequired) return;
      const [s, p, h, d] = await Promise.all([
        api("/security-dashboard"),
        api("/privacy/status"),
        api("/session/risk"),
        api("/explanations"),
      ]);
      setStats(s);
      setPrivacy(p);
      setHistory(h.reverse());
      setDecisions(d);
    } catch (e) {
      handleError(e);
    }
  }
  useEffect(() => {
    active.current = true;
    void refresh();
    if (pathname === "/model-monitoring")
      return () => {
        active.current = false;
      };
    const leave = () => {
      setMonitor(false);
      setPresence(false);
      setEnrolling(false);
      releaseMonitoring();
    };
    window.addEventListener("pagehide", leave);
    const stream = new EventSource("/api/v2/events", { withCredentials: true });
    stream.onmessage = (e) => {
      setEvents((old) => [JSON.parse(e.data), ...old].slice(0, 50));
    };
    stream.addEventListener("session-ended", () => {
      setMonitor(false);
      if (active.current) navigate("/login", { replace: true });
      stream.close();
    });
    return () => {
      active.current = false;
      stream.close();
      window.removeEventListener("pagehide", leave);
      releaseMonitoring();
    };
  }, [pathname]);
  useEffect(() => {
    if (!monitor) setPresence(false);
  }, [monitor]);
  useBehavior(
    monitor || enrolling,
    enrolling ? 10.5 : intervalSeconds + 0.5,
    async (data) => {
      try {
        const result = await api(
          enrolling ? "/behavior/enrollment/sample" : "/session/signals",
          { method: "POST", body: JSON.stringify(data) },
        );
        if (!active.current) return;
        if (enrolling) {
          setNotice(`Behavior baseline: ${result.count}/20 windows accepted.`);
          if (result.ready) {
            setEnrolling(false);
            setNotice(
              "Behavior model ready. You can enable continuous monitoring.",
            );
            void refresh();
          }
        } else {
          applyObservation(result);
          setHistory((h) =>
            [...h, { timestamp: new Date().toISOString(), ...result }].slice(
              -200,
            ),
          );
        }
      } catch (e) {
        if (e instanceof ApiError && [401, 403, 409].includes(e.status)) {
          setMonitor(false);
          setEnrolling(false);
          releaseMonitoring();
          handleError(e);
        } else setNotice((e as Error).message);
      }
    },
  );
  async function run(fn: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await fn();
    } catch (e) {
      handleError(e);
    } finally {
      setBusy(false);
    }
  }
  async function face(frames: FaceFrame[]) {
    await run(async () => {
      if (!challenge) return;
      const proof = challenge;
      setChallenge(null);
      const result = await api("/profile/face", {
        method: "POST",
        body: JSON.stringify({
          frames,
          consent: true,
          challengeId: proof.challengeId,
          nonce: proof.nonce,
        }),
      });
      setNotice(`Face enrollment: ${result.count}/3 accepted.`);
      if (!result.complete)
        setChallenge(
          await api("/profile/face/challenge", {
            method: "POST",
            body: JSON.stringify({ enabled: true }),
          }),
        );
      else await refresh();
    });
  }
  const continuous = pathname === "/continuous-auth";
  return (
    <>
      <PageTitle
        eyebrow="VAULTAUTH NEXUS AI / IDENTITY INTELLIGENCE"
        title={destinations.find((d) => d[0] === pathname)?.[1] || "Settings"}
      >
        Adaptive multimodal security, measured signals, and explicit privacy
        controls.
      </PageTitle>
      <div className="x2-tabs">
        {destinations.map(([url, label]) => (
          <Link key={url} to={url} className={url === pathname ? "active" : ""}>
            {label}
          </Link>
        ))}
      </div>
      {error && <ErrorState message={error} />}
      <p role="status">{notice}</p>
      {session?.stepUpRequired && (
        <section className="panel x2-alert">
          <h2>Additional verification required</h2>
          <p>
            A meaningful change in session signals requires a fresh identity
            check. Protected actions are paused.
          </p>
          <Link className="button" to="/login?stepup=1">
            Verify voice, face if enrolled, and gesture →
          </Link>
        </section>
      )}
      {pathname === "/model-monitoring" && (
        <section className="x2-grid">
          {models.map((m) => (
            <article className="panel" key={m.name}>
              <span className="eyebrow">MODEL HEALTH</span>
              <h2>{m.name}</h2>
              <strong className={m.status === "READY" ? "positive" : ""}>
                {m.status}
              </strong>
              <p>{m.version || "No version available"}</p>
              <p>{m.device || "Device unavailable"}</p>
              {m.averageInferenceMs != null && (
                <p>
                  {m.averageInferenceMs.toFixed(1)} ms average · {m.errors}{" "}
                  errors
                </p>
              )}
            </article>
          ))}
        </section>
      )}
      {session && (pathname === "/security-dashboard" || continuous) && (
        <>
          <section className="x2-grid">
            <article className="panel">
              <span className="eyebrow">IDENTITY SECURITY STATUS</span>
              <h2>
                {session.stepUpRequired ? "STEP-UP REQUIRED" : "AUTHENTICATED"}
              </h2>
              <p>
                Confidence index:{" "}
                {session.identityConfidence == null
                  ? "Unavailable"
                  : `${(session.identityConfidence * 100).toFixed(1)}%`}
              </p>
              <small>
                Calculated index, not a calibrated identity probability.
              </small>
            </article>
            <article className="panel">
              <span className="eyebrow">SESSION RISK</span>
              <h2>{session.riskLevel}</h2>
              <p>{session.riskScore?.toFixed(1) ?? "Unassessed"} / 100</p>
              <p>{session.recommendedAction}</p>
            </article>
            <article className="panel">
              <span className="eyebrow">CONTINUOUS AUTHENTICATION</span>
              <h2>{monitor ? "ACTIVE" : "OFF"}</h2>
              <p>Behavior: {session.behaviorStatus}</p>
              <p>Collection stops when you leave this page.</p>
            </article>
          </section>
          {continuous && !session.stepUpRequired && (
            <section className="panel">
              <h2>Visible, consented monitoring</h2>
              <p>
                Only timing and movement statistics are sent. Typed text, key
                names and pointer coordinates are not transmitted or stored.
                Camera monitoring is off unless separately enabled. A behavioral
                baseline needs 20 windows with typing and pointer activity.
              </p>
              <button
                disabled={busy || enrolling || monitor}
                onClick={() =>
                  run(async () => {
                    await api("/behavior/enrollment/start", {
                      method: "POST",
                      body: JSON.stringify({ enabled: true }),
                    });
                    setEnrolling(true);
                  })
                }
              >
                Consent & collect behavior baseline
              </button>
              {enrolling && (
                <button className="quiet" onClick={() => setEnrolling(false)}>
                  Pause enrollment
                </button>
              )}
              <button
                disabled={busy || enrolling}
                onClick={() =>
                  run(async () => {
                    const id = monitor
                      ? activation.current
                      : crypto.randomUUID();
                    if (monitor) {
                      setMonitor(false);
                      setPresence(false);
                    }
                    const result = await api("/session/monitoring", {
                      method: "POST",
                      body: JSON.stringify({
                        enabled: !monitor,
                        activation: id,
                      }),
                    });
                    activation.current = result.enabled ? id : null;
                    if (!active.current) {
                      releaseMonitoring();
                      return;
                    }
                    setIntervalSeconds(result.intervalSeconds);
                    setMonitor(result.enabled);
                  })
                }
              >
                {monitor ? "Stop monitoring" : "Consent & enable monitoring"}
              </button>
              <label className="checkbox">
                <input
                  type="checkbox"
                  checked={presence}
                  onChange={(e) => setPresence(e.target.checked)}
                  disabled={!monitor}
                />
                I consent to optional transient camera checks while monitoring.
                No images are retained.
              </label>
              <FacePresence
                enabled={monitor && presence}
                onResult={applyObservation}
              />
              <label>
                Practice typing (stays in this browser)
                <textarea placeholder="Type naturally and move/click your pointer while collecting your baseline." />
              </label>
            </section>
          )}
          <section className="panel">
            <h2>Session risk timeline</h2>
            {history.length ? (
              <ResponsiveContainer width="100%" height={260}>
                <LineChart data={history}>
                  <CartesianGrid stroke="#24434a" />
                  <XAxis
                    dataKey="timestamp"
                    tickFormatter={(v) => new Date(v).toLocaleTimeString()}
                  />
                  <YAxis domain={[0, 100]} />
                  <Tooltip />
                  <Line
                    type="monotone"
                    dataKey="riskScore"
                    stroke="#62e7de"
                    dot={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            ) : (
              <p>
                No continuous observations yet. Enable monitoring to collect
                real session data.
              </p>
            )}
          </section>
          {stats && (
            <section className="x2-grid">
              {Object.entries(stats)
                .filter(([k, v]) => typeof v === "number")
                .map(([k, v]) => (
                  <article className="panel" key={k}>
                    <span>{k.replace(/([A-Z])/g, " $1")}</span>
                    <h2>{String(v)}</h2>
                  </article>
                ))}
            </section>
          )}
          <section className="panel">
            <h2>Live security event stream</h2>
            <p>Account-scoped events delivered by Server-Sent Events.</p>
            {events.length ? (
              events.map((e, i) => (
                <p key={i}>
                  <time>{new Date(e.timestamp).toLocaleTimeString()}</time> ·{" "}
                  {e.eventType}
                </p>
              ))
            ) : (
              <p>Waiting for new security events.</p>
            )}
          </section>
        </>
      )}
      {pathname === "/identity-graph" && privacy && (
        <section className="panel identity-graph">
          <div className="identity-center">ENCRYPTED IDENTITY</div>
          {["voice", "face", "gesture", "behavior"].map((k) => (
            <div className="identity-node" key={k}>
              <h2>{k.toUpperCase()}</h2>
              <p>{privacy[k] ? "Template stored" : "Not enrolled"}</p>
              <small>
                {session?.gates?.[k]
                  ? "Verified in this session"
                  : "No current verification"}
              </small>
            </div>
          ))}
        </section>
      )}
      {pathname === "/explainability" && (
        <section className="panel">
          <h2>Explainable decisions</h2>
          <p>
            Available only in development research mode. Scores are measured
            signals, not accuracy claims.
          </p>
          {decisions.map((d, i) => (
            <article key={i}>
              <h3>
                {new Date(d.timestamp).toLocaleString()} · {d.result}
              </h3>
              <p>{d.failedStage && `Failed stage: ${d.failedStage}`}</p>
              {d.decisionDetails?.explanations?.map((reason: string) => (
                <p key={reason}>{reason}</p>
              ))}
            </article>
          ))}
        </section>
      )}
      {(pathname === "/settings/privacy" || pathname === "/settings") &&
        privacy && (
          <>
            <section className="panel">
              <h2>Your biometric data</h2>
              <div className="review-grid">
                {Object.entries(privacy).map(([k, v]) => (
                  <div key={k}>
                    <span>{k.replace(/([A-Z])/g, " $1")}</span>
                    <strong>{String(v ?? "Unavailable")}</strong>
                  </div>
                ))}
              </div>
              <p>
                Raw audio and face frames are processed in memory. Stored
                biometric and behavioral templates use authenticated encryption.
              </p>
              <button
                disabled={busy}
                onClick={() =>
                  run(async () => {
                    if (
                      !window.confirm(
                        "Delete your behavioral baseline and stop monitoring?",
                      )
                    )
                      return;
                    await api("/privacy/behavior", {
                      method: "DELETE",
                      headers: { "X-Confirm-Delete": "DELETE BEHAVIOR" },
                    });
                    setMonitor(false);
                    await refresh();
                  })
                }
              >
                Delete behavioral baseline
              </button>
              <Link className="button quiet" to="/dashboard">
                Delete all biometrics and account
              </Link>
            </section>
            {!privacy.face && (
              <section className="panel">
                <h2>Add face verification</h2>
                <p>
                  Three active captures build an encrypted SFace template. Once
                  enrolled, face verification is mandatory on future logins.
                  Existing sessions on other devices will end.
                </p>
                {challenge ? (
                  <FaceCapture
                    key={challenge.challengeId}
                    challenge={challenge}
                    onCapture={face}
                    disabled={busy}
                  />
                ) : (
                  <button
                    disabled={busy}
                    onClick={() =>
                      run(async () => {
                        setChallenge(
                          await api("/profile/face/challenge", {
                            method: "POST",
                            body: JSON.stringify({ enabled: true }),
                          }),
                        );
                      })
                    }
                  >
                    Consent & start face enrollment
                  </button>
                )}
              </section>
            )}
          </>
        )}
      {pathname === "/security-lab" && (
        <section className="panel">
          <h2>Local defensive evaluation</h2>
          <p>
            Upload labeled score observations from your own authorized test
            samples. This computes evaluation metrics; it does not generate
            attacks or claim to test unavailable models.
          </p>
          <input
            aria-label="Labeled evaluation JSON"
            type="file"
            accept="application/json"
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file)
                void run(async () => {
                  setLab(null);
                  setLabInput(null);
                  if (file.size > 500000)
                    throw new Error("Maximum file size is 500 KB");
                  const input = JSON.parse(await file.text());
                  if (
                    !input ||
                    !Array.isArray(input.labels) ||
                    !Array.isArray(input.scores) ||
                    (input.threshold !== undefined &&
                      typeof input.threshold !== "number")
                  )
                    throw new Error(
                      "Supply labels, scores and an optional numeric threshold.",
                    );
                  const result = await api("/security-lab/evaluate", {
                    method: "POST",
                    body: JSON.stringify(input),
                  });
                  setLabInput(input);
                  setThreshold(result.threshold);
                  setLab(result);
                });
            }}
          />
          <p>
            Format: {`{"labels":[1,0],"scores":[0.9,0.1],"threshold":0.5}`}. Use
            a held-out dataset and a threshold selected separately.
          </p>
          {lab && (
            <div className="review-grid">
              {Object.entries(lab)
                .filter(([, v]) => typeof v === "number")
                .map(([k, v]) => (
                  <div key={k}>
                    <span>{k}</span>
                    <strong>{Number(v).toFixed(3)}</strong>
                  </div>
                ))}
            </div>
          )}
          {labInput && (
            <label>
              Research threshold: {threshold.toFixed(2)}
              <input
                type="range"
                min="0"
                max="1"
                step="0.01"
                value={threshold}
                onChange={(e) => setThreshold(Number(e.target.value))}
              />
              <button
                disabled={busy}
                onClick={() =>
                  run(async () =>
                    setLab(
                      await api("/security-lab/evaluate", {
                        method: "POST",
                        body: JSON.stringify({ ...labInput, threshold }),
                      }),
                    ),
                  )
                }
              >
                Evaluate this threshold
              </button>
              <small>
                Exploratory only. Runtime thresholds are unchanged; do not tune
                final test data and report it as held-out evaluation.
              </small>
            </label>
          )}
          {lab?.confusionMatrix && (
            <>
              <h3>Confusion matrix</h3>
              <div className="review-grid">
                {Object.entries(lab.confusionMatrix).map(([key, value]) => (
                  <div key={key}>
                    <span>{key}</span>
                    <strong>{String(value)}</strong>
                  </div>
                ))}
              </div>
              <p>
                TP: genuine accepted · TN: impostor rejected · FP: impostor
                accepted · FN: genuine rejected.
              </p>
              <h3>FAR / FRR by threshold</h3>
              <ResponsiveContainer width="100%" height={260}>
                <LineChart
                  data={[...lab.roc].sort((a, b) => a.threshold - b.threshold)}
                >
                  <XAxis dataKey="threshold" />
                  <YAxis domain={[0, 1]} />
                  <Tooltip />
                  <Line dataKey="FAR" stroke="#ed7b7b" dot={false} />
                  <Line dataKey="FRR" stroke="#62e7de" dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </>
          )}
          <h3>Attack coverage and limitations</h3>
          <table>
            <thead>
              <tr>
                <th>Test</th>
                <th>Check</th>
              </tr>
            </thead>
            <tbody>
              {[
                ["Wrong speaker", "ECAPA similarity"],
                [
                  "Recorded voice / synthetic voice",
                  "Fresh phrase; neural anti-spoof only when installed",
                ],
                ["Wrong face", "SFace embedding"],
                [
                  "Static face image",
                  "Random active movement; not certified presentation-attack detection",
                ],
                [
                  "Wrong gesture / replay",
                  "DTW and fresh movement challenge; client landmarks are untrusted",
                ],
                ["Behavior change", "Personal Isolation Forest baseline"],
                [
                  "Mixed identity",
                  "Mandatory modality gates and consistency checks",
                ],
                [
                  "Expired / reused challenge",
                  "Server expiration and single-use ownership",
                ],
              ].map(([a, b]) => (
                <tr key={a}>
                  <td>{a}</td>
                  <td>{b}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
    </>
  );
}
