import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, ApiError } from "../services/api";
import { PageTitle, ErrorState } from "../components/UI";

export default function Research() {
  const [data, setData] = useState<any>(null),
    [error, setError] = useState("");
  const navigate = useNavigate();
  async function load() {
    setError("");
    try {
      setData(await api("/research"));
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
  }, []);
  return (
    <>
      <PageTitle
        eyebrow="DEVELOPMENT / RESEARCH"
        title="Measure before you trust."
      >
        Experimental configuration and measured processing times. These are
        separate from live authentication outcomes.
      </PageTitle>
      {error && <ErrorState message={error} onRetry={() => void load()} />}
      {data && (
        <>
          <div className="health-grid">
            {[
              ["Speaker model", data.speakerModel],
              ["Embedding dimension", data.embeddingDimension],
              ["Gesture algorithm", data.gestureAlgorithm],
              ...Object.entries(data.thresholds),
            ].map(([key, value]) => (
              <article className="panel" key={String(key)}>
                <span className="eyebrow">{String(key)}</span>
                <strong>{String(value)}</strong>
              </article>
            ))}
          </div>
          <section className="panel">
            <h2>Evaluation metrics</h2>
            <p>{data.note}</p>
            <div className="stats">
              {["evaluationSamples", "FAR", "FRR", "EER"].map((k) => (
                <div key={k}>
                  <span className="eyebrow">{k}</span>
                  <strong>{data[k] ?? "Unavailable"}</strong>
                </div>
              ))}
            </div>
          </section>
          <section className="panel audit">
            <h2>Recent measured processing times</h2>
            {data.processingTimes.length ? (
              data.processingTimes.map((item: any, i: number) => (
                <div key={i}>
                  <time>{new Date(item.timestamp).toLocaleString()}</time>
                  <code>
                    {Object.entries(item.timings)
                      .map(([key, value]) => `${key}: ${value} ms`)
                      .join(" · ")}
                  </code>
                </div>
              ))
            ) : (
              <p>No processed attempts available for this account.</p>
            )}
          </section>
        </>
      )}
      <Link className="button secondary" to="/dashboard">
        Back to dashboard
      </Link>
      <div style={{ height: 40 }} />
    </>
  );
}
