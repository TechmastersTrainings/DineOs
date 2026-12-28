"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Flame,
  Radio,
  RefreshCw,
  ShieldAlert,
  Volume2,
  VolumeX,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { CardModal, SquareActionCard } from "@/components/ui/square-card";
import {
  apiRequest,
  type BranchRecord,
  type KdsOrderRecord,
  type KdsPerformanceRecord,
} from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { playKitchenOrderChime } from "@/lib/chime";
import { publicEnv } from "@/lib/env";

const STATIONS = ["ALL", "HOT", "COLD", "GRILL", "BAR", "DESSERT", "PACKING"] as const;

export function KdsPanel() {
  const { accessToken, user } = useAuth();
  const restaurantId = user?.restaurant_id ?? null;

  const [branches, setBranches] = useState<BranchRecord[]>([]);
  const [branchId, setBranchId] = useState("");
  const [stationFilter, setStationFilter] = useState<string>("ALL");
  const [queue, setQueue] = useState<KdsOrderRecord[]>([]);
  const [perf, setPerf] = useState<KdsPerformanceRecord | null>(null);
  const [wsConnected, setWsConnected] = useState(false);
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [selectedTicket, setSelectedTicket] = useState<KdsOrderRecord | null>(null);
  const [soundEnabled, setSoundEnabled] = useState(true);
  const [nowTick, setNowTick] = useState(() => Date.now());
  const prevOrderCountRef = useRef<number>(0);
  const prevDelayedCountRef = useRef<number>(0);
  const reconnectTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    const id = setInterval(() => setNowTick(Date.now()), 15000);
    return () => clearInterval(id);
  }, []);

  const loadBranches = useCallback(async () => {
    if (!accessToken || !restaurantId) return;
    setLoading(true);
    try {
      const rows = await apiRequest<BranchRecord[]>(`/restaurants/${restaurantId}/branches`, {
        accessToken,
      });
      setBranches(rows);
      setBranchId((prev) => prev || rows[0]?.id || "");
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to load branches.",
      });
    } finally {
      setLoading(false);
    }
  }, [accessToken, restaurantId]);

  const loadKds = useCallback(async () => {
    if (!accessToken || !restaurantId || !branchId) return;
    const qs = stationFilter !== "ALL" ? `?station=${stationFilter}` : "";
    try {
      const [queueRows, perfData] = await Promise.all([
        apiRequest<KdsOrderRecord[]>(
          `/restaurants/${restaurantId}/branches/${branchId}/kds/queue${qs}`,
          { accessToken },
        ),
        apiRequest<KdsPerformanceRecord>(
          `/restaurants/${restaurantId}/branches/${branchId}/kds/performance`,
          { accessToken },
        ),
      ]);
      // Kitchen displays orders once reviewed and sent by the waiter (or already preparing)
      const kitchenTickets = queueRows.filter(
        (q) => !(q.source === "QR" && q.status === "PENDING"),
      );
      if (soundEnabled && prevOrderCountRef.current > 0 && kitchenTickets.length > prevOrderCountRef.current) {
        playKitchenOrderChime();
      }
      prevOrderCountRef.current = kitchenTickets.length;
      setQueue(kitchenTickets);
      setPerf(perfData);
      if (perfData.delayed_order_count > prevDelayedCountRef.current) {
        if (soundEnabled) playKitchenOrderChime();
        void apiRequest(`/restaurants/${restaurantId}/branches/${branchId}/kds/check-sla`, {
          method: "POST",
          accessToken,
        }).catch(() => undefined);
      }
      prevDelayedCountRef.current = perfData.delayed_order_count;
      setSelectedTicket((prev) =>
        prev ? kitchenTickets.find((q) => q.id === prev.id) ?? null : null,
      );
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to load kitchen queue.",
      });
    }
  }, [accessToken, restaurantId, branchId, stationFilter, soundEnabled]);

  useEffect(() => {
    void loadBranches();
  }, [loadBranches]);

  useEffect(() => {
    void loadKds();
  }, [loadKds]);

  useEffect(() => {
    if (!accessToken || !restaurantId || !branchId) return;
    let active = true;
    let attempt = 0;
    let socket: WebSocket | null = null;

    const connect = () => {
      if (!active) return;
      const wsBase = publicEnv.NEXT_PUBLIC_API_URL.replace(/^http/, "ws");
      const url = `${wsBase}/ws/restaurants/${restaurantId}/branches/${branchId}?token=${encodeURIComponent(accessToken)}`;
      socket = new WebSocket(url);

      socket.onopen = () => {
        if (!active) return;
        attempt = 0;
        setWsConnected(true);
      };
      socket.onmessage = () => {
        void loadKds();
      };
      socket.onclose = () => {
        if (!active) return;
        setWsConnected(false);
        attempt += 1;
        reconnectTimer.current = setTimeout(connect, Math.min(1000 * 2 ** attempt, 15000));
      };
    };

    connect();
    return () => {
      active = false;
      setWsConnected(false);
      if (reconnectTimer.current) clearTimeout(reconnectTimer.current);
      socket?.close();
    };
  }, [accessToken, restaurantId, branchId, loadKds]);

  const handleEscalateSla = async () => {
    if (!accessToken || !restaurantId || !branchId) return;
    setNotice(null);
    try {
      const res = await apiRequest<{ delayed_count: number; alerts_sent: number }>(
        `/restaurants/${restaurantId}/branches/${branchId}/kds/check-sla`,
        { method: "POST", accessToken },
      );
      setNotice({
        type: "success",
        text:
          res.delayed_count === 0
            ? "All kitchen orders are on time."
            : `Escalated ${res.delayed_count} delayed ticket(s) (${res.alerts_sent} new alert(s) sent).`,
      });
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to escalate delayed tickets.",
      });
    }
  };

  const handleAcceptOrder = async (orderId: string) => {
    if (!accessToken || !restaurantId || !branchId) return;
    setNotice(null);
    try {
      await apiRequest(
        `/restaurants/${restaurantId}/branches/${branchId}/kds/orders/${orderId}/accept`,
        { method: "POST", accessToken },
      );
      setNotice({ type: "success", text: "Order accepted and cooking timer started." });
      await loadKds();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to accept order.",
      });
    }
  };

  const handleMarkAllReady = async (order: KdsOrderRecord) => {
    if (!accessToken || !restaurantId || !branchId) return;
    const pendingItems = order.items.filter((i) => i.prep_status !== "READY");
    if (pendingItems.length === 0) return;
    setNotice(null);
    try {
      for (const item of pendingItems) {
        await apiRequest(
          `/restaurants/${restaurantId}/branches/${branchId}/kds/orders/${order.id}/items/${item.id}/status`,
          {
            method: "POST",
            accessToken,
            body: JSON.stringify({ prep_status: "READY" }),
          },
        );
      }
      setNotice({ type: "success", text: `${order.order_number} marked READY.` });
      await loadKds();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to mark all items ready.",
      });
    }
  };

  const handleItemStatus = async (
    orderId: string,
    itemId: string,
    prepStatus: "PREPARING" | "READY",
  ) => {
    if (!accessToken || !restaurantId || !branchId) return;
    setNotice(null);
    try {
      await apiRequest(
        `/restaurants/${restaurantId}/branches/${branchId}/kds/orders/${orderId}/items/${itemId}/status`,
        {
          method: "POST",
          accessToken,
          body: JSON.stringify({ prep_status: prepStatus }),
        },
      );
      await loadKds();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to update item status.",
      });
    }
  };

  const calcMinutes = (order: KdsOrderRecord) => {
    const start = new Date(order.prep_started_at ?? order.created_at).getTime();
    return Math.max(0, Math.floor((nowTick - start) / 60000));
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-3">
        {branches.length > 0 ? (
          <select
            value={branchId}
            onChange={(e) => setBranchId(e.target.value)}
            className="h-10 rounded-md border border-brand-border bg-white px-3 text-sm text-brand-navy"
          >
            {branches.map((b) => (
              <option key={b.id} value={b.id}>
                {b.name} ({b.code})
              </option>
            ))}
          </select>
        ) : null}
        <span
          className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-semibold ${wsConnected
            ? "border-green-200 bg-green-50 text-brand-success"
            : "border-amber-200 bg-amber-50 text-brand-warning"
            }`}
        >
          <Radio className="h-3.5 w-3.5" aria-hidden="true" />
          {wsConnected ? "KDS Live" : "Reconnecting..."}
        </span>
        <Button
          size="sm"
          variant="outline"
          onClick={() => {
            const next = !soundEnabled;
            setSoundEnabled(next);
            if (next) playKitchenOrderChime();
          }}
        >
          {soundEnabled ? (
            <Volume2 className="h-3.5 w-3.5 text-brand-blue" aria-hidden="true" />
          ) : (
            <VolumeX className="h-3.5 w-3.5 text-brand-muted" aria-hidden="true" />
          )}
          {soundEnabled ? "Sound On" : "Muted"}
        </Button>
      </div>

      <div className="flex flex-wrap gap-2">
        {STATIONS.map((st) => (
          <Button
            key={st}
            size="sm"
            variant={stationFilter === st ? "primary" : "outline"}
            onClick={() => setStationFilter(st)}
          >
            {st}
          </Button>
        ))}
      </div>

      {notice ? (
        <div
          role={notice.type === "error" ? "alert" : "status"}
          className={`flex items-start gap-2.5 rounded-md border px-4 py-3 text-sm ${notice.type === "error"
            ? "border-red-200 bg-red-50 text-red-800"
            : "border-green-200 bg-green-50 text-green-800"
            }`}
        >
          {notice.type === "error" ? (
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-brand-error" />
          ) : (
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-brand-success" />
          )}
          <span>{notice.text}</span>
        </div>
      ) : null}

      <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
        <SquareActionCard
          icon={Flame}
          title="Active Queue"
          subtitle={`${perf?.active_queue_count ?? queue.length} ticket(s)`}
          badge={loading ? "Loading" : queue.length === 0 ? "Clear" : "Busy"}
          onClick={() => void loadKds()}
        />
        <SquareActionCard
          icon={AlertTriangle}
          title="Delayed"
          subtitle={`${perf?.delayed_order_count ?? 0} order(s)`}
          badge={(perf?.delayed_order_count ?? 0) > 0 ? "Escalate" : "On time"}
          badgeClassName={
            (perf?.delayed_order_count ?? 0) > 0
              ? "border-red-200 bg-red-50 text-brand-error"
              : "border-green-200 bg-green-50 text-green-800"
          }
          onClick={() => void handleEscalateSla()}
        />
        <SquareActionCard
          icon={Clock}
          title="Avg Prep"
          subtitle={`${perf?.average_prep_minutes ?? 0} mins`}
          onClick={() => void loadKds()}
        />
        <SquareActionCard
          icon={RefreshCw}
          title="Refresh"
          subtitle="Reload queue"
          onClick={() => void loadKds()}
        />

        {queue.map((order) => {
          const mins = calcMinutes(order);
          const delayed = order.is_delayed || mins >= (perf?.delay_threshold_minutes ?? 15);
          const warning = !delayed && mins >= 8;
          return (
            <SquareActionCard
              key={order.id}
              icon={delayed ? AlertTriangle : warning ? Clock : Flame}
              title={order.order_number}
              subtitle={`${order.items.length} item(s) • ${mins}m`}
              badge={delayed ? "Delayed" : warning ? "Due Soon" : order.status}
              badgeClassName={
                delayed
                  ? "border-red-200 bg-red-50 text-brand-error"
                  : warning
                    ? "border-amber-200 bg-amber-50 text-amber-800"
                    : "border-orange-200 bg-orange-50 text-brand-blue"
              }
              onClick={() => setSelectedTicket(order)}
            />
          );
        })}
      </div>

      <CardModal
        open={Boolean(selectedTicket)}
        title={selectedTicket?.order_number ?? "Kitchen Ticket"}
        subtitle={
          selectedTicket
            ? `${selectedTicket.source} • ${selectedTicket.priority} • ${selectedTicket.status}`
            : undefined
        }
        onClose={() => setSelectedTicket(null)}
      >
        {selectedTicket ? (
          <div className="space-y-3">
            <ul className="space-y-2">
              {selectedTicket.items.map((item) => (
                <li
                  key={item.id}
                  className="rounded-md border border-brand-border bg-brand-surface p-3 text-sm"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium text-brand-navy">
                      {item.quantity}× {item.item_name}
                    </span>
                    <span className="text-[11px] font-semibold uppercase text-brand-blue">
                      {item.station}
                    </span>
                  </div>
                  {item.special_instructions ? (
                    <p className="mt-0.5 text-xs text-brand-muted">
                      Note: {item.special_instructions}
                    </p>
                  ) : null}
                  <div className="mt-2 flex items-center justify-between gap-2">
                    <span
                      className={`text-xs font-semibold ${item.prep_status === "READY"
                        ? "text-brand-success"
                        : item.prep_status === "PREPARING"
                          ? "text-brand-blue"
                          : "text-brand-muted"
                        }`}
                    >
                      {item.prep_status}
                    </span>
                    <div className="flex gap-1.5">
                      {item.prep_status === "PENDING" ? (
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() =>
                            void handleItemStatus(selectedTicket.id, item.id, "PREPARING")
                          }
                        >
                          Start
                        </Button>
                      ) : null}
                      {item.prep_status !== "READY" ? (
                        <Button
                          size="sm"
                          onClick={() =>
                            void handleItemStatus(selectedTicket.id, item.id, "READY")
                          }
                        >
                          Ready
                        </Button>
                      ) : null}
                    </div>
                  </div>
                </li>
              ))}
            </ul>

            {selectedTicket.status === "PENDING" ? (
              <Button
                className="w-full"
                size="sm"
                onClick={() => void handleAcceptOrder(selectedTicket.id)}
              >
                Accept &amp; Start Timer
              </Button>
            ) : null}
            {selectedTicket.items.some((i) => i.prep_status !== "READY") ? (
              <Button
                className="w-full"
                size="sm"
                variant="outline"
                onClick={() => void handleMarkAllReady(selectedTicket)}
              >
                Mark All Items Ready
              </Button>
            ) : null}
          </div>
        ) : null}
      </CardModal>
    </div>
  );
}
