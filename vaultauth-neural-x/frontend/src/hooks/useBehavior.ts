import { useEffect, useRef } from "react";
export function useBehavior(
  active: boolean,
  seconds: number,
  onWindow: (data: Record<string, number>) => void,
) {
  const callback = useRef(onWindow);
  callback.current = onWindow;
  useEffect(() => {
    if (!active) return;
    let started = performance.now(),
      lastKey = 0,
      lastClick = 0;
    let holds: number[] = [],
      intervals: number[] = [],
      speeds: number[] = [],
      accelerations: number[] = [],
      curves: number[] = [],
      clicks: number[] = [];
    let keys = 0,
      corrections = 0,
      moves = 0;
    const pressed = new Map<string, number>();
    let pointer: {
      x: number;
      y: number;
      t: number;
      speed: number;
      angle: number;
    } | null = null;
    const mean = (a: number[]) =>
      a.length ? a.reduce((x, y) => x + y, 0) / a.length : 0;
    const down = (e: KeyboardEvent) => {
      if (
        e.repeat ||
        (e.target instanceof HTMLInputElement && e.target.type === "password")
      )
        return;
      const t = performance.now();
      pressed.set(e.code, t);
      keys++;
      if (e.key === "Backspace" || e.key === "Delete") corrections++;
      if (lastKey && t - lastKey < 10000) intervals.push(t - lastKey);
      lastKey = t;
    };
    const up = (e: KeyboardEvent) => {
      const start = pressed.get(e.code);
      if (start) holds.push(Math.min(10000, performance.now() - start));
      pressed.delete(e.code);
    };
    const move = (e: MouseEvent) => {
      const t = performance.now();
      if (pointer && t - pointer.t < 50) return;
      let speed = 0,
        angle = 0;
      if (pointer) {
        const dt = (t - pointer.t) / 1000;
        speed = Math.hypot(e.clientX - pointer.x, e.clientY - pointer.y) / dt;
        angle = Math.atan2(e.clientY - pointer.y, e.clientX - pointer.x);
        speeds.push(Math.min(100000, speed));
        accelerations.push(
          Math.min(1000000, Math.abs(speed - pointer.speed) / dt),
        );
        curves.push(
          Math.abs(
            Math.atan2(
              Math.sin(angle - pointer.angle),
              Math.cos(angle - pointer.angle),
            ),
          ),
        );
      }
      pointer = { x: e.clientX, y: e.clientY, t, speed, angle };
      moves++;
    };
    const click = () => {
      const t = performance.now();
      if (lastClick) clicks.push(Math.min(60000, t - lastClick));
      lastClick = t;
    };
    window.addEventListener("keydown", down);
    window.addEventListener("keyup", up);
    window.addEventListener("mousemove", move);
    window.addEventListener("click", click);
    const timer = window.setInterval(() => {
      const duration = (performance.now() - started) / 1000;
      callback.current({
        keyHoldMs: mean(holds),
        keyIntervalMs: mean(intervals),
        typingRate: keys / duration,
        correctionRatio: keys ? corrections / keys : 0,
        mouseSpeed: mean(speeds),
        mouseAcceleration: mean(accelerations),
        mouseCurvature: mean(curves),
        clickIntervalMs: mean(clicks),
        keyCount: keys,
        mouseCount: moves,
        durationSeconds: Math.min(120, duration),
      });
      holds = [];
      intervals = [];
      speeds = [];
      accelerations = [];
      curves = [];
      clicks = [];
      keys = 0;
      corrections = 0;
      moves = 0;
      started = performance.now();
      pressed.clear();
      lastKey = 0;
      lastClick = 0;
      pointer = null;
    }, seconds * 1000);
    return () => {
      clearInterval(timer);
      window.removeEventListener("keydown", down);
      window.removeEventListener("keyup", up);
      window.removeEventListener("mousemove", move);
      window.removeEventListener("click", click);
      pressed.clear();
    };
  }, [active, seconds]);
}
