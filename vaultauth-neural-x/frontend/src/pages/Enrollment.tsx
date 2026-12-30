import { FaceCapture, type FaceFrame } from "../components/FaceCapture";
import { useReadiness } from "../hooks/useReadiness";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api, type Challenge, type HandFrame } from "../services/api";
import { VoiceRecorder } from "../components/VoiceRecorder";
import { HandTracker } from "../components/HandTracker";
import { ChallengeCard } from "../components/ChallengeCard";
import {
  PageTitle,
  StepIndicator,
  ErrorState,
  SecurityTerminal,
} from "../components/UI";
export default function Enrollment() {
  const readiness = useReadiness();
  const [faceConsent, setFaceConsent] = useState(false);
  const [faceCount, setFaceCount] = useState(0);
  const [step, setStep] = useState(0),
    [token, setToken] = useState(""),
    [challenge, setChallenge] = useState<Challenge | null>(null),
    [voices, setVoices] = useState(0),
    [gestures, setGestures] = useState(0),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [quality, setQuality] = useState<any>(null),
    [review, setReview] = useState<any>(null),
    [events, setEvents] = useState<string[]>([]),
    [complete, setComplete] = useState(false);
  const log = (s: string) => setEvents((e) => [...e, s]);
  async function task(fn: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await fn();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function nextChallenge(kind: string, t = token) {
    setChallenge(
      await api("/enrollment/challenge/" + kind, { method: "POST" }, t),
    );
  }
  async function account(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = new FormData(e.currentTarget);
    await task(async () => {
      const r = await api("/enrollment/start", {
        method: "POST",
        body: JSON.stringify({
          username: data.get("username"),
          displayName: data.get("displayName"),
          consent: data.get("consent") === "on",
          faceConsent,
        }),
      });
      setToken(r.enrollmentToken);
      setStep(1);
      log("Enrollment opened. Consent recorded.");
      await nextChallenge("voice", r.enrollmentToken);
    });
  }
  async function voice(blob: Blob) {
    await task(async () => {
      if (!challenge) return;
      const body = new FormData();
      body.set("audio", blob, "capture.wav");
      body.set("challengeId", challenge.challengeId);
      body.set("nonce", challenge.nonce);
      setChallenge(null);
      log("Voice sample uploaded for server verification.");
      const result = await api(
        "/enrollment/voice",
        { method: "POST", body },
        token,
      );
      setVoices(result.count);
      setQuality(result.quality);
      log(
        `Voice sample ${result.count}/5 accepted. Server transcript verified.`,
      );
      if (result.count === 5) {
        setStep(2);
        await nextChallenge("gesture");
      } else await nextChallenge("voice");
    });
  }
  async function openReview() {
    setStep(3);
    setReview(await api("/enrollment/review", {}, token));
  }
  async function gesture(frames: HandFrame[], hand: string) {
    await task(async () => {
      if (!challenge) return;
      const proof = challenge;
      setChallenge(null);
      const r = await api(
        "/enrollment/gesture",
        {
          method: "POST",
          body: JSON.stringify({
            frames,
            hand,
            challengeId: proof.challengeId,
            nonce: proof.nonce,
          }),
        },
        token,
      );
      setGestures(r.count);
      log(`Gesture sample ${r.count}/3 accepted · ${r.frames} frames.`);
      if (r.count === 3) {
        if (faceConsent) {
          setStep(4);
          await nextChallenge("face");
        } else {
          await openReview();
        }
      } else await nextChallenge("gesture");
    });
  }
  async function face(frames: FaceFrame[]) {
    await task(async () => {
      if (!challenge) return;
      const proof = challenge;
      setChallenge(null);
      const r = await api(
        "/enrollment/face",
        {
          method: "POST",
          body: JSON.stringify({
            frames,
            consent: true,
            challengeId: proof.challengeId,
            nonce: proof.nonce,
          }),
        },
        token,
      );
      setFaceCount(r.count);
      if (r.count === 3) {
        await openReview();
      } else await nextChallenge("face");
    });
  }
  return (
    <>
      <PageTitle
        eyebrow="IDENTITY / ENROLLMENT"
        title="Your identity. Mathematically secured."
      >
        Build an encrypted profile with five voice samples and three consistent
        dynamic gestures.
      </PageTitle>
      <StepIndicator
        steps={["Account", "Voice", "Gesture", "Face if selected", "Review"]}
        current={step === 4 ? 3 : step === 3 ? 4 : step}
      />
      <div className="workspace">
        <section className="panel main-panel">
          {complete ? (
            <div className="success-screen">
              <span className="eyebrow">PROFILE CREATED</span>
              <h2>Enrollment complete.</h2>
              <p>
                Your biometric templates are encrypted. Authenticate to open a
                secure session.
              </p>
              <Link className="button" to="/login">
                Authenticate now →
              </Link>
            </div>
          ) : (
            <>
              {error && <ErrorState message={error} />}
              <div aria-live="polite">
                {busy && (
                  <p className="processing">Processing on the server…</p>
                )}
              </div>
              {step === 0 && (
                <form onSubmit={account}>
                  {readiness !== "READY" && (
                    <p role="status">
                      Biometric services: {readiness.toLowerCase()}.{" "}
                      <Link to="/health">Check system health</Link>.
                    </p>
                  )}
                  <h2>Create your identity</h2>
                  <label>
                    Username
                    <input
                      name="username"
                      required
                      pattern="[a-z0-9_]{3,32}"
                      minLength={3}
                      maxLength={32}
                      placeholder="e.g. alex_morgan"
                      autoComplete="username"
                    />
                  </label>
                  <label>
                    Display name
                    <input
                      name="displayName"
                      required
                      maxLength={80}
                      placeholder="Your name"
                      autoComplete="name"
                    />
                  </label>
                  <label className="checkbox">
                    <input type="checkbox" name="consent" required />
                    <span>
                      I consent to biometric processing and encrypted template
                      storage. <Link to="/privacy">Privacy & biometrics</Link>
                    </span>
                  </label>
                  <label className="checkbox">
                    <input
                      type="checkbox"
                      checked={faceConsent}
                      onChange={(e) => setFaceConsent(e.target.checked)}
                    />
                    Add face verification. I consent to transient face
                    processing and encrypted template storage. Three captures
                    with small pose variations are required; face becomes
                    mandatory for future logins.
                  </label>
                  <button disabled={busy || readiness !== "READY"}>
                    Continue to voice setup →
                  </button>
                </form>
              )}
              {step === 1 && (
                <>
                  <div className="panel-heading">
                    <h2>Train your voice profile</h2>
                    <span className="badge">{voices} / 5 ACCEPTED</span>
                  </div>
                  {challenge ? (
                    <>
                      <ChallengeCard challenge={challenge} />
                      <VoiceRecorder disabled={busy} onCapture={voice} />
                    </>
                  ) : (
                    <button
                      disabled={busy}
                      onClick={() => task(() => nextChallenge("voice"))}
                    >
                      Request fresh phrase
                    </button>
                  )}
                  {quality && (
                    <div className="metric-row">
                      <span>Last sample: {quality.duration.toFixed(1)}s</span>
                      <span>
                        Silence {(quality.silenceRatio * 100).toFixed(0)}%
                      </span>
                      <span>
                        Clipping {(quality.clipping * 100).toFixed(1)}%
                      </span>
                    </div>
                  )}
                </>
              )}
              {step === 2 && (
                <>
                  <div className="panel-heading">
                    <h2>Enroll a dynamic gesture</h2>
                    <span className="badge">{gestures} / 3 ACCEPTED</span>
                  </div>
                  <p>
                    Choose a distinctive 3-second hand movement. Repeat exactly
                    the same gesture three times, using the same hand. Direction
                    challenges are added during login.
                  </p>
                  {challenge ? (
                    <HandTracker
                      key={challenge.challengeId}
                      disabled={busy}
                      onCapture={gesture}
                    />
                  ) : (
                    <button
                      disabled={busy}
                      onClick={() => task(() => nextChallenge("gesture"))}
                    >
                      Prepare next capture
                    </button>
                  )}
                </>
              )}
              {step === 4 && (
                <>
                  <h2>Face samples {faceCount}/3</h2>
                  <p>
                    Use small natural pose and expression variations between
                    captures. Keep lighting clear.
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
                      onClick={() => task(() => nextChallenge("face"))}
                    >
                      Fresh face challenge
                    </button>
                  )}
                </>
              )}
              {step === 3 && !review && !busy && (
                <button onClick={() => task(openReview)}>
                  Reload enrollment review
                </button>
              )}
              {step === 3 && review && (
                <>
                  <h2>Ready to secure your profile</h2>
                  <div className="review-grid">
                    {Object.entries(review).map(([k, v]) => (
                      <div key={k}>
                        <span>{k.replace(/([A-Z])/g, " $1")}</span>
                        <strong>
                          {typeof v === "number" && !Number.isInteger(v)
                            ? `${(v * 100).toFixed(1)}%`
                            : String(v)}
                        </strong>
                      </div>
                    ))}
                  </div>
                  <button
                    disabled={busy}
                    onClick={() =>
                      task(async () => {
                        await api(
                          "/enrollment/complete",
                          { method: "POST" },
                          token,
                        );
                        setToken("");
                        setComplete(true);
                        log("Encrypted biometric profile created.");
                      })
                    }
                  >
                    Create biometric profile →
                  </button>
                </>
              )}
            </>
          )}
        </section>
        <aside>
          <div className="panel note">
            <span className="eyebrow">ENROLLMENT PROTOCOL</span>
            <h3>A stronger profile starts with consistency.</h3>
            <p>
              Use a quiet room, a comfortable speaking volume, and a well-lit
              camera view.
            </p>
            <ul>
              <li>Five different server-issued phrases</li>
              <li>Cross-sample speaker consistency</li>
              <li>Three temporal gesture sequences</li>
              <li>AES-256-GCM template encryption</li>
            </ul>
            <p className="hint">
              Raw microphone and camera recordings are not permanently stored.
            </p>
          </div>
          <SecurityTerminal events={events} />
        </aside>
      </div>
    </>
  );
}
