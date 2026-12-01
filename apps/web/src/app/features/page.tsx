import { PublicFooter, PublicHeader } from "@/components/public-chrome";
import { Card } from "@/components/ui";

export default function FeaturesPage() {
  const features = [
    [
      "Collaborative QR Table Ordering",
      "Zero-app table QR menus with Veg/Non-Veg filters, variants, add-ons, itemized order tracking, live kitchen progress bars, and post-meal reviews.",
    ],
    [
      "Kitchen Display System (KDS)",
      "Real-time WebSocket tickets, All-Day Prep dish counters, color-coded SLA timers, and refresh-safe synchronization.",
    ],
    [
      "Waiter Control Centre",
      "Live sound alerts, shared cart review, Direct UPI QR & Cash collection, WhatsApp/Print GST bills, and 1-tap table reset.",
    ],
    [
      "Owner Dashboard & Analytics",
      "Permanent DINE-REST business ID, date-filtered revenue (Today/7D/30D/All), UPI vs Cash totals, settled bills, and staff codes.",
    ],
    [
      "Super Admin 360° & Activity Timeline",
      "Day-1-to-Present restaurant timeline, automatic grouped incident detection, support tickets, and exportable audit logs.",
    ],
    [
      "Database Portal & Tenant Isolation",
      "Server-enforced RBAC, PostgreSQL Row-Level Security, masked read-only SQL explorer, and 1-click JSON/CSV backups.",
    ],
  ];
  return (
    <div className="min-h-screen flex flex-col bg-[#F8F6F1]">
      <PublicHeader />
      <main className="mx-auto flex-1 max-w-6xl px-6 py-14 animate-fade-up">
        <h1 className="font-serif text-4xl font-semibold">Platform Capabilities</h1>
        <p className="mt-2 max-w-2xl text-[#747A75]">
          Every module in DineOS is connected in real time—built for commercial restaurant &amp; hotel operations.
        </p>
        <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {features.map(([title, desc]) => (
            <Card key={title} className="hover:-translate-y-0.5 hover:border-[#C76E4A]/40 hover:shadow-md">
              <h2 className="text-base font-semibold">{title}</h2>
              <p className="mt-2 text-sm text-[#747A75]">{desc}</p>
            </Card>
          ))}
        </div>
      </main>
      <PublicFooter />
    </div>
  );
}
