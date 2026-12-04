"use client";

import { useState } from "react";
import { Check, ChefHat, ChevronDown, Clock, Lock, QrCode, Receipt, TrendingUp, Users } from "lucide-react";

type ShowcaseTab = "qr" | "waiter" | "kds" | "owner";

export function InteractivePlatformShowcase() {
  const [tab, setTab] = useState<ShowcaseTab>("qr");

  const tabs: { id: ShowcaseTab; label: string; icon: React.ReactNode }[] = [
    { id: "qr", label: "Guest QR Menu", icon: <QrCode className="h-4 w-4" /> },
    { id: "waiter", label: "Waiter Screen", icon: <Users className="h-4 w-4" /> },
    { id: "kds", label: "Kitchen Screen", icon: <ChefHat className="h-4 w-4" /> },
    { id: "owner", label: "Bills & Sales", icon: <TrendingUp className="h-4 w-4" /> },
  ];

  return (
    <div className="overflow-hidden rounded-xl border border-[#E4DFD5] bg-white text-[#171614] shadow-[0_8px_30px_rgba(23,22,20,0.06)]">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E4DFD5] bg-[#F7F4EE] px-5 py-3">
        <div className="flex flex-wrap gap-1.5">
          {tabs.map((t) => (
            <button
              key={t.id}
              onClick={() => setTab(t.id)}
              className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-semibold transition-colors ${
                tab === t.id
                  ? "bg-[#171614] text-white"
                  : "border border-[#E4DFD5] bg-white text-[#615D56] hover:text-[#171614]"
              }`}
            >
              {t.icon}
              {t.label}
            </button>
          ))}
        </div>
        <span className="font-mono text-xs text-[#615D56]">Cafe Aroma · Table 03 · Live</span>
      </div>

      <div className="p-6 sm:p-10">
        {tab === "qr" && (
          <div className="grid items-center gap-10 md:grid-cols-2">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-[#C84B31]">
                For Guests
              </p>
              <h3 className="mt-2 font-serif text-3xl text-[#171614]">
                One table, many friends, one shared order.
              </h3>
              <p className="mt-3 text-sm leading-relaxed text-[#615D56]">
                Guests scan the QR code on Table 03, see their waiter&apos;s name, and add dishes to one shared list.
                Nothing goes to the kitchen until the waiter checks and approves it.
              </p>
              <ul className="mt-5 space-y-2.5 text-xs font-medium text-[#171614]">
                <li className="flex items-center gap-2.5">
                  <Check className="h-4 w-4 text-[#2D6A4F]" /> Everyone at the table sees new items right away
                </li>
                <li className="flex items-center gap-2.5">
                  <Check className="h-4 w-4 text-[#2D6A4F]" /> Shows who is serving your table (and if transferred)
                </li>
                <li className="flex items-center gap-2.5">
                  <Check className="h-4 w-4 text-[#2D6A4F]" /> One-tap button to call your table&apos;s waiter
                </li>
              </ul>
            </div>

            <div className="rounded-xl border border-[#E4DFD5] bg-[#F7F4EE] p-5">
              <div className="mb-3 flex items-center justify-between border-b border-[#E4DFD5] pb-3">
                <div>
                  <div className="text-sm font-bold text-[#171614]">Table 03 — Shared Order</div>
                  <div className="text-xs text-[#615D56]">Round 01 · 3 Guests · Waiter: Don</div>
                </div>
                <span className="rounded border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-xs font-semibold text-[#92400E]">
                  Waiting for Waiter
                </span>
              </div>
              <div className="space-y-2 text-xs">
                <div className="flex items-center justify-between rounded-lg border border-[#E4DFD5] bg-white p-3">
                  <div>
                    <strong className="text-[#171614]">1x Chicken Biryani</strong>
                    <div className="text-[#2D6A4F]">Ordered by Rahul</div>
                  </div>
                  <span className="font-mono font-semibold tabular-nums">₹280.00</span>
                </div>
                <div className="flex items-center justify-between rounded-lg border border-[#E4DFD5] bg-white p-3">
                  <div>
                    <strong className="text-[#171614]">1x Paneer Tikka</strong>
                    <div className="text-[#2D6A4F]">Ordered by Priya</div>
                  </div>
                  <span className="font-mono font-semibold tabular-nums">₹240.00</span>
                </div>
                <div className="flex items-center justify-between rounded-lg border border-[#E4DFD5] bg-white p-3">
                  <div>
                    <strong className="text-[#171614]">2x Butter Naan</strong>
                    <div className="text-[#2D6A4F]">Ordered by Arjun</div>
                  </div>
                  <span className="font-mono font-semibold tabular-nums">₹140.00</span>
                </div>
              </div>
              <div className="mt-3 flex items-center justify-between border-t border-[#E4DFD5] pt-3 text-sm font-bold tabular-nums">
                <span>Subtotal</span>
                <span className="font-mono text-[#C84B31]">₹660.00</span>
              </div>
            </div>
          </div>
        )}

        {tab === "waiter" && (
          <div className="grid items-center gap-10 md:grid-cols-2">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-[#2D6A4F]">
                For Waiters
              </p>
              <h3 className="mt-2 font-serif text-3xl text-[#171614]">
                Take your tables, lock them, and transfer anytime.
              </h3>
              <p className="mt-3 text-sm leading-relaxed text-[#615D56]">
                Each waiter can take as many tables as they want. Once locked, other waiters cannot touch your table,
                and all guest calls from that table come only to you.
              </p>
            </div>
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="rounded-lg border border-[#E4DFD5] bg-[#F7F4EE] p-4">
                <div className="flex justify-between font-bold">
                  <span>TABLE 01</span>
                  <span className="inline-flex items-center gap-1 text-[#615D56]"><Lock className="h-3 w-3" /> Alex</span>
                </div>
                <div className="mt-1 text-[#615D56]">Cooking now</div>
              </div>
              <div className="rounded-lg border border-[#E4DFD5] bg-white p-4">
                <div className="flex justify-between font-bold">
                  <span>TABLE 02</span>
                  <span className="text-[#2D6A4F]">Free</span>
                </div>
                <div className="mt-1 text-[#615D56]">4 Seats · Patio</div>
              </div>
              <div className="col-span-2 rounded-lg border-2 border-[#C84B31] bg-[#FDF8F6] p-4">
                <div className="flex justify-between font-bold">
                  <span>TABLE 03 · Locked to You (Don)</span>
                  <span className="font-mono text-[#C84B31]">₹693.00</span>
                </div>
                <div className="mt-1 text-[#615D56]">Guests: Rahul, Priya, Arjun · 4 Items</div>
                <div className="mt-3 inline-block rounded-lg bg-[#C84B31] px-3.5 py-1.5 font-semibold text-white">
                  Send to Kitchen
                </div>
              </div>
            </div>
          </div>
        )}

        {tab === "kds" && (
          <div className="grid items-center gap-10 md:grid-cols-2">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-[#92400E]">
                For Chefs
              </p>
              <h3 className="mt-2 font-serif text-3xl text-[#171614]">
                Clear kitchen cards. Zero missed dishes.
              </h3>
              <p className="mt-3 text-sm leading-relaxed text-[#615D56]">
                Only orders approved by a waiter appear in the kitchen. Each card shows the table number, waiter name,
                dishes, and how long it has been cooking.
              </p>
            </div>
            <div className="rounded-xl bg-[#11100E] p-5">
              <div className="rounded-lg border-t-4 border-t-[#C84B31] bg-white p-4 text-[#171614]">
                <div className="flex items-center justify-between">
                  <strong className="text-lg">Table 03</strong>
                  <span className="inline-flex items-center gap-1 rounded border border-amber-200 bg-amber-50 px-2.5 py-0.5 font-mono text-xs font-semibold text-[#92400E]">
                    <Clock className="h-3 w-3" /> 04:18
                  </span>
                </div>
                <div className="mt-0.5 font-mono text-xs text-[#615D56]">Round 01 · Waiter: Don</div>
                <div className="my-3 border-y border-[#E4DFD5] py-2.5 text-sm font-semibold">
                  1x Chicken Biryani · 1x Paneer Tikka · 2x Butter Naan
                </div>
                <div className="rounded-lg bg-[#2D6A4F] py-2 text-center text-xs font-semibold text-white">
                  Mark Ready
                </div>
              </div>
            </div>
          </div>
        )}

        {tab === "owner" && (
          <div className="grid items-center gap-10 md:grid-cols-2">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-[#2D6A4F]">
                For Owners &amp; Cashiers
              </p>
              <h3 className="mt-2 font-serif text-3xl text-[#171614]">
                One final bill and clear daily sales.
              </h3>
              <p className="mt-3 text-sm leading-relaxed text-[#615D56]">
                Put all rounds into one GST bill, take Cash or 0%-fee UPI, share the PDF bill on WhatsApp, and check
                your daily earnings anytime.
              </p>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="rounded-lg border border-[#E4DFD5] bg-[#F7F4EE] p-4">
                <div className="text-xs text-[#615D56]">Today&apos;s Sales</div>
                <div className="mt-1 font-mono text-xl font-bold tabular-nums">₹48,920.00</div>
              </div>
              <div className="rounded-lg border border-[#E4DFD5] bg-[#F7F4EE] p-4">
                <div className="text-xs text-[#615D56]">Average Bill</div>
                <div className="mt-1 font-mono text-xl font-bold tabular-nums text-[#2D6A4F]">₹764.00</div>
              </div>
              <div className="col-span-2 flex items-center justify-between rounded-lg border border-[#E4DFD5] bg-white p-4 text-xs">
                <span className="inline-flex items-center gap-2 font-semibold">
                  <Receipt className="h-4 w-4 text-[#C84B31]" /> Bill #INV-84A1
                </span>
                <span className="rounded border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 font-semibold text-[#2D6A4F]">
                  PAID · UPI
                </span>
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
      q: "Do guests need to download an app?",
      a: "No. Guests just scan the QR code on their table and the menu opens right in their phone browser.",
    },
    {
      q: "Can friends at the same table order together?",
      a: "Yes. Everyone at the table joins the same shared order, and each item shows who added it.",
    },
    {
      q: "Do guest orders go straight to the kitchen?",
      a: "No. Your waiter checks the order first and taps one button to send it to the kitchen, so there are no mistakes.",
    },
    {
      q: "How much does DineOS cost?",
      a: "There is only one simple plan: ₹1,499/- for the first month (including setup), and then ₹999 every month with all features included.",
    },
  ];

  return (
    <div className="divide-y divide-[#E4DFD5] border-y border-[#E4DFD5] bg-white">
      {faqs.map((item, idx) => {
        const isOpen = openIdx === idx;
        return (
          <div key={item.q}>
            <button
              onClick={() => setOpenIdx(isOpen ? null : idx)}
              className="flex w-full items-center justify-between px-4 py-5 text-left text-sm font-semibold text-[#171614] hover:bg-[#F7F4EE]/60"
            >
              <span>{item.q}</span>
              <ChevronDown className={`h-4 w-4 shrink-0 text-[#615D56] transition-transform ${isOpen ? "rotate-180" : ""}`} />
            </button>
            {isOpen && <div className="px-4 pb-5 text-sm leading-relaxed text-[#615D56]">{item.a}</div>}
          </div>
        );
      })}
    </div>
  );
}
