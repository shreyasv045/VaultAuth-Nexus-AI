import { directionCue } from "../services/preview";
import { useEffect, useRef, useState } from "react";
import { Camera, ScanLine } from "lucide-react";
import {
  HandLandmarker,
  FilesetResolver,
  DrawingUtils,
} from "@mediapipe/tasks-vision";
import { ErrorState } from "./UI";
import type { HandFrame } from "../services/api";
export function HandTracker({
  direction,
  onCapture,
  disabled = false,
}: {
  direction?: string;
  onCapture: (frames: HandFrame[], hand: string) => Promise<void>;
  disabled?: boolean;
}) {
  const video = useRef<HTMLVideoElement>(null),
    canvas = useRef<HTMLCanvasElement>(null),
    cleanup = useRef<() => void>(() => {}),
    begin = useRef<() => void>(() => {}),
    alive = useRef(true);
  const [ready, setReady] = useState(false),
    [handVisible, setHandVisible] = useState(false),
    [loading, setLoading] = useState(false),
    [recording, setRecording] = useState(false),
    [status, setStatus] = useState("Camera off"),
    [error, setError] = useState(""),
    [phase, setPhase] = useState(""),
    [seconds, setSeconds] = useState(0);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
      cleanup.current();
    };
  }, []);
  async function open() {
    cleanup.current();
    setError("");
    setLoading(true);
    setHandVisible(false);
    let stream: MediaStream | undefined,
      model: HandLandmarker | undefined,
      raf = 0,
      stopped = false;
    const clean = () => {
      stopped = true;
      cancelAnimationFrame(raf);
      stream?.getTracks().forEach((t) => t.stop());
      model?.close();
      model = undefined;
    };
    cleanup.current = clean;
    try {
      const fileset = await FilesetResolver.forVisionTasks("/mediapipe/wasm");
      model = await HandLandmarker.createFromOptions(fileset, {
        baseOptions: {
          modelAssetPath: "/models/hand_landmarker.task",
          delegate: "CPU",
        },
        runningMode: "VIDEO",
        numHands: 1,
        minHandDetectionConfidence: 0.6,
        minTrackingConfidence: 0.6,
      });
      if (!alive.current) {
        clean();
        return;
      }
      stream = await navigator.mediaDevices.getUserMedia({
        video: { width: 640, height: 480 },
        audio: false,
      });
      if (!alive.current) {
        clean();
        return;
      }
      video.current!.srcObject = stream;
      await video.current!.play();
      if (stopped) return;
      setReady(true);
      setLoading(false);
      let started: number | null = null,
        lastVideo = -1,
        lastFrame = 0,
        frames: HandFrame[] = [],
        hand = "",
        mixed = false;
      begin.current = () => {
        frames = [];
        hand = "";
        mixed = false;
        started = performance.now();
        setRecording(true);
        setSeconds(0);
      };
      const tick = () => {
        try {
          if (stopped || !video.current || !model) return;
          const current = performance.now(),
            elapsed = started === null ? 0 : current - started;
          if (started !== null) {
            setSeconds(elapsed / 1000);
            setPhase(
              elapsed < 3000
                ? "Perform your enrolled gesture"
                : elapsed < 5000
                  ? "Hold still for 2 seconds"
                  : `Move ${directionCue(direction)} in the mirror preview`,
            );
          }
          if (
            video.current.currentTime !== lastVideo &&
            current - lastFrame >= 45
          ) {
            lastVideo = video.current.currentTime;
            lastFrame = current;
            const result = model.detectForVideo(video.current, current),
              points = result.landmarks[0],
              label = result.handedness[0]?.[0];
            const c = canvas.current?.getContext("2d");
            if (c && canvas.current) {
              c.clearRect(0, 0, 640, 480);
              if (points) {
                const draw = new DrawingUtils(c);
                draw.drawConnectors(points, HandLandmarker.HAND_CONNECTIONS, {
                  color: "#62e7de",
                  lineWidth: 2,
                });
                draw.drawLandmarks(points, { color: "#ffffff", radius: 3 });
              }
            }
            setHandVisible(Boolean(points));
            setStatus(
              points
                ? `Hand detected · ${label.categoryName} · ${(label.score * 100).toFixed(0)}% handedness confidence`
                : "No hand detected",
            );
            if (started !== null && points) {
              if (hand && hand !== label.categoryName) mixed = true;
              hand = label.categoryName;
              frames.push({
                t: elapsed,
                points: points.map((p) => [p.x, p.y, p.z]),
              });
            }
          }
          if (started !== null && elapsed >= (direction ? 7200 : 3000)) {
            started = null;
            setRecording(false);
            clean();
            setReady(false);
            if (frames.length < 25 || mixed) {
              setError(
                "Keep the same hand visible throughout capture. Open camera and retry.",
              );
              return;
            }
            void onCapture(frames, hand);
            return;
          }
          raf = requestAnimationFrame(tick);
        } catch {
          clean();
          setRecording(false);
          setReady(false);
          setError("Hand tracking stopped. Reopen the camera and retry.");
        }
      };
      tick();
    } catch (e) {
      clean();
      if (alive.current) {
        setLoading(false);
        setReady(false);
        setError(
          e instanceof DOMException && e.name === "NotAllowedError"
            ? "Camera access denied. Allow it in browser settings and retry."
            : "Hand tracker unavailable. Check camera and locally downloaded MediaPipe model assets.",
        );
      }
    }
  }
  return (
    <div className="hand-tracker">
      <div className="camera camera-mirrored">
        <video ref={video} playsInline muted />
        <canvas ref={canvas} width="640" height="480" />
        {recording && seconds >= 5 && direction && (
          <span className="movement-cue">{directionCue(direction)}</span>
        )}
        {!ready && (
          <div className="camera-placeholder">
            <ScanLine size={40} />
            <span>
              {loading ? "Loading hand tracker…" : "Hand tracking workspace"}
            </span>
          </div>
        )}
        <span className="camera-label">
          {recording ? `${seconds.toFixed(1)}s · ${phase}` : status}
        </span>
      </div>
      {recording && (
        <div className="challenge" role="status" aria-live="polite">
          <h2>{phase}</h2>
          <p>
            {seconds < 3
              ? "Repeat the same moving gesture you enrolled."
              : seconds < 5
                ? "Stop moving. Keep your hand steady until the next prompt."
                : "Move at least one eighth of the preview in that direction, then stay there until capture ends."}
          </p>
        </div>
      )}
      <p className="hint">
        Mirror preview: follow the arrow. Your hand moves the same way as your
        reflection. Keep one hand fully visible.
      </p>
      {error && <ErrorState message={error} />}
      <button
        disabled={disabled || loading || recording || (ready && !handVisible)}
        onClick={() => (ready ? begin.current() : void open())}
      >
        <Camera size={16} />
        {recording
          ? "Capturing…"
          : ready
            ? handVisible
              ? "Capture gesture"
              : "Show your hand to begin"
            : loading
              ? "Loading…"
              : "Open camera"}
      </button>
    </div>
  );
}
