// CSS mirrors only the preview. Captured pixels and landmarks stay unchanged.
export function previewDirection(direction?: string) {
  return direction === "LEFT"
    ? "RIGHT"
    : direction === "RIGHT"
      ? "LEFT"
      : direction;
}
export function directionCue(direction?: string) {
  const shown = previewDirection(direction);
  return `${({ LEFT: "←", RIGHT: "→", UP: "↑", DOWN: "↓" } as Record<string, string>)[shown || ""] || ""} ${shown || ""}`.trim();
}
