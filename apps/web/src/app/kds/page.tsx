"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChefHat, Clock, LogOut, RefreshCw, Volume2, VolumeX, Wifi } from "lucide-react";
import { PortalGuard } from "@/components/portal-guard";
import { Alert, Badge, Button, EmptyState } from "@/components/ui";
import { apiFetch, ensureFreshAccessToken, getWsUrl } from "@/lib/api";
import { useAuthStore } from "@/stores/auth";

interface KDSTicket {
  ticket_id: string;
  order_id: string;
  order_number: string;
  round_number: number;
  customer_summary: string | null;
  waiter_name: string | null;
  branch_id: string;
  table_number: string;
  status: "PENDING" | "ACCEPTED" | "PREPARING" | "READY";
  notes: string | null;
  created_at: string;
  items: {
    id: string;
    item_name: string;
    variant_name: string | null;
    modifiers?: { name: string; price?: number }[] | null;
    quantity: number;
    special_instructions: string | null;
  }[];
}

function elapsedMinutesCount(iso: string): number {
  return Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 60000));
}

function elapsedMinutes(iso: string): string {
  const diffSec = Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 1000));
  const m = Math.floor(diffSec / 60);
  const s = diffSec % 60;
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

function TicketClock({ createdAt, status }: { createdAt: string; status: KDSTicket["status"] }) {
  const [, setTick] = useState(0);

  useEffect(() => {
    const timer = setInterval(() => setTick((t) => t + 1), 1000);
    return () => clearInterval(timer);
  }, []);

  const mins = elapsedMinutesCount(createdAt);
  const tone =
    status === "READY"
      ? "success"
      : mins >= 15
        ? "error"
        : mins >= 10 || status === "PREPARING"
          ? "warning"
          : "info";

  return (
    <Badge tone={tone}>
      <Clock className="mr-1 h-3 w-3" /> {elapsedMinutes(createdAt)}
    </Badge>
  );
}

export default function KDSPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { user, accessToken, clearSession } = useAuthStore();
  const [wsConnected, setWsConnected] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [soundEnabled, setSoundEnabled] = useState(true);
  const prevCountRef = useRef<number | null>(null);
  const primaryBranchId = user?.branch_ids?.[0] ?? null;

  const ticketsQuery = useQuery({
    queryKey: ["kds-tickets"],
    queryFn: () => apiFetch<KDSTicket[]>("/kds/tickets"),
    enabled: Boolean(user),
    staleTime: 5_000,
    refetchOnWindowFocus: false,
    refetchInterval: 20_000,
  });

  useEffect(() => {
    const count = ticketsQuery.data?.length;
    if (typeof count !== "number") return;
    if (prevCountRef.current !== null && count > prevCountRef.current && soundEnabled) {
      try {
        const AudioCtx =
          window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
        if (AudioCtx) {
          const ctx = new AudioCtx();
          const osc = ctx.createOscillator();
          const gain = ctx.createGain();
          osc.type = "sine";
          osc.frequency.setValueAtTime(784, ctx.currentTime);
          osc.frequency.exponentialRampToValueAtTime(1046.5, ctx.currentTime + 0.14);
          gain.gain.setValueAtTime(0.08, ctx.currentTime);
          gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.32);
          osc.connect(gain);
          gain.connect(ctx.destination);
          osc.start();
          osc.stop(ctx.currentTime + 0.34);
        }
      } catch {
        // ignore autoplay restrictions
      }
    }
    prevCountRef.current = count;
  }, [ticketsQuery.data?.length, soundEnabled]);

  useEffect(() => {
    if (!accessToken || !primaryBranchId) return;
    const wsBase = getWsUrl();
    let ws: WebSocket | null = null;
    let invalidateTimer: ReturnType<typeof setTimeout> | null = null;
    let reconnectTimer: ReturnType<typeof setTimeout> | null = null;
    let retryMs = 1000;
    let closedByCleanup = false;

    const connect = async () => {
      if (closedByCleanup) return;
      const freshToken = (await ensureFreshAccessToken()) || accessToken;
      if (closedByCleanup || !freshToken) return;
      ws = new WebSocket(`${wsBase}/branches/${primaryBranchId}?token=${encodeURIComponent(freshToken)}`);
      ws.onopen = () => {
        retryMs = 1000;
        setWsConnected(true);
      };
      ws.onmessage = () => {
        if (invalidateTimer) clearTimeout(invalidateTimer);
        invalidateTimer = setTimeout(() => {
          queryClient.invalidateQueries({ queryKey: ["kds-tickets"] });
        }, 250);
      };
      ws.onclose = () => {
        setWsConnected(false);
        if (closedByCleanup) return;
        reconnectTimer = setTimeout(() => {
          retryMs = Math.min(retryMs * 2, 10_000);
          connect();
        }, retryMs);
      };
    };

    connect();
    return () => {
      closedByCleanup = true;
      if (invalidateTimer) clearTimeout(invalidateTimer);
      if (reconnectTimer) clearTimeout(reconnectTimer);
      ws?.close();
    };
  }, [accessToken, primaryBranchId, queryClient]);

  const transition = useMutation({
    mutationFn: ({ orderId, toStatus }: { orderId: string; toStatus: string }) =>
      apiFetch(`/kds/tickets/${orderId}/transition`, {
        method: "POST",
        body: JSON.stringify({ to_status: toStatus }),
      }),
    onMutate: async ({ orderId, toStatus }) => {
      setActionError(null);
      await queryClient.cancelQueries({ queryKey: ["kds-tickets"] });
      const prev = queryClient.getQueryData<KDSTicket[]>(["kds-tickets"]);
      if (prev) {
        queryClient.setQueryData<KDSTicket[]>(
          ["kds-tickets"],
          toStatus === "READY"
            ? prev.filter((t) => t.order_id !== orderId)
            : prev.map((t) => (t.order_id === orderId ? { ...t, status: toStatus as KDSTicket["status"] } : t))
        );
      }
      return { prev };
    },
    onError: (err, _vars, ctx) => {
      if (ctx?.prev) queryClient.setQueryData(["kds-tickets"], ctx.prev);
      setActionError(err instanceof Error ? err.message : "Failed to update ticket status");
    },
  });

  const allDayPrep = useMemo(() => {
    const counts: Record<string, number> = {};
    for (const t of ticketsQuery.data ?? []) {
      if (t.status !== "READY") {
        for (const it of t.items) {
          counts[it.item_name] = (counts[it.item_name] || 0) + it.quantity;
        }
      }
    }
    return Object.entries(counts);
  }, [ticketsQuery.data]);

  const handleLogout = async () => {
    await apiFetch("/auth/logout", { method: "POST" }).catch(() => undefined);
    clearSession();
    router.push("/kds/login");
  };

  const nextAction: Record<string, { label: string; toStatus: string; variant: "primary" | "secondary" | "olive" }> = {
    PENDING: { label: "Accept Order", toStatus: "ACCEPTED", variant: "secondary" },
    ACCEPTED: { label: "Start Preparation", toStatus: "PREPARING", variant: "primary" },
    PREPARING: { label: "Mark Ready", toStatus: "READY", variant: "olive" },
  };

  return (
    <PortalGuard allowedRoles={["KITCHEN"]} portalName="Kitchen Display System" loginPath="/kds/login" dark>
    <div className="min-h-screen bg-[#171614] text-zinc-100">
      <header className="border-b border-white/10 bg-[#121514] px-6 py-4">
        <div className="mx-auto flex max-w-7xl items-center justify-between">
          <div className="flex items-center gap-3">
            <ChefHat className="h-6 w-6 text-[#C84B31]" />
            <div>
              <h1 className="text-lg font-bold">Kitchen Display System</h1>
              <p className="text-xs text-[#94A3B8]">{user?.full_name} • {ticketsQuery.data?.length ?? 0} active tickets</p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <Badge tone={wsConnected ? "success" : "warning"}>
              <Wifi className="mr-1 h-3 w-3" /> {wsConnected ? "Live Sync" : "Polling Sync"}
            </Badge>
            <Button variant="outline" size="sm" onClick={() => setSoundEnabled((v) => !v)}>
              {soundEnabled ? <Volume2 className="h-4 w-4" /> : <VolumeX className="h-4 w-4" />}
              {soundEnabled ? "Sound On" : "Muted"}
            </Button>
            <Button variant="outline" size="sm" onClick={() => ticketsQuery.refetch()}>
              <RefreshCw className="h-4 w-4" /> Sync
            </Button>
            <Button variant="outline" size="sm" onClick={handleLogout}>
              <LogOut className="h-4 w-4" /> Sign Out
            </Button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl p-6">
        {actionError && (
          <div className="mb-4">
            <Alert type="error" message={actionError} />
          </div>
        )}
        {ticketsQuery.isError && (
          <Alert type="error" message="Failed to load kitchen tickets" onRetry={() => ticketsQuery.refetch()} />
        )}

        {!ticketsQuery.data?.length ? (
          <div className="mt-10 rounded-lg border border-dashed border-[#1E293B] p-12 text-center">
            <EmptyState title="Kitchen queue is clear" description="New customer QR orders will appear here automatically." />
          </div>
        ) : (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center gap-2 rounded-lg border border-[#2E332F] bg-[#171614] px-4 py-3 text-xs">
              <span className="font-semibold uppercase tracking-wider text-[#94A3B8]">All-Day Prep Counter:</span>
              {allDayPrep.map(([name, qty]) => (
                <span key={name} className="rounded-full border border-[#1E293B] bg-[#2A2E2B] px-2.5 py-1 font-semibold text-[#F7F4EE]">
                  {name} × {qty}
                </span>
              ))}
            </div>
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {ticketsQuery.data.map((t) => {
              const action = nextAction[t.status];
              return (
                <div
                  key={t.ticket_id}
                  className={`rounded-xl border border-[#E4DFD5] border-t-4 bg-white p-4 text-[#171614] transition-all duration-200 hover:-translate-y-0.5 hover:shadow-lg animate-fade-up ${
                    elapsedMinutesCount(t.created_at) >= 15 && t.status !== "READY"
                      ? "border-t-[#DC2626] ring-2 ring-[#DC2626]/30"
                      : t.status === "READY"
                        ? "border-t-[#059669]"
                        : "border-t-[#C84B31]"
                  }`}
                >
                  <div className="mb-2 flex items-center justify-between">
                    <strong className="text-xl">Table {t.table_number}</strong>
                    <TicketClock createdAt={t.created_at} status={t.status} />
                  </div>
                  <div className="mb-1 flex items-center justify-between font-mono text-xs text-[#615D56]">
                    <span>Round {String(t.round_number || 1).padStart(2, "0")} • {t.order_number}</span>
                    <span>{t.status}</span>
                  </div>
                  {(t.customer_summary || t.waiter_name) && (
                    <div className="mb-2 text-xs text-[#059669] font-medium">
                      {t.customer_summary ? `Guests: ${t.customer_summary}` : ""}
                      {t.customer_summary && t.waiter_name ? " • " : ""}
                      {t.waiter_name ? `Waiter: ${t.waiter_name}` : ""}
                    </div>
                  )}
                  <ul className="mb-3 space-y-1.5 border-y border-[#E4DFD5] py-3 text-base font-semibold">
                    {t.items.map((it) => (
                      <li key={it.id}>
                        {it.quantity}x {it.item_name}
                        {it.variant_name ? ` (${it.variant_name})` : ""}
                        {it.modifiers && it.modifiers.length > 0 && (
                          <div className="mt-0.5 text-xs font-medium text-[#059669]">
                            + {it.modifiers.map((m) => m.name).join(", ")}
                          </div>
                        )}
                        {it.special_instructions && (
                          <div className="mt-0.5 rounded bg-[#FFF5EF] px-2 py-1 text-xs font-normal text-[#C2410C]">
                            Note: {it.special_instructions}
                          </div>
                        )}
                      </li>
                    ))}
                  </ul>
                  {t.notes && (
                    <div className="mb-3 rounded bg-[#FFF5EF] px-2.5 py-1.5 text-xs text-[#C2410C]">
                      Order Note: {t.notes}
                    </div>
                  )}
                  {action ? (
                    <Button
                      variant={action.variant}
                      size="lg"
                      className="w-full"
                      loading={transition.isPending && transition.variables?.orderId === t.order_id}
                      onClick={() => transition.mutate({ orderId: t.order_id, toStatus: action.toStatus })}
                    >
                      {action.label}
                    </Button>
                  ) : (
                    <Badge tone="success">Ready for Waiter Pickup</Badge>
                  )}
                </div>
              );
            })}
            </div>
          </div>
        )}
      </main>
    </div>
    </PortalGuard>
  );
}
