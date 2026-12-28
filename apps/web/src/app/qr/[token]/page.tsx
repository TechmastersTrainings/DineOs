"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useParams } from "next/navigation";
import {
  ArrowLeft,
  Bell,
  CheckCircle2,
  Droplets,
  Minus,
  Plus,
  Receipt,
  Search,
  ShieldAlert,
  ShoppingBag,
  Sparkles,
  UserCheck,
  UtensilsCrossed,
} from "lucide-react";
import { DINEOS_BRAND } from "@dineos/shared";
import { FloatingHotelDoodles } from "@/components/qr/floating-hotel-doodles";
import { BrandLogo } from "@/components/ui/brand-logo";
import { Button } from "@/components/ui/button";
import {
  apiRequest,
  type MenuItemRecord,
  type PublicMenuRecord,
  type QrOrderSummary,
} from "@/lib/api-client";

interface CartLine {
  item: MenuItemRecord;
  quantity: number;
}

export default function PublicQrOrderingPage() {
  const params = useParams<{ token: string }>();
  const token = params?.token ?? "";

  const [menu, setMenu] = useState<PublicMenuRecord | null>(null);
  const [orders, setOrders] = useState<QrOrderSummary[]>([]);
  const [myOrderNumbers, setMyOrderNumbers] = useState<string[]>([]);
  const [cart, setCart] = useState<Record<string, CartLine>>({});
  const [specialNote, setSpecialNote] = useState("");
  const [rating, setRating] = useState(5);
  const [comment, setComment] = useState("");
  const [guestName, setGuestName] = useState("");
  const [guestPhone, setGuestPhone] = useState("");
  const [guestSaved, setGuestSaved] = useState(false);
  const [activeSessionToken, setActiveSessionToken] = useState<string | null>(null);
  const [savingGuest, setSavingGuest] = useState(false);
  const [activeCategoryId, setActiveCategoryId] = useState<string | null>(null);
  const [activeCategoryDiet, setActiveCategoryDiet] = useState<"VEG" | "NON_VEG" | null>(null);
  const [dietFilter, setDietFilter] = useState<"ALL" | "VEG" | "NON_VEG">("ALL");
  const [dishSearch, setDishSearch] = useState("");
  const [aiQuery, setAiQuery] = useState("");
  const [aiLoading, setAiLoading] = useState(false);
  const [aiResult, setAiResult] = useState<{
    summary: string;
    recommendations: Array<{
      item_id: string;
      name: string;
      price: string;
      dietary_type: string;
      reason: string;
    }>;
  } | null>(null);

  const [loading, setLoading] = useState(true);
  const [placingOrder, setPlacingOrder] = useState(false);
  const [notice, setNotice] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const loadData = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    try {
      const [menuData, orderRows] = await Promise.all([
        apiRequest<PublicMenuRecord>(`/qr/${encodeURIComponent(token)}/menu`),
        apiRequest<QrOrderSummary[]>(`/qr/${encodeURIComponent(token)}/orders`),
      ]);
      setMenu(menuData);
      setOrders(orderRows);

      const liveSessionToken = menuData.active_session_token ?? null;
      setActiveSessionToken(liveSessionToken);

      try {
        const storageKey = `dineos_qr_session_${token}`;
        const raw = window.localStorage.getItem(storageKey);
        const saved = raw
          ? (JSON.parse(raw) as {
              session_token?: string;
              name?: string;
              phone?: string;
              order_numbers?: string[];
            })
          : null;

        if (liveSessionToken && saved && saved.session_token === liveSessionToken) {
          if (saved.name && saved.phone) {
            setGuestName(saved.name);
            setGuestPhone(saved.phone);
            setGuestSaved(true);
          }
          if (Array.isArray(saved.order_numbers)) {
            setMyOrderNumbers(saved.order_numbers);
          }
        } else {
          // Table session ended or changed — wipe stale customer data immediately
          window.localStorage.removeItem(storageKey);
          setGuestSaved(false);
          setMyOrderNumbers([]);
        }
      } catch {
        // ignore storage errors
      }
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Invalid or inactive table QR code.",
      });
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  // Silently poll order status every 10s so the live timeline updates automatically
  useEffect(() => {
    if (!token || myOrderNumbers.length === 0) return;
    const hasActive = orders.some(
      (o) =>
        myOrderNumbers.includes(o.order_number) &&
        !["SERVED", "COMPLETED", "CANCELLED"].includes(o.status),
    );
    if (!hasActive) return;
    const timer = setInterval(() => {
      void apiRequest<QrOrderSummary[]>(`/qr/${encodeURIComponent(token)}/orders`)
        .then((rows) => setOrders(rows))
        .catch(() => {
          // ignore transient poll errors
        });
    }, 10000);
    return () => clearInterval(timer);
  }, [token, myOrderNumbers, orders]);

  const handleAskAi = async (customQuery?: string) => {
    const text = (customQuery ?? aiQuery).trim();
    if (!token || text.length < 2) return;
    setAiLoading(true);
    try {
      const res = await apiRequest<{
        summary: string;
        recommendations: Array<{
          item_id: string;
          name: string;
          price: string;
          dietary_type: string;
          reason: string;
        }>;
      }>(`/qr/${encodeURIComponent(token)}/recommend`, {
        method: "POST",
        body: JSON.stringify({ preference: text }),
      });
      setAiResult(res);
    } catch {
      setNotice({ type: "error", text: "Unable to get suggestions right now." });
    } finally {
      setAiLoading(false);
    }
  };

  const handleSaveGuestInfo = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (!token || !guestName.trim() || !guestPhone.trim()) return;
    setSavingGuest(true);
    setNotice(null);
    try {
      const res = await apiRequest<{ session_token: string }>(
        `/qr/${encodeURIComponent(token)}/guest-info`,
        {
          method: "POST",
          body: JSON.stringify({
            customer_name: guestName.trim(),
            customer_phone: guestPhone.trim(),
          }),
        },
      );
      setActiveSessionToken(res.session_token);
      setGuestSaved(true);
      try {
        window.localStorage.setItem(
          `dineos_qr_session_${token}`,
          JSON.stringify({
            session_token: res.session_token,
            name: guestName.trim(),
            phone: guestPhone.trim(),
            order_numbers: myOrderNumbers,
          }),
        );
      } catch {
        // ignore storage errors
      }
      setNotice({
        type: "success",
        text: "Details saved. Your bill receipt will be shared on WhatsApp after payment.",
      });
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Could not save your details.",
      });
    } finally {
      setSavingGuest(false);
    }
  };

  // Poll order status so diners see live kitchen updates without manual refresh
  useEffect(() => {
    if (!token) return;
    const timer = setInterval(() => {
      apiRequest<QrOrderSummary[]>(`/qr/${encodeURIComponent(token)}/orders`)
        .then((rows) => setOrders(rows))
        .catch(() => {
          // Ignore transient polling failures
        });
    }, 8000);
    return () => clearInterval(timer);
  }, [token]);

  const adjustQty = (item: MenuItemRecord, delta: number) => {
    setCart((prev) => {
      const current = prev[item.id]?.quantity ?? 0;
      const next = current + delta;
      const updated = { ...prev };
      if (next <= 0) {
        delete updated[item.id];
      } else {
        updated[item.id] = { item, quantity: next };
      }
      return updated;
    });
  };

  const cartLines = useMemo(() => Object.values(cart), [cart]);
  const subtotal = useMemo(
    () =>
      cartLines.reduce(
        (sum, line) => sum + Number(line.item.base_price) * line.quantity,
        0,
      ),
    [cartLines],
  );

  const handlePlaceOrder = async () => {
    if (!token || cartLines.length === 0) return;
    setPlacingOrder(true);
    setNotice(null);
    try {
      const idemKey = `qr-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
      const placed = await apiRequest<QrOrderSummary>(
        `/qr/${encodeURIComponent(token)}/orders`,
        {
          method: "POST",
          body: JSON.stringify({
            items: cartLines.map((line) => ({
              menu_item_id: line.item.id,
              quantity: line.quantity,
            })),
            special_instructions: specialNote || null,
            idempotency_key: idemKey,
          }),
        },
      );
      setCart({});
      setSpecialNote("");
      setMyOrderNumbers((prev) => {
        const next = prev.includes(placed.order_number) ? prev : [placed.order_number, ...prev];
        try {
          if (activeSessionToken) {
            window.localStorage.setItem(
              `dineos_qr_session_${token}`,
              JSON.stringify({
                session_token: activeSessionToken,
                name: guestName.trim(),
                phone: guestPhone.trim(),
                order_numbers: next,
              }),
            );
          }
        } catch {
          // ignore storage errors
        }
        return next;
      });
      setNotice({
        type: "success",
        text: `Order ${placed.order_number} sent to your waiter for review! Total: ${menu?.currency_code ?? "INR"} ${placed.total_amount}`,
      });
      await loadData();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to place order.",
      });
    } finally {
      setPlacingOrder(false);
    }
  };

  const handleServiceRequest = async (type: "WAITER" | "WATER" | "BILL") => {
    if (!token) return;
    setNotice(null);
    try {
      await apiRequest(`/qr/${encodeURIComponent(token)}/service-requests`, {
        method: "POST",
        body: JSON.stringify({ request_type: type }),
      });
      setNotice({
        type: "success",
        text:
          type === "BILL"
            ? "Bill requested. Our staff will bring it shortly."
            : type === "WATER"
              ? "Water request sent to your waiter."
              : "Waiter notified and on the way.",
      });
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to send request.",
      });
    }
  };

  const handleSubmitFeedback = async () => {
    if (!token) return;
    setNotice(null);
    try {
      await apiRequest(`/qr/${encodeURIComponent(token)}/feedback`, {
        method: "POST",
        body: JSON.stringify({ rating, comment: comment || null }),
      });
      setComment("");
      setNotice({ type: "success", text: "Thank you for your feedback!" });
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to submit feedback.",
      });
    }
  };

  return (
    <div className="relative min-h-screen bg-[#FAF9F6] text-brand-navy">
      <FloatingHotelDoodles />

      <header className="sticky top-0 z-20 border-b border-orange-200/60 bg-white/70 backdrop-blur-md">
        <div className="mx-auto flex max-w-3xl items-center justify-between gap-3 px-4 py-2.5">
          <div className="min-w-0">
            <h1 className="truncate text-lg font-bold capitalize tracking-tight text-brand-navy">
              {menu?.restaurant_name ?? DINEOS_BRAND.name}
            </h1>
            {menu ? (
              <div className="mt-0.5 flex flex-wrap items-center gap-2 text-xs text-brand-muted">
                <span>{menu.branch_name}</span>
                <span className="shrink-0 border border-orange-200/90 bg-orange-50/85 px-2 py-0.5 text-[11px] font-semibold text-brand-blue">
                  Table {menu.table_number}
                </span>
              </div>
            ) : null}
          </div>
          <BrandLogo size="lg" />
        </div>
      </header>

      <main className="relative z-10 mx-auto max-w-3xl space-y-5 px-4 py-6 pb-24">
        {notice ? (
          <div
            role={notice.type === "error" ? "alert" : "status"}
            className={`flex items-start gap-2.5 border px-4 py-3 text-sm ${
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

        {loading ? (
          <div className="border border-brand-border/70 bg-white/70 p-8 text-center text-sm text-brand-muted backdrop-blur-sm">
            Loading digital menu...
          </div>
        ) : menu && !guestSaved ? (
          <section className="border border-brand-border/80 border-t-[3px] border-t-brand-blue bg-white/75 p-6 backdrop-blur-sm sm:p-8">
            <form onSubmit={(e) => void handleSaveGuestInfo(e)} className="space-y-5">
              <div>
                <div className="inline-flex items-center gap-1.5 border border-orange-200 bg-orange-50 px-2.5 py-1 text-[11px] font-semibold uppercase tracking-wide text-brand-blue">
                  <UtensilsCrossed className="h-3.5 w-3.5" aria-hidden="true" />
                  Welcome • Table {menu.table_number}
                </div>
                <h2 className="mt-3 text-xl font-bold text-brand-navy">
                  Browse Menu &amp; Order
                </h2>
                <p className="mt-1 text-sm text-brand-muted">
                  Enter your name and WhatsApp number so we can send your bill receipt after dining.
                </p>
              </div>
              <div className="grid gap-3.5 sm:grid-cols-2">
                <div>
                  <label htmlFor="qr-guest-name" className="block text-xs font-semibold text-brand-navy">
                    Your Name *
                  </label>
                  <input
                    id="qr-guest-name"
                    required
                    minLength={2}
                    placeholder="e.g. Shiva Bhalke"
                    value={guestName}
                    onChange={(e) => setGuestName(e.target.value)}
                    className="mt-1.5 h-11 w-full border border-brand-border bg-[#FAF9F6] px-3 text-sm text-brand-navy outline-none focus:border-brand-blue focus:bg-white"
                  />
                </div>
                <div>
                  <label htmlFor="qr-guest-phone" className="block text-xs font-semibold text-brand-navy">
                    WhatsApp Number *
                  </label>
                  <input
                    id="qr-guest-phone"
                    required
                    type="tel"
                    minLength={10}
                    maxLength={15}
                    placeholder="10-digit WhatsApp number"
                    value={guestPhone}
                    onChange={(e) => setGuestPhone(e.target.value)}
                    className="mt-1.5 h-11 w-full border border-brand-border bg-[#FAF9F6] px-3 text-sm text-brand-navy outline-none focus:border-brand-blue focus:bg-white"
                  />
                </div>
              </div>
              <Button type="submit" className="h-12 w-full text-sm font-semibold sm:w-auto sm:px-8" disabled={savingGuest}>
                {savingGuest ? "Opening Menu..." : "View Menu & Order"}
              </Button>
            </form>
          </section>
        ) : menu ? (
          <>
            <section className="border border-brand-border/60 bg-white/35 p-4 backdrop-blur-md">
              <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
                <div>
                  <p className="font-bold text-brand-navy">Hi, {guestName}</p>
                  <p className="text-xs text-brand-muted">
                    Receipt on WhatsApp: {guestPhone}
                  </p>
                </div>
                <div className="flex items-center gap-3">
                  {menu.assigned_waiter_name ? (
                    <span className="inline-flex items-center gap-1.5 border border-orange-200 bg-orange-50 px-2.5 py-1 text-xs font-semibold text-brand-blue">
                      <UserCheck className="h-3.5 w-3.5" aria-hidden="true" />
                      Server: {menu.assigned_waiter_name}
                    </span>
                  ) : null}
                  <button
                    type="button"
                    onClick={() => setGuestSaved(false)}
                    className="text-xs font-semibold text-brand-blue hover:underline"
                  >
                    Edit
                  </button>
                </div>
              </div>
            </section>

            {/* Quick Service Request Strip */}
            <div className="grid grid-cols-3 gap-2.5">
              <button
                type="button"
                onClick={() => void handleServiceRequest("WAITER")}
                className="flex flex-col items-center justify-center gap-1.5 border border-brand-border/60 bg-white/35 px-2 py-3 text-xs font-semibold text-brand-navy backdrop-blur-md transition-colors hover:border-brand-blue hover:bg-white/60"
              >
                <Bell className="h-4 w-4 text-brand-blue" aria-hidden="true" />
                <span>Call Waiter</span>
              </button>
              <button
                type="button"
                onClick={() => void handleServiceRequest("WATER")}
                className="flex flex-col items-center justify-center gap-1.5 border border-brand-border/60 bg-white/35 px-2 py-3 text-xs font-semibold text-brand-navy backdrop-blur-md transition-colors hover:border-brand-blue hover:bg-white/60"
              >
                <Droplets className="h-4 w-4 text-sky-600" aria-hidden="true" />
                <span>Water</span>
              </button>
              <button
                type="button"
                onClick={() => void handleServiceRequest("BILL")}
                className="flex flex-col items-center justify-center gap-1.5 border border-brand-border/60 bg-white/35 px-2 py-3 text-xs font-semibold text-brand-navy backdrop-blur-md transition-colors hover:border-brand-blue hover:bg-white/60"
              >
                <Receipt className="h-4 w-4 text-emerald-600" aria-hidden="true" />
                <span>Ask for Bill</span>
              </button>
            </div>

            {/* AI Menu Helper */}
            <section className="border border-orange-200/70 bg-white/35 p-4 backdrop-blur-md">
              <div className="flex items-center gap-2 text-sm font-bold text-brand-navy">
                <Sparkles className="h-4 w-4 text-brand-blue" aria-hidden="true" />
                Not sure what to eat? Ask AI Helper
              </div>
              <div className="mt-2.5 flex flex-wrap gap-1.5">
                {["Veg under ₹300", "Popular main course", "Best non-veg starter"].map((chip) => (
                  <button
                    key={chip}
                    type="button"
                    onClick={() => {
                      setAiQuery(chip);
                      void handleAskAi(chip);
                    }}
                    className="border border-brand-border/70 bg-white/40 px-2.5 py-1 text-[11px] font-semibold text-brand-navy backdrop-blur-sm transition-colors hover:border-brand-blue hover:bg-white/70"
                  >
                    {chip}
                  </button>
                ))}
              </div>
              <div className="mt-2.5 flex gap-2">
                <input
                  value={aiQuery}
                  onChange={(e) => setAiQuery(e.target.value)}
                  placeholder="Ask e.g. spicy veg under ₹250..."
                  className="h-10 flex-1 border border-brand-border/70 bg-white/40 px-3 text-xs text-brand-navy outline-none backdrop-blur-sm focus:border-brand-blue focus:bg-white/80"
                />
                <Button
                  size="sm"
                  disabled={aiLoading || aiQuery.trim().length < 2}
                  onClick={() => void handleAskAi()}
                >
                  {aiLoading ? "..." : "Suggest"}
                </Button>
              </div>
              {aiResult ? (
                <div className="mt-3 space-y-2 border-t border-brand-border pt-3">
                  <p className="text-xs text-brand-muted">{aiResult.summary}</p>
                  <div className="grid gap-2 sm:grid-cols-2">
                    {aiResult.recommendations.map((rec) => {
                      const menuObj = menu.items.find((m) => m.id === rec.item_id);
                      return (
                        <div
                          key={rec.item_id}
                          className="flex items-center justify-between gap-2 border border-brand-border bg-[#FAF9F6] p-2.5 text-xs"
                        >
                          <div>
                            <p className="font-semibold text-brand-navy">{rec.name}</p>
                            <p className="text-brand-muted">
                              {menu.currency_code} {rec.price} • {rec.dietary_type.replace("_", " ")}
                            </p>
                          </div>
                          {menuObj ? (
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => adjustQty(menuObj, 1)}
                            >
                              + Add
                            </Button>
                          ) : null}
                        </div>
                      );
                    })}
                  </div>
                </div>
              ) : null}
            </section>

            {/* Dietary Filter Chips */}
            <div className="flex flex-wrap gap-2">
              {(["ALL", "VEG", "NON_VEG"] as const).map((d) => (
                <button
                  key={d}
                  type="button"
                  onClick={() => {
                    setDietFilter(d);
                    if (d === "ALL") {
                      setActiveCategoryDiet(null);
                    } else if (activeCategoryId !== null) {
                      setActiveCategoryDiet(d);
                    }
                  }}
                  className={`border px-3 py-1.5 text-xs font-semibold transition-colors ${
                    dietFilter === d
                      ? "border-brand-blue bg-brand-blue text-white"
                      : "border-brand-border bg-white/75 text-brand-navy backdrop-blur-sm hover:bg-white"
                  }`}
                >
                  {d === "ALL" ? "All Dishes" : d.replace("_", " ")}
                </button>
              ))}
            </div>

            {/* Dish Search Bar */}
            <div className="relative">
              <Search
                className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-brand-muted"
                aria-hidden="true"
              />
              <input
                type="search"
                value={dishSearch}
                onChange={(e) => setDishSearch(e.target.value)}
                placeholder="Search dishes (e.g. paneer, biryani, tea)..."
                className="h-10 w-full border border-brand-border bg-white pl-9 pr-3 text-sm text-brand-navy outline-none focus:border-brand-blue"
              />
            </div>

            {/* Colorful Sharp Square Category Cards OR Search Results OR Selected Category Items */}
            {dishSearch.trim().length > 0 ? (
              <section className="border border-brand-border/60 bg-white/35 p-4 backdrop-blur-md sm:p-5">
                <div className="flex items-center justify-between gap-2 border-b border-brand-border pb-3">
                  <h2 className="text-base font-semibold text-brand-navy">Search Results</h2>
                  <button
                    type="button"
                    onClick={() => setDishSearch("")}
                    className="border border-brand-border bg-brand-surface px-2.5 py-1 text-xs font-semibold text-brand-navy"
                  >
                    Clear
                  </button>
                </div>
                {(() => {
                  const q = dishSearch.trim().toLowerCase();
                  const matches = menu.items.filter(
                    (i) =>
                      (dietFilter === "ALL" || i.dietary_type === dietFilter) &&
                      (i.name.toLowerCase().includes(q) ||
                        (i.description ?? "").toLowerCase().includes(q)),
                  );
                  if (matches.length === 0) {
                    return (
                      <p className="py-6 text-center text-xs text-brand-muted">
                        No dishes match &ldquo;{dishSearch}&rdquo;.
                      </p>
                    );
                  }
                  return (
                    <div className="divide-y divide-brand-border">
                      {matches.map((item) => {
                        const qty = cart[item.id]?.quantity ?? 0;
                        return (
                          <div
                            key={item.id}
                            className="flex items-start justify-between gap-4 py-3.5"
                          >
                            <div>
                              <p className="text-sm font-semibold text-brand-navy">
                                {item.name}
                                <span className="ml-2 text-[11px] font-medium text-brand-teal">
                                  {item.dietary_type.replace("_", " ")}
                                </span>
                              </p>
                              <p className="mt-1 text-sm font-medium text-brand-navy">
                                {menu.currency_code} {item.base_price}
                              </p>
                            </div>
                            <div className="flex shrink-0 items-center gap-2">
                              {qty === 0 ? (
                                <Button
                                  size="sm"
                                  variant="outline"
                                  onClick={() => adjustQty(item, 1)}
                                  disabled={!menu.accepts_qr_ordering}
                                >
                                  Add
                                </Button>
                              ) : (
                                <>
                                  <button
                                    type="button"
                                    onClick={() => adjustQty(item, -1)}
                                    className="flex h-9 w-9 items-center justify-center border border-brand-border bg-white text-brand-navy"
                                    aria-label={`Remove one ${item.name}`}
                                  >
                                    <Minus className="h-3.5 w-3.5" />
                                  </button>
                                  <span className="w-6 text-center text-sm font-semibold">
                                    {qty}
                                  </span>
                                  <button
                                    type="button"
                                    onClick={() => adjustQty(item, 1)}
                                    className="flex h-9 w-9 items-center justify-center border border-brand-blue bg-brand-blue text-white"
                                    aria-label={`Add one ${item.name}`}
                                  >
                                    <Plus className="h-3.5 w-3.5" />
                                  </button>
                                </>
                              )}
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  );
                })()}
              </section>
            ) : activeCategoryId === null ? (
              <section>
                <h2 className="mb-3 text-base font-semibold text-brand-navy">Browse by Category</h2>
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4">
                  {menu.categories.map((cat, idx) => {
                    const palette = [
                      "bg-orange-50 border-orange-200 text-orange-900",
                      "bg-amber-50 border-amber-200 text-amber-900",
                      "bg-emerald-50 border-emerald-200 text-emerald-900",
                      "bg-sky-50 border-sky-200 text-sky-900",
                      "bg-rose-50 border-rose-200 text-rose-900",
                      "bg-stone-100 border-stone-300 text-stone-900",
                    ][idx % 6];
                    const count = menu.items.filter(
                      (i) =>
                        i.category_id === cat.id &&
                        (dietFilter === "ALL" || i.dietary_type === dietFilter),
                    ).length;
                    if (count === 0 && dietFilter !== "ALL") return null;
                    return (
                      <button
                        key={cat.id}
                        type="button"
                        onClick={() => {
                          setActiveCategoryId(cat.id);
                          setActiveCategoryDiet(dietFilter === "ALL" ? null : dietFilter);
                        }}
                        className={`flex aspect-square flex-col items-center justify-center border p-4 text-center backdrop-blur-sm transition-opacity hover:opacity-90 ${palette}`}
                      >
                        <UtensilsCrossed className="h-6 w-6 opacity-80" aria-hidden="true" />
                        <span className="mt-2.5 text-sm font-semibold">{cat.name}</span>
                        <span className="mt-1 text-[11px] opacity-75">{count} dish(es)</span>
                      </button>
                    );
                  })}
                </div>
              </section>
            ) : (
              menu.categories
                .filter((cat) => cat.id === activeCategoryId)
                .map((cat) => {
                  const categoryAll = menu.items.filter((i) => i.category_id === cat.id);
                  const vegCount = categoryAll.filter((i) => i.dietary_type === "VEG").length;
                  const nonVegCount = categoryAll.filter((i) => i.dietary_type === "NON_VEG").length;

                  // First show 2 square cards: Veg and Non-Veg
                  if (activeCategoryDiet === null) {
                    return (
                      <section
                        key={cat.id}
                        className="border border-brand-border/70 bg-white/70 p-4 backdrop-blur-sm sm:p-5"
                      >
                        <div className="flex items-center justify-between gap-2 border-b border-brand-border pb-3">
                          <h2 className="text-base font-semibold text-brand-navy">{cat.name}</h2>
                          <button
                            type="button"
                            onClick={() => {
                              setActiveCategoryId(null);
                              setActiveCategoryDiet(null);
                            }}
                            className="inline-flex items-center gap-1 border border-brand-border bg-white/80 px-2.5 py-1 text-xs font-semibold text-brand-navy"
                          >
                            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
                            All Categories
                          </button>
                        </div>
                        <div className="mt-4 grid grid-cols-2 gap-3">
                          <button
                            type="button"
                            onClick={() => setActiveCategoryDiet("VEG")}
                            className="flex aspect-square flex-col items-center justify-center border border-emerald-300 bg-emerald-50/80 p-4 text-center text-emerald-900 backdrop-blur-sm transition-colors hover:border-emerald-500 hover:bg-emerald-50"
                          >
                            <span className="inline-flex h-5 w-5 items-center justify-center border-2 border-emerald-600">
                              <span className="h-2.5 w-2.5 bg-emerald-600" />
                            </span>
                            <span className="mt-3 text-base font-bold">Veg</span>
                            <span className="mt-1 text-xs opacity-80">{vegCount} dish(es)</span>
                          </button>
                          <button
                            type="button"
                            onClick={() => setActiveCategoryDiet("NON_VEG")}
                            className="flex aspect-square flex-col items-center justify-center border border-rose-300 bg-rose-50/80 p-4 text-center text-rose-900 backdrop-blur-sm transition-colors hover:border-rose-500 hover:bg-rose-50"
                          >
                            <span className="inline-flex h-5 w-5 items-center justify-center border-2 border-rose-600">
                              <span className="h-2.5 w-2.5 bg-rose-600" />
                            </span>
                            <span className="mt-3 text-base font-bold">Non-Veg</span>
                            <span className="mt-1 text-xs opacity-80">{nonVegCount} dish(es)</span>
                          </button>
                        </div>
                      </section>
                    );
                  }

                  const catItems = categoryAll.filter((i) => i.dietary_type === activeCategoryDiet);
                  return (
                    <section key={cat.id} className="border border-brand-border/60 bg-white/35 p-4 backdrop-blur-md sm:p-5">
                      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-brand-border pb-3">
                        <div className="flex items-center gap-2">
                          <h2 className="text-base font-semibold text-brand-navy">{cat.name}</h2>
                          <span
                            className={`border px-2 py-0.5 text-[11px] font-semibold ${
                              activeCategoryDiet === "VEG"
                                ? "border-emerald-300 bg-emerald-50 text-emerald-800"
                                : "border-rose-300 bg-rose-50 text-rose-800"
                            }`}
                          >
                            {activeCategoryDiet === "VEG" ? "Veg" : "Non-Veg"}
                          </span>
                        </div>
                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => setActiveCategoryDiet(null)}
                            className="inline-flex items-center gap-1 border border-brand-border bg-white/80 px-2.5 py-1 text-xs font-semibold text-brand-navy"
                          >
                            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
                            Veg / Non-Veg
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              setActiveCategoryId(null);
                              setActiveCategoryDiet(null);
                            }}
                            className="border border-brand-border bg-white/80 px-2.5 py-1 text-xs font-semibold text-brand-navy"
                          >
                            Categories
                          </button>
                        </div>
                      </div>
                      {catItems.length === 0 ? (
                        <p className="py-6 text-center text-xs text-brand-muted">
                          No dishes match this filter.
                        </p>
                      ) : (
                        <div className="divide-y divide-brand-border">
                          {catItems.map((item) => {
                            const qty = cart[item.id]?.quantity ?? 0;
                            return (
                              <div
                                key={item.id}
                                className="flex items-start justify-between gap-4 py-3.5"
                              >
                                <div>
                                  <div className="flex items-center gap-2">
                                    <span
                                      aria-label={
                                        item.dietary_type === "NON_VEG" ? "Non-Veg" : "Veg"
                                      }
                                      className={`inline-flex h-4 w-4 shrink-0 items-center justify-center border-2 ${
                                        item.dietary_type === "NON_VEG"
                                          ? "border-rose-600"
                                          : "border-emerald-600"
                                      }`}
                                    >
                                      <span
                                        className={`h-2 w-2 ${
                                          item.dietary_type === "NON_VEG"
                                            ? "bg-rose-600"
                                            : "bg-emerald-600"
                                        }`}
                                      />
                                    </span>
                                    <p className="text-sm font-bold text-brand-navy">
                                      {item.name}
                                    </p>
                                  </div>
                                  {item.description ? (
                                    <p className="mt-1 text-xs text-brand-muted">
                                      {item.description}
                                    </p>
                                  ) : null}
                                  <p className="mt-1.5 text-sm font-bold text-brand-navy">
                                    {menu.currency_code} {item.base_price}
                                  </p>
                                </div>
                                <div className="flex shrink-0 items-center gap-2">
                                  {qty === 0 ? (
                                    <Button
                                      size="sm"
                                      variant="outline"
                                      onClick={() => adjustQty(item, 1)}
                                      disabled={!menu.accepts_qr_ordering}
                                    >
                                      Add
                                    </Button>
                                  ) : (
                                    <>
                                      <button
                                        type="button"
                                        onClick={() => adjustQty(item, -1)}
                                        className="flex h-9 w-9 items-center justify-center border border-brand-border bg-white text-brand-navy"
                                        aria-label={`Remove one ${item.name}`}
                                      >
                                        <Minus className="h-3.5 w-3.5" />
                                      </button>
                                      <span className="w-6 text-center text-sm font-semibold">
                                        {qty}
                                      </span>
                                      <button
                                        type="button"
                                        onClick={() => adjustQty(item, 1)}
                                        className="flex h-9 w-9 items-center justify-center border border-brand-blue bg-brand-blue text-white"
                                        aria-label={`Add one ${item.name}`}
                                      >
                                        <Plus className="h-3.5 w-3.5" />
                                      </button>
                                    </>
                                  )}
                                </div>
                              </div>
                            );
                          })}
                        </div>
                      )}
                    </section>
                  );
                })
            )}

            {cartLines.length > 0 ? (
              <section id="qr-cart" className="border border-brand-blue/80 bg-white/80 p-5 backdrop-blur-sm">
                <div className="flex items-center gap-2 text-brand-navy">
                  <ShoppingBag className="h-4 w-4 text-brand-blue" />
                  <h2 className="text-base font-semibold">Your Order Cart</h2>
                </div>
                <div className="mt-3 space-y-1.5 text-sm">
                  {cartLines.map((line) => (
                    <div key={line.item.id} className="flex justify-between">
                      <span>
                        {line.quantity} × {line.item.name}
                      </span>
                      <span className="font-medium">
                        {menu.currency_code} {(Number(line.item.base_price) * line.quantity).toFixed(2)}
                      </span>
                    </div>
                  ))}
                </div>
                <input
                  placeholder="Special instructions (e.g. less spicy, no onion)"
                  value={specialNote}
                  onChange={(e) => setSpecialNote(e.target.value)}
                  className="mt-3 h-10 w-full rounded-md border border-brand-border px-3 text-sm"
                />
                <div className="mt-4 flex items-center justify-between border-t border-brand-border pt-3">
                  <span className="text-sm font-semibold text-brand-navy">
                    Estimated Subtotal: {menu.currency_code} {subtotal.toFixed(2)}
                  </span>
                  <Button onClick={() => void handlePlaceOrder()} disabled={placingOrder}>
                    {placingOrder ? "Placing Order..." : "Place Order"}
                  </Button>
                </div>
              </section>
            ) : null}

            {orders.filter((o) => myOrderNumbers.includes(o.order_number)).length > 0 ? (
              <section className="border border-brand-border/70 bg-white/70 p-5 backdrop-blur-sm">
                <h2 className="text-base font-semibold text-brand-navy">Your Table Orders</h2>
                <div className="mt-3 space-y-3">
                  {orders
                    .filter((o) => myOrderNumbers.includes(o.order_number))
                    .map((ord) => {
                      const steps = [
                        { key: "waiter", label: "Sent to Waiter" },
                        { key: "kitchen", label: "Sent to Kitchen" },
                        { key: "ready", label: "Ready" },
                        { key: "served", label: "Served" },
                      ];
                      const activeStep =
                        ord.status === "PENDING"
                          ? 0
                          : ord.status === "ACCEPTED" || ord.status === "PREPARING"
                            ? 1
                            : ord.status === "READY"
                              ? 2
                              : ord.status === "SERVED" || ord.status === "COMPLETED"
                                ? 3
                                : -1;
                      const statusLabel =
                        ord.status === "PENDING"
                          ? "With Waiter"
                          : ord.status === "ACCEPTED" || ord.status === "PREPARING"
                            ? "In Kitchen"
                            : ord.status === "READY"
                              ? "Ready"
                              : ord.status === "SERVED" || ord.status === "COMPLETED"
                                ? "Served"
                                : ord.status;
                      return (
                        <div
                          key={ord.order_number}
                          className="border border-brand-border bg-brand-surface p-3.5 text-sm"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-semibold text-brand-navy">
                              {ord.order_number}
                            </span>
                            <span
                              className={`border px-2 py-0.5 text-[11px] font-semibold ${
                                ord.status === "CANCELLED"
                                  ? "border-red-200 bg-red-50 text-red-700"
                                  : ord.status === "READY"
                                    ? "border-green-200 bg-green-50 text-green-800"
                                    : "border-orange-200 bg-orange-50 text-brand-blue"
                              }`}
                            >
                              {statusLabel}
                            </span>
                          </div>
                          <p className="mt-1.5 text-xs text-brand-muted">
                            {ord.items.map((i) => `${i.quantity}× ${i.item_name}`).join(", ")}
                          </p>

                          {ord.status !== "CANCELLED" ? (
                            <div className="mt-3 grid grid-cols-4 gap-1.5">
                              {steps.map((step, idx) => {
                                const done = idx <= activeStep;
                                const current = idx === activeStep;
                                return (
                                  <div key={step.key} className="space-y-1">
                                    <div
                                      className={`h-1.5 w-full ${
                                        done ? "bg-brand-blue" : "bg-brand-border"
                                      }`}
                                    />
                                    <p
                                      className={`text-[10px] leading-tight ${
                                        current
                                          ? "font-semibold text-brand-blue"
                                          : done
                                            ? "font-medium text-brand-navy"
                                            : "text-brand-muted"
                                      }`}
                                    >
                                      {step.label}
                                    </p>
                                  </div>
                                );
                              })}
                            </div>
                          ) : null}

                          <p className="mt-2.5 text-xs font-medium text-brand-navy">
                            Total: {menu.currency_code} {ord.total_amount} (incl. tax{" "}
                            {ord.tax_amount})
                          </p>
                        </div>
                      );
                    })}
                </div>
              </section>
            ) : null}

            <section className="border border-brand-border/70 bg-white/70 p-5 backdrop-blur-sm">
              <h2 className="text-base font-semibold text-brand-navy">Share Feedback</h2>
              <div className="mt-3 flex flex-wrap items-center gap-3">
                <select
                  value={rating}
                  onChange={(e) => setRating(Number(e.target.value))}
                  className="h-10 rounded-md border border-brand-border bg-white px-3 text-sm"
                >
                  {[5, 4, 3, 2, 1].map((n) => (
                    <option key={n} value={n}>
                      {n} / 5
                    </option>
                  ))}
                </select>
                <input
                  placeholder="Optional comment"
                  value={comment}
                  onChange={(e) => setComment(e.target.value)}
                  className="h-10 flex-1 rounded-md border border-brand-border px-3 text-sm"
                />
                <Button variant="outline" size="sm" onClick={() => void handleSubmitFeedback()}>
                  Send Feedback
                </Button>
              </div>
            </section>
            <footer className="pt-2 text-center text-[11px] font-medium text-brand-muted">
              DineOs, powered by TechmastersInnovation.
            </footer>
          </>
        ) : null}
      </main>
      {menu && cartLines.length > 0 ? (
        <div className="fixed inset-x-0 bottom-0 z-30 border-t border-brand-blue bg-brand-navy px-4 py-3 text-white pb-safe">
          <div className="mx-auto flex max-w-4xl items-center justify-between gap-3">
            <div className="text-sm">
              <span className="font-semibold">
                {cartLines.reduce((sum, l) => sum + l.quantity, 0)} item(s)
              </span>
              <span className="mx-2 opacity-60">•</span>
              <span className="font-semibold">
                {menu.currency_code} {subtotal.toFixed(2)}
              </span>
            </div>
            <button
              type="button"
              onClick={() => {
                document.getElementById("qr-cart")?.scrollIntoView({ behavior: "smooth" });
              }}
              className="inline-flex h-9 items-center gap-1.5 bg-brand-blue px-4 text-xs font-semibold text-white"
            >
              <ShoppingBag className="h-3.5 w-3.5" aria-hidden="true" />
              View Cart
            </button>
          </div>
        </div>
      ) : null}
    </div>
  );
}
