"use client";

import { use, useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import {
  Bell,
  Check,
  Clock,
  Download,
  Minus,
  Plus,
  Receipt,
  RotateCcw,
  Search,
  ShoppingBag,
  Smartphone,
  Sparkles,
  Split,
  Star,
  Trash2,
  Users,
  UtensilsCrossed,
  Wifi,
  X,
} from "lucide-react";
import { Alert, Badge, Button, EmptyState } from "@/components/ui";
import { apiFetch, getWsUrl } from "@/lib/api";

interface Variant { id: string; name: string; price_delta: number; }
interface Modifier { id: string; name: string; price: number; }
interface MenuItem {
  id: string;
  category_id: string;
  name: string;
  description: string | null;
  base_price: number;
  dietary_tag: string;
  is_available: boolean;
  is_bestseller: boolean;
  variants: Variant[];
  modifiers: Modifier[];
}
interface SharedCartItem {
  id: string;
  menu_item_id?: string;
  item_name: string;
  variant_name: string | null;
  unit_price: number;
  line_total: number;
  quantity: number;
  added_by_name: string;
  special_instructions: string | null;
  modified_by_waiter: boolean;
}
interface SharedCart {
  id: string;
  round_number: number;
  status: string;
  subtotal_amount: number;
  tax_amount: number;
  total_amount: number;
  item_count: number;
  items: SharedCartItem[];
}
interface OrderItemSummary {
  id: string;
  menu_item_id?: string | null;
  item_name: string;
  variant_name?: string | null;
  modifiers?: string[];
  quantity: number;
  unit_price?: number;
  line_total: number;
  special_instructions?: string | null;
}
interface OrderSummary {
  id: string;
  order_number: string;
  round_number: number;
  status: string;
  subtotal_amount?: number;
  tax_amount?: number;
  total_amount: number;
  notes?: string | null;
  items: OrderItemSummary[];
}
interface QRContext {
  restaurant: { id: string; name: string; wifi_ssid?: string; wifi_password?: string; upi_vpa?: string | null };
  branch: { id: string; name: string };
  table: { id: string; table_number: string; zone: string | null };
  session: { id: string; status: string };
  waiter?: { id: string; name: string; previous_waiter_name?: string | null } | null;
  guests: { id: string; guest_name: string; whatsapp_number?: string | null; is_host: boolean }[];
  shared_cart: SharedCart;
  service_requests?: { id: string; request_type: string; message: string | null; status: string; created_at: string }[];
  latest_invoice?: { id: string; invoice_number: string; total_amount: number; payment_status: string } | null;
  categories: { id: string; name: string }[];
  menu_items: MenuItem[];
  orders: OrderSummary[];
}

const ORDER_PROGRESS_STEPS = ["PENDING", "ACCEPTED", "PREPARING", "READY", "SERVED"] as const;
const ORDER_PROGRESS_LABELS: Record<string, string> = {
  PENDING: "Sent",
  ACCEPTED: "Accepted",
  PREPARING: "Cooking",
  READY: "Ready",
  SERVED: "Served",
};
const ORDER_STATUS_META: Record<string, { label: string; tone: "success" | "warning" | "error" | "info" | "neutral" }> = {
  PENDING: { label: "Sent to Kitchen", tone: "info" },
  ACCEPTED: { label: "Accepted", tone: "info" },
  PREPARING: { label: "Preparing", tone: "warning" },
  READY: { label: "Ready to Serve", tone: "success" },
  SERVED: { label: "Served", tone: "success" },
  CANCELLED: { label: "Cancelled", tone: "error" },
};

export default function CustomerQRPage({ params }: { params: Promise<{ token: string }> }) {
  const { token } = use(params);
  const queryClient = useQueryClient();

  const [activeTab, setActiveTab] = useState<"menu" | "orders" | "service">("menu");
  const [guestToken, setGuestToken] = useState<string | null>(null);
  const [guestName, setGuestName] = useState<string>("");
  const [joinNameInput, setJoinNameInput] = useState("");
  const [joinWhatsappInput, setJoinWhatsappInput] = useState("");
  const [selectedCategory, setSelectedCategory] = useState<string>("ALL");
  const [dietaryFilter, setDietaryFilter] = useState<"ALL" | "VEG" | "NON_VEG">("ALL");
  const [search, setSearch] = useState("");
  const [reviewOpen, setReviewOpen] = useState(false);
  const [sessionClosed, setSessionClosed] = useState(false);
  const [rating, setRating] = useState(5);
  const [reviewComment, setReviewComment] = useState("");
  const [reviewSubmitted, setReviewSubmitted] = useState(false);
  const [visitCount, setVisitCount] = useState(1);
  const [splitOpen, setSplitOpen] = useState(false);
  const [customizing, setCustomizing] = useState<MenuItem | null>(null);
  const [selectedVariant, setSelectedVariant] = useState<string | undefined>();
  const [selectedMods, setSelectedMods] = useState<string[]>([]);
  const [specialNotes, setSpecialNotes] = useState("");
  const [cartOpen, setCartOpen] = useState(false);
  const [showWifi, setShowWifi] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  const qrQuery = useQuery({
    queryKey: ["qr-portal", token],
    queryFn: () => apiFetch<QRContext>(`/public/qr/${token}`),
    enabled: !sessionClosed,
    staleTime: 60_000,
    refetchOnWindowFocus: false,
  });

  useQuery({
    queryKey: ["qr-portal-state", token],
    queryFn: async () => {
      const state = await apiFetch<QRContext>(`/public/qr/${token}?include_menu=false`);
      queryClient.setQueryData<QRContext>(["qr-portal", token], (prev) =>
        prev
          ? {
              ...prev,
              waiter: state.waiter,
              session: state.session,
              guests: state.guests,
              shared_cart: state.shared_cart,
              service_requests: state.service_requests,
              latest_invoice: state.latest_invoice,
              orders: state.orders,
            }
          : state
      );
      return state;
    },
    enabled: Boolean(qrQuery.data) && !sessionClosed,
    staleTime: 3_000,
    refetchOnWindowFocus: false,
    refetchInterval: 25_000,
  });

  const sessionId = qrQuery.data?.session.id;

  useEffect(() => {
    if (!sessionId) return;
    const saved = localStorage.getItem(`dineos_guest_${sessionId}`);
    if (saved) {
      try {
        const parsed = JSON.parse(saved);
        setGuestToken(parsed.guest_token);
        setGuestName(parsed.guest_name);
        if (parsed.visit_count && parsed.visit_count > 1) setVisitCount(parsed.visit_count);
        return;
      } catch {
        localStorage.removeItem(`dineos_guest_${sessionId}`);
      }
    }
    setGuestToken(null);
    setGuestName("");
    setJoinNameInput("");
    setCartOpen(false);
  }, [sessionId]);

  useEffect(() => {
    if (!sessionId || !guestToken || sessionClosed) return;
    const wsBase = getWsUrl();
    let ws: WebSocket | null = null;
    let invalidateTimer: ReturnType<typeof setTimeout> | null = null;
    let reconnectTimer: ReturnType<typeof setTimeout> | null = null;
    let retryMs = 1000;
    let closedByCleanup = false;

    const connect = () => {
      if (closedByCleanup) return;
      ws = new WebSocket(`${wsBase}/sessions/${sessionId}?guest_token=${encodeURIComponent(guestToken)}`);
      ws.onopen = () => {
        retryMs = 1000;
      };
      ws.onmessage = (event) => {
        let handledLocally = false;
        try {
          const msg = JSON.parse(event.data);
          if (msg?.event === "table.session.closed") {
            handledLocally = true;
            localStorage.removeItem(`dineos_guest_${sessionId}`);
            setSessionClosed(true);
            setGuestToken(null);
            setGuestName("");
            setJoinNameInput("");
            setJoinWhatsappInput("");
            setCartOpen(false);
            setReviewOpen(true);
          } else if (typeof msg?.event === "string" && msg.event.startsWith("cart.item.")) {
            const nextCart = msg?.data?.cart ?? msg?.cart;
            if (nextCart) {
              handledLocally = true;
              queryClient.setQueryData<QRContext>(["qr-portal", token], (prev) =>
                prev ? { ...prev, shared_cart: nextCart } : prev
              );
            }
          }
        } catch {
          // ignore non-JSON frames
        }
        if (handledLocally) return;
        if (invalidateTimer) clearTimeout(invalidateTimer);
        invalidateTimer = setTimeout(() => {
          queryClient.invalidateQueries({ queryKey: ["qr-portal-state", token] });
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
  }, [sessionId, guestToken, sessionClosed, token, queryClient]);

  const joinSession = useMutation({
    mutationFn: ({ name, whatsapp }: { name?: string; whatsapp?: string }) =>
      apiFetch<{ guest_token: string; guest_name: string; whatsapp_number?: string | null; visit_count?: number }>(
        `/public/qr/${token}/join`,
        {
          method: "POST",
          body: JSON.stringify({ guest_name: name || null, whatsapp_number: whatsapp || null }),
        },
      ),
    onSuccess: (res) => {
      if (sessionId) {
        localStorage.setItem(`dineos_guest_${sessionId}`, JSON.stringify(res));
      }
      setGuestToken(res.guest_token);
      setGuestName(res.guest_name);
      if (res.visit_count && res.visit_count > 1) setVisitCount(res.visit_count);
      queryClient.invalidateQueries({ queryKey: ["qr-portal-state", token] });
    },
  });

  const quickAddItem = useMutation({
    mutationFn: ({
      menuItemId,
      variantId,
      modifierIds = [],
      notes,
    }: {
      menuItemId: string;
      variantId?: string | null;
      modifierIds?: string[];
      notes?: string | null;
    }) =>
      apiFetch<SharedCart>(`/public/qr/${token}/cart/items`, {
        method: "POST",
        headers: guestToken ? { "X-Guest-Token": guestToken } : {},
        body: JSON.stringify({
          menu_item_id: menuItemId,
          variant_id: variantId ?? null,
          modifier_ids: modifierIds,
          quantity: 1,
          special_instructions: notes || null,
        }),
      }),
    onMutate: async ({ menuItemId, variantId, modifierIds = [], notes }) => {
      await queryClient.cancelQueries({ queryKey: ["qr-portal", token] });
      const prev = queryClient.getQueryData<QRContext>(["qr-portal", token]);
      if (prev) {
        const menuItem = prev.menu_items.find((m) => m.id === menuItemId);
        if (menuItem) {
          const variant = variantId ? menuItem.variants.find((v) => v.id === variantId) : null;
          const modDelta = modifierIds.reduce((sum, mid) => {
            const mod = menuItem.modifiers.find((m) => m.id === mid);
            return sum + (mod ? mod.price : 0);
          }, 0);
          const unitPrice = menuItem.base_price + (variant ? variant.price_delta : 0) + modDelta;
          const actorName = guestName || "You";
          const nextItems = [...prev.shared_cart.items];
          const existingIdx = nextItems.findIndex(
            (it) =>
              it.menu_item_id === menuItemId &&
              (it.variant_name ?? null) === (variant?.name ?? null) &&
              (it.special_instructions ?? null) === (notes || null) &&
              modifierIds.length === 0
          );
          if (existingIdx >= 0) {
            const cur = nextItems[existingIdx];
            const nextQty = cur.quantity + 1;
            nextItems[existingIdx] = {
              ...cur,
              quantity: nextQty,
              line_total: Number((cur.unit_price * nextQty).toFixed(2)),
            };
          } else {
            nextItems.push({
              id: `temp_${Date.now()}`,
              menu_item_id: menuItemId,
              item_name: menuItem.name,
              variant_name: variant?.name ?? null,
              quantity: 1,
              unit_price: Number(unitPrice.toFixed(2)),
              line_total: Number(unitPrice.toFixed(2)),
              added_by_name: actorName,
              special_instructions: notes || null,
              modified_by_waiter: false,
            });
          }
          const subtotal = nextItems.reduce((sum, it) => sum + it.line_total, 0);
          const itemCount = nextItems.reduce((sum, it) => sum + it.quantity, 0);
          queryClient.setQueryData<QRContext>(["qr-portal", token], {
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
      }
      setCustomizing(null);
      setNotice("Added to shared table cart.");
      return { prev };
    },
    onSuccess: (serverCart) => {
      queryClient.setQueryData<QRContext>(["qr-portal", token], (prev) =>
        prev ? { ...prev, shared_cart: serverCart } : prev
      );
    },
    onError: (err, _vars, ctx) => {
      if (ctx?.prev) queryClient.setQueryData(["qr-portal", token], ctx.prev);
      setNotice(err instanceof Error ? err.message : "Could not add item");
    },
  });

  const updateCartQty = useMutation({
    mutationFn: ({ itemId, quantity }: { itemId: string; quantity: number }) =>
      apiFetch<SharedCart>(`/public/qr/${token}/cart/items/${itemId}`, {
        method: "PATCH",
        headers: guestToken ? { "X-Guest-Token": guestToken } : {},
        body: JSON.stringify({ quantity }),
      }),
    onMutate: async ({ itemId, quantity }) => {
      await queryClient.cancelQueries({ queryKey: ["qr-portal", token] });
      const prev = queryClient.getQueryData<QRContext>(["qr-portal", token]);
      if (prev) {
        const nextItems = prev.shared_cart.items
          .map((it) =>
            it.id === itemId
              ? { ...it, quantity, line_total: Number((it.unit_price * quantity).toFixed(2)) }
              : it
          )
          .filter((it) => it.quantity > 0);
        const subtotal = nextItems.reduce((sum, it) => sum + it.line_total, 0);
        const itemCount = nextItems.reduce((sum, it) => sum + it.quantity, 0);
        queryClient.setQueryData<QRContext>(["qr-portal", token], {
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
    onSuccess: (serverCart) => {
      queryClient.setQueryData<QRContext>(["qr-portal", token], (prev) =>
        prev ? { ...prev, shared_cart: serverCart } : prev
      );
    },
    onError: (_err, _vars, ctx) => {
      if (ctx?.prev) queryClient.setQueryData(["qr-portal", token], ctx.prev);
    },
  });

  const callService = useMutation({
    mutationFn: ({ requestType, message }: { requestType: "WAITER_CALL" | "BILL_REQUEST" | "WATER_CUTLERY"; message?: string }) =>
      apiFetch<{ id: string; request_type: string; message: string | null; status: string; created_at: string }>(
        `/public/qr/${token}/service-requests`,
        {
          method: "POST",
          body: JSON.stringify({ request_type: requestType, message: message || null }),
        }
      ),
    onMutate: async (vars) => {
      await queryClient.cancelQueries({ queryKey: ["qr-portal", token] });
      const prev = queryClient.getQueryData<QRContext>(["qr-portal", token]);
      setNotice(
        vars.requestType === "BILL_REQUEST"
          ? "Bill requested. Your waiter will bring your consolidated bill."
          : `${vars.message || "Waiter"} requested. Assistance is on the way.`
      );
      if (prev) {
        queryClient.setQueryData<QRContext>(["qr-portal", token], {
          ...prev,
          service_requests: [
            ...(prev.service_requests ?? []),
            {
              id: `temp_${Date.now()}`,
              request_type: vars.requestType,
              message: vars.message || null,
              status: "OPEN",
              created_at: new Date().toISOString(),
            },
          ],
        });
      }
      return { prev };
    },
    onSuccess: (created) => {
      queryClient.setQueryData<QRContext>(["qr-portal", token], (prev) =>
        prev
          ? {
              ...prev,
              service_requests: [
                ...(prev.service_requests ?? []).filter((r) => !r.id.startsWith("temp_")),
                created,
              ],
            }
          : prev
      );
    },
    onError: (err, _vars, ctx) => {
      if (ctx?.prev) queryClient.setQueryData(["qr-portal", token], ctx.prev);
      setNotice(err instanceof Error ? err.message : "Could not send request");
    },
  });

  const submitReview = useMutation({
    mutationFn: () =>
      apiFetch(`/public/qr/${token}/reviews`, {
        method: "POST",
        body: JSON.stringify({ rating, comment: reviewComment.trim() || null }),
      }),
    onSuccess: () => {
      setReviewSubmitted(true);
      setReviewOpen(false);
      setNotice("Thank you for your feedback!");
    },
  });

  const filteredItems = useMemo(() => {
    if (!qrQuery.data) return [];
    return qrQuery.data.menu_items.filter((item) => {
      const matchesCat = selectedCategory === "ALL" || item.category_id === selectedCategory;
      const matchesDiet =
        dietaryFilter === "ALL" ||
        (dietaryFilter === "VEG" && item.dietary_tag !== "NON_VEG") ||
        (dietaryFilter === "NON_VEG" && item.dietary_tag === "NON_VEG");
      const matchesSearch =
        !search.trim() ||
        item.name.toLowerCase().includes(search.toLowerCase()) ||
        (item.description || "").toLowerCase().includes(search.toLowerCase());
      return matchesCat && matchesDiet && matchesSearch;
    });
  }, [qrQuery.data, selectedCategory, dietaryFilter, search]);

  if (qrQuery.isLoading) {
    return (
      <div className="min-h-screen bg-[#F4F5F7] p-4">
        <div className="mx-auto max-w-md space-y-3">
          <div className="h-16 animate-pulse rounded-2xl bg-zinc-200" />
          <div className="h-28 animate-pulse rounded-2xl bg-zinc-200" />
          <div className="h-24 animate-pulse rounded-2xl bg-zinc-200" />
        </div>
      </div>
    );
  }

  if (qrQuery.isError || !qrQuery.data) {
    return (
      <div className="mx-auto max-w-md p-6">
        <Alert
          type="error"
          message={qrQuery.error instanceof Error ? qrQuery.error.message : "Invalid or expired QR code"}
          onRetry={() => qrQuery.refetch()}
        />
      </div>
    );
  }

  const data = qrQuery.data;
  const cart = data.shared_cart;

  const findCartMatch = (itemName: string) =>
    cart.items.find((ci) => ci.item_name === itemName && !ci.variant_name);

  if (sessionClosed && !reviewOpen) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F4F5F7] p-6 text-zinc-900">
        <div className="w-full max-w-md rounded-2xl border border-zinc-200 bg-white p-6 text-center shadow-lg">
          <h1 className="text-lg font-bold">{data.restaurant.name}</h1>
          <p className="mt-1 text-sm text-zinc-600">
            Thank you for dining at Table {data.table.table_number}! Your session has been closed.
          </p>
          <Button
            className="mt-5 w-full"
            onClick={() => {
              setSessionClosed(false);
              queryClient.invalidateQueries({ queryKey: ["qr-portal", token] });
            }}
          >
            Start New Visit
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#F4F5F7] pb-36 text-zinc-900">
      {/* Sleek Dark App Header */}
      <header className="sticky top-0 z-20 border-b border-white/10 bg-[#171614]/95 backdrop-blur-xl px-4 py-3.5 text-white">
        <div className="mx-auto flex max-w-lg items-center justify-between gap-2">
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <h1 className="truncate text-base font-bold tracking-tight text-white">{data.restaurant.name}</h1>
              <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-emerald-500/15 px-2 py-0.5 text-[10px] font-semibold text-emerald-300">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" /> Live
              </span>
            </div>
            <p className="mt-0.5 truncate text-xs text-zinc-400">
              {data.branch.name} • Table {data.table.table_number}
              {guestName ? ` • ${guestName}` : ""}
            </p>
          </div>
          <div className="flex shrink-0 items-center gap-1.5">
            {visitCount > 1 && (
              <span className="hidden sm:inline-flex items-center gap-1 rounded-full bg-blue-500/15 px-2.5 py-1 text-[10px] font-semibold text-indigo-300">
                <Sparkles className="h-3 w-3" /> #{visitCount}
              </span>
            )}
            <button
              onClick={() => setShowWifi(!showWifi)}
              className="inline-flex items-center gap-1 rounded-xl border border-white/15 bg-white/5 px-2.5 py-1.5 text-xs font-semibold text-zinc-200 hover:bg-white/10"
            >
              <Wifi className="h-3.5 w-3.5 text-[#C84B31]" /> Wi-Fi
            </button>
          </div>
        </div>
        <AnimatePresence>
          {showWifi && (
            <motion.div
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: "auto" }}
              exit={{ opacity: 0, height: 0 }}
              className="mx-auto mt-2.5 max-w-lg overflow-hidden rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-xs text-zinc-300"
            >
              Network: <strong className="text-white">{data.restaurant.wifi_ssid || "Ask staff for Wi-Fi"}</strong>
              {data.restaurant.wifi_password ? ` • Password: ${data.restaurant.wifi_password}` : ""}
            </motion.div>
          )}
        </AnimatePresence>
      </header>

      <main className="mx-auto max-w-lg space-y-4 px-4 pt-4">
        {notice && <Alert type="success" message={notice} />}

        {/* Compact Table Session Bar */}
        <div className="flex items-center justify-between rounded-2xl border border-zinc-200 bg-white px-4 py-2.5 shadow-xs">
          <div className="flex items-center gap-2 text-xs">
            <span className="flex h-7 w-7 items-center justify-center rounded-full bg-emerald-50 text-emerald-700">
              <Users className="h-3.5 w-3.5" />
            </span>
            <div>
              <div className="font-semibold text-zinc-900">
                Table {data.table.table_number} • {data.guests.length} {data.guests.length === 1 ? "Guest" : "Guests"}
              </div>
              {data.guests.length > 0 && (
                <div className="text-[11px] text-zinc-500 truncate max-w-[200px]">
                  {data.guests.map((g) => g.guest_name).join(", ")}
                </div>
              )}
              {data.waiter && (
                <div className="mt-0.5 text-[11px] font-medium text-emerald-700">
                  Your Waiter: <strong>{data.waiter.name}</strong>
                  {data.waiter.previous_waiter_name ? (
                    <span className="text-zinc-500"> (Transferred from {data.waiter.previous_waiter_name})</span>
                  ) : null}
                </div>
              )}
            </div>
          </div>
          <Badge tone="neutral">{data.session.status}</Badge>
        </div>

        {/* TAB 1: MENU */}
        {activeTab === "menu" && (
          <motion.div
            key="tab-menu"
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            className="space-y-3.5"
          >
            {/* Search + Veg/Non-Veg Pill Toggle */}
            <div className="flex items-center gap-2">
              <div className="relative flex-1">
                <Search className="absolute left-3 top-2.5 h-4 w-4 text-zinc-400" />
                <input
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search dishes..."
                  className="h-10 w-full rounded-xl border border-zinc-200 bg-white pl-9 pr-3 text-sm shadow-xs focus:border-[#C84B31] focus:outline-none"
                />
              </div>
              <div className="flex shrink-0 rounded-xl border border-zinc-200 bg-white p-1 text-xs font-semibold shadow-xs">
                {(["ALL", "VEG", "NON_VEG"] as const).map((df) => (
                  <button
                    key={df}
                    onClick={() => setDietaryFilter(df)}
                    className={`rounded-lg px-2.5 py-1.5 transition-colors ${
                      dietaryFilter === df
                        ? df === "NON_VEG"
                          ? "bg-rose-600 text-white"
                          : "bg-emerald-600 text-white"
                        : "text-zinc-600 hover:bg-zinc-100"
                    }`}
                  >
                    {df === "ALL" ? "All" : df === "VEG" ? "Veg" : "Non-Veg"}
                  </button>
                ))}
              </div>
            </div>

            {/* Category Pills */}
            <div className="flex gap-2 overflow-x-auto pb-1">
              <button
                onClick={() => setSelectedCategory("ALL")}
                className={`shrink-0 rounded-full px-4 py-1.5 text-xs font-semibold transition-all active:scale-95 ${
                  selectedCategory === "ALL"
                    ? "bg-blue-600 text-white shadow-sm"
                    : "border border-zinc-200 bg-white text-zinc-700 hover:bg-zinc-100"
                }`}
              >
                All Dishes
              </button>
              {data.categories.map((cat) => (
                <button
                  key={cat.id}
                  onClick={() => setSelectedCategory(cat.id)}
                  className={`shrink-0 rounded-full px-4 py-1.5 text-xs font-semibold transition-all active:scale-95 ${
                    selectedCategory === cat.id
                      ? "bg-blue-600 text-white shadow-sm"
                      : "border border-zinc-200 bg-white text-zinc-700 hover:bg-zinc-100"
                  }`}
                >
                  {cat.name}
                </button>
              ))}
            </div>

            {/* Dish Cards (Zero Photos, Inline Stepper) */}
            {filteredItems.length === 0 ? (
              <EmptyState title="No dishes match" description="Try clearing your search or selecting another category." />
            ) : (
              <div className="space-y-2.5">
                {filteredItems.map((item) => {
                  const hasOptions = item.variants.length > 0 || item.modifiers.length > 0;
                  const cartMatch = !hasOptions ? findCartMatch(item.name) : undefined;
                  return (
                    <div
                      key={item.id}
                      className="flex items-center justify-between gap-3 rounded-2xl border border-zinc-200 bg-white p-4 shadow-xs transition-all hover:border-[#C84B31]/40"
                    >
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-2">
                          <span
                            className={`inline-flex h-3.5 w-3.5 shrink-0 items-center justify-center rounded-sm border ${
                              item.dietary_tag === "NON_VEG" ? "border-rose-600" : "border-emerald-600"
                            }`}
                          >
                            <span
                              className={`h-1.5 w-1.5 rounded-full ${
                                item.dietary_tag === "NON_VEG" ? "bg-rose-600" : "bg-emerald-600"
                              }`}
                            />
                          </span>
                          <span className="font-semibold text-zinc-900 truncate">{item.name}</span>
                          {item.is_bestseller && <Badge tone="success">Bestseller</Badge>}
                        </div>
                        {item.description && (
                          <p className="mt-1 line-clamp-2 text-xs text-zinc-500">{item.description}</p>
                        )}
                        <p className="mt-2 text-sm font-bold tabular-nums text-zinc-900">
                          ₹{item.base_price.toFixed(2)}
                        </p>
                      </div>

                      <div className="shrink-0">
                        {!item.is_available ? (
                          <span className="rounded-xl bg-zinc-100 px-3 py-2 text-xs font-semibold text-zinc-400">
                            Sold Out
                          </span>
                        ) : cartMatch ? (
                          <div className="inline-flex items-center gap-2 rounded-xl border border-[#C84B31] bg-[#FFF5EF] px-2 py-1">
                            <button
                              onClick={() => updateCartQty.mutate({ itemId: cartMatch.id, quantity: cartMatch.quantity - 1 })}
                              className="flex h-6 w-6 items-center justify-center rounded-lg bg-white text-[#C84B31] shadow-xs active:scale-90"
                            >
                              <Minus className="h-3.5 w-3.5" />
                            </button>
                            <span className="w-4 text-center text-xs font-bold tabular-nums text-zinc-900">
                              {cartMatch.quantity}
                            </span>
                            <button
                              onClick={() => updateCartQty.mutate({ itemId: cartMatch.id, quantity: cartMatch.quantity + 1 })}
                              className="flex h-6 w-6 items-center justify-center rounded-lg bg-[#C84B31] text-white shadow-xs active:scale-90"
                            >
                              <Plus className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        ) : (
                          <button
                            onClick={() => {
                              if (hasOptions) {
                                setCustomizing(item);
                                setSelectedVariant(item.variants[0]?.id);
                                setSelectedMods([]);
                                setSpecialNotes("");
                              } else {
                                quickAddItem.mutate({ menuItemId: item.id });
                              }
                            }}
                            className="rounded-xl border border-[#C84B31]/30 bg-[#FFF5EF] px-4 py-2 text-xs font-bold text-[#C84B31] transition-all hover:bg-[#C84B31] hover:text-white active:scale-95"
                          >
                            + Add{hasOptions ? " •" : ""}
                          </button>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </motion.div>
        )}

        {/* TAB 2: ORDERS & BILL */}
        {activeTab === "orders" && (
          <motion.div
            key="tab-orders"
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            className="space-y-4"
          >
            {data.orders.length === 0 ? (
              <div className="rounded-2xl border border-zinc-200 bg-white p-8 text-center">
                <EmptyState
                  title="No confirmed orders yet"
                  description="Add dishes from the Menu tab and your waiter will fire them to the kitchen."
                />
                <Button className="mt-4" onClick={() => setActiveTab("menu")}>
                  Browse Menu
                </Button>
              </div>
            ) : (
              <div className="rounded-2xl border border-zinc-200 bg-white p-4 shadow-xs">
                <div className="mb-3 flex items-center justify-between border-b border-zinc-100 pb-3">
                  <div>
                    <h2 className="text-sm font-bold text-zinc-900">Your Placed Orders ({data.orders.length})</h2>
                    <p className="text-[11px] text-zinc-500">Live kitchen progress &amp; itemized bill</p>
                  </div>
                  <div className="flex items-center gap-2.5">
                    {!reviewSubmitted && (
                      <button
                        onClick={() => setReviewOpen(true)}
                        className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-blue-50 px-2.5 py-1 text-[11px] font-semibold text-blue-800"
                      >
                        <Star className="h-3 w-3 fill-amber-400 text-amber-500" /> Rate
                      </button>
                    )}
                    <div className="text-right">
                      <span className="block text-[10px] uppercase text-zinc-400">Total</span>
                      <span className="text-base font-bold tabular-nums text-zinc-900">
                        ₹{data.orders.reduce((sum, o) => sum + o.total_amount, 0).toFixed(2)}
                      </span>
                    </div>
                  </div>
                </div>

                <div className="space-y-3">
                  {data.orders.map((o) => {
                    const statusMeta = ORDER_STATUS_META[o.status] ?? { label: o.status, tone: "info" as const };
                    return (
                      <div key={o.id} className="rounded-xl border border-zinc-200 bg-zinc-50/70 p-3">
                        <div className="mb-2 flex items-center justify-between gap-2">
                          <span className="font-mono text-xs font-semibold text-zinc-900">
                            Round {String(o.round_number).padStart(2, "0")} • {o.order_number}
                          </span>
                          <div className="flex items-center gap-1.5">
                            {(o.status === "ACCEPTED" || o.status === "PREPARING") && (
                              <span className="inline-flex items-center gap-1 rounded-full bg-blue-100 px-2 py-0.5 text-[10px] font-semibold text-blue-800">
                                <Clock className="h-2.5 w-2.5" /> ~12-15m
                              </span>
                            )}
                            <Badge tone={statusMeta.tone}>{statusMeta.label}</Badge>
                          </div>
                        </div>

                        {o.status !== "CANCELLED" && (
                          <div className="mb-2.5 grid grid-cols-5 gap-1">
                            {ORDER_PROGRESS_STEPS.map((step, idx) => {
                              const activeIdx = ORDER_PROGRESS_STEPS.indexOf(o.status as (typeof ORDER_PROGRESS_STEPS)[number]);
                              const reached = activeIdx >= idx;
                              const isCurrent = activeIdx === idx && o.status !== "SERVED";
                              return (
                                <div key={step} className="text-center">
                                  <div
                                    className={`h-1.5 rounded-full transition-all duration-500 ${
                                      isCurrent ? "bg-[#C84B31] animate-pulse" : reached ? "bg-emerald-600" : "bg-zinc-200"
                                    }`}
                                  />
                                  <span
                                    className={`mt-1 block text-[10px] ${
                                      isCurrent ? "font-bold text-[#C84B31]" : reached ? "font-semibold text-zinc-900" : "text-zinc-400"
                                    }`}
                                  >
                                    {ORDER_PROGRESS_LABELS[step]}
                                  </span>
                                </div>
                              );
                            })}
                          </div>
                        )}

                        <ul className="space-y-1.5 border-t border-zinc-200 pt-2 text-xs">
                          {o.items.map((item) => (
                            <li key={item.id} className="flex items-start justify-between gap-2">
                              <div className="min-w-0 flex-1">
                                <span className="font-semibold text-zinc-900">
                                  {item.quantity}× {item.item_name}
                                </span>
                                {item.variant_name && <span className="ml-1 text-[11px] text-zinc-500">({item.variant_name})</span>}
                                {item.modifiers && item.modifiers.length > 0 && (
                                  <p className="text-[11px] text-zinc-500">+ {item.modifiers.join(", ")}</p>
                                )}
                              </div>
                              <div className="flex shrink-0 items-center gap-2">
                                {item.menu_item_id && (
                                  <button
                                    onClick={() => quickAddItem.mutate({ menuItemId: item.menu_item_id! })}
                                    className="inline-flex items-center gap-1 rounded-md border border-zinc-200 bg-white px-2 py-0.5 text-[10px] font-semibold text-emerald-700 hover:border-emerald-500"
                                  >
                                    <RotateCcw className="h-2.5 w-2.5" /> Again
                                  </button>
                                )}
                                <span className="font-semibold tabular-nums text-zinc-900">₹{item.line_total.toFixed(2)}</span>
                              </div>
                            </li>
                          ))}
                        </ul>
                      </div>
                    );
                  })}
                </div>

                <div className="mt-4 flex flex-wrap gap-2 border-t border-zinc-100 pt-3">
                  <button
                    onClick={() => setSplitOpen((v) => !v)}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-zinc-200 bg-zinc-50 px-3 py-2 text-xs font-semibold text-zinc-800 hover:bg-zinc-100"
                  >
                    <Split className="h-3.5 w-3.5 text-emerald-700" /> Split Bill
                  </button>
                  {data.restaurant.upi_vpa && (
                    <a
                      href={`upi://pay?pa=${encodeURIComponent(data.restaurant.upi_vpa)}&pn=${encodeURIComponent(data.restaurant.name)}&am=${data.orders.reduce((s, o) => s + o.total_amount, 0).toFixed(2)}&cu=INR&tn=${encodeURIComponent(`Table-${data.table.table_number}`)}`}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-3 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
                    >
                      <Smartphone className="h-3.5 w-3.5" /> Pay via UPI
                    </a>
                  )}
                  {data.latest_invoice && (
                    <a
                      href={`${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1"}/public/qr/invoices/${data.latest_invoice.id}/pdf`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1.5 rounded-xl border border-emerald-600 bg-emerald-50 px-3 py-2 text-xs font-semibold text-emerald-700"
                    >
                      <Download className="h-3.5 w-3.5" /> Download PDF Bill
                    </a>
                  )}
                </div>

                {splitOpen && (
                  <div className="mt-3 rounded-xl border border-zinc-200 bg-zinc-50 p-3 text-xs">
                    <div className="flex justify-between font-semibold">
                      <span>Even Split ({Math.max(1, data.guests.length)} guests):</span>
                      <span className="tabular-nums text-emerald-700">
                        ₹{(data.orders.reduce((s, o) => s + o.total_amount, 0) / Math.max(1, data.guests.length)).toFixed(2)} / person
                      </span>
                    </div>
                  </div>
                )}
              </div>
            )}
          </motion.div>
        )}

        {/* TAB 3: SERVICE & BILL */}
        {activeTab === "service" && (
          <motion.div
            key="tab-service"
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            className="space-y-4"
          >
            <div className="rounded-2xl border border-zinc-200 bg-white p-4 shadow-xs">
              <h2 className="text-sm font-bold text-zinc-900">1-Tap Table Service</h2>
              <p className="mt-0.5 text-xs text-zinc-500">Tap any request below to notify your waiter instantly.</p>
              {data.waiter && (
                <div className="mt-2.5 rounded-xl border border-emerald-200 bg-emerald-50/70 px-3 py-2 text-xs text-emerald-900">
                  Your Waiter: <strong>{data.waiter.name}</strong>
                  {data.waiter.previous_waiter_name ? (
                    <span className="block text-[11px] text-emerald-700">
                      Transferred from {data.waiter.previous_waiter_name} → {data.waiter.name}
                    </span>
                  ) : null}
                </div>
              )}
              <div className="mt-3 grid grid-cols-2 gap-2.5">
                {[
                  { label: "Call Waiter", type: "WAITER_CALL" as const },
                  { label: "Water", type: "WATER_CUTLERY" as const },
                  { label: "Cutlery & Napkins", type: "WATER_CUTLERY" as const },
                  { label: "Clean Table", type: "WATER_CUTLERY" as const },
                ].map((btn) => (
                  <button
                    key={btn.label}
                    onClick={() => callService.mutate({ requestType: btn.type, message: btn.label })}
                    className="flex items-center gap-2.5 rounded-xl border border-zinc-200 bg-zinc-50 p-3.5 text-left text-xs font-semibold text-zinc-900 transition-all hover:border-[#C84B31] hover:bg-[#FFF5EF] active:scale-95"
                  >
                    <Bell className="h-4 w-4 text-[#C84B31]" />
                    {btn.label}
                  </button>
                ))}
              </div>
              <button
                onClick={() => callService.mutate({ requestType: "BILL_REQUEST", message: "Bill" })}
                className="mt-3 flex w-full items-center justify-center gap-2 rounded-xl bg-[#171614] py-3 text-sm font-semibold text-white transition-all hover:bg-zinc-800 active:scale-[0.98]"
              >
                <Receipt className="h-4 w-4 text-[#C84B31]" /> Request Final Bill
              </button>

              {data.service_requests && data.service_requests.length > 0 && (
                <div className="mt-4 space-y-1.5 border-t border-zinc-100 pt-3">
                  <div className="text-[11px] font-semibold uppercase text-zinc-400">Active Requests</div>
                  <div className="flex flex-wrap gap-1.5">
                    {data.service_requests.map((sr) => (
                      <Badge key={sr.id} tone="warning">
                        {sr.message || sr.request_type.replace("_", " ")} • {sr.status === "ACKNOWLEDGED" ? "On the way" : "Requested"}
                      </Badge>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </motion.div>
        )}
      </main>

      {/* Floating Shared Cart Bar (above bottom navigation) */}
      <AnimatePresence>
        {cart.item_count > 0 && (
          <motion.div
            initial={{ y: 30, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            exit={{ y: 30, opacity: 0 }}
            className="fixed bottom-16 left-0 right-0 z-30 px-4 pb-2"
          >
            <div className="mx-auto flex max-w-lg items-center justify-between rounded-2xl border border-white/10 bg-[#171614]/95 px-4 py-3 text-white shadow-2xl backdrop-blur-xl">
              <div>
                <div className="text-[11px] text-zinc-400">Shared Table Cart • {cart.item_count} items</div>
                <div className="text-sm font-bold tabular-nums">₹{cart.total_amount.toFixed(2)} (incl. GST)</div>
              </div>
              <Button size="sm" onClick={() => setCartOpen(true)}>
                <ShoppingBag className="h-4 w-4" /> Review Cart
              </Button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Native-Style 3-Tab Bottom Navigation */}
      <nav className="fixed bottom-0 left-0 right-0 z-30 border-t border-zinc-200 bg-white/95 backdrop-blur-xl">
        <div className="mx-auto grid max-w-lg grid-cols-3 text-xs font-semibold">
          {[
            { id: "menu", label: "Menu", icon: UtensilsCrossed },
            { id: "orders", label: `Orders (${data.orders.length})`, icon: Receipt },
            { id: "service", label: "Service & Bill", icon: Bell },
          ].map((t) => {
            const Icon = t.icon;
            const active = activeTab === t.id;
            return (
              <button
                key={t.id}
                onClick={() => setActiveTab(t.id as typeof activeTab)}
                className={`relative flex flex-col items-center gap-1 py-2.5 transition-colors ${
                  active ? "text-[#C84B31]" : "text-zinc-500 hover:text-zinc-800"
                }`}
              >
                {active && (
                  <motion.span
                    layoutId="qr-tab-indicator"
                    className="absolute top-0 h-0.5 w-10 rounded-full bg-[#C84B31]"
                  />
                )}
                <Icon className="h-4 w-4" />
                <span className="text-[11px]">{t.label}</span>
              </button>
            );
          })}
        </div>
      </nav>

      {/* Join Table Modal (Name + WhatsApp Number) */}
      <AnimatePresence>
        {!guestToken && (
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
              className="w-full max-w-sm rounded-2xl bg-white p-6 shadow-2xl"
            >
              <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-2.5 py-1 text-[11px] font-semibold text-emerald-700">
                Table {data.table.table_number} • {data.restaurant.name}
              </span>
              <h2 className="mt-3 text-lg font-bold text-zinc-900">Welcome! Ready to order?</h2>
              <p className="mt-1 text-xs text-zinc-500">
                Enter your name and WhatsApp number so we can send your PDF bill right after your meal.
              </p>
              <input
                value={joinNameInput}
                onChange={(e) => setJoinNameInput(e.target.value)}
                placeholder="Your name (e.g. Rahul)"
                className="mt-3.5 h-10 w-full rounded-xl border border-zinc-200 px-3 text-sm focus:border-[#C84B31] focus:outline-none"
              />
              <input
                type="tel"
                value={joinWhatsappInput}
                onChange={(e) => setJoinWhatsappInput(e.target.value)}
                placeholder="WhatsApp number (e.g. 9876543210)"
                className="mt-2.5 h-10 w-full rounded-xl border border-zinc-200 px-3 text-sm focus:border-[#C84B31] focus:outline-none"
              />
              <div className="mt-4 flex gap-2">
                <Button
                  className="flex-1 rounded-xl"
                  loading={joinSession.isPending}
                  onClick={() => joinSession.mutate({ name: joinNameInput, whatsapp: joinWhatsappInput })}
                >
                  Start Ordering
                </Button>
                <Button
                  variant="outline"
                  className="rounded-xl"
                  loading={joinSession.isPending}
                  onClick={() => joinSession.mutate({ name: "", whatsapp: joinWhatsappInput })}
                >
                  Guest
                </Button>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Customize Dish Bottom Sheet */}
      <AnimatePresence>
        {customizing && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-40 flex items-end justify-center bg-black/50 backdrop-blur-xs sm:items-center sm:p-4"
          >
            <motion.div
              initial={{ y: 40, opacity: 0 }}
              animate={{ y: 0, opacity: 1 }}
              exit={{ y: 40, opacity: 0 }}
              className="w-full max-w-md rounded-t-2xl bg-white p-5 shadow-2xl sm:rounded-2xl"
            >
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-base font-bold text-zinc-900">{customizing.name}</h2>
                <button onClick={() => setCustomizing(null)}><X className="h-5 w-5 text-zinc-500" /></button>
              </div>
              {customizing.variants.length > 0 && (
                <div className="mb-3 space-y-1.5">
                  <p className="text-xs font-semibold text-zinc-500">Choose Variant</p>
                  {customizing.variants.map((v) => (
                    <label key={v.id} className="flex items-center justify-between rounded-xl border border-zinc-200 px-3 py-2 text-sm">
                      <span className="flex items-center gap-2">
                        <input type="radio" checked={selectedVariant === v.id} onChange={() => setSelectedVariant(v.id)} />
                        {v.name}
                      </span>
                      <span className="tabular-nums font-semibold">+₹{v.price_delta.toFixed(2)}</span>
                    </label>
                  ))}
                </div>
              )}
              {customizing.modifiers.length > 0 && (
                <div className="mb-3 space-y-1.5">
                  <p className="text-xs font-semibold text-zinc-500">Add-ons</p>
                  {customizing.modifiers.map((m) => {
                    const checked = selectedMods.includes(m.id);
                    return (
                      <label key={m.id} className="flex items-center justify-between rounded-xl border border-zinc-200 px-3 py-2 text-sm">
                        <span className="flex items-center gap-2">
                          <input
                            type="checkbox"
                            checked={checked}
                            onChange={() =>
                              setSelectedMods((prev) => (checked ? prev.filter((id) => id !== m.id) : [...prev, m.id]))
                            }
                          />
                          {m.name}
                        </span>
                        <span className="tabular-nums font-semibold">+₹{m.price.toFixed(2)}</span>
                      </label>
                    );
                  })}
                </div>
              )}
              <input
                value={specialNotes}
                onChange={(e) => setSpecialNotes(e.target.value)}
                placeholder="Special instructions (e.g. less spicy)..."
                className="mb-4 h-10 w-full rounded-xl border border-zinc-200 px-3 text-sm"
              />
              <Button
                className="w-full rounded-xl"
                loading={quickAddItem.isPending}
                onClick={() =>
                  quickAddItem.mutate({
                    menuItemId: customizing.id,
                    variantId: selectedVariant,
                    modifierIds: selectedMods,
                    notes: specialNotes.trim() || null,
                  })
                }
              >
                <Check className="h-4 w-4" /> Add to Shared Cart
              </Button>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Shared Cart Bottom Sheet */}
      <AnimatePresence>
        {cartOpen && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-40 flex items-end justify-center bg-black/50 backdrop-blur-xs sm:items-center sm:p-4"
          >
            <motion.div
              initial={{ y: 40, opacity: 0 }}
              animate={{ y: 0, opacity: 1 }}
              exit={{ y: 40, opacity: 0 }}
              className="max-h-[85vh] w-full max-w-md overflow-y-auto rounded-t-2xl bg-white p-5 shadow-2xl sm:rounded-2xl"
            >
              <div className="mb-3 flex items-center justify-between border-b border-zinc-100 pb-2">
                <div>
                  <h2 className="text-base font-bold text-zinc-900">Shared Table Cart</h2>
                  <p className="text-xs text-zinc-500">Round {String(cart.round_number).padStart(2, "0")} • Waiter confirms before kitchen</p>
                </div>
                <button onClick={() => setCartOpen(false)}><X className="h-5 w-5 text-zinc-500" /></button>
              </div>
              <div className="divide-y divide-zinc-100">
                {cart.items.map((c) => (
                  <div key={c.id} className="flex items-center justify-between py-2.5 text-sm">
                    <div>
                      <div className="font-semibold text-zinc-900">
                        {c.item_name} {c.variant_name ? `(${c.variant_name})` : ""}
                      </div>
                      <div className="text-xs text-emerald-700">
                        Added by {c.added_by_name} {c.modified_by_waiter ? "• Edited by Waiter" : ""}
                      </div>
                      <div className="text-xs font-semibold tabular-nums text-zinc-600">₹{c.line_total.toFixed(2)}</div>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <button
                        onClick={() => updateCartQty.mutate({ itemId: c.id, quantity: c.quantity - 1 })}
                        className="rounded-lg border border-zinc-200 p-1"
                      >
                        <Minus className="h-3.5 w-3.5" />
                      </button>
                      <span className="w-5 text-center font-semibold">{c.quantity}</span>
                      <button
                        onClick={() => updateCartQty.mutate({ itemId: c.id, quantity: c.quantity + 1 })}
                        className="rounded-lg border border-zinc-200 p-1"
                      >
                        <Plus className="h-3.5 w-3.5" />
                      </button>
                      <button
                        onClick={() => updateCartQty.mutate({ itemId: c.id, quantity: 0 })}
                        className="ml-1 rounded-lg border border-zinc-200 p-1 text-rose-600"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
              <div className="mt-3 space-y-1 border-t border-zinc-100 pt-3 text-sm tabular-nums">
                <div className="flex justify-between text-zinc-600"><span>Subtotal</span><span>₹{cart.subtotal_amount.toFixed(2)}</span></div>
                <div className="flex justify-between text-zinc-500"><span>GST (5%)</span><span>₹{cart.tax_amount.toFixed(2)}</span></div>
                <div className="flex justify-between pt-1 text-base font-bold text-zinc-900">
                  <span>Total</span><span>₹{cart.total_amount.toFixed(2)}</span>
                </div>
              </div>
              <Button
                className="mt-4 w-full rounded-xl"
                onClick={() => {
                  setCartOpen(false);
                  callService.mutate({ requestType: "WAITER_CALL", message: "Review Shared Cart" });
                }}
              >
                <Bell className="h-4 w-4" /> Notify Waiter to Confirm Order
              </Button>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Rate Meal Modal */}
      <AnimatePresence>
        {reviewOpen && (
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
              className="w-full max-w-sm rounded-2xl bg-white p-6 shadow-2xl"
            >
              <div className="mb-2 flex items-center justify-between">
                <h2 className="text-base font-bold text-zinc-900">Rate Your Meal</h2>
                <button onClick={() => setReviewOpen(false)}><X className="h-5 w-5 text-zinc-500" /></button>
              </div>
              <p className="text-xs text-zinc-500">How was the food and service at {data.restaurant.name}?</p>
              <div className="my-4 flex justify-center gap-2">
                {[1, 2, 3, 4, 5].map((star) => (
                  <button
                    key={star}
                    type="button"
                    onClick={() => setRating(star)}
                    className="rounded-md p-1 transition-transform active:scale-90"
                  >
                    <Star className={`h-7 w-7 ${star <= rating ? "fill-amber-400 text-amber-500" : "text-zinc-300"}`} />
                  </button>
                ))}
              </div>
              <textarea
                value={reviewComment}
                onChange={(e) => setReviewComment(e.target.value)}
                placeholder="Share a quick comment (optional)..."
                rows={3}
                className="w-full rounded-xl border border-zinc-200 p-2.5 text-sm"
              />
              <Button className="mt-3 w-full rounded-xl" loading={submitReview.isPending} onClick={() => submitReview.mutate()}>
                Submit Feedback
              </Button>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
