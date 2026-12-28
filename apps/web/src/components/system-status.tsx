"use client";

import { useCallback, useEffect, useState } from "react";
import { Activity, Database, RefreshCw, Server, ShieldAlert, CheckCircle2, XCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  apiRequest,
  type HealthStatusResponse,
  type ReadinessResponse,
} from "@/lib/api-client";
import { publicEnv } from "@/lib/env";

interface ServiceCheckState {
  loading: boolean;
  apiStatus: "checking" | "online" | "offline";
  database: "checking" | "connected" | "unreachable";
  redis: "checking" | "connected" | "unreachable";
  environment: string | null;
  version: string | null;
  errorMessage: string | null;
  lastChecked: string | null;
}

const initialState: ServiceCheckState = {
  loading: true,
  apiStatus: "checking",
  database: "checking",
  redis: "checking",
  environment: null,
  version: null,
  errorMessage: null,
  lastChecked: null,
};

export function SystemStatus() {
  const [state, setState] = useState<ServiceCheckState>(initialState);

  const runHealthChecks = useCallback(async () => {
    setState((prev) => ({ ...prev, loading: true, errorMessage: null }));

    try {
      const liveness = await apiRequest<HealthStatusResponse>("/health");

      let dbState: ServiceCheckState["database"] = "unreachable";
      let redisState: ServiceCheckState["redis"] = "unreachable";

      try {
        const readyUrl = `${publicEnv.NEXT_PUBLIC_API_URL}/health/ready`;
        const readyRes = await fetch(readyUrl, { credentials: "include", cache: "no-store" });
        const readiness = (await readyRes.json()) as ReadinessResponse;
        dbState = readiness.checks?.database === "connected" ? "connected" : "unreachable";
        redisState = readiness.checks?.redis === "connected" ? "connected" : "unreachable";
      } catch {
        dbState = "unreachable";
        redisState = "unreachable";
      }

      setState({
        loading: false,
        apiStatus: liveness.status === "ok" ? "online" : "offline",
        database: dbState,
        redis: redisState,
        environment: liveness.environment,
        version: liveness.version,
        errorMessage: null,
        lastChecked: new Date().toLocaleTimeString(),
      });
    } catch (err) {
      setState({
        loading: false,
        apiStatus: "offline",
        database: "unreachable",
        redis: "unreachable",
        environment: null,
        version: null,
        errorMessage:
          err instanceof Error
            ? err.message
            : "Could not verify backend status. Ensure the FastAPI server is running.",
        lastChecked: new Date().toLocaleTimeString(),
      });
    }
  }, []);

  useEffect(() => {
    void runHealthChecks();
  }, [runHealthChecks]);

  return (
    <section
      aria-labelledby="system-status-heading"
      className="rounded-lg border border-brand-border bg-white p-6"
    >
      <div className="flex flex-col gap-4 border-b border-brand-border pb-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 id="system-status-heading" className="text-base font-semibold text-brand-navy">
            Live Foundation Status
          </h2>
          <p className="mt-1 text-sm text-brand-muted">
            Direct status checks against the FastAPI health endpoints.
          </p>
        </div>
        <Button
          variant="outline"
          size="sm"
          onClick={() => void runHealthChecks()}
          disabled={state.loading}
          aria-label="Refresh system status checks"
          className="h-10 shrink-0"
        >
          <RefreshCw
            className={`h-4 w-4 ${state.loading ? "animate-spin" : ""}`}
            aria-hidden="true"
          />
          {state.loading ? "Checking..." : "Refresh Checks"}
        </Button>
      </div>

      {state.errorMessage ? (
        <div
          role="alert"
          className="mt-4 flex items-start gap-2.5 rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800"
        >
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-brand-error" aria-hidden="true" />
          <span>{state.errorMessage}</span>
        </div>
      ) : null}

      <div className="mt-5 grid gap-4 sm:grid-cols-3">
        <StatusTile
          icon={<Activity className="h-4 w-4 text-brand-blue" aria-hidden="true" />}
          label="API Server"
          statusText={
            state.apiStatus === "checking"
              ? "Checking"
              : state.apiStatus === "online"
                ? "Online"
                : "Offline"
          }
          healthy={state.apiStatus === "online"}
          checking={state.apiStatus === "checking"}
        />
        <StatusTile
          icon={<Database className="h-4 w-4 text-brand-teal" aria-hidden="true" />}
          label="PostgreSQL"
          statusText={
            state.database === "checking"
              ? "Checking"
              : state.database === "connected"
                ? "Connected"
                : "Unreachable"
          }
          healthy={state.database === "connected"}
          checking={state.database === "checking"}
        />
        <StatusTile
          icon={<Server className="h-4 w-4 text-brand-gold" aria-hidden="true" />}
          label="Redis"
          statusText={
            state.redis === "checking"
              ? "Checking"
              : state.redis === "connected"
                ? "Connected"
                : "Unreachable"
          }
          healthy={state.redis === "connected"}
          checking={state.redis === "checking"}
        />
      </div>

      <div className="mt-4 flex flex-wrap items-center justify-between gap-2 text-xs text-brand-muted">
        <span>
          {state.environment && state.version
            ? `Environment: ${state.environment} | API v${state.version}`
            : "Environment: awaiting API response"}
        </span>
        <span>
          {state.lastChecked ? `Last checked at ${state.lastChecked}` : "Not yet checked"}
        </span>
      </div>
    </section>
  );
}

function StatusTile({
  icon,
  label,
  statusText,
  healthy,
  checking,
}: {
  icon: React.ReactNode;
  label: string;
  statusText: string;
  healthy: boolean;
  checking: boolean;
}) {
  return (
    <div className="rounded-md border border-brand-border bg-brand-surface p-4">
      <div className="flex items-center justify-between gap-2">
        <span className="inline-flex items-center gap-2 text-sm font-medium text-brand-navy">
          {icon}
          {label}
        </span>
        {checking ? (
          <span className="text-xs font-medium text-brand-muted">...</span>
        ) : healthy ? (
          <CheckCircle2 className="h-4 w-4 text-brand-success" aria-label="Healthy" />
        ) : (
          <XCircle className="h-4 w-4 text-brand-error" aria-label="Unavailable" />
        )}
      </div>
      <p
        className={`mt-2 text-sm font-semibold ${
          checking
            ? "text-brand-muted"
            : healthy
              ? "text-brand-success"
              : "text-brand-error"
        }`}
      >
        {statusText}
      </p>
    </div>
  );
}
