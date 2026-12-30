import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import { AudioLines, Camera, ArrowDown, ShieldCheck } from "lucide-react";
import { PageTitle, ErrorState } from "../components/UI";
import { api } from "../services/api";
const algorithms = [
  [
    "SFace + YuNet",
    "Pretrained face detection and alignment produce face embeddings. Three active captures form an encrypted centroid; enrolled faces become mandatory on login.",
  ],
  [
    "Behavior and continuous risk",
    "Consented statistical timing and pointer windows train a personal Isolation Forest. Session risk can request step-up or terminate access. Scores are risk indexes, not calibrated identity probabilities.",
  ],
  [
    "Research Transformer encoders",
    "Siamese gesture and multimodal Transformer architectures require real datasets and validated checkpoints. DTW remains the active baseline.",
  ],
  [
    "ECAPA-TDNN",
    "A pretrained neural speaker encoder maps 16 kHz speech to normalized 192-dimensional embeddings. Five consistent enrollment embeddings form a normalized centroid.",
  ],
  [
    "Cosine similarity",
    "The dot product of normalized embeddings measures speaker similarity. Thresholds are configurable research defaults and need representative genuine and impostor validation.",
  ],
  [
    "Automatic speech recognition",
    "faster-whisper transcribes audio on the server. Normalized text must exactly match the stored challenge. The browser cannot assert a phrase match.",
  ],
  [
    "Landmark normalization",
    "Twenty-one three-dimensional hand landmarks are centered on the wrist and scaled by palm length. Finger shape, orientation, and relative wrist trajectory form each temporal frame.",
  ],
  [
    "Dynamic time warping",
    "Dynamic programming aligns ordered gesture sequences at different movement speeds. Query similarity must pass against every enrolled sequence. Averaged static poses are not used.",
  ],
  [
    "Challenge-response",
    "Cryptographically random IDs, nonces, phrases and movement directions are stored with expiry. An atomic database update consumes each challenge once, including failed verification.",
  ],
  [
    "Voice liveness indicators",
    "Fresh phrase checks, one-day waveform fingerprint deduplication, repeated-block detection, silence and clipping analysis provide deterministic replay indicators. No trained anti-spoof model is claimed.",
  ],
  [
    "Risk scoring",
    "A transparent weighted fusion of available modality signals, cross-modal disagreement and prior failures produces risk. It is evaluated only after all mandatory gates pass.",
  ],
  [
    "AES-GCM encryption",
    "Templates and temporary enrollment samples use AES-256-GCM with fresh nonces and owner-bound authenticated data. The encryption key comes from environment configuration.",
  ],
  [
    "JWT and revocable sessions",
    "Short-lived signed tokens live in HttpOnly SameSite cookies. Every protected request also checks a non-revoked, unexpired database session and active account.",
  ],
];
export default function Information() {
  const { pathname } = useLocation();
  if (pathname === "/health") return <Health />;
  if (pathname === "/architecture")
    return (
      <>
        <PageTitle
          eyebrow="SYSTEM / ARCHITECTURE"
          title="Every factor has a purpose."
        >
          Capture in the browser. Verify on the server. Grant access only after
          every gate.
        </PageTitle>
        <div className="architecture">
          <div className="architecture-columns">
            <section className="panel">
              <AudioLines />
              <h2>Microphone</h2>
              {[
                "PCM / WAV capture",
                "Audio validation · 16 kHz mono",
                "Whisper speech recognition",
                "ECAPA-TDNN speaker identity",
                "Deterministic liveness checks",
              ].map((s) => (
                <div className="flow-node" key={s}>
                  <ArrowDown size={16} />
                  {s}
                </div>
              ))}
            </section>
            <section className="panel">
              <Camera />
              <h2>Camera</h2>
              {[
                "MediaPipe Hand Landmarker",
                "21 landmarks per frame",
                "Wrist / palm normalization",
                "Temporal DTW matching",
                "Hold + directional motion challenge",
              ].map((s) => (
                <div className="flow-node" key={s}>
                  <ArrowDown size={16} />
                  {s}
                </div>
              ))}
            </section>
            <section className="panel">
              <Camera />
              <h2>Face</h2>
              {[
                "Transient JPEG frames",
                "YuNet face detection",
                "Aligned SFace embedding",
                "Server-selected active movement",
                "Encrypted face template",
              ].map((s) => (
                <div className="flow-node" key={s}>
                  <ArrowDown size={16} />
                  {s}
                </div>
              ))}
            </section>
            <section className="panel">
              <ShieldCheck />
              <h2>Behavior & session</h2>
              {[
                "Explicit consent",
                "Typing and pointer statistics",
                "Personal Isolation Forest",
                "Risk and session timeline",
                "Step-up / termination",
              ].map((s) => (
                <div className="flow-node" key={s}>
                  <ArrowDown size={16} />
                  {s}
                </div>
              ))}
            </section>
          </div>
          <div className="flow-center">
            <ArrowDown />
            <div className="panel">
              <ShieldCheck />
              <h2>Multimodal authentication engine</h2>
              <p>
                Mandatory gates → risk assessment → signed, revocable session
              </p>
            </div>
            <ArrowDown />
            <div className="flow-bottom">
              <span>MongoDB · encrypted templates</span>
              <span>Protected dashboard · account analytics</span>
            </div>
          </div>
        </div>
      </>
    );
  if (pathname === "/algorithms")
    return (
      <>
        <PageTitle
          eyebrow="RESEARCH / ALGORITHMS"
          title="Real methods. Visible boundaries."
        >
          An implementation guide to the algorithms that power VaultAuth.
        </PageTitle>
        <div className="algorithm-grid">
          {algorithms.map(([title, text], i) => (
            <article className="panel" key={title}>
              <span className="eyebrow">
                METHOD {String(i + 1).padStart(2, "0")}
              </span>
              <h2>{title}</h2>
              <p>{text}</p>
            </article>
          ))}
        </div>
      </>
    );
  return (
    <>
      <PageTitle
        eyebrow="TRUST / PRIVACY"
        title="Your biometrics deserve clarity."
      />
      <div className="prose panel">
        <h2>What we store</h2>
        <p>
          VaultAuth stores mathematical biometric templates rather than
          permanently storing raw microphone or camera recordings. Templates are
          encrypted with AES-256-GCM. Temporary enrollment templates expire
          after 30 minutes.
        </p>
        <h2>What leaves your device</h2>
        <p>
          Voice recordings are sent to the server for quality analysis,
          transcription and speaker embedding extraction, then released from
          request memory. Hand tracking frames remain in your browser; landmark
          sequences are sent for temporal verification. If you consent to face
          enrollment or presence checks, selected camera frames are sent
          transiently to the server and are not saved. Consented behavior
          monitoring sends timing and movement statistics, never typed content.
        </p>
        <h2>Other records</h2>
        <p>
          Your username, display name, consent timestamp, session records and
          authentication events support account security. A hash of processed
          audio expires after one day and is removed during database cleanup. No
          full embeddings are included in audit logs.
        </p>
        <h2>Your controls</h2>
        <p>
          You can end a session or permanently delete your account and biometric
          profile from the protected dashboard. Deletion removes active sessions
          and personal authentication history. Browser reloads clear the
          enrollment token; unfinished enrollment expires automatically.
        </p>
        <h2>Research boundaries</h2>
        <p>
          This is a biometric research prototype. Voice liveness checks are
          deterministic indicators, not a certified presentation attack
          detector. Browser landmarks can be fabricated by a modified client;
          trusted camera attestation is not implemented. Voice cloning, virtual
          devices, and sophisticated replay attacks remain possible.
        </p>
        <p>
          Gestures measure repeatable behavior, not a unique biological
          identity. Thresholds require population-specific calibration. There is
          no recovery mechanism if you lose the ability to reproduce your
          enrolled factors. Raw sample retention is disabled and unsupported.
        </p>
        <h2>Session authentication</h2>
        <p>
          Login checks voice, gesture and any enrolled face. Optional monitoring
          on the Continuous Authentication page can require a new login or end
          the session. Sessions also expire after the configured lifetime.
        </p>
      </div>
    </>
  );
}
function Health() {
  const [data, setData] = useState<any>(null),
    [error, setError] = useState("");
  async function load() {
    setError("");
    try {
      setData(await api("/health"));
    } catch (e) {
      setData(null);
      setError((e as Error).message);
    }
  }
  useEffect(() => {
    void load();
    const t = setInterval(() => void load(), 15000);
    return () => clearInterval(t);
  }, []);
  return (
    <>
      <PageTitle
        eyebrow="OPERATIONS / SYSTEM HEALTH"
        title="A clear view of readiness."
      >
        Live service status. Unavailable models never fall back to simulated
        verification.
      </PageTitle>
      {error && <ErrorState message={error} onRetry={() => void load()} />}
      <div className="health-grid">
        {data &&
          Object.entries(data).map(([key, value]) => (
            <div className="panel" key={key}>
              <span className="eyebrow">{key.replace(/([A-Z])/g, " $1")}</span>
              <strong
                className={
                  value === true || value === "READY" ? "positive" : ""
                }
              >
                {typeof value === "boolean"
                  ? value
                    ? "READY"
                    : "UNAVAILABLE"
                  : String(value)}
              </strong>
            </div>
          ))}
      </div>
      <button className="secondary" onClick={() => void load()}>
        Refresh status
      </button>
    </>
  );
}
