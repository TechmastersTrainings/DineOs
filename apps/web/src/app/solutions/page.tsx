import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { PublicFooter, PublicHeader } from "@/components/public-chrome";

export default function SolutionsPage() {
  const solutions = [
    {
      tag: "Restaurants & Bistros",
      title: "Full-Service Dining",
      desc: "Guests order from the table QR, waiters lock their tables, receive calls from their tables only, and print or share WhatsApp bills.",
    },
    {
      tag: "Cafes & Quick Service",
      title: "Fast Counter & QR Orders",
      desc: "Quick menu browsing on the guest's phone, clear kitchen cards with timers, and instant 0%-fee UPI payments.",
    },
    {
      tag: "Multi-Branch Groups",
      title: "All Branches in One Place",
      desc: "Check sales, menus, staff accounts, and table activity across every branch from one owner login.",
    },
  ];

  return (
    <div className="flex min-h-screen flex-col bg-[#F7F4EE] text-[#171614]">
      <PublicHeader />
      <main className="mx-auto w-full max-w-6xl flex-1 px-6 py-16">
        <div className="max-w-2xl">
          <p className="text-xs font-semibold uppercase tracking-[0.16em] text-[#C84B31]">Solutions</p>
          <h1 className="mt-2 font-serif text-5xl leading-tight text-[#171614]">
            Built for every kind of food business.
          </h1>
          <p className="mt-4 text-base leading-relaxed text-[#615D56]">
            Whether you run a single cafe or multiple busy dining rooms, DineOS keeps your floor and kitchen in sync.
          </p>
        </div>

        <div className="mt-12 grid gap-8 border-t border-[#E4DFD5] pt-10 md:grid-cols-3">
          {solutions.map((s) => (
            <div key={s.title} className="border-l-2 border-[#C84B31] pl-5">
              <div className="text-xs font-semibold uppercase tracking-wider text-[#615D56]">{s.tag}</div>
              <h2 className="mt-1 text-xl font-bold text-[#171614]">{s.title}</h2>
              <p className="mt-2 text-sm leading-relaxed text-[#615D56]">{s.desc}</p>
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
