import { useEffect, useState } from "react";
import { api } from "../services/api";

export function useReadiness() {
  const [status, setStatus] = useState("CHECKING");
  useEffect(() => {
    let active = true;
    const refresh = async () => {
      try {
        const health = await api("/health");
        if (active) setStatus(health.status);
      } catch {
        if (active) setStatus("OFFLINE");
      }
    };
    void refresh();
    const timer = setInterval(() => void refresh(), 15000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, []);
  return status;
}
