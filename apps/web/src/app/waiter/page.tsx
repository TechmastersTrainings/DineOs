"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Banknote, Bell, CheckCircle2, ChefHat, Download, LogOut, MessageCircle, Minus, Plus, Printer, QrCode, RotateCcw, Send, Smartphone, Trash2, Users, Utensils, Volume2, VolumeX, X } from "lucide-react";
import { PortalGuard } from "@/components/portal-guard";
import { Alert, Badge, Button, Card, EmptyState } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { useAuthStore } from "@/stores/auth";

interface TableCard {
  id: string;
  table_number: string;
  zone: string | null;
  status: string;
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
  tables: TableCard[];
  ready_orders: { order_id: string; order_number: string; table_number: string; total_amount: number }[];
  service_requests: { id: string; table_number: string; request_type: string; message: string | null }[];
}

interface TableDetail {
  restaurant_name: string;
  branch_name: string;
  table: { id: string; table_number: string; zone: string | null; status: string };
  session: { id: string; status: string } | null;
  guests: { id: string; guest_name: string; is_host: boolean }[];
  shared_cart: {
    id: string;
    round_number: number;
    status: string;
    item_count: number;
    subtotal_amount: number;
    tax_amount: number;
    total_amount: number;
    items: {
      id: string;
      item_name: string;
      variant_name: string | null;
      unit_price: number;
      line_total: number;
      quantity: number;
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
  const [soundEnabled, setSoundEnabled] = useState(true);
  const prevAlertCountRef = useRef<number | null>(null);

  const playChime = () => {
    if (!soundEnabled || typeof window === "undefined") return;
    try {
      const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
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

  const overviewQuery = useQuery({
    queryKey: ["waiter-overview"],
    queryFn: () => apiFetch<WaiterOverview>("/waiter/overview"),
    enabled: Boolean(user),
    refetchInterval: 6_000,
  });

  const detailQuery = useQuery({
    queryKey: ["waiter-table-detail", selectedTableId],
    queryFn: () => apiFetch<TableDetail>(`/waiter/tables/${selectedTableId}`),
    enabled: Boolean(user && selectedTableId),
    refetchInterval: 5_000,
  });

  useEffect(() => {
    if (!accessToken || !user?.branch_ids?.[0]) return;
    const wsBase = process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8000/ws";
    const ws = new WebSocket(`${wsBase}/branches/${user.branch_ids[0]}?token=${encodeURIComponent(accessToken)}`);
    ws.onmessage = () => {
      queryClient.invalidateQueries({ queryKey: ["waiter-overview"] });
      if (selectedTableId) {
        queryClient.invalidateQueries({ queryKey: ["waiter-table-detail", selectedTableId] });
      }
    };
    return () => ws.close();
  }, [accessToken, user?.branch_ids, selectedTableId, queryClient]);

  const modifyCartItem = useMutation({
    mutationFn: ({ tableId, itemId, quantity }: { tableId: string; itemId: string; quantity: number }) =>
      apiFetch(`/waiter/tables/${tableId}/cart/items/${itemId}`, {
        method: "PATCH",
        body: JSON.stringify({ quantity }),
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["waiter-table-detail", selectedTableId] });
      queryClient.invalidateQueries({ queryKey: ["waiter-overview"] });
    },
  });

  const submitOrder = useMutation({
    mutationFn: (tableId: string) =>
      apiFetch<{ order_number: string; round_number: number }>(`/waiter/tables/${tableId}/submit-order`, {
        method: "POST",
        body: JSON.stringify({
          idempotency_key: `waiter_${tableId}_${Date.now()}`,
          notes: orderNotes.trim() || null,
        }),
      }),
    onSuccess: (res) => {
      setConfirmingSubmit(false);
      setOrderNotes("");
      setNotice({
        type: "success",
        message: `Round ${String(res.round_number).padStart(2, "0")} (${res.order_number}) sent to Kitchen.`,
      });
      queryClient.invalidateQueries({ queryKey: ["waiter-table-detail", selectedTableId] });
      queryClient.invalidateQueries({ queryKey: ["waiter-overview"] });
    },
    onError: (err) => setNotice({ type: "error", message: err instanceof Error ? err.message : "Submission failed" }),
  });

  const serveOrder = useMutation({
    mutationFn: (orderId: string) => apiFetch(`/waiter/orders/${orderId}/serve`, { method: "POST" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["waiter-overview"] }),
  });

  const resolveReq = useMutation({
    mutationFn: (reqId: string) => apiFetch(`/waiter/requests/${reqId}/resolve`, { method: "POST" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["waiter-overview"] }),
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
    const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";
    const res = await fetch(`${apiUrl}/waiter/tables/${tableId}/payment-qr-svg`, {
      headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {},
    });
    if (res.ok) {
      setPaymentQrSvg(await res.text());
    }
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
      <div className="min-h-screen bg-[#F8F6F1] text-[#202321]">
        <header className="border-b border-[#323633] bg-[#202321] px-6 py-4 text-white">
          <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <span className="flex h-9 w-9 items-center justify-center rounded-md bg-[#2E332F]">
                <Utensils className="h-4 w-4 text-[#C76E4A]" />
              </span>
              <div>
                <h1 className="text-base font-bold">DineOS Waiter Control Centre</h1>
                <p className="text-xs text-[#87968A]">{user?.full_name} • Dedicated Floor &amp; Cart Approval Portal</p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <Button
                variant="outline"
                size="sm"
                onClick={() => setSoundEnabled((v) => !v)}
                title={soundEnabled ? "Mute alert chime" : "Enable alert chime"}
              >
                {soundEnabled ? <Volume2 className="h-4 w-4 text-[#32845B]" /> : <VolumeX className="h-4 w-4 text-[#747A75]" />}
                {soundEnabled ? "Sound On" : "Muted"}
              </Button>
              <Button variant="outline" size="sm" onClick={handleLogout}>
                <LogOut className="h-4 w-4" /> Sign Out
              </Button>
            </div>
          </div>
        </header>

        <main className="mx-auto max-w-7xl space-y-6 p-5">
          {notice && <Alert type={notice.type} message={notice.message} />}
          {overviewQuery.isError && <Alert type="error" message="Could not load waiter overview" onRetry={() => overviewQuery.refetch()} />}

          {data && (
            <div className="space-y-3">
              <div className="grid gap-3 sm:grid-cols-2">
                <Card className="border-l-4 border-l-[#566B52] p-4">
                  <div className="text-xs font-semibold text-[#747A75]">My Tables Served</div>
                  <div className="mt-1 text-2xl font-bold tabular-nums">{data.my_stats.tables_served}</div>
                </Card>
                <Card className="border-l-4 border-l-[#C76E4A] p-4">
                  <div className="text-xs font-semibold text-[#747A75]">Total Amount Made</div>
                  <div className="mt-1 text-2xl font-bold tabular-nums">₹{data.my_stats.total_amount_made.toFixed(2)}</div>
                </Card>
              </div>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7">
                <Card className="p-3"><div className="text-xs text-[#747A75]">Assigned</div><strong className="text-xl tabular-nums">{data.kpis.total_tables}</strong></Card>
                <Card className="p-3"><div className="text-xs text-[#747A75]">Occupied</div><strong className="text-xl tabular-nums">{data.kpis.occupied_tables}</strong></Card>
                <Card className="p-3"><div className="text-xs text-[#747A75]">Available</div><strong className="text-xl tabular-nums">{data.kpis.available_tables}</strong></Card>
                <Card className="p-3 border-[#C76E4A]"><div className="text-xs text-[#C76E4A] font-semibold">Cart Pending</div><strong className="text-xl tabular-nums">{data.kpis.pending_carts}</strong></Card>
                <Card className="p-3"><div className="text-xs text-[#747A75]">Preparing</div><strong className="text-xl tabular-nums">{data.kpis.preparing_orders}</strong></Card>
                <Card className="p-3"><div className="text-xs text-[#32845B]">Ready</div><strong className="text-xl tabular-nums">{data.kpis.ready_orders}</strong></Card>
                <Card className="p-3"><div className="text-xs text-[#747A75]">Bill Req.</div><strong className="text-xl tabular-nums">{data.kpis.bill_requests}</strong></Card>
              </div>
            </div>
          )}

          <Card>
            <h2 className="mb-3 text-base font-semibold">Interactive Floor Tables (Click a table to review shared cart)</h2>
            <div className="grid gap-3 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4">
              {data?.tables.map((t) => {
                const hasCart = t.pending_cart_items > 0;
                return (
                  <button
                    key={t.id}
                    onClick={() => {
                      setSelectedTableId(t.id);
                      setConfirmingSubmit(false);
                    }}
                    className={`rounded-xl border p-4 text-left transition-all duration-200 hover:-translate-y-0.5 hover:shadow-md active:scale-[0.99] ${hasCart
                      ? "border-[#C76E4A] bg-[#FDF6E9] shadow-[0_2px_12px_rgba(199,110,74,0.12)] hover:bg-[#FCEFD9]"
                      : "border-[#E9E5DC] bg-white hover:border-[#C76E4A]/40 hover:bg-[#F8F6F1]"
                      }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="inline-flex items-center gap-2">
                        <span
                          className={`h-2 w-2 rounded-full ${hasCart
                            ? "bg-[#C76E4A] animate-pulse"
                            : t.status === "AVAILABLE"
                              ? "bg-[#32845B]"
                              : "bg-[#537C9D] animate-pulse"
                            }`}
                        />
                        <strong className="text-base">TABLE {t.table_number}</strong>
                      </span>
                      <Badge tone={hasCart ? "warning" : t.status === "AVAILABLE" ? "success" : "info"}>
                        {hasCart ? "Cart Pending" : t.status}
                      </Badge>
                    </div>
                    {hasCart ? (
                      <div className="mt-2 space-y-0.5 text-xs">
                        <div className="font-semibold text-[#202321]">
                          {t.guests.length > 0 ? `Guests: ${t.guests.join(", ")}` : "Active Guest Cart"}
                        </div>
                        <div className="tabular-nums text-[#C76E4A] font-semibold">
                          {t.pending_cart_items} Items • ₹{t.pending_cart_total.toFixed(2)}
                        </div>
                      </div>
                    ) : (
                      <div className="mt-2 text-xs text-[#747A75]">
                        {t.order_count > 0 ? `${t.order_count} confirmed round(s)` : t.zone || "Main Dining"}
                      </div>
                    )}
                  </button>
                );
              })}
            </div>
          </Card>

          <div className="grid gap-6 md:grid-cols-2">
            <Card>
              <div className="mb-3 flex items-center gap-2"><Bell className="h-5 w-5 text-[#537C9D]" /><h2 className="text-base font-semibold">Service &amp; Bill Requests</h2></div>
              {!data?.service_requests.length ? (
                <EmptyState title="No open requests" description="Customer waiter calls and bill requests appear here." />
              ) : (
                <div className="space-y-3">
                  {data.service_requests.map((r) => (
                    <div key={r.id} className="flex items-center justify-between rounded-md border border-[#E9E5DC] p-3">
                      <div>
                        <div className="font-semibold">Table {r.table_number} • {r.request_type.replace("_", " ")}</div>
                        {r.message && <div className="text-xs text-[#747A75]">{r.message}</div>}
                      </div>
                      <Button variant="olive" size="sm" onClick={() => resolveReq.mutate(r.id)}>
                        <CheckCircle2 className="h-4 w-4" /> Resolve
                      </Button>
                    </div>
                  ))}
                </div>
              )}
            </Card>

            <Card>
              <div className="mb-3 flex items-center gap-2"><Utensils className="h-5 w-5 text-[#32845B]" /><h2 className="text-base font-semibold">Ready for Pickup</h2></div>
              {!data?.ready_orders.length ? (
                <EmptyState title="Nothing waiting at pass" description="Orders marked Ready by KDS appear here." />
              ) : (
                <div className="space-y-3">
                  {data.ready_orders.map((o) => (
                    <div key={o.order_id} className="flex items-center justify-between rounded-md border border-[#E9E5DC] p-3">
                      <div>
                        <div className="font-semibold">Table {o.table_number} • {o.order_number}</div>
                        <div className="text-xs text-[#747A75] tabular-nums">₹{o.total_amount.toFixed(2)}</div>
                      </div>
                      <Button variant="secondary" size="sm" onClick={() => serveOrder.mutate(o.order_id)}>Mark Served</Button>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          </div>
        </main>

        {selectedTableId && detail && (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-[2px] p-4">
            <Card className="max-h-[90vh] w-full max-w-2xl overflow-y-auto animate-pop-in">
              <div className="mb-4 flex items-center justify-between border-b border-[#E9E5DC] pb-3">
                <div>
                  <h2 className="text-lg font-bold">
                    {detail.restaurant_name} • Table {detail.table.table_number}
                  </h2>
                  <p className="text-xs text-[#747A75]">
                    {detail.branch_name} {detail.session ? `• Session ${detail.session.id.slice(0, 8)} (${detail.session.status})` : "• No active session"}
                  </p>
                </div>
                <button onClick={() => setSelectedTableId(null)}><X className="h-5 w-5" /></button>
              </div>

              {detail.guests.length > 0 && (
                <div className="mb-4 flex flex-wrap items-center gap-2 text-xs">
                  <span className="inline-flex items-center gap-1 font-semibold"><Users className="h-4 w-4 text-[#566B52]" /> Guests:</span>
                  {detail.guests.map((g) => (
                    <Badge key={g.id} tone="neutral">{g.guest_name}</Badge>
                  ))}
                </div>
              )}

              <div className="mb-5">
                <div className="mb-2 flex items-center justify-between">
                  <h3 className="text-sm font-bold">
                    Shared Cart {detail.shared_cart ? `(Round ${String(detail.shared_cart.round_number).padStart(2, "0")})` : ""}
                  </h3>
                  {detail.shared_cart && <Badge tone="warning">{detail.shared_cart.status}</Badge>}
                </div>

                {!detail.shared_cart || detail.shared_cart.items.length === 0 ? (
                  <EmptyState title="No pending items in cart" description="Waiting for customers at this table to add items." />
                ) : (
                  <div className="space-y-2.5">
                    {detail.shared_cart.items.map((item) => (
                      <div key={item.id} className="flex items-center justify-between rounded-md border border-[#E9E5DC] p-3 text-sm">
                        <div>
                          <div className="font-semibold">
                            {item.item_name} {item.variant_name ? `(${item.variant_name})` : ""}
                          </div>
                          <div className="text-xs text-[#566B52]">
                            Added by {item.added_by_name} {item.modified_by_waiter ? "• Edited by Waiter" : ""}
                          </div>
                          {item.special_instructions && (
                            <div className="text-xs text-[#9E6E20]">Note: {item.special_instructions}</div>
                          )}
                          <div className="text-xs tabular-nums text-[#747A75]">
                            ₹{item.unit_price.toFixed(2)} each • Line ₹{item.line_total.toFixed(2)}
                          </div>
                        </div>
                        <div className="flex items-center gap-1.5">
                          <button
                            onClick={() => modifyCartItem.mutate({ tableId: detail.table.id, itemId: item.id, quantity: item.quantity - 1 })}
                            className="rounded border border-[#E9E5DC] p-1"
                          >
                            <Minus className="h-3.5 w-3.5" />
                          </button>
                          <span className="w-6 text-center font-semibold">{item.quantity}</span>
                          <button
                            onClick={() => modifyCartItem.mutate({ tableId: detail.table.id, itemId: item.id, quantity: item.quantity + 1 })}
                            className="rounded border border-[#E9E5DC] p-1"
                          >
                            <Plus className="h-3.5 w-3.5" />
                          </button>
                          <button
                            onClick={() => modifyCartItem.mutate({ tableId: detail.table.id, itemId: item.id, quantity: 0 })}
                            className="ml-1 rounded border border-[#E9E5DC] p-1 text-[#C6534B]"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      </div>
                    ))}

                    <div className="rounded-md bg-[#F8F6F1] p-3 text-sm tabular-nums">
                      <div className="flex justify-between"><span>Subtotal</span><span>₹{detail.shared_cart.subtotal_amount.toFixed(2)}</span></div>
                      <div className="flex justify-between text-[#747A75]"><span>GST (5%)</span><span>₹{detail.shared_cart.tax_amount.toFixed(2)}</span></div>
                      <div className="flex justify-between font-bold text-base border-t border-[#E9E5DC] mt-1.5 pt-1.5">
                        <span>Total</span><span>₹{detail.shared_cart.total_amount.toFixed(2)}</span>
                      </div>
                    </div>

                    <input
                      value={orderNotes}
                      onChange={(e) => setOrderNotes(e.target.value)}
                      placeholder="Kitchen order notes (optional)"
                      className="h-9 w-full rounded-md border border-[#D5CFC4] px-3 text-sm"
                    />

                    {!confirmingSubmit ? (
                      <Button className="w-full" size="lg" onClick={() => setConfirmingSubmit(true)}>
                        <Send className="h-4 w-4" /> SEND ORDER TO KITCHEN
                      </Button>
                    ) : (
                      <div className="rounded-md border border-[#C76E4A] bg-[#FDF6E9] p-3">
                        <p className="mb-2 text-xs font-semibold">
                          Confirm sending Round {String(detail.shared_cart.round_number).padStart(2, "0")} ({detail.shared_cart.item_count} items, ₹{detail.shared_cart.total_amount.toFixed(2)}) to Kitchen?
                        </p>
                        <div className="flex gap-2">
                          <Button className="flex-1" loading={submitOrder.isPending} onClick={() => submitOrder.mutate(detail.table.id)}>
                            <ChefHat className="h-4 w-4" /> Confirm &amp; Send
                          </Button>
                          <Button variant="outline" onClick={() => setConfirmingSubmit(false)}>Cancel</Button>
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </div>

              {detail.orders.length > 0 && (
                <div className="space-y-4">
                  <div>
                    <h3 className="mb-2 text-sm font-bold">Previous Order Rounds</h3>
                    <div className="space-y-2 text-xs">
                      {detail.orders.map((o) => (
                        <div key={o.id} className="flex items-center justify-between rounded border border-[#E9E5DC] px-3 py-2">
                          <span>
                            <strong>Round {String(o.round_number).padStart(2, "0")}</strong> ({o.order_number}) —{" "}
                            {o.items.map((it) => `${it.quantity}x ${it.item_name}`).join(", ")}
                          </span>
                          <Badge tone={o.status === "READY" || o.status === "SERVED" ? "success" : "info"}>{o.status}</Badge>
                        </div>
                      ))}
                    </div>
                  </div>

                  <div className="rounded-lg border border-[#E9E5DC] bg-[#F8F6F1] p-4 space-y-3">
                    <div className="flex items-center justify-between">
                      <h3 className="text-sm font-bold">Collect Payment &amp; Generate Bill</h3>
                      <Button variant="outline" size="sm" onClick={() => loadPaymentQr(detail.table.id)}>
                        <QrCode className="h-4 w-4" /> Show Payment QR
                      </Button>
                    </div>
                    {paymentQrSvg && (
                      <div className="mx-auto flex h-44 w-44 items-center justify-center rounded-md border border-[#E9E5DC] bg-white p-2">
                        <div className="h-full w-full [&>svg]:h-full [&>svg]:w-full" dangerouslySetInnerHTML={{ __html: paymentQrSvg }} />
                      </div>
                    )}
                    <div className="grid grid-cols-2 gap-2">
                      <Button
                        variant="olive"
                        loading={collectPayment.isPending}
                        onClick={() => collectPayment.mutate({ tableId: detail.table.id, method: "UPI_COUNTER" })}
                      >
                        <Smartphone className="h-4 w-4" /> Received via UPI
                      </Button>
                      <Button
                        variant="secondary"
                        loading={collectPayment.isPending}
                        onClick={() => collectPayment.mutate({ tableId: detail.table.id, method: "CASH" })}
                      >
                        <Banknote className="h-4 w-4" /> Received via Cash
                      </Button>
                    </div>
                  </div>
                </div>
              )}

              {(detail.session || detail.table.status !== "AVAILABLE") && (
                <div className="border-t border-[#E9E5DC] pt-3">
                  <Button
                    variant="outline"
                    size="sm"
                    className="w-full text-[#C6534B] border-[#ECC6C3] hover:bg-[#FBEFEE]"
                    loading={resetTable.isPending}
                    onClick={() => resetTable.mutate(detail.table.id)}
                  >
                    <RotateCcw className="h-4 w-4" /> Free &amp; Make Table Available
                  </Button>
                </div>
              )}
            </Card>
          </div>
        )}

        {generatedBill && (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-[2px] p-4">
            <Card className="w-full max-w-md animate-pop-in">
              <div id="printable-bill">
              <div className="mb-3 flex items-center justify-between border-b border-[#E9E5DC] pb-2">
                <div>
                  <h2 className="text-base font-bold">
                    {generatedBill.restaurant_name || "DineOS"} • {generatedBill.invoice_number}
                  </h2>
                  <p className="text-xs text-[#747A75]">
                    Table {generatedBill.table_number} • Paid via {generatedBill.method.replace("_", " ")}
                    {generatedBill.customer_name ? ` • ${generatedBill.customer_name}` : ""}
                    {generatedBill.customer_whatsapp ? ` (${generatedBill.customer_whatsapp})` : ""}
                  </p>
                </div>
                <button className="no-print" onClick={() => setGeneratedBill(null)}><X className="h-5 w-5" /></button>
              </div>
            <div className="divide-y divide-[#E9E5DC] text-sm">
              {generatedBill.line_items.map((it, idx) => (
                <div key={idx} className="flex justify-between py-2">
                  <span>{it.quantity}x {it.item_name}</span>
                  <span className="tabular-nums">₹{it.line_total.toFixed(2)}</span>
                </div>
              ))}
            </div>
            <div className="mt-3 space-y-1 border-t border-[#E9E5DC] pt-3 text-sm tabular-nums">
              <div className="flex justify-between"><span>Subtotal</span><span>₹{generatedBill.subtotal_amount.toFixed(2)}</span></div>
              <div className="flex justify-between text-[#747A75]"><span>CGST + SGST (5%)</span><span>₹{(generatedBill.cgst_amount + generatedBill.sgst_amount).toFixed(2)}</span></div>
              <div className="flex justify-between text-base font-bold"><span>Total Paid</span><span>₹{generatedBill.total_amount.toFixed(2)}</span></div>
            </div>
            <p className="mt-4 hidden text-center text-xs text-[#747A75] print:block">
              Thank you for dining with {generatedBill.restaurant_name || "us"}! • Powered by DineOS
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
                className="inline-flex items-center justify-center gap-1.5 rounded-md border border-[#E9E5DC] bg-white px-3 py-2 text-sm font-semibold text-[#202321] hover:bg-[#F8F6F1]"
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
                    // fallback to opening WhatsApp with direct PDF link
                  }
                  const rawDigits = (generatedBill.customer_whatsapp || "").replace(/\D/g, "");
                  const waNumber = rawDigits.length === 10 ? `91${rawDigits}` : rawDigits;
                  const waBase = waNumber ? `https://wa.me/${waNumber}` : "https://wa.me/";
                  const msg = `${hotel} — Tax Invoice ${generatedBill.invoice_number}\nTable: ${generatedBill.table_number} • Total Paid: ₹${generatedBill.total_amount.toFixed(2)}\nDownload PDF Bill: ${pdfUrl}`;
                  window.open(`${waBase}?text=${encodeURIComponent(msg)}`, "_blank", "noopener,noreferrer");
                }}
                  className="inline-flex items-center justify-center gap-1.5 rounded-md border border-[#32845B] bg-[#EDF6F1] px-3 py-2 text-sm font-semibold text-[#32845B] hover:bg-[#DCF0E4]"
                >
                  <MessageCircle className="h-4 w-4" /> WhatsApp PDF
                </button>
              </div>
            </Card>
          </div>
        )}
      </div>
    </PortalGuard>
  );
}
