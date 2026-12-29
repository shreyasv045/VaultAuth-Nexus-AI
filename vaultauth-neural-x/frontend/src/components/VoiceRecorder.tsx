import { useEffect, useRef, useState } from "react";
import { Mic, Square, AudioLines } from "lucide-react";
import { ErrorState } from "./UI";

function wav(samples: Float32Array, rate: number) {
  const buffer = new ArrayBuffer(44 + samples.length * 2),
    v = new DataView(buffer);
  const text = (at: number, s: string) =>
    [...s].forEach((c, i) => v.setUint8(at + i, c.charCodeAt(0)));
  text(0, "RIFF");
  v.setUint32(4, 36 + samples.length * 2, true);
  text(8, "WAVE");
  text(12, "fmt ");
  v.setUint32(16, 16, true);
  v.setUint16(20, 1, true);
  v.setUint16(22, 1, true);
  v.setUint32(24, rate, true);
  v.setUint32(28, rate * 2, true);
  v.setUint16(32, 2, true);
  v.setUint16(34, 16, true);
  text(36, "data");
  v.setUint32(40, samples.length * 2, true);
  samples.forEach((x, i) =>
    v.setInt16(
      44 + i * 2,
      Math.max(-1, Math.min(1, x)) * (x < 0 ? 32768 : 32767),
      true,
    ),
  );
  return new Blob([buffer], { type: "audio/wav" });
}
export function VoiceRecorder({
  onCapture,
  disabled = false,
}: {
  onCapture: (b: Blob) => Promise<void>;
  disabled?: boolean;
}) {
  const [recording, setRecording] = useState(false),
    [seconds, setSeconds] = useState(0),
    [initializing, setInitializing] = useState(false),
    [level, setLevel] = useState(0),
    [error, setError] = useState("");
  const canvas = useRef<HTMLCanvasElement>(null),
    cleanup = useRef<() => void>(() => {}),
    stop = useRef<() => void>(() => {}),
    alive = useRef(true);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
      cleanup.current();
    };
  }, []);
  async function start() {
    setError("");
    setInitializing(true);
    let stream: MediaStream | undefined,
      context: AudioContext | undefined,
      raf = 0,
      timer: ReturnType<typeof setTimeout> | undefined;
    const clean = () => {
      cancelAnimationFrame(raf);
      clearTimeout(timer);
      stream?.getTracks().forEach((t) => t.stop());
      if (context && context.state !== "closed")
        void context.close().catch(() => {});
    };
    cleanup.current = clean;
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          channelCount: 1,
          echoCancellation: false,
          noiseSuppression: false,
          autoGainControl: false,
        },
      });
      if (!alive.current) {
        clean();
        return;
      }
      context = new AudioContext();
      await context.resume();
      const source = context.createMediaStreamSource(stream),
        analyser = context.createAnalyser();
      analyser.fftSize = 1024;
      source.connect(analyser);
      await context.audioWorklet.addModule("/pcm-worklet.js");
      if (!alive.current) {
        clean();
        return;
      }
      const recorder = new AudioWorkletNode(context, "pcm-recorder"),
        mute = context.createGain();
      mute.gain.value = 0;
      source.connect(recorder);
      recorder.connect(mute);
      mute.connect(context.destination);
      const chunks: Float32Array[] = [];
      recorder.port.onmessage = (e) => chunks.push(new Float32Array(e.data));
      const started = performance.now();
      setInitializing(false);
      setRecording(true);
      setSeconds(0);
      let stopped = false;
      stop.current = () => {
        if (stopped) return;
        stopped = true;
        recorder.port.onmessage = null;
        const rate = context!.sampleRate;
        const length = chunks.reduce((n, c) => n + c.length, 0),
          samples = new Float32Array(length);
        let offset = 0;
        chunks.forEach((c) => {
          samples.set(c, offset);
          offset += c.length;
        });
        clean();
        setRecording(false);
        void onCapture(wav(samples, rate));
      };
      const draw = () => {
        const points = new Float32Array(analyser.fftSize);
        analyser.getFloatTimeDomainData(points);
        setSeconds((performance.now() - started) / 1000);
        setLevel(
          Math.sqrt(points.reduce((n, x) => n + x * x, 0) / points.length),
        );
        const el = canvas.current,
          c = el?.getContext("2d");
        if (el && c) {
          c.clearRect(0, 0, el.width, el.height);
          c.strokeStyle = "#62e7de";
          c.lineWidth = 2;
          c.beginPath();
          points.forEach((p, i) => {
            const x = (i / points.length) * el.width,
              y = el.height / 2 + p * el.height * 0.9;
            i ? c.lineTo(x, y) : c.moveTo(x, y);
          });
          c.stroke();
        }
        raf = requestAnimationFrame(draw);
      };
      draw();
      timer = setTimeout(() => stop.current(), 10000);
    } catch (e) {
      clean();
      if (alive.current) {
        setInitializing(false);
        setRecording(false);
        setError(
          e instanceof DOMException && e.name === "NotAllowedError"
            ? "Microphone access denied. Allow it in browser settings and retry."
            : "Microphone unavailable. Connect a microphone and retry.",
        );
      }
    }
  }
  return (
    <div className="recorder">
      <div className="capture-label">
        <span>
          <AudioLines size={16} /> PCM AUDIO · MONO
        </span>
        <span>{seconds.toFixed(1)}s / 10s</span>
      </div>
      <canvas
        ref={canvas}
        width="760"
        height="100"
        aria-label="Live microphone waveform"
      />
      <div className="capture-label">
        <span>Signal level: {level.toFixed(3)} RMS</span>
        <span>{recording ? "● RECORDING" : "READY TO CAPTURE"}</span>
      </div>
      {error && <ErrorState message={error} />}
      <button
        disabled={disabled || initializing}
        onClick={() => (recording ? stop.current() : void start())}
      >
        {recording ? <Square size={16} /> : <Mic size={16} />}{" "}
        {recording
          ? "Finish recording"
          : initializing
            ? "Opening microphone…"
            : "Start recording"}
      </button>
      <p className="hint">
        Read every word and digit clearly. Record at least 2 seconds.
      </p>
    </div>
  );
}
