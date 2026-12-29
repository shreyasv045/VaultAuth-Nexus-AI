import { directionCue } from "../services/preview";
import { useEffect, useState } from "react";
import { Clock3 } from "lucide-react";
import type { Challenge } from "../services/api";
export function ChallengeCard({ challenge }: { challenge: Challenge }) {
  const [remaining, setRemaining] = useState(0);
  useEffect(() => {
    const update = () =>
      setRemaining(
        Math.max(
          0,
          Math.ceil((Date.parse(challenge.expiresAt) - Date.now()) / 1000),
        ),
      );
    update();
    const timer = setInterval(update, 1000);
    return () => clearInterval(timer);
  }, [challenge]);
  return (
    <div className="challenge">
      <div className="capture-label">
        <span>SERVER-ISSUED CHALLENGE</span>
        <span>
          <Clock3 size={14} />{" "}
          {remaining
            ? `${remaining}s remaining`
            : "Expired — request a new challenge"}
        </span>
      </div>
      <h2>
        {challenge.phrase ||
          `Gesture → hold → ${directionCue(challenge.direction)}`}
      </h2>
      <p>
        {challenge.phrase
          ? "Speak each digit separately. This phrase can be used only once."
          : "Perform your gesture for 3 seconds, hold for 2 seconds, then move in the arrow’s direction in the mirror preview."}
      </p>
    </div>
  );
}
