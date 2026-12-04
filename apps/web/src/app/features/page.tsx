import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { PublicFooter, PublicHeader } from "@/components/public-chrome";

export default function FeaturesPage() {
  const features = [
    {
      tag: "For Guests",
      title: "Easy Phone Menu (QR)",
      desc: "Guests scan the table QR code, filter Veg or Non-Veg dishes, see their waiter's name, and call the waiter in one tap.",
    },
    {
      tag: "For Waiters",
      title: "Waiter Screen & Table Locking",
      desc: "Waiters pick their tables, lock them so nobody else edits them, get calls only for their tables, and pass tables to another waiter anytime.",
    },
    {
      tag: "For Chefs",
      title: "Kitchen Screen (KDS)",
      desc: "Clear order cards with live timers and total dish counts so the kitchen cooks faster without losing track of any order.",
    },
    {
      tag: "For Owners",
      title: "Daily Sales & Stock",
      desc: "Check today's sales, UPI vs cash totals, popular dishes, customer reviews, and low-stock alerts from your phone or laptop.",
    },
    {
      tag: "For Billing",
      title: "0%-Fee UPI & WhatsApp Bills",
      desc: "Take UPI payments directly to your bank account with zero extra fees, print bills, and send PDF bills straight to WhatsApp.",
    },
    {
      tag: "Privacy & Backups",
      title: "Safe & Private Data",
      desc: "Every restaurant's data stays 100% separate and private, and you can download your sales and bill reports anytime.",
    },
  ];

  return (
    <div className="flex min-h-screen flex-col bg-[#F7F4EE] text-[#171614]">
      <PublicHeader />
      <main className="mx-auto w-full max-w-6xl flex-1 px-6 py-16">
        <div className="max-w-2xl">
          <p className="text-xs font-semibold uppercase tracking-[0.16em] text-[#C84B31]">Features</p>
          <h1 className="mt-2 font-serif text-5xl leading-tight text-[#171614]">
            Everything your restaurant needs in one place.
          </h1>
          <p className="mt-4 text-base leading-relaxed text-[#615D56]">
            Simple tools for guests, waiters, chefs, and owners—all connected live.
          </p>
        </div>

        <div className="mt-12 grid gap-x-10 gap-y-8 border-t border-[#E4DFD5] pt-10 md:grid-cols-2">
          {features.map((f) => (
            <div key={f.title} className="border-l-2 border-[#C84B31] pl-5">
              <div className="text-xs font-semibold uppercase tracking-wider text-[#615D56]">{f.tag}</div>
              <h2 className="mt-1 text-xl font-bold text-[#171614]">{f.title}</h2>
              <p className="mt-2 text-sm leading-relaxed text-[#615D56]">{f.desc}</p>
            </div>
          ))}
        </div>

        <div className="mt-14 border-t border-[#E4DFD5] pt-10">
          <Link
            href="/get-started"
            className="inline-flex items-center gap-2 rounded-lg bg-[#C84B31] px-6 py-3 text-sm font-semibold text-white transition-colors hover:bg-[#A83B24]"
          >
            Start Your Restaurant <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
      </main>
      <PublicFooter />
    </div>
  );
}
