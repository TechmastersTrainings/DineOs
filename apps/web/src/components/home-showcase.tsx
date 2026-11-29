"use client";

import { useState } from "react";
import { Check, ChefHat, ChevronDown, Clock, QrCode, Receipt, TrendingUp, Users } from "lucide-react";

type ShowcaseTab = "qr" | "waiter" | "kds" | "owner";

export function InteractivePlatformShowcase() {
  const [tab, setTab] = useState<ShowcaseTab>("qr");

  const tabs: { id: ShowcaseTab; label: string; icon: React.ReactNode }[] = [
    { id: "qr", label: "Shared Table QR", icon: <QrCode className="h-4 w-4" /> },
    { id: "waiter", label: "Waiter Review", icon: <Users className="h-4 w-4" /> },
    { id: "kds", label: "Kitchen Display", icon: <ChefHat className="h-4 w-4" /> },
    { id: "owner", label: "Owner & POS", icon: <TrendingUp className="h-4 w-4" /> },
  ];

  return (
    <div className="rounded-lg border border-[#E9E5DC] bg-white shadow-[0_6px_24px_rgba(32,35,33,0.06)]">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E9E5DC] bg-[#F8F6F1] px-4 py-3">
        <div className="flex flex-wrap gap-1.5">
          {tabs.map((t) => (
            <button
              key={t.id}
              onClick={() => setTab(t.id)}
              className={`inline-flex items-center gap-2 rounded-md px-3.5 py-2 text-xs font-semibold transition-colors ${
                tab === t.id
                  ? "bg-[#202321] text-white"
                  : "bg-white text-[#202321] border border-[#E9E5DC] hover:bg-[#E9E5DC]/50"
              }`}
            >
              {t.icon}
              {t.label}
            </button>
          ))}
        </div>
        <span className="font-mono text-xs text-[#747A75]">Cafe Aroma • Table 03 • Live Sync</span>
      </div>

      <div className="p-6">
        {tab === "qr" && (
          <div className="grid items-center gap-6 md:grid-cols-2">
            <div>
              <span className="inline-block rounded bg-[#FDF6E9] px-2.5 py-1 text-xs font-semibold text-[#9E6E20]">
                Collaborative Dining • Zero App Install
              </span>
              <h3 className="mt-3 font-serif text-2xl font-semibold text-[#202321]">
                One table, multiple guests, one shared cart.
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-[#747A75]">
                Every diner at Table 03 scans the same QR code, enters an optional name, and adds dishes to a single
                real-time shared cart. No kitchen ticket fires until your waiter reviews and approves the round.
              </p>
              <ul className="mt-4 space-y-2 text-xs font-medium text-[#202321]">
                <li className="flex items-center gap-2"><Check className="h-4 w-4 text-[#32845B]" /> Real-time WebSocket cart sync across all table devices</li>
                <li className="flex items-center gap-2"><Check className="h-4 w-4 text-[#32845B]" /> Guest attribution (Added by Rahul, Priya, Arjun)</li>
                <li className="flex items-center gap-2"><Check className="h-4 w-4 text-[#32845B]" /> One-tap Waiter Assistance &amp; Bill Request</li>
              </ul>
            </div>

            <div className="rounded-lg border border-[#E9E5DC] bg-[#F8F6F1] p-4">
              <div className="mb-3 flex items-center justify-between border-b border-[#E9E5DC] pb-2.5">
                <div>
                  <div className="text-sm font-bold">Table 03 — Shared Cart</div>
                  <div className="text-xs text-[#747A75]">Round 01 • 3 Guests Joined</div>
                </div>
                <span className="rounded bg-[#FDF6E9] px-2 py-0.5 text-xs font-semibold text-[#9E6E20]">Pending Waiter</span>
              </div>
              <div className="space-y-2 text-xs">
                <div className="flex justify-between rounded bg-white p-2.5 border border-[#E9E5DC]">
                  <div><strong>1x Chicken Biryani</strong><div className="text-[#566B52]">Added by Rahul</div></div>
                  <span className="font-semibold tabular-nums">₹280.00</span>
                </div>
                <div className="flex justify-between rounded bg-white p-2.5 border border-[#E9E5DC]">
                  <div><strong>1x Paneer Tikka</strong><div className="text-[#566B52]">Added by Priya</div></div>
                  <span className="font-semibold tabular-nums">₹240.00</span>
                </div>
                <div className="flex justify-between rounded bg-white p-2.5 border border-[#E9E5DC]">
                  <div><strong>2x Butter Naan</strong><div className="text-[#566B52]">Added by Arjun</div></div>
                  <span className="font-semibold tabular-nums">₹140.00</span>
                </div>
              </div>
              <div className="mt-3 flex items-center justify-between border-t border-[#E9E5DC] pt-2.5 text-sm font-bold tabular-nums">
                <span>Subtotal (excl. GST)</span>
                <span>₹660.00</span>
              </div>
            </div>
          </div>
        )}

        {tab === "waiter" && (
          <div className="grid items-center gap-6 md:grid-cols-2">
            <div>
              <span className="inline-block rounded bg-[#EEF4F8] px-2.5 py-1 text-xs font-semibold text-[#537C9D]">
                Waiter Control Centre
              </span>
              <h3 className="mt-3 font-serif text-2xl font-semibold text-[#202321]">
                Review, adjust, and dispatch rounds in one tap.
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-[#747A75]">
                Waiters see live floor cards with pending carts, edit quantities or special notes, and dispatch each
                confirmed round straight to the Kitchen Display System without losing previous rounds.
              </p>
            </div>
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="rounded-md border border-[#E9E5DC] bg-[#F8F6F1] p-3">
                <div className="flex justify-between font-bold"><span>TABLE 01</span><span className="text-[#537C9D]">Preparing</span></div>
                <div className="mt-1 text-[#747A75]">Round 01 • 2 Items</div>
              </div>
              <div className="rounded-md border border-[#E9E5DC] bg-white p-3">
                <div className="flex justify-between font-bold"><span>TABLE 02</span><span className="text-[#32845B]">Available</span></div>
                <div className="mt-1 text-[#747A75]">4 Seats • Patio</div>
              </div>
              <div className="rounded-md border-2 border-[#C76E4A] bg-[#FDF6E9] p-3 col-span-2">
                <div className="flex justify-between font-bold"><span>TABLE 03 • Cart Pending</span><span className="text-[#C76E4A]">₹693.00</span></div>
                <div className="mt-1 text-[#202321]">Guests: Rahul, Priya, Arjun • 4 Items</div>
                <div className="mt-2 inline-block rounded bg-[#C76E4A] px-2.5 py-1 font-semibold text-white">SEND ORDER TO KITCHEN</div>
              </div>
            </div>
          </div>
        )}

        {tab === "kds" && (
          <div className="grid items-center gap-6 md:grid-cols-2">
            <div>
              <span className="inline-block rounded bg-[#EDF6F1] px-2.5 py-1 text-xs font-semibold text-[#32845B]">
                High-Contrast Kitchen Display
              </span>
              <h3 className="mt-3 font-serif text-2xl font-semibold text-[#202321]">
                Zero lost tickets. Built for busy kitchens.
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-[#747A75]">
                Only waiter-confirmed rounds reach the kitchen. Tickets display table number, round number, waiter,
                guest attribution, and live prep timers—resynchronizing automatically on refresh.
              </p>
            </div>
            <div className="rounded-lg bg-[#171918] p-4">
              <div className="rounded-md border-t-4 border-t-[#C76E4A] bg-white p-4 text-[#202321]">
                <div className="flex items-center justify-between">
                  <strong className="text-lg">Table 03</strong>
                  <span className="inline-flex items-center gap-1 rounded bg-[#FDF6E9] px-2 py-0.5 text-xs font-semibold text-[#9E6E20]">
                    <Clock className="h-3 w-3" /> 04:18
                  </span>
                </div>
                <div className="mt-0.5 font-mono text-xs text-[#747A75]">Round 01 • Waiter: Ravi • Guests: Rahul, Priya, Arjun</div>
                <div className="my-3 border-y border-[#E9E5DC] py-2 text-sm font-semibold">
                  1x Chicken Biryani • 1x Paneer Tikka • 2x Butter Naan
                </div>
                <div className="rounded bg-[#566B52] py-2 text-center text-xs font-semibold text-white">Mark Ready</div>
              </div>
            </div>
          </div>
        )}

        {tab === "owner" && (
          <div className="grid items-center gap-6 md:grid-cols-2">
            <div>
              <span className="inline-block rounded bg-[#E9E5DC] px-2.5 py-1 text-xs font-semibold text-[#202321]">
                POS, GST &amp; Owner Analytics
              </span>
              <h3 className="mt-3 font-serif text-2xl font-semibold text-[#202321]">
                Consolidated table billing &amp; real-time P&amp;L.
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-[#747A75]">
                Consolidate every order round into one GST invoice, accept split Cash, Card, UPI, or server-verified
                Razorpay payments, and track live sales, AOV, inventory, and reviews from your Owner Dashboard.
              </p>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="rounded-md border border-[#E9E5DC] bg-[#F8F6F1] p-3.5">
                <div className="text-xs text-[#747A75]">Today&apos;s Revenue</div>
                <div className="mt-1 text-xl font-bold tabular-nums">₹48,920.00</div>
              </div>
              <div className="rounded-md border border-[#E9E5DC] bg-[#F8F6F1] p-3.5">
                <div className="text-xs text-[#747A75]">Avg Order Value</div>
                <div className="mt-1 text-xl font-bold tabular-nums">₹764.00</div>
              </div>
              <div className="col-span-2 flex items-center justify-between rounded-md border border-[#E9E5DC] bg-white p-3.5 text-xs">
                <span className="inline-flex items-center gap-2 font-semibold"><Receipt className="h-4 w-4 text-[#C76E4A]" /> Consolidated GST Invoice #INV-84A1</span>
                <span className="rounded bg-[#EDF6F1] px-2 py-0.5 font-semibold text-[#32845B]">PAID • UPI</span>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export function HomeFAQ() {
  const [openIdx, setOpenIdx] = useState<number | null>(0);
  const faqs = [
    {
      q: "Do customers need to download an app to order?",
      a: "No. Guests scan the table QR code and open the DineOS mobile web portal directly in Safari or Chrome.",
    },
    {
      q: "Can multiple guests at the same table order together?",
      a: "Yes. Everyone at the table joins the same active table session and adds items to one real-time Shared Table Cart with individual guest attribution.",
    },
    {
      q: "Do customer orders go straight to the kitchen?",
      a: "No—by design, waiters review and approve each shared cart round before dispatching it to the Kitchen Display System, preventing accidental or duplicate kitchen tickets.",
    },
    {
      q: "How is multi-restaurant data isolated?",
      a: "Every restaurant is isolated by server-enforced RBAC, tenant-bound JWTs, PostgreSQL Row-Level Security, and tenant-prefixed Cloudflare R2 storage.",
    },
  ];

  return (
    <div className="space-y-3">
      {faqs.map((item, idx) => {
        const isOpen = openIdx === idx;
        return (
          <div key={item.q} className="rounded-lg border border-[#E9E5DC] bg-white">
            <button
              onClick={() => setOpenIdx(isOpen ? null : idx)}
              className="flex w-full items-center justify-between px-5 py-4 text-left text-sm font-semibold text-[#202321]"
            >
              <span>{item.q}</span>
              <ChevronDown className={`h-4 w-4 text-[#747A75] transition-transform ${isOpen ? "rotate-180" : ""}`} />
            </button>
            {isOpen && <div className="border-t border-[#E9E5DC] px-5 py-3.5 text-sm text-[#747A75]">{item.a}</div>}
          </div>
        );
      })}
    </div>
  );
}
