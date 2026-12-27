"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Bell,
  CheckCircle2,
  ClipboardList,
  Minus,
  Pencil,
  Plus,
  Radio,
  RefreshCw,
  ShieldAlert,
  UtensilsCrossed,
  Volume2,
  VolumeX,
} from "lucide-react";
import type { OrderStatus } from "@dineos/shared";
import { Button } from "@/components/ui/button";
import { CardModal, SquareActionCard } from "@/components/ui/square-card";
import {
  apiRequest,
  type BranchRecord,
  type BranchServiceRequestRecord,
  type MenuItemRecord,
  type StaffOrderRecord,
  type TableRecord,
} from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { playWaiterReadyChime } from "@/lib/chime";
import { publicEnv } from "@/lib/env";

const STAFF_NEXT_STATUS: Partial<Record<OrderStatus, { next: OrderStatus; label: string }>> = {
  PENDING: { next: "ACCEPTED", label: "Send to Kitchen" },
  ACCEPTED: { next: "PREPARING", label: "Start Preparing" },
  PREPARING: { next: "READY", label: "Mark Ready" },
  READY: { next: "SERVED", label: "Mark Served" },
  SERVED: { next: "COMPLETED", label: "Complete Order" },
};

const STATUS_BADGE: Record<OrderStatus, string> = {
  PENDING: "border-amber-200 bg-amber-50 text-brand-warning",
  ACCEPTED: "border-orange-200 bg-orange-50 text-brand-blue",
  PREPARING: "border-orange-300 bg-orange-50 text-brand-blue-hover",
  READY: "border-green-200 bg-green-50 text-brand-success",
  SERVED: "border-stone-200 bg-stone-50 text-brand-navy",
  COMPLETED: "border-stone-200 bg-stone-100 text-brand-muted",
  CANCELLED: "border-red-200 bg-red-50 text-brand-error",
};

const COLLECTED_STORAGE_KEY = "dineos_waiter_collected_orders_v1";

function loadCollectedSet(): Set<string> {
  try {
    const raw = window.localStorage.getItem(COLLECTED_STORAGE_KEY);
    if (!raw) return new Set();
    const arr = JSON.parse(raw) as string[];
    return new Set(Array.isArray(arr) ? arr : []);
  } catch {
    return new Set();
  }
}

function saveCollectedSet(next: Set<string>) {
  try {
    window.localStorage.setItem(COLLECTED_STORAGE_KEY, JSON.stringify(Array.from(next)));
  } catch {
    // ignore storage errors
  }
}

const PROGRESS_STEPS: Array<{ key: string; label: string }> = [
  { key: "PENDING", label: "Order Placed" },
  { key: "ACCEPTED", label: "Sent to Kitchen" },
  { key: "PREPARING", label: "Kitchen Preparing" },
  { key: "READY", label: "Ready in Kitchen" },
  { key: "COLLECTED", label: "Collected" },
  { key: "SERVED", label: "Served to Table" },
  { key: "COMPLETED", label: "Completed & Paid" },
];

const STATUS_RANK: Record<OrderStatus, number> = {
  PENDING: 0,
  ACCEPTED: 1,
  PREPARING: 2,
  READY: 3,
  SERVED: 5,
  COMPLETED: 6,
  CANCELLED: -1,
};

function badgeLabelFor(status: OrderStatus, isWaiter: boolean, isCollected: boolean): string {
  if (status === "PENDING") return "Pending Review";
  if (isWaiter) {
    if (status === "ACCEPTED") return "Sent to Kitchen";
    if (status === "PREPARING") return "In Kitchen";
    if (status === "READY" && !isCollected) return "Ready! Pickup";
    if (status === "READY" && isCollected) return "Collected";
  }
  return status;
}

export function OrdersBoardPanel({
  allowCancel,
  onCompletePayment,
}: {
  allowCancel: boolean;
  onCompletePayment?: (tableId: string) => void;
}) {
  const { accessToken, user } = useAuth();
  const restaurantId = user?.restaurant_id ?? null;
  const isWaiter = user?.role === "WAITER";

  const [branches, setBranches] = useState<BranchRecord[]>([]);
  const [branchId, setBranchId] = useState("");
  const [orders, setOrders] = useState<StaffOrderRecord[]>([]);
  const [myTableIds, setMyTableIds] = useState<Set<string>>(new Set());
  const [serviceRequests, setServiceRequests] = useState<BranchServiceRequestRecord[]>([]);
  const [collectedIds, setCollectedIds] = useState<Set<string>>(new Set());
  const [wsConnected, setWsConnected] = useState(false);
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [selectedOrder, setSelectedOrder] = useState<StaffOrderRecord | null>(null);
  const [showRequestsModal, setShowRequestsModal] = useState(false);
  const [editingOrder, setEditingOrder] = useState(false);
  const [editQtys, setEditQtys] = useState<Record<string, number>>({});
  const [editNote, setEditNote] = useState("");
  const [menuCatalog, setMenuCatalog] = useState<MenuItemRecord[]>([]);
  const [addMenuItemId, setAddMenuItemId] = useState("");
  const [savingEdit, setSavingEdit] = useState(false);
  const [soundEnabled, setSoundEnabled] = useState(true);
  const prevReadyCountRef = useRef<number>(0);
  const reconnectTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    setCollectedIds(loadCollectedSet());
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

  const loadOrders = useCallback(async () => {
    if (!accessToken || !restaurantId || !branchId) return;
    try {
      const [orderRows, reqRows] = await Promise.all([
        apiRequest<StaffOrderRecord[]>(
          `/restaurants/${restaurantId}/branches/${branchId}/orders`,
          { accessToken },
        ),
        apiRequest<BranchServiceRequestRecord[]>(
          `/restaurants/${restaurantId}/branches/${branchId}/service-requests`,
          { accessToken },
        ),
      ]);
      setOrders(orderRows);
      setServiceRequests(reqRows);
      setSelectedOrder((prev) =>
        prev ? orderRows.find((o) => o.id === prev.id) ?? null : null,
      );

      if (isWaiter) {
        const assigned = await apiRequest<TableRecord[]>(
          `/restaurants/${restaurantId}/branches/${branchId}/waiter/my-tables`,
          { accessToken },
        ).catch(() => []);
        setMyTableIds(new Set(assigned.map((t) => t.id)));
      }
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to load live orders.",
      });
    }
  }, [accessToken, restaurantId, branchId, isWaiter]);

  useEffect(() => {
    void loadBranches();
  }, [loadBranches]);

  useEffect(() => {
    void loadOrders();
  }, [loadOrders]);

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
        void loadOrders();
      };

      socket.onclose = () => {
        if (!active) return;
        setWsConnected(false);
        attempt += 1;
        const delay = Math.min(1000 * 2 ** attempt, 15000);
        reconnectTimer.current = setTimeout(connect, delay);
      };
    };

    connect();
    return () => {
      active = false;
      setWsConnected(false);
      if (reconnectTimer.current) clearTimeout(reconnectTimer.current);
      socket?.close();
    };
  }, [accessToken, restaurantId, branchId, loadOrders]);

  const isMyOrder = useCallback(
    (order: StaffOrderRecord) => {
      if (!isWaiter) return false;
      if (order.assigned_waiter_id && order.assigned_waiter_id === user?.id) return true;
      if (order.table_id && myTableIds.has(order.table_id)) return true;
      return false;
    },
    [isWaiter, user?.id, myTableIds],
  );

  // Ready-for-pickup alert ONLY for the waiter assigned to that table
  const myReadyOrders = useMemo(
    () =>
      isWaiter
        ? orders.filter(
            (o) => o.status === "READY" && !collectedIds.has(o.id) && isMyOrder(o),
          )
        : [],
    [isWaiter, orders, collectedIds, isMyOrder],
  );

  // Chime notification when Kitchen marks an assigned order READY
  useEffect(() => {
    if (!isWaiter) return;
    if (soundEnabled && myReadyOrders.length > prevReadyCountRef.current) {
      playWaiterReadyChime();
    }
    prevReadyCountRef.current = myReadyOrders.length;
  }, [isWaiter, soundEnabled, myReadyOrders.length]);

  const handleTransition = async (orderId: string, nextStatus: OrderStatus, reason?: string) => {
    if (!accessToken || !restaurantId || !branchId) return;
    setNotice(null);
    try {
      await apiRequest(
        `/restaurants/${restaurantId}/branches/${branchId}/orders/${orderId}/status`,
        {
          method: "POST",
          accessToken,
          body: JSON.stringify({ status: nextStatus, reason: reason || null }),
        },
      );
      setNotice({
        type: "success",
        text:
          nextStatus === "ACCEPTED"
            ? "Order reviewed and sent straight to the kitchen!"
            : nextStatus === "SERVED"
              ? "Order marked as served!"
              : `Order updated to ${nextStatus}.`,
      });
      await loadOrders();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to update order status.",
      });
    }
  };

  const handleMarkCollected = (order: StaffOrderRecord) => {
    const next = new Set(collectedIds);
    next.add(order.id);
    setCollectedIds(next);
    saveCollectedSet(next);
    setNotice({
      type: "success",
      text: `${order.order_number} marked Collected from kitchen. You can now tap Mark Served.`,
    });
  };

  const openEditOrder = async (order: StaffOrderRecord) => {
    const initial: Record<string, number> = {};
    for (const line of order.items) {
      initial[line.id] = line.quantity;
    }
    setEditQtys(initial);
    setEditNote(order.special_instructions ?? "");
    setAddMenuItemId("");
    setEditingOrder(true);
    if (menuCatalog.length === 0 && accessToken && restaurantId) {
      const items = await apiRequest<MenuItemRecord[]>(
        `/restaurants/${restaurantId}/menu/items`,
        { accessToken },
      ).catch(() => []);
      setMenuCatalog(items.filter((i) => i.is_available));
    }
  };

  const handleSaveOrderEdit = async () => {
    if (!selectedOrder || !accessToken || !restaurantId || !branchId) return;
    setSavingEdit(true);
    setNotice(null);
    const payloadItems: Array<{
      order_item_id?: string;
      menu_item_id?: string;
      quantity: number;
    }> = selectedOrder.items.map((line) => ({
      order_item_id: line.id,
      quantity: editQtys[line.id] ?? line.quantity,
    }));
    if (addMenuItemId) {
      payloadItems.push({ menu_item_id: addMenuItemId, quantity: 1 });
    }
    try {
      await apiRequest(
        `/restaurants/${restaurantId}/branches/${branchId}/waiter/orders/${selectedOrder.id}/items`,
        {
          method: "PATCH",
          accessToken,
          body: JSON.stringify({
            items: payloadItems,
            special_instructions: editNote,
          }),
        },
      );
      setEditingOrder(false);
      setAddMenuItemId("");
      setNotice({ type: "success", text: `Order ${selectedOrder.order_number} updated.` });
      await loadOrders();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Could not update order.",
      });
    } finally {
      setSavingEdit(false);
    }
  };

  const handleCancelOrder = (order: StaffOrderRecord) => {
    const reason = window.prompt(`Enter cancellation reason for ${order.order_number}:`);
    if (!reason || !reason.trim()) return;
    void handleTransition(order.id, "CANCELLED", reason.trim());
  };

  const handleResolveRequest = async (requestId: string) => {
    if (!accessToken || !restaurantId || !branchId) return;
    try {
      await apiRequest(
        `/restaurants/${restaurantId}/branches/${branchId}/service-requests/${requestId}/resolve`,
        { method: "POST", accessToken },
      );
      setNotice({ type: "success", text: "Service request resolved." });
      await loadOrders();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to resolve request.",
      });
    }
  };

  const isSelectedCollected = selectedOrder ? collectedIds.has(selectedOrder.id) : false;
  const selectedRank = selectedOrder
    ? selectedOrder.status === "READY" && isSelectedCollected
      ? 4
      : STATUS_RANK[selectedOrder.status]
    : -1;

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
          className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-semibold ${
            wsConnected
              ? "border-green-200 bg-green-50 text-brand-success"
              : "border-amber-200 bg-amber-50 text-brand-warning"
          }`}
        >
          <Radio className="h-3.5 w-3.5" aria-hidden="true" />
          {wsConnected ? "Live Connected" : "Reconnecting..."}
        </span>
        {isWaiter ? (
          <Button
            size="sm"
            variant="outline"
            onClick={() => {
              const next = !soundEnabled;
              setSoundEnabled(next);
              if (next) playWaiterReadyChime();
            }}
          >
            {soundEnabled ? (
              <Volume2 className="h-3.5 w-3.5 text-brand-blue" aria-hidden="true" />
            ) : (
              <VolumeX className="h-3.5 w-3.5 text-brand-muted" aria-hidden="true" />
            )}
            {soundEnabled ? "Chime On" : "Muted"}
          </Button>
        ) : null}
      </div>

      {/* Targeted Kitchen-Ready Notification (ONLY for the Waiter assigned to that table) */}
      {myReadyOrders.length > 0 ? (
        <div
          role="alert"
          className="rounded-md border border-green-300 bg-green-50 p-4 text-sm text-green-900"
        >
          <p className="flex items-center gap-2 font-semibold">
            <Bell className="h-4 w-4 text-green-700" aria-hidden="true" />
            Ready in Kitchen for Your Table ({myReadyOrders.length})
          </p>
          <div className="mt-2 flex flex-wrap gap-2">
            {myReadyOrders.map((o) => (
              <button
                key={o.id}
                type="button"
                onClick={() => setSelectedOrder(o)}
                className="rounded-md border border-green-300 bg-white px-3 py-1.5 text-xs font-semibold text-green-800 hover:bg-green-100"
              >
                {o.order_number} — Tap to Collect
              </button>
            ))}
          </div>
        </div>
      ) : null}

      {notice ? (
        <div
          role={notice.type === "error" ? "alert" : "status"}
          className={`flex items-start gap-2.5 rounded-md border px-4 py-3 text-sm ${
            notice.type === "error"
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
          icon={ClipboardList}
          title="Live Orders"
          subtitle={`${orders.length} order(s)`}
          badge={loading ? "Loading" : orders.length === 0 ? "Empty" : "Active"}
          onClick={() => void loadOrders()}
        />
        <SquareActionCard
          icon={Bell}
          title="Requests"
          subtitle={`${serviceRequests.length} open`}
          badge={serviceRequests.length > 0 ? "Action" : "Clear"}
          badgeClassName={
            serviceRequests.length > 0
              ? "border-amber-200 bg-amber-50 text-amber-800"
              : "border-green-200 bg-green-50 text-green-800"
          }
          onClick={() => setShowRequestsModal(true)}
        />
        <SquareActionCard
          icon={RefreshCw}
          title="Refresh"
          subtitle="Sync live orders"
          onClick={() => void loadOrders()}
        />

        {orders.map((order) => {
          const mine = isMyOrder(order);
          const collected = collectedIds.has(order.id);
          return (
            <SquareActionCard
              key={order.id}
              icon={mine ? UtensilsCrossed : ClipboardList}
              title={order.order_number}
              subtitle={`${mine ? "My Table • " : ""}₹${order.total_amount}`}
              badge={badgeLabelFor(order.status, isWaiter, collected)}
              badgeClassName={STATUS_BADGE[order.status]}
              onClick={() => setSelectedOrder(order)}
            />
          );
        })}
      </div>

      <CardModal
        open={showRequestsModal}
        title={`Customer Service Requests (${serviceRequests.length})`}
        onClose={() => setShowRequestsModal(false)}
      >
        {serviceRequests.length === 0 ? (
          <p className="text-sm text-brand-muted">No open waiter, water, or bill requests.</p>
        ) : (
          <div className="space-y-2">
            {serviceRequests.map((req) => (
              <div
                key={req.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-brand-border bg-brand-surface px-3 py-2 text-sm"
              >
                <span className="font-medium text-brand-navy">
                  {req.request_type} request
                  {req.note ? <span className="text-brand-muted"> — {req.note}</span> : null}
                </span>
                <Button size="sm" variant="outline" onClick={() => void handleResolveRequest(req.id)}>
                  Resolve
                </Button>
              </div>
            ))}
          </div>
        )}
      </CardModal>

      <CardModal
        open={Boolean(selectedOrder)}
        title={selectedOrder?.order_number ?? "Order"}
        subtitle={
          selectedOrder
            ? `${isMyOrder(selectedOrder) ? "My Table • " : ""}${selectedOrder.source} • ₹${selectedOrder.total_amount}`
            : undefined
        }
        onClose={() => {
          setEditingOrder(false);
          setSelectedOrder(null);
        }}
      >
        {selectedOrder ? (
          <div className="space-y-4">
            {/* Items (View or Inline Edit) */}
            {editingOrder ? (
              <div className="space-y-3 rounded-md border border-brand-border bg-brand-surface p-3">
                <p className="text-xs font-semibold uppercase text-brand-navy">Edit Order Items</p>
                <ul className="divide-y divide-brand-border text-sm">
                  {selectedOrder.items.map((item) => {
                    const qty = editQtys[item.id] ?? item.quantity;
                    return (
                      <li key={item.id} className="flex items-center justify-between gap-2 py-2">
                        <span className={qty === 0 ? "text-brand-muted line-through" : "text-brand-navy"}>
                          {item.item_name_snapshot}
                        </span>
                        <div className="flex items-center gap-1.5">
                          <button
                            type="button"
                            onClick={() =>
                              setEditQtys((prev) => ({
                                ...prev,
                                [item.id]: Math.max(0, (prev[item.id] ?? item.quantity) - 1),
                              }))
                            }
                            className="inline-flex h-8 w-8 items-center justify-center rounded-md border border-brand-border bg-white text-brand-navy hover:bg-brand-surface"
                            aria-label={`Decrease ${item.item_name_snapshot}`}
                          >
                            <Minus className="h-3.5 w-3.5" />
                          </button>
                          <span className="w-6 text-center text-xs font-semibold text-brand-navy">
                            {qty}
                          </span>
                          <button
                            type="button"
                            onClick={() =>
                              setEditQtys((prev) => ({
                                ...prev,
                                [item.id]: Math.min(99, (prev[item.id] ?? item.quantity) + 1),
                              }))
                            }
                            className="inline-flex h-8 w-8 items-center justify-center rounded-md border border-brand-border bg-white text-brand-navy hover:bg-brand-surface"
                            aria-label={`Increase ${item.item_name_snapshot}`}
                          >
                            <Plus className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      </li>
                    );
                  })}
                </ul>
                {menuCatalog.length > 0 ? (
                  <div>
                    <label
                      htmlFor="waiter-add-dish"
                      className="block text-[11px] font-medium uppercase text-brand-muted"
                    >
                      Add Another Dish
                    </label>
                    <select
                      id="waiter-add-dish"
                      value={addMenuItemId}
                      onChange={(e) => setAddMenuItemId(e.target.value)}
                      className="mt-1 h-10 w-full rounded-md border border-brand-border bg-white px-3 text-sm text-brand-navy"
                    >
                      <option value="">— Select dish to add —</option>
                      {menuCatalog.map((m) => (
                        <option key={m.id} value={m.id}>
                          {m.name} (₹{m.base_price})
                        </option>
                      ))}
                    </select>
                  </div>
                ) : null}
                <div>
                  <label
                    htmlFor="waiter-edit-note"
                    className="block text-[11px] font-medium uppercase text-brand-muted"
                  >
                    Kitchen Note
                  </label>
                  <input
                    id="waiter-edit-note"
                    value={editNote}
                    onChange={(e) => setEditNote(e.target.value)}
                    placeholder="e.g. Less spicy, no onion"
                    className="mt-1 h-10 w-full rounded-md border border-brand-border bg-white px-3 text-sm text-brand-navy"
                  />
                </div>
                <div className="flex justify-end gap-2 pt-1">
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => setEditingOrder(false)}
                  >
                    Cancel
                  </Button>
                  <Button
                    size="sm"
                    disabled={savingEdit}
                    onClick={() => void handleSaveOrderEdit()}
                  >
                    {savingEdit ? "Saving..." : "Save Changes"}
                  </Button>
                </div>
              </div>
            ) : (
              <ul className="divide-y divide-brand-border text-sm">
                {selectedOrder.items.map((item) => (
                  <li key={item.id} className="flex justify-between py-2">
                    <span className="text-brand-navy">
                      {item.quantity}× {item.item_name_snapshot}
                      {item.variant_name_snapshot ? ` (${item.variant_name_snapshot})` : ""}
                    </span>
                    <span className="text-xs text-brand-muted">
                      served {item.served_quantity}/{item.quantity}
                    </span>
                  </li>
                ))}
              </ul>
            )}

            {/* Clear Order Progress Timeline */}
            {selectedOrder.status !== "CANCELLED" ? (
              <div className="rounded-md border border-brand-border bg-brand-surface p-3">
                <p className="text-[11px] font-semibold uppercase text-brand-muted">
                  Order Progress
                </p>
                <ol className="mt-2 space-y-1.5 text-xs">
                  {PROGRESS_STEPS.map((step, idx) => {
                    const done = selectedRank >= idx;
                    return (
                      <li key={step.key} className="flex items-center gap-2">
                        <span
                          className={`inline-block h-2.5 w-2.5 rounded-sm ${
                            done ? "bg-brand-blue" : "bg-brand-border"
                          }`}
                        />
                        <span className={done ? "font-semibold text-brand-navy" : "text-brand-muted"}>
                          {step.label}
                        </span>
                      </li>
                    );
                  })}
                </ol>
              </div>
            ) : (
              <p className="text-xs text-brand-error">
                Cancelled: {selectedOrder.cancellation_reason || "No reason recorded"}
              </p>
            )}

            {/* Actions — Strict Waiter vs Kitchen Separation */}
            <div className="flex flex-wrap gap-2 border-t border-brand-border pt-4">
              {!editingOrder &&
              selectedOrder.status !== "COMPLETED" &&
              selectedOrder.status !== "CANCELLED" ? (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => void openEditOrder(selectedOrder)}
                >
                  <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
                  Edit Order
                </Button>
              ) : null}
              {isWaiter ? (
                <>
                  {selectedOrder.status === "PENDING" ? (
                    <Button
                      size="sm"
                      onClick={() => void handleTransition(selectedOrder.id, "ACCEPTED")}
                    >
                      Send to Kitchen
                    </Button>
                  ) : null}

                  {selectedOrder.status === "ACCEPTED" ||
                  selectedOrder.status === "PREPARING" ? (
                    <div className="flex flex-wrap items-center gap-2">
                      <Button size="sm" disabled>
                        Collected
                      </Button>
                      <span className="text-xs text-brand-muted">
                        Waiting for Kitchen to mark this order Ready.
                      </span>
                    </div>
                  ) : null}

                  {selectedOrder.status === "READY" && !isSelectedCollected ? (
                    <Button size="sm" onClick={() => handleMarkCollected(selectedOrder)}>
                      Collected from Kitchen
                    </Button>
                  ) : null}

                  {selectedOrder.status === "READY" && isSelectedCollected ? (
                    <Button
                      size="sm"
                      onClick={() => void handleTransition(selectedOrder.id, "SERVED")}
                    >
                      Mark Served
                    </Button>
                  ) : null}

                  {selectedOrder.status === "SERVED" ? (
                    <Button
                      size="sm"
                      onClick={() => {
                        if (selectedOrder.table_id && onCompletePayment) {
                          setSelectedOrder(null);
                          onCompletePayment(selectedOrder.table_id);
                        } else {
                          void handleTransition(selectedOrder.id, "COMPLETED");
                        }
                      }}
                    >
                      Complete Order &amp; Collect Payment
                    </Button>
                  ) : null}
                </>
              ) : (
                <>
                  {STAFF_NEXT_STATUS[selectedOrder.status] ? (
                    <Button
                      size="sm"
                      onClick={() =>
                        void handleTransition(
                          selectedOrder.id,
                          STAFF_NEXT_STATUS[selectedOrder.status]!.next,
                        )
                      }
                    >
                      {STAFF_NEXT_STATUS[selectedOrder.status]!.label}
                    </Button>
                  ) : null}
                  {allowCancel &&
                  selectedOrder.status !== "COMPLETED" &&
                  selectedOrder.status !== "CANCELLED" ? (
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => handleCancelOrder(selectedOrder)}
                    >
                      Cancel Order
                    </Button>
                  ) : null}
                </>
              )}
            </div>
          </div>
        ) : null}
      </CardModal>
    </div>
  );
}
