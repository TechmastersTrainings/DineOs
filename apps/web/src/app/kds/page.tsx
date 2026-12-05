"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChefHat, Clock, LogOut, RefreshCw, Wifi } from "lucide-react";
import { PortalGuard } from "@/components/portal-guard";
import { Alert, Badge, Button, EmptyState } from "@/components/ui";
import { apiFetch } from "@/lib/api";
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

export default function KDSPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { user, accessToken, clearSession } = useAuthStore();
  const [wsConnected, setWsConnected] = useState(false);
  const [, setTick] = useState(0);

  const ticketsQuery = useQuery({
    queryKey: ["kds-tickets"],
    queryFn: () => apiFetch<KDSTicket[]>("/kds/tickets"),
    enabled: Boolean(user),
    refetchInterval: 20_000,
  });

  useEffect(() => {
    const timer = setInterval(() => setTick((t) => t + 1), 1000);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    if (!accessToken || !user?.branch_ids?.[0]) return;
    const wsBase = process.env.NEXT_PUBLIC_WS_URL || "ws://127.0.0.1:8000/ws";
    const ws = new WebSocket(`${wsBase}/branches/${user.branch_ids[0]}?token=${encodeURIComponent(accessToken)}`);
    let timer: ReturnType<typeof setTimeout> | null = null;
    ws.onopen = () => setWsConnected(true);
    ws.onclose = () => setWsConnected(false);
    ws.onmessage = () => {
      if (timer) clearTimeout(timer);
      timer = setTimeout(() => {
        queryClient.invalidateQueries({ queryKey: ["kds-tickets"] });
      }, 250);
    };
    return () => {
      if (timer) clearTimeout(timer);
      ws.close();
    };
  }, [accessToken, user?.branch_ids, queryClient]);

  const transition = useMutation({
    mutationFn: ({ orderId, toStatus }: { orderId: string; toStatus: string }) =>
      apiFetch(`/kds/tickets/${orderId}/transition`, {
        method: "POST",
        body: JSON.stringify({ to_status: toStatus }),
      }),
    onMutate: async ({ orderId, toStatus }) => {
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
    onError: (_err, _vars, ctx) => {
      if (ctx?.prev) queryClient.setQueryData(["kds-tickets"], ctx.prev);
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["kds-tickets"] }),
  });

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
              {Object.entries(
                ticketsQuery.data.reduce<Record<string, number>>((acc, t) => {
                  if (t.status !== "READY") {
                    for (const it of t.items) {
                      acc[it.item_name] = (acc[it.item_name] || 0) + it.quantity;
                    }
                  }
                  return acc;
                }, {}),
              ).map(([name, qty]) => (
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
                    <Badge
                      tone={
                        t.status === "READY"
                          ? "success"
                          : elapsedMinutesCount(t.created_at) >= 15
                            ? "error"
                            : elapsedMinutesCount(t.created_at) >= 10 || t.status === "PREPARING"
                              ? "warning"
                              : "info"
                      }
                    >
                      <Clock className="mr-1 h-3 w-3" /> {elapsedMinutes(t.created_at)}
                    </Badge>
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
                      loading={transition.isPending}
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
