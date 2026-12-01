"use client";

import { use, useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Minus, Plus, Search, ShoppingBag, Star, Trash2, Users, UtensilsCrossed, Wifi, X } from "lucide-react";
import { Alert, Badge, Button, Card, EmptyState } from "@/components/ui";
import { apiFetch } from "@/lib/api";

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
const ORDER_PROGRESS_STEPS = ["PENDING", "ACCEPTED", "PREPARING", "READY", "SERVED"] as const;
const ORDER_PROGRESS_LABELS: Record<string, string> = {
  PENDING: "Sent",
  ACCEPTED: "Accepted",
  PREPARING: "Cooking",
  READY: "Ready",
  SERVED: "Served",
};

const ORDER_STATUS_META: Record<
  string,
  { label: string; tone: "success" | "warning" | "error" | "info" | "neutral" }
> = {
  PENDING: { label: "Sent to Kitchen", tone: "info" },
  ACCEPTED: { label: "Accepted", tone: "info" },
  PREPARING: { label: "Preparing", tone: "warning" },
  READY: { label: "Ready to Serve", tone: "success" },
  SERVED: { label: "Served", tone: "success" },
  CANCELLED: { label: "Cancelled", tone: "error" },
};
interface QRContext {
  restaurant: { id: string; name: string; wifi_ssid?: string; wifi_password?: string };
  branch: { id: string; name: string };
  table: { id: string; table_number: string; zone: string | null };
  session: { id: string; status: string };
  guests: { id: string; guest_name: string; is_host: boolean }[];
  shared_cart: SharedCart;
  categories: { id: string; name: string }[];
  menu_items: MenuItem[];
  orders: OrderSummary[];
}

export default function CustomerQRPage({ params }: { params: Promise<{ token: string }> }) {
  const { token } = use(params);
  const queryClient = useQueryClient();

  const [guestToken, setGuestToken] = useState<string | null>(null);
  const [guestName, setGuestName] = useState<string>("");
  const [joinNameInput, setJoinNameInput] = useState("");
  const [joinWhatsappInput, setJoinWhatsappInput] = useState("");
  const [selectedCategory, setSelectedCategory] = useState<string>("ALL");
  const [dietaryFilter, setDietaryFilter] = useState<"ALL" | "VEG" | "NON_VEG">("ALL");
  const [search, setSearch] = useState("");
  const [reviewOpen, setReviewOpen] = useState(false);
  const [rating, setRating] = useState(5);
  const [reviewComment, setReviewComment] = useState("");
  const [reviewSubmitted, setReviewSubmitted] = useState(false);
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
    refetchInterval: 6_000,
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
    if (!sessionId || !guestToken) return;
    const wsBase = process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8000/ws";
    const ws = new WebSocket(`${wsBase}/sessions/${sessionId}?guest_token=${encodeURIComponent(guestToken)}`);
    ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data);
        if (msg?.event === "table.session.closed") {
          localStorage.removeItem(`dineos_guest_${sessionId}`);
          setGuestToken(null);
          setGuestName("");
          setJoinNameInput("");
          setCartOpen(false);
        }
      } catch {
        // ignore non-JSON frames
      }
      queryClient.invalidateQueries({ queryKey: ["qr-portal", token] });
    };
    return () => ws.close();
  }, [sessionId, guestToken, token, queryClient]);

  const joinSession = useMutation({
    mutationFn: ({ name, whatsapp }: { name?: string; whatsapp?: string }) =>
      apiFetch<{ guest_token: string; guest_name: string; whatsapp_number?: string | null }>(`/public/qr/${token}/join`, {
        method: "POST",
        body: JSON.stringify({ guest_name: name || null, whatsapp_number: whatsapp || null }),
      }),
    onSuccess: (res) => {
      if (sessionId) {
        localStorage.setItem(`dineos_guest_${sessionId}`, JSON.stringify(res));
      }
      setGuestToken(res.guest_token);
      setGuestName(res.guest_name);
      queryClient.invalidateQueries({ queryKey: ["qr-portal", token] });
    },
  });

  const addCartItem = useMutation({
    mutationFn: () => {
      if (!customizing) throw new Error("No item selected");
      return apiFetch(`/public/qr/${token}/cart/items`, {
        method: "POST",
        headers: guestToken ? { "X-Guest-Token": guestToken } : {},
        body: JSON.stringify({
          menu_item_id: customizing.id,
          variant_id: selectedVariant ?? null,
          modifier_ids: selectedMods,
          quantity: 1,
          special_instructions: specialNotes.trim() || null,
        }),
      });
    },
    onSuccess: () => {
      setCustomizing(null);
      setNotice("Added to shared table cart. Your waiter will review & send it to the kitchen.");
      queryClient.invalidateQueries({ queryKey: ["qr-portal", token] });
    },
  });

  const updateCartQty = useMutation({
    mutationFn: ({ itemId, quantity }: { itemId: string; quantity: number }) =>
      apiFetch(`/public/qr/${token}/cart/items/${itemId}`, {
        method: "PATCH",
        headers: guestToken ? { "X-Guest-Token": guestToken } : {},
        body: JSON.stringify({ quantity }),
      }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["qr-portal", token] }),
  });

  const callService = useMutation({
    mutationFn: (requestType: "WAITER_CALL" | "BILL_REQUEST") =>
      apiFetch(`/public/qr/${token}/service-requests`, {
        method: "POST",
        body: JSON.stringify({ request_type: requestType }),
      }),
    onSuccess: (_data, requestType) => {
      setNotice(
        requestType === "BILL_REQUEST"
          ? "Bill requested. Your waiter or cashier will bring your consolidated bill."
          : "Waiter notified. Assistance is on the way."
      );
      queryClient.invalidateQueries({ queryKey: ["qr-portal", token] });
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
      setNotice("Thank you for your feedback! Your review was sent to the restaurant.");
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
      <div className="mx-auto max-w-md space-y-4 p-4">
        <div className="h-16 animate-pulse rounded-lg bg-[#E9E5DC]" />
        <div className="h-32 animate-pulse rounded-lg bg-[#E9E5DC]" />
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

  return (
    <div className="min-h-screen bg-[#F8F6F1] pb-28 text-[#202321]">
      <header className="sticky top-0 z-20 border-b border-[#323633] bg-[#202321] px-4 py-3.5 text-white">
        <div className="mx-auto flex max-w-lg items-center justify-between gap-2">
          <div>
            <div className="flex items-center gap-2">
              <h1 className="font-serif text-lg font-semibold leading-tight text-white">{data.restaurant.name}</h1>
              <span className="inline-flex items-center gap-1 rounded-full bg-[#32845B]/20 px-2 py-0.5 text-[10px] font-semibold text-[#6EE7B7]">
                <span className="h-1.5 w-1.5 rounded-full bg-[#34D399] animate-pulse" /> Live
              </span>
            </div>
            <p className="text-xs text-[#E9E5DC]/80">
              {data.branch.name} • Table {data.table.table_number} {guestName ? `• ${guestName}` : ""}
            </p>
          </div>
          <div className="flex items-center gap-1.5">
            <button
              onClick={() => setShowWifi(!showWifi)}
              className="inline-flex items-center gap-1 rounded-md border border-[#3A3F3B] bg-[#2E332F] px-2.5 py-1.5 text-xs font-semibold text-white"
            >
              <Wifi className="h-3.5 w-3.5 text-[#87968A]" /> Wi-Fi
            </button>
            <button
              onClick={() => callService.mutate("WAITER_CALL")}
              className="rounded-md bg-[#566B52] px-2.5 py-1.5 text-xs font-semibold text-white"
            >
              Call Waiter
            </button>
            <button
              onClick={() => callService.mutate("BILL_REQUEST")}
              className="rounded-md bg-[#C76E4A] px-2.5 py-1.5 text-xs font-semibold text-white"
            >
              Bill
            </button>
          </div>
        </div>
        {showWifi && (
          <div className="mx-auto mt-2.5 max-w-lg rounded-md bg-[#2E332F] px-3 py-2 text-xs text-[#E9E5DC]">
            Network: <strong className="text-white">{data.restaurant.wifi_ssid || "Ask staff for Wi-Fi"}</strong>
            {data.restaurant.wifi_password ? ` • Password: ${data.restaurant.wifi_password}` : ""}
          </div>
        )}
      </header>

      <main className="mx-auto max-w-lg space-y-4 px-4 pt-4">
        {notice && <Alert type="success" message={notice} />}

        <Card className="p-3.5 bg-white">
          <div className="flex items-center justify-between text-xs">
            <span className="inline-flex items-center gap-1.5 font-semibold">
              <Users className="h-4 w-4 text-[#566B52]" />
              {data.guests.length} {data.guests.length === 1 ? "Guest" : "Guests"} at Table {data.table.table_number}
            </span>
            <Badge tone="neutral">{data.session.status}</Badge>
          </div>
          {data.guests.length > 0 && (
            <p className="mt-1 text-xs text-[#747A75]">
              Joined: {data.guests.map((g) => g.guest_name).join(", ")}
            </p>
          )}
        </Card>

        {cart.item_count > 0 && (
          <Card className="border-[#D49A42] bg-[#FDF6E9] p-3.5">
            <div className="flex items-center justify-between">
              <strong className="text-xs">Round {String(cart.round_number).padStart(2, "0")} — Shared Cart</strong>
              <Badge tone="warning">Waiting for Waiter Approval</Badge>
            </div>
            <p className="mt-1 text-xs text-[#747A75]">
              {cart.item_count} items (₹{cart.total_amount.toFixed(2)} incl. GST). Tap View Shared Cart to review or edit.
            </p>
          </Card>
        )}

        {data.orders.length > 0 && (
          <Card className="border-[#C7D9E6] bg-white p-3.5">
            <div className="mb-3 flex items-center justify-between border-b border-[#E9E5DC] pb-2">
              <div>
                <span className="text-xs font-bold uppercase tracking-wide text-[#202321]">
                  Your Placed Orders ({data.orders.length})
                </span>
                <p className="text-[11px] text-[#747A75]">Sent to kitchen • Live status updates</p>
              </div>
              <div className="flex items-center gap-3">
                {!reviewSubmitted && (
                  <button
                    onClick={() => setReviewOpen(true)}
                    className="inline-flex items-center gap-1 rounded-full border border-[#F0DCB5] bg-[#FDF6E9] px-2.5 py-1 text-[11px] font-semibold text-[#9E6E20] hover:bg-[#FCEFD9]"
                  >
                    <Star className="h-3 w-3 fill-[#D49A42] text-[#D49A42]" /> Rate Meal
                  </button>
                )}
                <div className="text-right">
                  <span className="block text-[10px] uppercase text-[#747A75]">Total Ordered</span>
                  <span className="text-sm font-bold tabular-nums text-[#202321]">
                    ₹{data.orders.reduce((sum, o) => sum + o.total_amount, 0).toFixed(2)}
                  </span>
                </div>
              </div>
            </div>
            <div className="space-y-3">
              {data.orders.map((o) => {
                const statusMeta = ORDER_STATUS_META[o.status] ?? { label: o.status, tone: "info" as const };
                return (
                  <div key={o.id} className="rounded-md border border-[#E9E5DC] bg-[#F8F6F1] p-2.5">
                    <div className="mb-2 flex items-center justify-between gap-2">
                      <span className="font-mono text-xs font-semibold text-[#202321]">
                        Round {String(o.round_number).padStart(2, "0")} • {o.order_number}
                      </span>
                      <Badge tone={statusMeta.tone}>{statusMeta.label}</Badge>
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
                                className={`h-1.5 rounded-full transition-all duration-500 ${isCurrent
                                  ? "bg-[#C76E4A] animate-pulse"
                                  : reached
                                    ? "bg-[#32845B]"
                                    : "bg-[#E9E5DC]"
                                  }`}
                              />
                              <span
                                className={`mt-1 block text-[10px] ${isCurrent
                                  ? "font-bold text-[#C76E4A]"
                                  : reached
                                    ? "font-semibold text-[#202321]"
                                    : "text-[#87968A]"
                                  }`}
                              >
                                {ORDER_PROGRESS_LABELS[step]}
                              </span>
                            </div>
                          );
                        })}
                      </div>
                    )}
                    <ul className="space-y-1.5 border-t border-[#E9E5DC] pt-2 text-xs">
                      {o.items.map((item) => (
                        <li key={item.id} className="flex items-start justify-between gap-2">
                          <div className="min-w-0 flex-1">
                            <span className="font-semibold text-[#202321]">
                              {item.quantity}× {item.item_name}
                            </span>
                            {item.variant_name && (
                              <span className="ml-1 text-[11px] text-[#747A75]">({item.variant_name})</span>
                            )}
                            {item.modifiers && item.modifiers.length > 0 && (
                              <p className="text-[11px] text-[#747A75]">+ {item.modifiers.join(", ")}</p>
                            )}
                            {item.special_instructions && (
                              <p className="text-[11px] italic text-[#87968A]">Note: {item.special_instructions}</p>
                            )}
                          </div>
                          <span className="shrink-0 font-medium tabular-nums text-[#202321]">
                            ₹{item.line_total.toFixed(2)}
                          </span>
                        </li>
                      ))}
                    </ul>
                    <div className="mt-2 flex items-center justify-between border-t border-[#E9E5DC] pt-1.5 text-[11px] text-[#747A75]">
                      <span>
                        {typeof o.subtotal_amount === "number" && typeof o.tax_amount === "number"
                          ? `Subtotal ₹${o.subtotal_amount.toFixed(2)} + GST ₹${o.tax_amount.toFixed(2)}`
                          : `${o.items.reduce((acc, it) => acc + it.quantity, 0)} items`}
                      </span>
                      <span className="font-bold tabular-nums text-[#202321]">
                        ₹{o.total_amount.toFixed(2)}
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          </Card>
        )}

        <div className="flex items-center gap-2">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-[#747A75]" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search dishes..."
              className="h-9 w-full rounded-md border border-[#D5CFC4] bg-white pl-9 pr-3 text-sm focus:border-[#566B52] focus:outline-none"
            />
          </div>
          <div className="flex shrink-0 rounded-md border border-[#D5CFC4] bg-white p-0.5 text-xs font-semibold">
            {(["ALL", "VEG", "NON_VEG"] as const).map((df) => (
              <button
                key={df}
                onClick={() => setDietaryFilter(df)}
                className={`rounded px-2 py-1 ${dietaryFilter === df
                  ? df === "NON_VEG"
                    ? "bg-[#C6534B] text-white"
                    : "bg-[#32845B] text-white"
                  : "text-[#747A75]"
                  }`}
              >
                {df === "ALL" ? "All" : df === "VEG" ? "Veg" : "Non-Veg"}
              </button>
            ))}
          </div>
        </div>

        <div className="flex gap-2 overflow-x-auto pb-1">
          <button
            onClick={() => setSelectedCategory("ALL")}
            className={`shrink-0 rounded-full px-3.5 py-1.5 text-xs font-semibold transition-all duration-150 active:scale-95 ${selectedCategory === "ALL" ? "bg-[#202321] text-white shadow-xs" : "bg-[#E9E5DC] text-[#202321] hover:bg-[#DCD6CA]"
              }`}
          >
            All
          </button>
          {data.categories.map((cat) => (
            <button
              key={cat.id}
              onClick={() => setSelectedCategory(cat.id)}
              className={`shrink-0 rounded-full px-3.5 py-1.5 text-xs font-semibold transition-all duration-150 active:scale-95 ${selectedCategory === cat.id ? "bg-[#202321] text-white shadow-xs" : "bg-[#E9E5DC] text-[#202321] hover:bg-[#DCD6CA]"
                }`}
            >
              {cat.name}
            </button>
          ))}
        </div>

        {filteredItems.length === 0 ? (
          <EmptyState title="No dishes match" description="Try clearing your search or selecting another category." />
        ) : (
          <div className="space-y-3 animate-fade-up">
            {filteredItems.map((item) => (
              <Card key={item.id} className="p-3.5 hover:border-[#C76E4A]/40 hover:shadow-md">
                <div className="flex items-start justify-between gap-3">
                  <div className="flex-1">
                    <div className="flex items-center gap-2">
                      <span
                        className={`inline-block h-2.5 w-2.5 rounded-sm border ${item.dietary_tag === "NON_VEG"
                          ? "border-[#C6534B] bg-[#C6534B]"
                          : "border-[#32845B] bg-[#32845B]"
                          }`}
                      />
                      <span className="font-semibold">{item.name}</span>
                      {item.is_bestseller && <Badge tone="success">Bestseller</Badge>}
                    </div>
                    {item.description && <p className="mt-1 text-xs text-[#747A75]">{item.description}</p>}
                    <p className="mt-2 font-semibold tabular-nums">₹{item.base_price.toFixed(2)}</p>
                  </div>
                  <div className="flex flex-col items-end gap-2">
                    <div className="flex h-12 w-12 items-center justify-center rounded bg-[#F8F6F1] text-[#87968A]">
                      <UtensilsCrossed className="h-5 w-5" />
                    </div>
                    <Button
                      size="sm"
                      disabled={!item.is_available}
                      onClick={() => {
                        setCustomizing(item);
                        setSelectedVariant(item.variants[0]?.id);
                        setSelectedMods([]);
                        setSpecialNotes("");
                      }}
                    >
                      {item.is_available ? "+ Add" : "Sold Out"}
                    </Button>
                  </div>
                </div>
              </Card>
            ))}
          </div>
        )}
      </main>

      {cart.item_count > 0 && (
        <div className="fixed bottom-0 left-0 right-0 z-30 border-t border-[#323633] bg-[#202321]/95 backdrop-blur-md px-4 py-3 text-white shadow-lg animate-slide-up">
          <div className="mx-auto flex max-w-lg items-center justify-between">
            <div>
              <div className="text-xs text-[#E9E5DC]">Shared Table Cart • {cart.item_count} items</div>
              <div className="font-semibold tabular-nums">₹{cart.total_amount.toFixed(2)} (incl. GST)</div>
            </div>
            <Button onClick={() => setCartOpen(true)}>
              <ShoppingBag className="h-4 w-4" /> View Shared Cart
            </Button>
          </div>
        </div>
      )}

      {!guestToken && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-[2px] p-4">
          <Card className="w-full max-w-sm animate-pop-in">
            <h2 className="text-base font-bold">Welcome to {data.restaurant.name}</h2>
            <p className="mt-1 text-xs text-[#747A75]">
              Join Table {data.table.table_number} to add dishes to your shared table cart.
            </p>
            <input
              value={joinNameInput}
              onChange={(e) => setJoinNameInput(e.target.value)}
              placeholder="Your name (e.g. Rahul)"
              className="mt-3 h-10 w-full rounded-md border border-[#D5CFC4] px-3 text-sm"
            />
            <input
              type="tel"
              value={joinWhatsappInput}
              onChange={(e) => setJoinWhatsappInput(e.target.value)}
              placeholder="WhatsApp number (for PDF bill, e.g. 9876543210)"
              className="mt-2.5 h-10 w-full rounded-md border border-[#D5CFC4] px-3 text-sm"
            />
            <div className="mt-4 flex gap-2">
              <Button
                className="flex-1"
                loading={joinSession.isPending}
                onClick={() => joinSession.mutate({ name: joinNameInput, whatsapp: joinWhatsappInput })}
              >
                Start Ordering
              </Button>
              <Button
                variant="outline"
                loading={joinSession.isPending}
                onClick={() => joinSession.mutate({ name: "", whatsapp: joinWhatsappInput })}
              >
                Guest
              </Button>
            </div>
          </Card>
        </div>
      )}

      {customizing && (
        <div className="fixed inset-0 z-40 flex items-end justify-center bg-black/40 backdrop-blur-[2px] p-0 sm:items-center sm:p-4">
          <Card className="w-full max-w-md rounded-t-xl sm:rounded-xl animate-pop-in">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-base font-semibold">{customizing.name}</h2>
              <button onClick={() => setCustomizing(null)}><X className="h-5 w-5" /></button>
            </div>
            {customizing.variants.length > 0 && (
              <div className="mb-3 space-y-1.5">
                <p className="text-xs font-semibold text-[#747A75]">Variant</p>
                {customizing.variants.map((v) => (
                  <label key={v.id} className="flex items-center justify-between rounded border border-[#E9E5DC] px-3 py-2 text-sm">
                    <span className="flex items-center gap-2">
                      <input type="radio" checked={selectedVariant === v.id} onChange={() => setSelectedVariant(v.id)} />
                      {v.name}
                    </span>
                    <span className="tabular-nums">+₹{v.price_delta.toFixed(2)}</span>
                  </label>
                ))}
              </div>
            )}
            {customizing.modifiers.length > 0 && (
              <div className="mb-3 space-y-1.5">
                <p className="text-xs font-semibold text-[#747A75]">Add-ons</p>
                {customizing.modifiers.map((m) => {
                  const checked = selectedMods.includes(m.id);
                  return (
                    <label key={m.id} className="flex items-center justify-between rounded border border-[#E9E5DC] px-3 py-2 text-sm">
                      <span className="flex items-center gap-2">
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => setSelectedMods((p) => (checked ? p.filter((id) => id !== m.id) : [...p, m.id]))}
                        />
                        {m.name}
                      </span>
                      <span className="tabular-nums">+₹{m.price.toFixed(2)}</span>
                    </label>
                  );
                })}
              </div>
            )}
            <input
              value={specialNotes}
              onChange={(e) => setSpecialNotes(e.target.value)}
              placeholder="Special instructions (optional)"
              className="mb-4 h-9 w-full rounded-md border border-[#D5CFC4] px-3 text-sm"
            />
            <Button className="w-full" loading={addCartItem.isPending} onClick={() => addCartItem.mutate()}>
              <Check className="h-4 w-4" /> Add to Shared Table Cart
            </Button>
          </Card>
        </div>
      )}

      {cartOpen && (
        <div className="fixed inset-0 z-40 flex items-end justify-center bg-black/40 sm:items-center sm:p-4">
          <Card className="w-full max-w-md rounded-t-xl sm:rounded-lg">
            <div className="mb-2 flex items-center justify-between">
              <h2 className="text-base font-semibold">Table {data.table.table_number} — Shared Cart</h2>
              <button onClick={() => setCartOpen(false)}><X className="h-5 w-5" /></button>
            </div>
            <p className="mb-3 rounded bg-[#FDF6E9] px-2.5 py-1.5 text-xs text-[#9E6E20]">
              Items stay in your shared cart until your waiter reviews and sends them to the kitchen.
            </p>
            <div className="max-h-72 space-y-2.5 overflow-y-auto">
              {cart.items.map((c) => (
                <div key={c.id} className="flex items-center justify-between border-b border-[#E9E5DC] pb-2 text-sm">
                  <div>
                    <div className="font-semibold">{c.item_name}</div>
                    <div className="text-xs text-[#566B52]">
                      Added by {c.added_by_name} {c.variant_name ? `• ${c.variant_name}` : ""}
                    </div>
                    {c.special_instructions && <div className="text-xs text-[#747A75]">Note: {c.special_instructions}</div>}
                    <div className="text-xs tabular-nums">₹{c.line_total.toFixed(2)}</div>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <button
                      onClick={() => updateCartQty.mutate({ itemId: c.id, quantity: c.quantity - 1 })}
                      className="rounded border border-[#E9E5DC] p-1"
                    >
                      <Minus className="h-3.5 w-3.5" />
                    </button>
                    <span className="w-5 text-center font-semibold">{c.quantity}</span>
                    <button
                      onClick={() => updateCartQty.mutate({ itemId: c.id, quantity: c.quantity + 1 })}
                      className="rounded border border-[#E9E5DC] p-1"
                    >
                      <Plus className="h-3.5 w-3.5" />
                    </button>
                    <button
                      onClick={() => updateCartQty.mutate({ itemId: c.id, quantity: 0 })}
                      className="ml-1 rounded border border-[#E9E5DC] p-1 text-[#C6534B]"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
            <div className="mt-3 space-y-1 text-sm tabular-nums">
              <div className="flex justify-between"><span>Subtotal</span><span>₹{cart.subtotal_amount.toFixed(2)}</span></div>
              <div className="flex justify-between text-[#747A75]"><span>GST (5%)</span><span>₹{cart.tax_amount.toFixed(2)}</span></div>
              <div className="flex justify-between border-t border-[#E9E5DC] pt-1.5 font-bold">
                <span>Total</span><span>₹{cart.total_amount.toFixed(2)}</span>
              </div>
            </div>
          </Card>
        </div>
      )}

      {reviewOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-[2px] p-4">
          <Card className="w-full max-w-sm animate-pop-in">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-base font-bold">Rate Your Meal</h2>
              <button onClick={() => setReviewOpen(false)}><X className="h-5 w-5" /></button>
            </div>
            <p className="text-xs text-[#747A75]">How was the food and service at {data.restaurant.name}?</p>
            <div className="my-4 flex justify-center gap-2">
              {[1, 2, 3, 4, 5].map((star) => (
                <button
                  key={star}
                  type="button"
                  onClick={() => setRating(star)}
                  className="rounded-md p-1 transition-transform active:scale-90"
                >
                  <Star className={`h-7 w-7 ${star <= rating ? "fill-[#D49A42] text-[#D49A42]" : "text-[#D5CFC4]"}`} />
                </button>
              ))}
            </div>
            <textarea
              value={reviewComment}
              onChange={(e) => setReviewComment(e.target.value)}
              placeholder="Share a quick comment (optional)..."
              rows={3}
              className="w-full rounded-md border border-[#D5CFC4] p-2.5 text-sm"
            />
            <Button className="mt-3 w-full" loading={submitReview.isPending} onClick={() => submitReview.mutate()}>
              Submit Feedback
            </Button>
          </Card>
        </div>
      )}
    </div>
  );
}
