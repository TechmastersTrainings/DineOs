import { PublicFooter, PublicHeader } from "@/components/public-chrome";
import { Card } from "@/components/ui";

export default function FeaturesPage() {
  const features = [
    ["Customer QR Ordering", "Zero-app table QR menus with variants, add-ons, multi-order table sessions, and live order tracking."],
    ["Kitchen Display System", "Real-time WebSocket tickets, station routing, elapsed timers, and refresh-safe synchronization."],
    ["Waiter Service Portal", "Instant alerts for waiter calls, bill requests, and ready-to-serve orders on mobile or tablet."],
    ["Cashier POS & Razorpay", "Itemized GST billing, split/partial payments, server-verified Razorpay checkout, and Z-reports."],
    ["Owner Analytics & Inventory", "Database-backed sales KPIs, popular dishes, stock tracking, coupons, and CSV exports."],
    ["Multi-Tenant Isolation", "Server-enforced RBAC, PostgreSQL Row-Level Security, and tenant-scoped Cloudflare R2 storage."],
  ];
  return (
    <div className="min-h-screen flex flex-col bg-[#F8F6F1]">
      <PublicHeader />
      <main className="mx-auto flex-1 max-w-6xl px-6 py-14">
        <h1 className="font-serif text-4xl font-semibold">Platform Capabilities</h1>
        <p className="mt-2 max-w-2xl text-[#747A75]">Every module in DineOS is connected in real time—built for commercial restaurant operations.</p>
        <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {features.map(([title, desc]) => (
            <Card key={title}><h2 className="text-base font-semibold">{title}</h2><p className="mt-2 text-sm text-[#747A75]">{desc}</p></Card>
          ))}
        </div>
      </main>
      <PublicFooter />
    </div>
  );
}
