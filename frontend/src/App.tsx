import { useEffect, useState } from "react";

import { getHealth } from "./api/health";
import type { HealthResponse } from "./types/health";

type HealthState =
  | { status: "loading" }
  | { status: "ready"; data: HealthResponse }
  | { status: "error"; message: string };

export function App() {
  const [health, setHealth] = useState<HealthState>({ status: "loading" });

  useEffect(() => {
    let mounted = true;

    getHealth()
      .then((data) => {
        if (mounted) {
          setHealth({ status: "ready", data });
        }
      })
      .catch((error: unknown) => {
        if (mounted) {
          const message = error instanceof Error ? error.message : "Unable to read service health";
          setHealth({ status: "error", message });
        }
      });

    return () => {
      mounted = false;
    };
  }, []);

  return (
    <main className="app-shell">
      <section className="workspace-header">
        <p className="eyebrow">Generic API quality platform</p>
        <h1>Quality Test Platform</h1>
      </section>

      <section className="status-panel" aria-live="polite">
        <h2>Backend Health</h2>
        {health.status === "loading" && <p className="muted">Checking service...</p>}
        {health.status === "ready" && (
          <p className="status-ok">
            {health.data.service}: {health.data.status}
          </p>
        )}
        {health.status === "error" && <p className="status-error">{health.message}</p>}
      </section>
    </main>
  );
}
