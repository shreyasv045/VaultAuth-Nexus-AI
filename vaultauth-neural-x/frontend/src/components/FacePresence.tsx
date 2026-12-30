import { useEffect, useRef, useState } from "react";
import { api } from "../services/api";
export function FacePresence({
  enabled,
  onResult,
}: {
  enabled: boolean;
  onResult: (data: any) => void;
}) {
  const video = useRef<HTMLVideoElement>(null),
    callback = useRef(onResult);
  callback.current = onResult;
  const [status, setStatus] = useState("OFF");
  useEffect(() => {
    if (!enabled) {
      setStatus("OFF");
      return;
    }
    let stopped = false,
      stream: MediaStream | null = null,
      timer: number | undefined;
    const start = async () => {
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          video: { width: 320, height: 240 },
          audio: false,
        });
        if (stopped) {
          stream.getTracks().forEach((t) => t.stop());
          return;
        }
        video.current!.srcObject = stream;
        await video.current!.play();
        if (stopped) return;
        setStatus("ACTIVE — transient frame every 30 seconds");
        timer = window.setInterval(async () => {
          if (!video.current || stopped) return;
          try {
            const canvas = document.createElement("canvas");
            canvas.width = 320;
            canvas.height = 240;
            canvas.getContext("2d")!.drawImage(video.current, 0, 0, 320, 240);
            const r = await api("/session/presence", {
              method: "POST",
              body: JSON.stringify({
                consent: true,
                image: canvas.toDataURL("image/jpeg", 0.7).split(",")[1],
              }),
            });
            if (stopped) return;
            setStatus(r.presence);
            callback.current(r);
          } catch (e) {
            if (!stopped) setStatus((e as Error).message);
          }
        }, 30000);
      } catch (e) {
        stream?.getTracks().forEach((t) => t.stop());
        if (!stopped) setStatus((e as Error).message);
      }
    };
    void start();
    return () => {
      stopped = true;
      clearInterval(timer);
      stream?.getTracks().forEach((t) => t.stop());
    };
  }, [enabled]);
  return (
    <div>
      <p>
        Optional face presence: {status}. Presence is not identity verification.
      </p>
      {enabled && <video ref={video} muted playsInline width={240} />}
    </div>
  );
}
