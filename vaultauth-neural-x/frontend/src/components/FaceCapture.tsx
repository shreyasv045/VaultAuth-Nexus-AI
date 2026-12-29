import { directionCue } from "../services/preview";
import { useEffect, useRef, useState } from "react";
import type { Challenge } from "../services/api";
export type FaceFrame = { t: number; image: string };
export function FaceCapture({
  challenge,
  onCapture,
  disabled = false,
}: {
  challenge: Challenge;
  onCapture: (frames: FaceFrame[]) => Promise<void>;
  disabled?: boolean;
}) {
  const video = useRef<HTMLVideoElement>(null),
    stream = useRef<MediaStream | null>(null),
    raf = useRef(0),
    alive = useRef(true);
  const [consent, setConsent] = useState(false),
    [ready, setReady] = useState(false),
    [opening, setOpening] = useState(false),
    [capturing, setCapturing] = useState(false),
    [submitting, setSubmitting] = useState(false),
    [phase, setPhase] = useState("Open the camera and centre your face"),
    [error, setError] = useState("");
  const stop = () => {
    cancelAnimationFrame(raf.current);
    stream.current?.getTracks().forEach((t) => t.stop());
    stream.current = null;
  };
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
      stop();
    };
  }, []);
  const action =
    challenge.action === "MOVE_CLOSER"
      ? "Move about one fifth closer, then hold"
      : `Gently turn toward ${directionCue(challenge.action?.replace("TURN_", ""))} in the mirror preview, then hold`;
  async function open() {
    setError("");
    setOpening(true);
    try {
      const media = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 640 }, height: { ideal: 480 } },
        audio: false,
      });
      if (!alive.current || !video.current) {
        media.getTracks().forEach((t) => t.stop());
        return;
      }
      stream.current = media;
      video.current.srcObject = media;
      await video.current.play();
      if (!alive.current) return;
      setReady(true);
      setPhase("Face straight ahead. Let the camera focus before starting.");
    } catch (e) {
      stop();
      if (alive.current)
        setError(e instanceof Error ? e.message : "Camera unavailable");
    } finally {
      if (alive.current) setOpening(false);
    }
  }
  function capture() {
    if (!video.current?.videoWidth || !stream.current) return;
    setError("");
    setCapturing(true);
    const canvas = document.createElement("canvas");
    const scale = Math.min(
      640 / video.current.videoWidth,
      480 / video.current.videoHeight,
      1,
    );
    canvas.width = Math.round(video.current.videoWidth * scale);
    canvas.height = Math.round(video.current.videoHeight * scale);
    const context = canvas.getContext("2d")!;
    const preparation = performance.now();
    let start: number | null = null,
      last = -500;
    const frames: FaceFrame[] = [];
    const tick = () => {
      if (!alive.current || !video.current || !stream.current) return;
      try {
        const current = performance.now();
        if (current - preparation < 3000) {
          setPhase(
            `Face straight ahead — starting in ${Math.ceil((3000 - current + preparation) / 1000)}`,
          );
          raf.current = requestAnimationFrame(tick);
          return;
        }
        if (start === null) start = current;
        const elapsed = current - start;
        setPhase(
          elapsed < 1500 ? "HOLD — face straight ahead and stay still" : action,
        );
        if (elapsed - last >= 400) {
          context.drawImage(video.current, 0, 0, canvas.width, canvas.height);
          let image = canvas.toDataURL("image/jpeg", 0.7).split(",")[1];
          if (image.length > 130000)
            image = canvas.toDataURL("image/jpeg", 0.4).split(",")[1];
          if (image.length > 130000)
            throw new Error(
              "Camera frame too large. Use a simpler background and retry.",
            );
          frames.push({ t: elapsed, image });
          last = elapsed;
        }
        if (elapsed >= 5000) {
          stop();
          setReady(false);
          setCapturing(false);
          setSubmitting(true);
          setPhase("Checking your face on the server…");
          void onCapture(frames)
            .catch((e) => {
              if (alive.current)
                setError(
                  e instanceof Error ? e.message : "Verification failed",
                );
            })
            .finally(() => {
              if (alive.current) setSubmitting(false);
            });
          return;
        }
        raf.current = requestAnimationFrame(tick);
      } catch (e) {
        stop();
        setReady(false);
        setCapturing(false);
        setError(e instanceof Error ? e.message : "Camera capture interrupted");
      }
    };
    tick();
  }
  const busy = opening || capturing || submitting || disabled;
  return (
    <div className="face-capture">
      <div className="camera camera-mirrored">
        <video ref={video} playsInline muted />
        {capturing && phase === action && (
          <span className="movement-cue">
            {challenge.action === "MOVE_CLOSER"
              ? "Move closer"
              : directionCue(challenge.action?.replace("TURN_", ""))}
          </span>
        )}
      </div>
      <div className="challenge" role="status" aria-live="polite">
        <h2>{phase}</h2>
        <p>
          First centre your face with both eyes visible and good lighting. After
          the countdown, hold still until the movement prompt appears. Make a
          small movement and stay in position until capture ends. The preview
          works like a mirror: follow the arrow with a small head turn, keeping
          your eyes on the screen.
        </p>
      </div>
      <label className="checkbox">
        <input
          type="checkbox"
          checked={consent}
          disabled={busy || ready}
          onChange={(e) => setConsent(e.target.checked)}
        />
        I consent to transient face processing and encrypted template storage
        during enrollment. Raw frames are not retained.
      </label>
      {error && <p role="alert">{error}</p>}
      <button
        type="button"
        disabled={!consent || busy}
        onClick={() => (ready ? capture() : void open())}
      >
        {opening
          ? "Opening camera…"
          : capturing
            ? "Follow the on-screen prompts…"
            : submitting
              ? "Verifying…"
              : ready
                ? "I’m ready — start face challenge"
                : "Open camera preview"}
      </button>
      {ready && !busy && (
        <button
          type="button"
          className="quiet"
          onClick={() => {
            stop();
            setReady(false);
            setPhase("Camera closed");
          }}
        >
          Close camera
        </button>
      )}
    </div>
  );
}
