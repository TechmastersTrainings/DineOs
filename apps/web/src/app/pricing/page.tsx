import Link from "next/link";
import { Check } from "lucide-react";
import { PublicFooter, PublicHeader } from "@/components/public-chrome";

export default function PricingPage() {
  const included = [
    "Table QR ordering for all guests at a table",
    "Waiter table locking, calls & table transfer",
    "Kitchen screen with timers & dish totals",
    "0%-fee direct UPI, cash & WhatsApp PDF bills",
    "Owner daily sales reports & stock tracking",
    "Works on any phone, tablet, or computer",
  ];

  return (
    <div className="flex min-h-screen flex-col bg-[#F7F4EE] text-[#171614]">
      <PublicHeader />
      <main className="mx-auto w-full max-w-6xl flex-1 px-6 py-16">
        <div className="max-w-2xl">
          <p className="text-xs font-semibold uppercase tracking-[0.16em] text-[#C84B31]">Simple Pricing</p>
          <h1 className="mt-2 font-serif text-5xl text-[#171614]">
            One simple plan. Everything included.
          </h1>
          <p className="mt-3 text-sm leading-relaxed text-[#615D56]">
            No hidden fees on UPI payments. Pay ₹1,499/- for your first month (setup included), and ₹999 every month
            after that.
          </p>
        </div>

        <div className="mt-12 grid overflow-hidden rounded-xl border border-[#171614] lg:grid-cols-[1.2fr_0.8fr]">
          <div className="bg-white p-8 sm:p-10">
            <div className="text-xs font-semibold uppercase tracking-wider text-[#615D56]">
              What You Get
            </div>
            <h2 className="mt-2 font-serif text-3xl text-[#171614]">Every tool your restaurant needs.</h2>
            <ul className="mt-6 grid gap-3.5 text-sm font-medium text-[#171614] sm:grid-cols-2">
              {included.map((feat) => (
                <li key={feat} className="flex items-start gap-2.5">
                  <Check className="mt-0.5 h-4 w-4 shrink-0 text-[#2D6A4F]" />
                  <span>{feat}</span>
                </li>
              ))}
            </ul>
          </div>

          <div className="flex flex-col justify-between bg-[#11100E] p-8 text-white sm:p-10">
            <div>
              <span className="inline-block rounded bg-[#C84B31] px-2.5 py-0.5 text-xs font-semibold text-white">
                Single Plan
              </span>
              <div className="mt-5 flex items-baseline gap-2">
                <span className="font-mono text-5xl font-bold tabular-nums">₹999</span>
                <span className="text-sm text-[#A8A29E]">/ month</span>
              </div>
              <div className="mt-4 rounded-lg border border-white/15 bg-white/5 px-4 py-3 text-xs">
                <div className="font-semibold text-white">First Month (with Setup): ₹1,499/-</div>
                <div className="mt-0.5 text-[#A8A29E]">
                  Pay ₹1,499/- for the first month including setup, then only ₹999 every month after that.
                </div>
              </div>
            </div>

            <Link
              href="/get-started"
              className="mt-8 block rounded-lg bg-[#C84B31] px-5 py-3 text-center text-sm font-semibold text-white transition-colors hover:bg-[#A83B24]"
            >
              Start Now — ₹1,499 First Month
            </Link>
          </div>
        </div>
      </main>
      <PublicFooter />
    </div>
  );
}
