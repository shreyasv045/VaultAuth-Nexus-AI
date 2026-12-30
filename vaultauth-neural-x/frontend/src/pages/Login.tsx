import { FaceCapture, type FaceFrame } from "../components/FaceCapture";
import { useReadiness } from "../hooks/useReadiness";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  api,
  ApiError,
  type Challenge,
  type HandFrame,
  type FactorRetry,
} from "../services/api";
import {
  PageTitle,
  StepIndicator,
  ErrorState,
  VerificationGate,
  SecurityTerminal,
} from "../components/UI";
import { VoiceRecorder } from "../components/VoiceRecorder";
import { HandTracker } from "../components/HandTracker";
import { ChallengeCard } from "../components/ChallengeCard";
const gates: { [key: string]: string } = {
  face: "Face identity",
  faceLiveness: "Face movement challenge",
  phrase: "Spoken challenge",
  voice: "Voice identity",
  voiceLiveness: "Voice liveness checks",
  gesture: "Gesture identity",
  gestureLiveness: "Gesture challenge",
};
export default function Login() {
  const readiness = useReadiness();
  const [step, setStep] = useState(0),
    [attempt, setAttempt] = useState(""),
    [challenge, setChallenge] = useState<Challenge | null>(null),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [passed, setPassed] = useState<Record<string, boolean>>({}),
    [events, setEvents] = useState<string[]>([]),
    [risk, setRisk] = useState("");
  const [factorRetry, setFactorRetry] = useState<FactorRetry | null>(null);
  const [username, setUsername] = useState("");
  const isStepUp = new URLSearchParams(window.location.search).has("stepup");
  useEffect(() => {
    if (isStepUp)
      api("/session/current")
        .then((r) => setUsername(r.username))
        .catch((e) => setError(e.message));
  }, [isStepUp]);
  const [cooldownDeadline, setCooldownDeadline] = useState(0);
  const [remaining, setRemaining] = useState(0);
  useEffect(() => {
    if (!cooldownDeadline) return;
    const update = () =>
      setRemaining(
        Math.max(0, Math.ceil((cooldownDeadline - performance.now()) / 1000)),
      );
    update();
    const timer = setInterval(update, 250);
    return () => clearInterval(timer);
  }, [cooldownDeadline]);
  const cooldownText = `${String(Math.floor(remaining / 60)).padStart(2, "0")}:${String(remaining % 60).padStart(2, "0")}`;
  useEffect(() => {
    if (!factorRetry) return;
    const timer = window.setTimeout(
      () => {
        setFactorRetry(null);
        setPassed({});
        setStep(0);
        setAttempt("");
        setError("Attempt expired. Start a fresh login.");
      },
      Math.max(0, Date.parse(factorRetry.expiresAt) - Date.now()),
    );
    return () => window.clearTimeout(timer);
  }, [factorRetry]);
  const log = (s: string) => setEvents((e) => [...e, s]);
  async function task(fn: () => Promise<void>) {
    if (busy) return;
    setBusy(true);
    setError("");
    setCooldownDeadline(0);
    try {
      await fn();
    } catch (e) {
      setError((e as Error).message);
      if (
        e instanceof ApiError &&
        e.retryAfterSeconds &&
        e.retryAfterSeconds > 0
      ) {
        setRemaining(Math.ceil(e.retryAfterSeconds));
        setCooldownDeadline(performance.now() + e.retryAfterSeconds * 1000);
        setStep(0);
        setPassed({});
        setAttempt("");
      }
      const retry = e instanceof ApiError ? e.factorRetry : undefined;
      setFactorRetry(retry || null);
      setChallenge(null);
      log(
        retry
          ? `Retry ${retry.modality} only. Earlier checks remain passed.`
          : "Verification did not complete. Start a fresh attempt.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function retryFailedFactor() {
    if (!factorRetry) return;
    await task(async () => {
      const result = await api(`/auth/${attempt}/retry`, {
        method: "POST",
        body: JSON.stringify({ retryToken: factorRetry.token }),
      });
      setFactorRetry(null);
      setPassed(result.gates);
      setChallenge(result.challenge);
      setStep(result.modality === "face" ? 4 : 2);
      log(
        `Fresh ${result.modality} challenge issued. Earlier checks retained.`,
      );
    });
  }
  async function start(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (remaining > 0) return;
    await task(async () => {
      const result = await api(
        new URLSearchParams(window.location.search).has("stepup")
          ? "/session/step-up"
          : "/auth/challenge",
        {
          method: "POST",
          body: JSON.stringify({ username }),
        },
      );
      setFactorRetry(null);
      setAttempt(result.attemptId);
      setChallenge(result);
      setStep(1);
      setPassed({});
      log("Authentication attempt opened. Fresh voice challenge issued.");
    });
  }
  async function voice(blob: Blob) {
    await task(async () => {
      if (!challenge) return;
      const body = new FormData();
      body.set("audio", blob, "capture.wav");
      body.set("challengeId", challenge.challengeId);
      body.set("nonce", challenge.nonce);
      log("Audio uploaded. Waiting for server verification.");
      const result = await api(`/auth/${attempt}/voice`, {
        method: "POST",
        body,
      });
      setPassed(result.gates);
      setChallenge(result.faceChallenge || result.gestureChallenge);
      setStep(result.faceChallenge ? 4 : 2);
      log(
        "Voice identity, spoken challenge and deterministic liveness checks passed.",
      );
    });
  }
  async function face(frames: FaceFrame[]) {
    await task(async () => {
      if (!challenge) return;
      const result = await api(`/auth/${attempt}/face`, {
        method: "POST",
        body: JSON.stringify({
          frames,
          consent: true,
          challengeId: challenge.challengeId,
          nonce: challenge.nonce,
        }),
      });
      setPassed(result.gates);
      setChallenge(result.gestureChallenge);
      setStep(2);
      log("Face identity and movement challenge passed.");
    });
  }
  async function gesture(frames: HandFrame[], hand: string) {
    await task(async () => {
      if (!challenge) return;
      log("Temporal landmark sequence submitted.");
      const result = await api(`/auth/${attempt}/gesture`, {
        method: "POST",
        body: JSON.stringify({
          frames,
          hand,
          challengeId: challenge.challengeId,
          nonce: challenge.nonce,
        }),
      });
      if (result.authenticationSuccess) {
        setPassed(result.gates);
        setRisk(result.riskLevel);
        setStep(3);
        log("All mandatory gates passed. Secure session created.");
      }
    });
  }
  const reset = () => {
    setFactorRetry(null);
    setStep(0);
    setError("");
    setChallenge(null);
    setPassed({});
    setAttempt("");
  };
  return (
    <>
      <PageTitle eyebrow="ACCESS / VERIFICATION" title="Prove it’s you.">
        A fresh challenge. Your voice. Your gesture. One secure session.
      </PageTitle>
      <StepIndicator
        steps={["Identify", "Voice", "Face if enrolled", "Gesture", "Verified"]}
        current={step === 4 ? 2 : step === 2 ? 3 : step === 3 ? 4 : step}
      />
      <div className="workspace">
        <section className="panel main-panel">
          {error && !(cooldownDeadline && remaining === 0) && (
            <ErrorState
              message={error}
              onRetry={remaining > 0 || factorRetry || busy ? undefined : reset}
            />
          )}
          {factorRetry && (
            <div role="status">
              <p>
                {factorRetry.modality === "face"
                  ? "Voice has passed."
                  : "Earlier required checks have passed."}{" "}
                Retry only the failed {factorRetry.modality} challenge.
              </p>
              <p className="hint">
                Passed checks remain valid until this login attempt expires.
                Three failed checks of the same factor trigger a three-minute
                cooldown.
              </p>
              <button disabled={busy} onClick={retryFailedFactor}>
                Retry {factorRetry.modality} only
              </button>
            </div>
          )}
          {cooldownDeadline > 0 && (
            <div className="cooldown-notice">
              <p role="status">
                {remaining > 0
                  ? "Login is temporarily paused. You can retry when the timer reaches zero."
                  : "Cooldown finished. You can try logging in again."}
              </p>
              {remaining > 0 && (
                <strong
                  role="timer"
                  aria-label="Time until you can retry"
                  aria-live="off"
                >
                  {cooldownText}
                </strong>
              )}
            </div>
          )}
          <div aria-live="polite">
            {busy && (
              <p className="processing">Server verification in progress…</p>
            )}
          </div>
          {step === 0 && (
            <form onSubmit={start}>
              {readiness !== "READY" && (
                <p role="status">
                  Biometric services: {readiness.toLowerCase()}.{" "}
                  <Link to="/health">Check system health</Link>.
                </p>
              )}
              <span className="eyebrow">START AUTHENTICATION</span>
              <h2>Welcome back.</h2>
              <label>
                Username
                <input
                  name="username"
                  value={username}
                  readOnly={isStepUp}
                  onChange={(e) => setUsername(e.target.value)}
                  pattern="[a-z0-9_]{3,32}"
                  required
                  autoComplete="username"
                  placeholder="Enter your enrolled username"
                />
              </label>
              <button disabled={busy || readiness !== "READY" || remaining > 0}>
                {remaining > 0
                  ? `Retry in ${cooldownText}`
                  : "Generate secure challenge →"}
              </button>
              <p className="hint">
                {isStepUp && <Link to="/login">Start a fresh login</Link>} New
                to VaultAuth? <Link to="/enroll">Enroll your identity</Link>
              </p>
            </form>
          )}
          {step === 4 && challenge && (
            <FaceCapture
              key={challenge.challengeId}
              challenge={challenge}
              onCapture={face}
              disabled={busy}
            />
          )}
          {step === 1 && challenge && (
            <>
              <ChallengeCard challenge={challenge} />
              <VoiceRecorder onCapture={voice} disabled={busy} />
            </>
          )}
          {step === 2 && challenge && (
            <>
              <ChallengeCard challenge={challenge} />
              <HandTracker
                key={challenge.challengeId}
                direction={challenge.direction}
                onCapture={gesture}
                disabled={busy}
              />
            </>
          )}
          {step === 3 && (
            <div className="success-screen">
              <div className="success-orb">✓</div>
              <span className="eyebrow">ACCESS GRANTED</span>
              <h2>Identity verified.</h2>
              <p>
                Security risk: {risk}. Your short-lived session is now active.
              </p>
              <Link className="button" to="/dashboard">
                Enter secure dashboard →
              </Link>
            </div>
          )}
          {step > 0 && step !== 3 && !busy && (
            <button className="quiet" onClick={reset}>
              Start a new attempt
            </button>
          )}
        </section>
        <aside>
          <div className="panel gates">
            <span className="eyebrow">MANDATORY SECURITY GATES</span>
            {Object.entries(gates)
              .filter(
                ([key]) => !key.startsWith("face") || step === 4 || passed.face,
              )
              .map(([key, name]) => (
                <VerificationGate key={key} name={name} passed={passed[key]} />
              ))}
            <p className="hint">
              Every required factor must pass. Risk scoring cannot override a
              failed gate.
            </p>
          </div>
          <SecurityTerminal events={events} />
        </aside>
      </div>
    </>
  );
}
