import Link from "next/link";
import { PublicFooter, PublicHeader } from "@/components/public-chrome";
import { Card } from "@/components/ui";

export default function PricingPage() {
  const plans = [
    { name: "Starter", price: "₹1,499/mo", desc: "1 branch, up to 15 tables, QR ordering, KDS & POS." },
    { name: "Growth", price: "₹2,999/mo", desc: "Up to 5 branches, 60 tables, Inventory, Coupons & Analytics." },
    { name: "Enterprise", price: "Custom", desc: "Unlimited branches, dedicated support, custom SLA." },
  ];
  return (
    <div className="min-h-screen flex flex-col bg-[#F8F6F1]">
      <PublicHeader />
      <main className="mx-auto flex-1 max-w-5xl px-6 py-14">
        <h1 className="font-serif text-4xl font-semibold">Transparent SaaS Pricing</h1>
        <div className="mt-8 grid gap-5 sm:grid-cols-3">
          {plans.map((p) => (
            <Card key={p.name} className="flex flex-col justify-between">
              <div>
                <h2 className="text-lg font-semibold">{p.name}</h2>
                <div className="mt-2 text-2xl font-bold tabular-nums">{p.price}</div>
                <p className="mt-2 text-sm text-[#747A75]">{p.desc}</p>
              </div>
              <Link href="/get-started" className="mt-6 block rounded-md bg-[#C76E4A] px-4 py-2 text-center text-sm font-semibold text-white">
                Start Free Trial
              </Link>
            </Card>
          ))}
        </div>
      </main>
      <PublicFooter />
    </div>
  );
}
