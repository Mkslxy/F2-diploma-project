"use client";

import { useEffect, useState } from "react";
import { Clock } from "lucide-react";

interface HoldTimerBadgeProps {
  expiresAtIso: string;
  onExpire?: () => void;
}

export function HoldTimerBadge({ expiresAtIso, onExpire }: HoldTimerBadgeProps) {
  const [secondsLeft, setSecondsLeft] = useState<number>(() =>
    Math.max(0, Math.floor((new Date(expiresAtIso).getTime() - Date.now()) / 1000))
  );

  useEffect(() => {
    const update = () => {
      const diff = Math.max(0, Math.floor((new Date(expiresAtIso).getTime() - Date.now()) / 1000));
      setSecondsLeft(diff);
      if (diff === 0 && onExpire) {
        onExpire();
      }
    };
    update();
    const timer = setInterval(update, 1000);
    return () => clearInterval(timer);
  }, [expiresAtIso, onExpire]);

  const mins = String(Math.floor(secondsLeft / 60)).padStart(2, "0");
  const secs = String(secondsLeft % 60).padStart(2, "0");

  return (
    <span
      data-testid="hold-timer"
      className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold ${
        secondsLeft <= 60
          ? "bg-rose-100 text-rose-800"
          : "bg-amber-100 text-amber-800"
      }`}
    >
      <Clock className="h-3.5 w-3.5" />
      Резерв слота: {mins}:{secs}
    </span>
  );
}
