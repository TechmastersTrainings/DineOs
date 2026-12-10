"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import {
  ArrowRightLeft,
  Banknote,
  Bell,
  CheckCircle2,
  ChefHat,
  Download,
  Lock,
  LogOut,
  MessageCircle,
  Minus,
  Plus,
  Printer,
  QrCode,
  RotateCcw,
  Send,
  Smartphone,
  Trash2,
  UserCheck,
  Users,
  Utensils,
  Volume2,
  VolumeX,
  X,
} from "lucide-react";
import { PortalGuard } from "@/components/portal-guard";
import { Alert, Badge, Button, Card, EmptyState } from "@/components/ui";
import { apiFetch, apiRawFetch, ensureFreshAccessToken, getWsUrl } from "@/lib/api";
import { useAuthStore } from "@/stores/auth";

interface TableCard {
  id: string;
  table_number: string;
  zone: string | null;
  status: string;
  assigned_waiter_id: string | null;
  assigned_waiter_name: string | null;
  previous_waiter_name: string | null;
  is_locked_by_other: boolean;
  session_id: string | null;
  session_status: string | null;
  guests: string[];
  pending_cart_items: number;
  pending_cart_total: number;
  order_count: number;
}

interface WaiterOverview {
  my_stats: {
    tables_served: number;
    orders_served: number;
    total_amount_made: number;
  };
  kpis: {
    total_tables: number;
    occupied_tables: number;
    available_tables: number;
    pending_carts: number;
    preparing_orders: number;
    ready_orders: number;
    bill_requests: number;
  };
  available_waiters: { id: string; full_name: string }[];
  tables: TableCard[];
  service_requests: {
    id: string;
    table_id: string;
    table_number: string;
    request_type: string;
    message: string | null;
    status: string;
    created_at: string;
  }[];
  ready_orders: {
    id?: string;
    order_id?: string;
    order_number: string;
    table_number: string;
    round_number?: number;
    items?: { item_name: string; quantity: number }[];
  }[];
}

interface TableDetail {
  restaurant_name: string;
  branch_name: string;
  table: {
    id: string;
    table_number: string;
    zone: string | null;
    status: string;
    assigned_waiter_id: string | null;
    assigned_waiter_name: string | null;
    previous_waiter_name: string | null;
    is_locked_by_other: boolean;
  };
  session: { id: string; status: string } | null;
  guests: { id: string; guest_name: string; whatsapp_number?: string | null; is_host: boolean }[];
  shared_cart: {
    id: string;
    round_number: number;
    status: string;
    subtotal_amount: number;
    tax_amount: number;
    total_amount: number;
    item_count: number;
    items: {
      id: string;
      item_name: string;
      variant_name: string | null;
      quantity: number;
      unit_price: number;
      line_total: number;
      added_by_name: string;
      special_instructions: string | null;
      modified_by_waiter: boolean;
    }[];
  } | null;
  orders: {
    id: string;
    order_number: string;
    round_number: number;
    status: string;
    total_amount: number;
    items: { id: string; item_name: string; quantity: number }[];
  }[];
}

export default function WaiterPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { user, accessToken, clearSession } = useAuthStore();
  const [selectedTableId, setSelectedTableId] = useState<string | null>(null);
  const [orderNotes, setOrderNotes] = useState("");
  const [confirmingSubmit, setConfirmingSubmit] = useState(false);
  const [paymentQrSvg, setPaymentQrSvg] = useState<string | null>(null);
  const [generatedBill, setGeneratedBill] = useState<{
    invoice_id: string;
    invoice_number: string;
    restaurant_name?: string;
    branch_name?: string | null;
    table_number: string;
    customer_name?: string | null;
    customer_whatsapp?: string | null;
    method: string;
    subtotal_amount: number;
    cgst_amount: number;
    sgst_amount: number;
    total_amount: number;
    line_items: { item_name: string; quantity: number; line_total: number }[];
  } | null>(null);
  const [notice, setNotice] = useState<{ type: "success" | "error"; message: string } | null>(null);
  const [lockedModal, setLockedModal] = useState<{ tableNumber: string; waiterName: string } | null>(null);
  const [sentKitchenModal, setSentKitchenModal] = useState<{
    tableNumber: string;
    orderNumber: string;
    roundNumber: number;
    items: { item_name: string; variant_name: string | null; quantity: number; added_by_name: string }[];
  } | null>(null);
  const [transferWaiterId, setTransferWaiterId] = useState<string>("");
  const [itemSearch, setItemSearch] = useState("");
  const [soundEnabled, setSoundEnabled] = useState(true);
  const prevAlertCountRef = useRef<number | null>(null);

  const playChime = () => {
    if (!soundEnabled || typeof window === "undefined") return;
    try {
      const AudioCtx =
        window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      if (!AudioCtx) return;
      const ctx = new AudioCtx();
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "sine";
      osc.frequency.setValueAtTime(880, ctx.currentTime);
      osc.frequency.exponentialRampToValueAtTime(1174.66, ctx.currentTime + 0.12);
      gain.gain.setValueAtTime(0.08, ctx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.35);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start();
      osc.stop(ctx.currentTime + 0.36);
    } catch {
      // ignore autoplay restrictions
    }
  };

  const selectedTableIdRef = useRef<string | null>(selectedTableId);
  selectedTableIdRef.current = selectedTableId;
  const primaryBranchId = user?.branch_ids?.[0] ?? null;

  const overviewQuery = useQuery({
    queryKey: ["waiter-overview"],
    queryFn: () => apiFetch<WaiterOverview>("/waiter/overview"),
    enabled: Boolean(user),
    staleTime: 5_000,
    refetchOnWindowFocus: false,
    placeholderData: (prev) => prev,
    refetchInterval: 20_000,
  });

  const detailQuery = useQuery({
    queryKey: ["waiter-table-detail", selectedTableId],
    queryFn: () => apiFetch<TableDetail>(`/waiter/tables/${selectedTableId}`),
    enabled: Boolean(user && selectedTableId),
    staleTime: 4_000,
    refetchOnWindowFocus: false,
    refetchInterval: 15_000,
  });

  const menuItemsQuery = useQuery({
    queryKey: ["waiter-menu-items"],
    queryFn: () => apiFetch<{ id: string; name: string; base_price: number; dietary_tag: string | null }[]>("/waiter/menu-items"),
    enabled: Boolean(user),
    staleTime: 60_000,
    refetchOnWindowFocus: false,
  });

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
      };
      ws.onmessage = () => {
        if (invalidateTimer) clearTimeout(invalidateTimer);
        invalidateTimer = setTimeout(() => {
          queryClient.invalidateQueries({ queryKey: ["waiter-overview"] });
          if (selectedTableIdRef.current) {
            queryClient.invalidateQueries({ queryKey: ["waiter-table-detail", selectedTableIdRef.current] });
          }
        }, 250);
      };
      ws.onclose = () => {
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

  const addCartItem = useMutation({
    mutationFn: ({ tableId, menuItemId }: { tableId: string; menuItemId: string }) =>
      apiFetch(`/waiter/tables/${tableId}/cart/items`, {
        method: "POST",
        body: JSON.stringify({ menu_item_id: menuItemId, quantity: 1 }),
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["waiter-table-detail", selectedTableId] });
      queryClient.invalidateQueries({ queryKey: ["waiter-overview"] });
    },
    onError: (err) => setNotice({ type: "error", message: err instanceof Error ? err.message : "Could not add item" }),
  });

  const modifyCartItem = useMutation({
    mutationFn: ({ tableId, itemId, quantity }: { tableId: string; itemId: string; quantity: number }) =>
      apiFetch(`/waiter/tables/${tableId}/cart/items/${itemId}`, {
        method: "PATCH",
        body: JSON.stringify({ quantity }),
      }),
    onMutate: async ({ itemId, quantity }) => {
      if (!selectedTableId) return;
      await queryClient.cancelQueries({ queryKey: ["waiter-table-detail", selectedTableId] });
      const prev = queryClient.getQueryData<TableDetail>(["waiter-table-detail", selectedTableId]);
      if (prev && prev.shared_cart) {
        const nextItems = prev.shared_cart.items
          .map((it) =>
            it.id === itemId
              ? { ...it, quantity, line_total: Number((it.unit_price * quantity).toFixed(2)) }
              : it
          )
          .filter((it) => it.quantity > 0);
        const subtotal = nextItems.reduce((sum, it) => sum + it.line_total, 0);
        const itemCount = nextItems.reduce((sum, it) => sum + it.quantity, 0);
        queryClient.setQueryData<TableDetail>(["waiter-table-detail", selectedTableId], {
          ...prev,
          shared_cart: {
            ...prev.shared_cart,
            items: nextItems,
            item_count: itemCount,
            subtotal_amount: Number(subtotal.toFixed(2)),
            total_amount: Number((subtotal * 1.05).toFixed(2)),
          },
        });
      }
      return { prev };
    },
    onError: (_err, _vars, ctx) => {
      if (ctx?.prev && selectedTableId) {
        queryClient.setQueryData(["waiter-table-detail", selectedTableId], ctx.prev);
      }
    },
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: ["waiter-table-detail", selectedTableId] });
      queryClient.invalidateQueries({ queryKey: ["waiter-overview"] });
    },
  });

  const submitOrder = useMutation({
    mutationFn: (tableId: string) =>
      apiFetch<{ order_number: string; round_number?: number }>(`/waiter/tables/${tableId}/submit-order`, {
        method: "POST",
        body: JSON.stringify({
          idempotency_key: `waiter_${tableId}_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
          notes: orderNotes.trim() || null,
        }),
      }),
    onSuccess: (res) => {
      const snapTable = detailQuery.data?.table.table_number ?? "Table";
      const snapRound = res.round_number ?? detailQuery.data?.shared_cart?.round_number ?? 1;
      const snapItems =
        detailQuery.data?.shared_cart?.items.map((it) => ({
          item_name: it.item_name,
          variant_name: it.variant_name,
          quantity: it.quantity,
          added_by_name: it.added_by_name,
        })) ?? [];
      setConfirmingSubmit(false);
      setOrderNotes("");
      setNotice({ type: "success", message: `Table ${snapTable} order ${res.order_number} sent to Kitchen!` });
      setSentKitchenModal({
        tableNumber: snapTable,
        orderNumber: res.order_number,
        roundNumber: snapRound,
        items: snapItems,
      });
      queryClient.invalidateQueries({ queryKey: ["waiter-overview"] });
      queryClient.invalidateQueries({ queryKey: ["waiter-table-detail", selectedTableId] });
    },
    onError: (err) => setNotice({ type: "error", message: err instanceof Error ? err.message : "Failed to submit" }),
  });

  const claimTable = useMutation({
    mutationFn: (tableId: string) =>
      apiFetch<{ assigned_waiter_name: string }>(`/waiter/tables/${tableId}/claim`, {
        method: "POST",
      }),
    onSuccess: (res) => {
      setNotice({ type: "success", message: `Table locked to ${res.assigned_waiter_name}.` });
      queryClient.invalidateQueries({ queryKey: ["waiter-overview"] });
      queryClient.invalidateQueries({ queryKey: ["waiter-table-detail", selectedTableId] });
    },
    onError: (err) => setNotice({ type: "error", message: err instanceof Error ? err.message : "Could not lock table" }),
  });

  const transferTable = useMutation({
    mutationFn: ({ tableId, targetWaiterId }: { tableId: string; targetWaiterId: string }) =>
      apiFetch<{ assigned_waiter_name: string }>(`/waiter/tables/${tableId}/transfer`, {
        method: "POST",
        body: JSON.stringify({ target_waiter_id: targetWaiterId }),
      }),
    onSuccess: (res) => {
      setTransferWaiterId("");
      setSelectedTableId(null);
      setNotice({ type: "success", message: `Table transferred to ${res.assigned_waiter_name}.` });
      queryClient.invalidateQueries({ queryKey: ["waiter-overview"] });
      queryClient.invalidateQueries({ queryKey: ["waiter-table-detail", selectedTableId] });
    },
    onError: (err) => setNotice({ type: "error", message: err instanceof Error ? err.message : "Could not transfer table" }),
  });

  const acknowledgeReq = useMutation({
    mutationFn: (id: string) => apiFetch(`/waiter/requests/${id}/acknowledge`, { method: "POST" }),
    onMutate: async (id) => {
      await queryClient.cancelQueries({ queryKey: ["waiter-overview"] });
      const prev = queryClient.getQueryData<WaiterOverview>(["waiter-overview"]);
      if (prev) {
        queryClient.setQueryData<WaiterOverview>(["waiter-overview"], {
          ...prev,
          service_requests: prev.service_requests.map((r) => (r.id === id ? { ...r, status: "ACKNOWLEDGED" } : r)),
        });
      }
      return { prev };
    },
    onError: (_err, _id, ctx) => {
      if (ctx?.prev) queryClient.setQueryData(["waiter-overview"], ctx.prev);
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["waiter-overview"] }),
  });

  const resolveReq = useMutation({
    mutationFn: (id: string) => apiFetch(`/waiter/requests/${id}/resolve`, { method: "POST" }),
    onMutate: async (id) => {
      await queryClient.cancelQueries({ queryKey: ["waiter-overview"] });
      const prev = queryClient.getQueryData<WaiterOverview>(["waiter-overview"]);
      if (prev) {
        queryClient.setQueryData<WaiterOverview>(["waiter-overview"], {
          ...prev,
          service_requests: prev.service_requests.filter((r) => r.id !== id),
        });
      }
      return { prev };
    },
    onError: (_err, _id, ctx) => {
      if (ctx?.prev) queryClient.setQueryData(["waiter-overview"], ctx.prev);
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["waiter-overview"] }),
  });

  const markServed = useMutation({
    mutationFn: (orderId: string) => apiFetch(`/waiter/orders/${orderId}/serve`, { method: "POST" }),
    onMutate: async (orderId) => {
      await queryClient.cancelQueries({ queryKey: ["waiter-overview"] });
      const prev = queryClient.getQueryData<WaiterOverview>(["waiter-overview"]);
      if (prev) {
        const nextReady = prev.ready_orders.filter((o) => (o.id || o.order_id || o.order_number) !== orderId);
        queryClient.setQueryData<WaiterOverview>(["waiter-overview"], {
          ...prev,
          kpis: {
            ...prev.kpis,
            ready_orders: nextReady.length,
          },
          ready_orders: nextReady,
        });
      }
      return { prev };
    },
    onSuccess: () => {
      setNotice({ type: "success", message: "Order marked Served." });
    },
    onError: (err, _id, ctx) => {
      if (ctx?.prev) queryClient.setQueryData(["waiter-overview"], ctx.prev);
      setNotice({ type: "error", message: err instanceof Error ? err.message : "Failed to mark order served" });
    },
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: ["waiter-overview"] });
      queryClient.invalidateQueries({ queryKey: ["waiter-table-detail"] });
    },
  });

  const collectPayment = useMutation({
    mutationFn: ({ tableId, method }: { tableId: string; method: "UPI_COUNTER" | "CASH" }) =>
      apiFetch<NonNullable<typeof generatedBill>>(`/waiter/tables/${tableId}/collect-payment`, {
        method: "POST",
        body: JSON.stringify({ method }),
      }),
    onSuccess: (bill) => {
      setGeneratedBill(bill);
      setPaymentQrSvg(null);
      setSelectedTableId(null);
      setNotice({ type: "success", message: `Payment received via ${bill.method}. Bill ${bill.invoice_number} generated.` });
      queryClient.invalidateQueries({ queryKey: ["waiter-overview"] });
    },
    onError: (err) => setNotice({ type: "error", message: err instanceof Error ? err.message : "Payment failed" }),
  });

  const resetTable = useMutation({
    mutationFn: (tableId: string) =>
      apiFetch<{ table_number: string }>(`/waiter/tables/${tableId}/reset`, { method: "POST" }),
    onSuccess: (res) => {
      setSelectedTableId(null);
      setPaymentQrSvg(null);
      setNotice({ type: "success", message: `Table ${res.table_number} freed and ready for the next customer.` });
      queryClient.invalidateQueries({ queryKey: ["waiter-overview"] });
    },
    onError: (err) => setNotice({ type: "error", message: err instanceof Error ? err.message : "Reset failed" }),
  });

  const loadPaymentQr = async (tableId: string) => {
    setPaymentQrSvg(null);
    const res = await apiRawFetch(`/waiter/tables/${tableId}/payment-qr-svg`);
    if (res.ok) setPaymentQrSvg(await res.text());
  };

  const data = overviewQuery.data;
  const detail = detailQuery.data;

  useEffect(() => {
    if (!data) return;
    const alertCount = data.kpis.pending_carts + data.kpis.ready_orders + data.service_requests.length;
    if (prevAlertCountRef.current !== null && alertCount > prevAlertCountRef.current) {
      playChime();
    }
    prevAlertCountRef.current = alertCount;
  }, [data]);

  const handleLogout = async () => {
    await apiFetch("/auth/logout", { method: "POST" }).catch(() => undefined);
    clearSession();
    router.push("/waiter/login");
  };

  return (
    <PortalGuard allowedRoles={["WAITER"]} portalName="Waiter Control Centre" loginPath="/waiter/login">
      <div className="min-h-screen bg-[#F4F5F7] text-zinc-900">
        <header className="sticky top-0 z-30 border-b border-white/10 bg-[#171614]/95 px-6 py-3.5 text-white backdrop-blur-xl">
          <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-[#C84B31] to-[#9E4E2E]">
                <Utensils className="h-4 w-4 text-white" />
              </span>
              <div>
                <div className="flex items-center gap-2">
                  <h1 className="text-base font-bold tracking-tight">Waiter Floor Command</h1>
                  <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-2 py-0.5 text-[10px] font-semibold text-emerald-300">
                    <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" /> Live
                  </span>
                </div>
                <p className="text-xs text-zinc-400">{user?.full_name} • Cart Approval &amp; Instant Billing</p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={() => setSoundEnabled((v) => !v)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-white/15 bg-white/5 px-3 py-1.5 text-xs font-semibold text-white hover:bg-white/10"
              >
                {soundEnabled ? <Volume2 className="h-4 w-4 text-emerald-400" /> : <VolumeX className="h-4 w-4 text-zinc-400" />}
                {soundEnabled ? "Sound On" : "Muted"}
              </button>
              <button
                onClick={handleLogout}
                className="inline-flex items-center gap-1.5 rounded-lg border border-white/15 bg-white/5 px-3 py-1.5 text-xs font-semibold text-white hover:bg-white/10"
              >
                <LogOut className="h-4 w-4" /> Sign Out
              </button>
            </div>
          </div>
        </header>

        <main className="mx-auto max-w-7xl space-y-5 p-5">
          {notice && <Alert type={notice.type} message={notice.message} />}
          {overviewQuery.isError && <Alert type="error" message="Could not load waiter overview" onRetry={() => overviewQuery.refetch()} />}

          {data && (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-9">
              <Card className="col-span-2 sm:col-span-2 rounded-2xl border-zinc-200 p-3.5 border-l-4 border-l-emerald-600">
                <div className="text-[11px] font-semibold text-zinc-500">My Tables • Revenue</div>
                <div className="mt-1 flex items-baseline gap-2">
                  <strong className="text-xl tabular-nums">{data.my_stats.tables_served}</strong>
                  <span className="text-sm font-bold tabular-nums text-emerald-700">₹{data.my_stats.total_amount_made.toFixed(2)}</span>
                </div>
              </Card>
              <Card className="rounded-2xl border-zinc-200 p-3.5"><div className="text-[11px] text-zinc-500">Assigned</div><strong className="text-xl tabular-nums">{data.kpis.total_tables}</strong></Card>
              <Card className="rounded-2xl border-zinc-200 p-3.5"><div className="text-[11px] text-zinc-500">Occupied</div><strong className="text-xl tabular-nums">{data.kpis.occupied_tables}</strong></Card>
              <Card className="rounded-2xl border-zinc-200 p-3.5"><div className="text-[11px] text-zinc-500">Available</div><strong className="text-xl tabular-nums text-emerald-700">{data.kpis.available_tables}</strong></Card>
              <Card className="rounded-2xl border-[#C84B31] bg-[#FFF5EF] p-3.5"><div className="text-[11px] font-semibold text-[#C84B31]">Cart Pending</div><strong className="text-xl tabular-nums">{data.kpis.pending_carts}</strong></Card>
              <Card className="rounded-2xl border-zinc-200 p-3.5"><div className="text-[11px] text-zinc-500">Preparing</div><strong className="text-xl tabular-nums">{data.kpis.preparing_orders}</strong></Card>
              <Card className="rounded-2xl border-zinc-200 p-3.5"><div className="text-[11px] text-emerald-700">Ready</div><strong className="text-xl tabular-nums text-emerald-700">{data.kpis.ready_orders}</strong></Card>
              <Card className="rounded-2xl border-zinc-200 p-3.5"><div className="text-[11px] text-zinc-500">Bill Req.</div><strong className="text-xl tabular-nums">{data.kpis.bill_requests}</strong></Card>
            </div>
          )}

          {/* Full-width Floor Map + Service Requests & Ready for Pickup */}
          <div className="space-y-5">
            <Card className="rounded-2xl border-zinc-200 p-5">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-sm font-bold uppercase tracking-wider text-zinc-700">Live Floor Map</h2>
                <span className="text-xs text-zinc-500">Tap any table to inspect</span>
              </div>
              <div className="grid gap-3 sm:grid-cols-2 md:grid-cols-4 lg:grid-cols-5">
                  {data?.tables.map((t) => {
                    const hasCart = t.pending_cart_items > 0;
                    const selected = selectedTableId === t.id;
                    return (
                      <button
                        key={t.id}
                        onMouseEnter={() => {
                          if (!t.is_locked_by_other) {
                            queryClient.prefetchQuery({
                              queryKey: ["waiter-table-detail", t.id],
                              queryFn: () => apiFetch<TableDetail>(`/waiter/tables/${t.id}`),
                              staleTime: 4_000,
                            });
                          }
                        }}
                        onClick={() => {
                          if (t.is_locked_by_other) {
                            setLockedModal({
                              tableNumber: t.table_number,
                              waiterName: t.assigned_waiter_name || "another waiter",
                            });
                            return;
                          }
                          setSelectedTableId(t.id);
                          setConfirmingSubmit(false);
                          setPaymentQrSvg(null);
                          setTransferWaiterId("");
                        }}
                        className={`rounded-2xl border p-4 text-left transition-all duration-150 hover:-translate-y-0.5 hover:shadow-md active:scale-[0.98] ${selected
                            ? "border-[#171614] bg-[#171614] text-white shadow-lg"
                            : t.is_locked_by_other
                              ? "border-zinc-200 bg-zinc-100/80 opacity-85 hover:opacity-100"
                              : hasCart
                                ? "border-[#C84B31] bg-[#FFF5EF] shadow-[0_2px_12px_rgba(79,70,229,0.14)]"
                                : "border-zinc-200 bg-zinc-50/70 hover:bg-white"
                          }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="inline-flex items-center gap-2">
                            <span
                              className={`h-2 w-2 rounded-full ${t.is_locked_by_other
                                  ? "bg-zinc-400"
                                  : hasCart
                                    ? "bg-[#C84B31] animate-pulse"
                                    : t.status === "AVAILABLE"
                                      ? "bg-emerald-500"
                                      : "bg-sky-500 animate-pulse"
                                }`}
                            />
                            <strong className="text-sm">TABLE {t.table_number}</strong>
                          </span>
                          <Badge tone={t.is_locked_by_other ? "neutral" : hasCart ? "warning" : t.status === "AVAILABLE" ? "success" : "info"}>
                            {t.is_locked_by_other ? "Locked" : hasCart ? "Cart" : t.status}
                          </Badge>
                        </div>
                        {t.assigned_waiter_name && (
                          <div
                            className={`mt-1.5 inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[11px] font-semibold ${t.is_locked_by_other
                                ? "bg-zinc-200 text-zinc-700"
                                : selected
                                  ? "bg-emerald-500/20 text-emerald-300"
                                  : "bg-emerald-50 text-emerald-700"
                              }`}
                          >
                            {t.is_locked_by_other ? <Lock className="h-3 w-3" /> : <UserCheck className="h-3 w-3" />}
                            {t.is_locked_by_other ? `Locked to ${t.assigned_waiter_name}` : `Yours • ${t.assigned_waiter_name}`}
                          </div>
                        )}
                        {hasCart ? (
                          <div className="mt-2 space-y-0.5 text-xs">
                            <div className={`font-semibold truncate ${selected ? "text-zinc-200" : "text-zinc-900"}`}>
                              {t.guests.length > 0 ? t.guests.join(", ") : "Active Cart"}
                            </div>
                            <div className="tabular-nums font-bold text-[#C84B31]">
                              {t.pending_cart_items} Items • ₹{t.pending_cart_total.toFixed(2)}
                            </div>
                          </div>
                        ) : (
                          <div className={`mt-2 text-xs ${selected ? "text-zinc-400" : "text-zinc-500"}`}>
                            {t.order_count > 0 ? `${t.order_count} confirmed round(s)` : t.zone || "Main Dining"}
                          </div>
                        )}
                      </button>
                    );
                  })}
                </div>
              </Card>

              <div className="grid gap-5 md:grid-cols-2">
                <Card className="rounded-2xl border-zinc-200 p-5">
                  <div className="mb-3 flex items-center gap-2">
                    <Bell className="h-4 w-4 text-[#C84B31]" />
                    <h2 className="text-sm font-bold">Service &amp; Bill Requests</h2>
                  </div>
                  {!data?.service_requests.length ? (
                    <EmptyState title="No open requests" description="Customer waiter calls and bill requests appear here." />
                  ) : (
                    <div className="space-y-2.5">
                      {data.service_requests.map((r) => (
                        <div key={r.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-zinc-200 bg-zinc-50 p-3 text-xs">
                          <div>
                            <div className="flex items-center gap-1.5 font-semibold">
                              <span>Table {r.table_number}</span>
                              <Badge tone="warning">{r.message || r.request_type}</Badge>
                            </div>
                          </div>
                          <div className="flex gap-1.5">
                            {r.status === "OPEN" && (
                              <Button variant="outline" size="sm" onClick={() => acknowledgeReq.mutate(r.id)}>Ack</Button>
                            )}
                            <Button variant="olive" size="sm" onClick={() => resolveReq.mutate(r.id)}>Done</Button>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </Card>

                <Card className="rounded-2xl border-zinc-200 p-5">
                  <div className="mb-3 flex items-center gap-2">
                    <ChefHat className="h-4 w-4 text-emerald-700" />
                    <h2 className="text-sm font-bold">Ready for Pickup</h2>
                  </div>
                  {!data?.ready_orders.length ? (
                    <EmptyState title="Nothing waiting at pass" description="Orders marked Ready by KDS appear here." />
                  ) : (
                    <div className="space-y-2.5">
                      {data.ready_orders.map((o) => {
                        const oid = o.id || o.order_id || o.order_number;
                        return (
                          <div key={oid} className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-3 text-xs">
                            <div className="mb-1 flex items-center justify-between">
                              <span className="font-bold">Table {o.table_number} • Round {String(o.round_number ?? 1).padStart(2, "0")}</span>
                              <span className="font-mono text-emerald-700">{o.order_number}</span>
                            </div>
                            <p className="mb-2 text-zinc-600">{(o.items ?? []).map((it) => `${it.quantity}x ${it.item_name}`).join(", ")}</p>
                            <Button variant="olive" size="sm" className="w-full" onClick={() => markServed.mutate(oid)}>
                              <CheckCircle2 className="h-4 w-4" /> Mark Served
                            </Button>
                          </div>
                        );
                      })}
                    </div>
                  )}
                </Card>
              </div>
          </div>
        </main>

        {/* Table Inspector Popup Modal */}
        <AnimatePresence>
          {selectedTableId && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setSelectedTableId(null)}
              className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-xs p-4"
            >
              <motion.div
                initial={{ scale: 0.96, opacity: 0 }}
                animate={{ scale: 1, opacity: 1 }}
                exit={{ scale: 0.96, opacity: 0 }}
                onClick={(e) => e.stopPropagation()}
                className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl bg-white p-6 shadow-2xl"
              >
                {!detail ? (
                  <div className="space-y-4">
                    <div className="flex items-center justify-between border-b border-zinc-100 pb-3">
                      <div className="h-5 w-48 animate-pulse rounded bg-zinc-200" />
                      <button onClick={() => setSelectedTableId(null)} className="rounded-lg p-1 hover:bg-zinc-100">
                        <X className="h-4 w-4 text-zinc-500" />
                      </button>
                    </div>
                    <div className="space-y-2 py-6 text-center text-sm text-zinc-500">Loading table details...</div>
                  </div>
                ) : (
                  <div className="space-y-4">
                    <div className="flex items-start justify-between border-b border-zinc-100 pb-3">
                      <div>
                        <h2 className="text-lg font-bold">{detail.restaurant_name} • Table {detail.table.table_number}</h2>
                        <p className="text-xs text-zinc-500">
                          {detail.branch_name} • {detail.session ? `Session ${detail.session.id.slice(0, 8)} (${detail.session.status})` : "No active session"}
                        </p>
                      </div>
                      <button onClick={() => setSelectedTableId(null)} className="rounded-lg p-1 hover:bg-zinc-100">
                        <X className="h-4 w-4 text-zinc-500" />
                      </button>
                    </div>

                    {/* Table Ownership & Waiter-to-Waiter Transfer */}
                    <div className="rounded-xl border border-zinc-200 bg-zinc-50 p-3 text-xs">
                      {!detail.table.assigned_waiter_id ? (
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="text-zinc-600">
                            Unclaimed table — take it to lock it to you and receive its calls.
                          </span>
                          <Button
                            size="sm"
                            loading={claimTable.isPending}
                            onClick={() => claimTable.mutate(detail.table.id)}
                          >
                            <Lock className="h-3.5 w-3.5" /> Take / Lock Table
                          </Button>
                        </div>
                      ) : detail.table.assigned_waiter_id === user?.user_id ? (
                        <div className="space-y-2.5">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="inline-flex items-center gap-1.5 font-semibold text-emerald-700">
                              <UserCheck className="h-3.5 w-3.5" /> Locked to You ({detail.table.assigned_waiter_name})
                            </span>
                            {detail.table.previous_waiter_name && (
                              <span className="text-[11px] text-zinc-500">
                                Transferred from {detail.table.previous_waiter_name}
                              </span>
                            )}
                          </div>
                          {(data?.available_waiters ?? []).filter((w) => w.id !== user?.user_id).length > 0 && (
                            <div className="flex items-center gap-2">
                              <select
                                value={transferWaiterId}
                                onChange={(e) => setTransferWaiterId(e.target.value)}
                                className="h-8 flex-1 rounded-lg border border-zinc-200 bg-white px-2 text-xs text-zinc-900"
                              >
                                <option value="">Transfer table to waiter...</option>
                                {(data?.available_waiters ?? [])
                                  .filter((w) => w.id !== user?.user_id)
                                  .map((w) => (
                                    <option key={w.id} value={w.id}>
                                      {w.full_name}
                                    </option>
                                  ))}
                              </select>
                              <Button
                                size="sm"
                                variant="outline"
                                disabled={!transferWaiterId}
                                loading={transferTable.isPending}
                                onClick={() =>
                                  transferTable.mutate({
                                    tableId: detail.table.id,
                                    targetWaiterId: transferWaiterId,
                                  })
                                }
                              >
                                <ArrowRightLeft className="h-3.5 w-3.5" /> Transfer
                              </Button>
                            </div>
                          )}
                        </div>
                      ) : (
                        <div className="inline-flex items-center gap-1.5 font-semibold text-zinc-700">
                          <Lock className="h-3.5 w-3.5" /> Locked to {detail.table.assigned_waiter_name}
                        </div>
                      )}
                    </div>

                    {detail.guests.length > 0 && (
                      <div className="flex flex-wrap items-center gap-1.5 text-xs">
                        <span className="inline-flex items-center gap-1 font-semibold text-zinc-700">
                          <Users className="h-3.5 w-3.5 text-emerald-700" /> Guests:
                        </span>
                        {detail.guests.map((g) => (
                          <Badge key={g.id} tone="neutral">
                            {g.guest_name}{g.whatsapp_number ? ` (${g.whatsapp_number})` : ""}
                          </Badge>
                        ))}
                      </div>
                    )}

                    {/* Shared Cart */}
                    <div>
                      <div className="mb-2 flex items-center justify-between">
                        <h3 className="text-xs font-bold uppercase tracking-wider text-zinc-600">
                          Shared Cart {detail.shared_cart ? `(Round ${String(detail.shared_cart.round_number).padStart(2, "0")})` : ""}
                        </h3>
                        {detail.shared_cart && <Badge tone="warning">{detail.shared_cart.status}</Badge>}
                      </div>

                      {(!detail.table.assigned_waiter_id || detail.table.assigned_waiter_id === user?.user_id) && (
                        <div className="mb-3 rounded-xl border border-zinc-200 bg-zinc-50/70 p-2.5">
                          <input
                            type="text"
                            value={itemSearch}
                            onChange={(e) => setItemSearch(e.target.value)}
                            placeholder="Add dish for verbal order (search menu)..."
                            className="h-8 w-full rounded-lg border border-zinc-200 bg-white px-2.5 text-xs outline-none focus:border-zinc-400"
                          />
                          {itemSearch.trim().length > 0 && (
                            <div className="mt-2 max-h-36 space-y-1 overflow-y-auto">
                              {(menuItemsQuery.data ?? [])
                                .filter((m) => m.name.toLowerCase().includes(itemSearch.trim().toLowerCase()))
                                .slice(0, 8)
                                .map((m) => (
                                  <div key={m.id} className="flex items-center justify-between rounded-lg bg-white px-2.5 py-1.5 text-xs border border-zinc-100">
                                    <span className="font-medium text-zinc-900">
                                      {m.name} <span className="text-zinc-500">• ₹{m.base_price.toFixed(0)}</span>
                                    </span>
                                    <Button
                                      size="sm"
                                      variant="olive"
                                      disabled={addCartItem.isPending}
                                      onClick={() => addCartItem.mutate({ tableId: detail.table.id, menuItemId: m.id })}
                                    >
                                      <Plus className="h-3 w-3" /> Add
                                    </Button>
                                  </div>
                                ))}
                            </div>
                          )}
                        </div>
                      )}

                      {!detail.shared_cart || detail.shared_cart.items.length === 0 ? (
                        <div className="rounded-xl border border-dashed border-zinc-200 p-4 text-center text-xs text-zinc-500">
                          No pending items in cart
                        </div>
                      ) : (
                        <div className="space-y-2">
                          {detail.shared_cart.items.map((item) => (
                            <div key={item.id} className="flex items-center justify-between rounded-xl border border-zinc-200 bg-zinc-50 p-2.5 text-xs">
                              <div>
                                <div className="font-semibold">{item.item_name} {item.variant_name ? `(${item.variant_name})` : ""}</div>
                                <div className="text-[11px] text-emerald-700">by {item.added_by_name}</div>
                              </div>
                              <div className="flex items-center gap-1.5">
                                <button onClick={() => modifyCartItem.mutate({ tableId: detail.table.id, itemId: item.id, quantity: item.quantity - 1 })} className="rounded border border-zinc-200 bg-white p-1"><Minus className="h-3 w-3" /></button>
                                <span className="w-4 text-center font-bold">{item.quantity}</span>
                                <button onClick={() => modifyCartItem.mutate({ tableId: detail.table.id, itemId: item.id, quantity: item.quantity + 1 })} className="rounded border border-zinc-200 bg-white p-1"><Plus className="h-3 w-3" /></button>
                                <button onClick={() => modifyCartItem.mutate({ tableId: detail.table.id, itemId: item.id, quantity: 0 })} className="rounded border border-zinc-200 bg-white p-1 text-rose-600"><Trash2 className="h-3 w-3" /></button>
                              </div>
                            </div>
                          ))}

                          <div className="flex justify-between pt-1 text-sm font-bold tabular-nums">
                            <span>Cart Total (incl. GST)</span>
                            <span>₹{detail.shared_cart.total_amount.toFixed(2)}</span>
                          </div>

                          <input
                            value={orderNotes}
                            onChange={(e) => setOrderNotes(e.target.value)}
                            placeholder="Kitchen note (optional)..."
                            className="h-9 w-full rounded-xl border border-zinc-200 px-3 text-xs"
                          />

                          {!confirmingSubmit ? (
                            <Button className="w-full rounded-xl" onClick={() => setConfirmingSubmit(true)}>
                              <Send className="h-4 w-4" /> Send to Kitchen
                            </Button>
                          ) : (
                            <div className="rounded-xl border border-[#C84B31] bg-[#FFF5EF] p-3">
                              <p className="mb-2 text-xs font-semibold">
                                Confirm Round {String(detail.shared_cart.round_number).padStart(2, "0")} ({detail.shared_cart.item_count} items, ₹{detail.shared_cart.total_amount.toFixed(2)})?
                              </p>
                              <div className="flex gap-2">
                                <Button size="sm" className="flex-1" loading={submitOrder.isPending} onClick={() => submitOrder.mutate(detail.table.id)}>
                                  <ChefHat className="h-3.5 w-3.5" /> Confirm
                                </Button>
                                <Button size="sm" variant="outline" onClick={() => setConfirmingSubmit(false)}>Cancel</Button>
                              </div>
                            </div>
                          )}
                        </div>
                      )}
                    </div>

                    {/* Confirmed Orders + Payment */}
                    {detail.orders.length > 0 && (
                      <div className="space-y-3 border-t border-zinc-100 pt-3">
                        <h3 className="text-xs font-bold uppercase tracking-wider text-zinc-600">Confirmed Rounds</h3>
                        <div className="space-y-1.5 text-xs">
                          {detail.orders.map((o) => (
                            <div key={o.id} className="flex items-center justify-between rounded-lg border border-zinc-200 px-2.5 py-2">
                              <span>
                                <strong>R{String(o.round_number).padStart(2, "0")}</strong> ({o.order_number}) — {o.items.map((it) => `${it.quantity}x ${it.item_name}`).join(", ")}
                              </span>
                              <Badge tone={o.status === "READY" || o.status === "SERVED" ? "success" : "info"}>{o.status}</Badge>
                            </div>
                          ))}
                        </div>

                        <div className="rounded-xl border border-zinc-200 bg-zinc-50 p-3.5 space-y-2.5">
                          <div className="flex items-center justify-between">
                            <span className="text-xs font-bold">Collect Payment &amp; Bill</span>
                            <Button variant="outline" size="sm" onClick={() => loadPaymentQr(detail.table.id)}>
                              <QrCode className="h-3.5 w-3.5" /> UPI QR
                            </Button>
                          </div>
                          {paymentQrSvg && (
                            <div className="mx-auto flex h-40 w-40 items-center justify-center rounded-xl border border-zinc-200 bg-white p-2">
                              <div className="h-full w-full [&>svg]:h-full [&>svg]:w-full" dangerouslySetInnerHTML={{ __html: paymentQrSvg }} />
                            </div>
                          )}
                          <div className="grid grid-cols-2 gap-2">
                            <Button variant="olive" size="sm" loading={collectPayment.isPending} onClick={() => collectPayment.mutate({ tableId: detail.table.id, method: "UPI_COUNTER" })}>
                              <Smartphone className="h-3.5 w-3.5" /> Received UPI
                            </Button>
                            <Button variant="secondary" size="sm" loading={collectPayment.isPending} onClick={() => collectPayment.mutate({ tableId: detail.table.id, method: "CASH" })}>
                              <Banknote className="h-3.5 w-3.5" /> Received Cash
                            </Button>
                          </div>
                        </div>
                      </div>
                    )}

                    {(detail.session || detail.table.status !== "AVAILABLE") && (
                      <div className="border-t border-zinc-100 pt-3">
                        <Button
                          variant="outline"
                          size="sm"
                          className="w-full rounded-xl border-rose-200 text-rose-600 hover:bg-rose-50"
                          loading={resetTable.isPending}
                          onClick={() => resetTable.mutate(detail.table.id)}
                        >
                          <RotateCcw className="h-3.5 w-3.5" /> Free &amp; Make Table Available
                        </Button>
                      </div>
                    )}
                  </div>
                )}
              </motion.div>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Generated Bill Modal (1-Page Print, PDF Download, Guest WhatsApp Share) */}
        <AnimatePresence>
          {generatedBill && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-xs p-4"
            >
              <motion.div
                initial={{ scale: 0.95, opacity: 0 }}
                animate={{ scale: 1, opacity: 1 }}
                exit={{ scale: 0.95, opacity: 0 }}
                className="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl"
              >
                <div id="printable-bill">
                  <div className="mb-3 flex items-center justify-between border-b border-zinc-200 pb-2">
                    <div>
                      <h2 className="text-base font-bold">
                        {generatedBill.restaurant_name || "DineOS"} • {generatedBill.invoice_number}
                      </h2>
                      <p className="text-xs text-zinc-500">
                        Table {generatedBill.table_number} • Paid via {generatedBill.method.replace("_", " ")}
                        {generatedBill.customer_name ? ` • ${generatedBill.customer_name}` : ""}
                        {generatedBill.customer_whatsapp ? ` (${generatedBill.customer_whatsapp})` : ""}
                      </p>
                    </div>
                    <button className="no-print" onClick={() => setGeneratedBill(null)}><X className="h-5 w-5 text-zinc-500" /></button>
                  </div>
                  <div className="divide-y divide-zinc-100 text-sm">
                    {generatedBill.line_items.map((it, idx) => (
                      <div key={idx} className="flex justify-between py-2">
                        <span>{it.quantity}x {it.item_name}</span>
                        <span className="tabular-nums font-medium">₹{it.line_total.toFixed(2)}</span>
                      </div>
                    ))}
                  </div>
                  <div className="mt-3 space-y-1 border-t border-zinc-200 pt-3 text-sm tabular-nums">
                    <div className="flex justify-between text-zinc-600"><span>Subtotal</span><span>₹{generatedBill.subtotal_amount.toFixed(2)}</span></div>
                    <div className="flex justify-between text-zinc-500"><span>CGST + SGST (5%)</span><span>₹{(generatedBill.cgst_amount + generatedBill.sgst_amount).toFixed(2)}</span></div>
                    <div className="flex justify-between pt-1 text-base font-bold"><span>Total Paid</span><span>₹{generatedBill.total_amount.toFixed(2)}</span></div>
                  </div>
                  <p className="mt-4 text-center text-xs text-zinc-500">
                    Thank you for dining with {generatedBill.restaurant_name || "us"}! • Powered by DineOS • Techmasters Innovations
                  </p>
                </div>

                <div className="no-print mt-4 grid grid-cols-3 gap-2">
                  <Button variant="outline" onClick={() => window.print()}>
                    <Printer className="h-4 w-4" /> Print
                  </Button>
                  <a
                    href={`${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1"}/public/qr/invoices/${generatedBill.invoice_id}/pdf`}
                    target="_blank"
                    rel="noopener noreferrer"
                    download={`${(generatedBill.restaurant_name || "DineOS").replace(/\s+/g, "_")}-${generatedBill.invoice_number}.pdf`}
                    className="inline-flex items-center justify-center gap-1.5 rounded-md border border-zinc-200 bg-white px-3 py-2 text-sm font-semibold text-zinc-900 hover:bg-zinc-50"
                  >
                    <Download className="h-4 w-4" /> PDF
                  </a>
                  <button
                    type="button"
                    onClick={async () => {
                      const apiBase = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";
                      const pdfUrl = `${apiBase}/public/qr/invoices/${generatedBill.invoice_id}/pdf`;
                      const hotel = generatedBill.restaurant_name || "DineOS";
                      const fileName = `${hotel.replace(/\s+/g, "_")}-${generatedBill.invoice_number}.pdf`;
                      try {
                        const resp = await fetch(pdfUrl);
                        const blob = await resp.blob();
                        const pdfFile = new File([blob], fileName, { type: "application/pdf" });
                        if (typeof navigator !== "undefined" && navigator.canShare && navigator.canShare({ files: [pdfFile] })) {
                          await navigator.share({
                            title: `${hotel} Bill ${generatedBill.invoice_number}`,
                            text: `${hotel} — Tax Invoice ${generatedBill.invoice_number} (₹${generatedBill.total_amount.toFixed(2)})`,
                            files: [pdfFile],
                          });
                          return;
                        }
                        const dlUrl = URL.createObjectURL(blob);
                        const a = document.createElement("a");
                        a.href = dlUrl;
                        a.download = fileName;
                        a.click();
                        URL.revokeObjectURL(dlUrl);
                      } catch {
                        // fallback to WhatsApp link
                      }
                      const rawDigits = (generatedBill.customer_whatsapp || "").replace(/\D/g, "");
                      const waNumber = rawDigits.length === 10 ? `91${rawDigits}` : rawDigits;
                      const waBase = waNumber ? `https://wa.me/${waNumber}` : "https://wa.me/";
                      const msg = `${hotel} — Tax Invoice ${generatedBill.invoice_number}\nTable: ${generatedBill.table_number} • Total Paid: ₹${generatedBill.total_amount.toFixed(2)}\nDownload PDF Bill: ${pdfUrl}`;
                      window.open(`${waBase}?text=${encodeURIComponent(msg)}`, "_blank", "noopener,noreferrer");
                    }}
                    className="inline-flex items-center justify-center gap-1.5 rounded-md border border-emerald-600 bg-emerald-50 px-3 py-2 text-sm font-semibold text-emerald-700 hover:bg-emerald-100"
                  >
                    <MessageCircle className="h-4 w-4" /> WhatsApp PDF
                  </button>
                </div>
              </motion.div>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Locked Table Popup Modal */}
        <AnimatePresence>
          {lockedModal && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-xs"
            >
              <motion.div
                initial={{ scale: 0.95, opacity: 0 }}
                animate={{ scale: 1, opacity: 1 }}
                exit={{ scale: 0.95, opacity: 0 }}
                className="w-full max-w-sm rounded-2xl bg-white p-6 shadow-2xl"
              >
                <div className="mb-3 flex items-center gap-2.5 text-zinc-900">
                  <span className="flex h-9 w-9 items-center justify-center rounded-full bg-blue-100 text-blue-700">
                    <Lock className="h-4 w-4" />
                  </span>
                  <h3 className="text-base font-bold">Table {lockedModal.tableNumber} Locked</h3>
                </div>
                <p className="text-sm text-zinc-600">
                  This table is locked to <strong className="text-zinc-900">{lockedModal.waiterName}</strong>. You can&apos;t take this for now.
                </p>
                <div className="mt-5 flex justify-end">
                  <Button size="sm" onClick={() => setLockedModal(null)}>Okay</Button>
                </div>
              </motion.div>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Order Sent to Kitchen Popup Modal */}
        <AnimatePresence>
          {sentKitchenModal && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-xs"
            >
              <motion.div
                initial={{ scale: 0.95, opacity: 0 }}
                animate={{ scale: 1, opacity: 1 }}
                exit={{ scale: 0.95, opacity: 0 }}
                className="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl"
              >
                <div className="mb-3 flex items-center gap-2.5 text-zinc-900">
                  <span className="flex h-10 w-10 items-center justify-center rounded-full bg-emerald-100 text-emerald-700">
                    <ChefHat className="h-5 w-5" />
                  </span>
                  <div>
                    <h3 className="text-base font-bold">Order Sent to Kitchen</h3>
                    <p className="text-xs text-zinc-500">
                      Table {sentKitchenModal.tableNumber} • Round {String(sentKitchenModal.roundNumber).padStart(2, "0")} • {sentKitchenModal.orderNumber}
                    </p>
                  </div>
                </div>
                <p className="mb-3 text-sm text-zinc-600">
                  Table <strong className="text-zinc-900">{sentKitchenModal.tableNumber}</strong> order has been sent to the kitchen with the following items:
                </p>
                <div className="max-h-56 space-y-1.5 overflow-y-auto rounded-xl border border-zinc-200 bg-zinc-50 p-3 text-xs">
                  {sentKitchenModal.items.map((it, idx) => (
                    <div key={`${it.item_name}-${idx}`} className="flex items-center justify-between border-b border-zinc-200/70 pb-1.5 last:border-b-0 last:pb-0">
                      <div>
                        <span className="font-bold text-zinc-900">{it.quantity}x {it.item_name}</span>
                        {it.variant_name && <span className="text-zinc-500"> ({it.variant_name})</span>}
                      </div>
                      <span className="text-emerald-700">by {it.added_by_name}</span>
                    </div>
                  ))}
                </div>
                <div className="mt-5 flex justify-end">
                  <Button size="sm" onClick={() => setSentKitchenModal(null)}>Done</Button>
                </div>
              </motion.div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </PortalGuard>
  );
}
