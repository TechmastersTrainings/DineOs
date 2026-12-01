import Link from "next/link";
import {
  ArrowRight,
  BarChart3,
  ChefHat,
  CreditCard,
  Layers,
  QrCode,
  ShieldCheck,
  Users,
} from "lucide-react";
import { HomeFAQ, InteractivePlatformShowcase } from "@/components/home-showcase";
import { PublicFooter, PublicHeader } from "@/components/public-chrome";
import { Card } from "@/components/ui";

export default function HomePage() {
  const workflow = [
    { step: "01", title: "Scan & Join", desc: "Guests scan the table QR and join one shared table session." },
    { step: "02", title: "Shared Cart", desc: "Multiple diners add dishes together with live WebSocket sync." },
    { step: "03", title: "Waiter Approval", desc: "Waiter reviews, adjusts, and dispatches each round to the kitchen." },
    { step: "04", title: "Kitchen & Serve", desc: "KDS tracks prep timers and alerts waiters when dishes are ready." },
    { step: "05", title: "Bill & Reconcile", desc: "Cashier generates one consolidated GST bill across all rounds." },
  ];

  const plans = [
    {
      name: "Starter",
      price: "₹1,499",
      period: "/month",
      desc: "Single-branch cafes and bistros.",
      points: ["1 Branch & up to 15 Tables", "Shared Table QR Ordering", "KDS, Waiter & Cashier POS"],
    },
    {
      name: "Growth",
      price: "₹2,999",
      period: "/month",
      featured: true,
      desc: "Growing restaurants & multi-outlet brands.",
      points: ["Up to 5 Branches & 60 Tables", "Inventory & Coupons Engine", "Owner Analytics & CSV Exports"],
    },
    {
      name: "Enterprise",
      price: "Custom",
      period: "",
      desc: "Hospitality groups & franchises.",
      points: ["Unlimited Branches & Tables", "Dedicated Onboarding & SLA", "Custom Integrations"],
    },
  ];

  return (
    <div className="min-h-screen flex flex-col bg-[#F8F6F1] text-[#202321]">
      <PublicHeader />

      <main className="flex-1">
        {/* 1. Hero & Positioning */}
        <section className="relative overflow-hidden mx-auto max-w-6xl px-6 pb-16 pt-16 sm:pt-20">
          <div className="pointer-events-none absolute inset-x-0 top-0 -z-10 h-80 bg-[radial-gradient(ellipse_at_top,rgba(199,110,74,0.12),transparent_65%)]" />
          <div className="mx-auto max-w-3xl text-center animate-fade-up">
            <span className="inline-flex items-center gap-2 rounded-full border border-[#E9E5DC] bg-white px-3.5 py-1 text-xs font-semibold text-[#566B52] shadow-xs">
              <span className="h-2 w-2 rounded-full bg-[#32845B] animate-pulse" />
              The Operating System for Restaurants
            </span>
            <h1 className="mt-5 font-serif text-4xl font-semibold tracking-tight text-[#202321] sm:text-6xl sm:leading-[1.08]">
              Every Table. Every Order. One Platform.
            </h1>
            <p className="mx-auto mt-5 max-w-2xl text-base leading-relaxed text-[#747A75] sm:text-lg">
              DineOS connects collaborative QR table ordering, waiter cart approval, real-time kitchen displays,
              GST billing with Direct UPI &amp; Cash, and multi-branch owner analytics in one isolated SaaS platform.
            </p>
            <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
              <Link
                href="/get-started"
                className="inline-flex items-center gap-2 rounded-md bg-[#C76E4A] px-6 py-3 text-sm font-semibold text-white shadow-sm transition-all duration-150 hover:-translate-y-0.5 hover:bg-[#B45D3A] hover:shadow-md active:scale-[0.98]"
              >
                Onboard Your Restaurant <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                href="/login"
                className="inline-flex items-center gap-2 rounded-md border border-[#E9E5DC] bg-white px-6 py-3 text-sm font-semibold text-[#202321] transition-all duration-150 hover:-translate-y-0.5 hover:bg-[#E9E5DC]/50 active:scale-[0.98]"
              >
                Staff &amp; Owner Sign In
              </Link>
            </div>
          </div>

          {/* Interactive Product Showcase (QR, Waiter, KDS, Owner/POS) */}
          <div className="mt-14">
            <InteractivePlatformShowcase />
          </div>
        </section>

        {/* 2. End-to-End Restaurant Workflow */}
        <section className="border-y border-[#E9E5DC] bg-white py-16">
          <div className="mx-auto max-w-6xl px-6">
            <div className="max-w-xl">
              <span className="text-xs font-semibold uppercase tracking-wider text-[#C76E4A]">Operational Flow</span>
              <h2 className="mt-2 font-serif text-3xl font-semibold">Built around real restaurant discipline.</h2>
            </div>
            <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
              {workflow.map((w) => (
                <div key={w.step} className="rounded-xl border border-[#E9E5DC] bg-[#F8F6F1] p-4 transition-all duration-200 hover:-translate-y-1 hover:border-[#C76E4A]/50 hover:bg-white hover:shadow-md">
                  <div className="font-mono text-xs font-bold text-[#C76E4A]">{w.step}</div>
                  <h3 className="mt-2 text-sm font-bold">{w.title}</h3>
                  <p className="mt-1 text-xs leading-relaxed text-[#747A75]">{w.desc}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* 3. Feature Modules */}
        <section className="mx-auto max-w-6xl px-6 py-16">
          <div className="max-w-xl">
            <span className="text-xs font-semibold uppercase tracking-wider text-[#566B52]">Complete Ecosystem</span>
            <h2 className="mt-2 font-serif text-3xl font-semibold">Six connected portals. Zero fragmented tools.</h2>
          </div>

          <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            <Card>
              <QrCode className="h-5 w-5 text-[#C76E4A]" />
              <h3 className="mt-3 text-base font-semibold">Shared Table QR Portal</h3>
              <p className="mt-1.5 text-sm text-[#747A75]">Unique cryptographic QR per table, multi-guest cart sync, modifiers, and round-by-round live tracking.</p>
            </Card>
            <Card>
              <Users className="h-5 w-5 text-[#566B52]" />
              <h3 className="mt-3 text-base font-semibold">Waiter Control Centre</h3>
              <p className="mt-1.5 text-sm text-[#747A75]">Interactive floor cards, pending cart review, quantity edits, and one-tap kitchen round dispatch.</p>
            </Card>
            <Card>
              <ChefHat className="h-5 w-5 text-[#202321]" />
              <h3 className="mt-3 text-base font-semibold">Kitchen Display System</h3>
              <p className="mt-1.5 text-sm text-[#747A75]">High-contrast touch tickets with round numbers, waiter attribution, elapsed timers, and refresh recovery.</p>
            </Card>
            <Card>
              <CreditCard className="h-5 w-5 text-[#C76E4A]" />
              <h3 className="mt-3 text-base font-semibold">Cashier POS &amp; Razorpay</h3>
              <p className="mt-1.5 text-sm text-[#747A75]">Consolidated GST invoices, split &amp; partial payments, Cash/Card/UPI, and server-verified Razorpay webhooks.</p>
            </Card>
            <Card>
              <BarChart3 className="h-5 w-5 text-[#537C9D]" />
              <h3 className="mt-3 text-base font-semibold">Owner Analytics &amp; Stock</h3>
              <p className="mt-1.5 text-sm text-[#747A75]">Database-backed sales KPIs, popular dishes, inventory stock alerts, coupons, reviews, and CSV exports.</p>
            </Card>
            <Card>
              <ShieldCheck className="h-5 w-5 text-[#32845B]" />
              <h3 className="mt-3 text-base font-semibold">Enterprise Multi-Tenancy</h3>
              <p className="mt-1.5 text-sm text-[#747A75]">Strict restaurant isolation via RBAC, PostgreSQL Row-Level Security, and tenant-scoped R2 storage.</p>
            </Card>
          </div>
        </section>

        {/* 4. Pricing */}
        <section className="border-y border-[#E9E5DC] bg-white py-16">
          <div className="mx-auto max-w-6xl px-6">
            <div className="text-center">
              <span className="text-xs font-semibold uppercase tracking-wider text-[#C76E4A]">Pricing</span>
              <h2 className="mt-2 font-serif text-3xl font-semibold">Predictable plans for every restaurant size.</h2>
            </div>

            <div className="mt-10 grid gap-6 md:grid-cols-3">
              {plans.map((p) => (
                <div
                  key={p.name}
                  className={`flex flex-col justify-between rounded-lg border p-6 ${p.featured ? "border-[#C76E4A] bg-[#F8F6F1]" : "border-[#E9E5DC] bg-white"
                    }`}
                >
                  <div>
                    <div className="flex items-center justify-between">
                      <h3 className="text-lg font-bold">{p.name}</h3>
                      {p.featured && (
                        <span className="rounded bg-[#C76E4A] px-2 py-0.5 text-xs font-semibold text-white">Popular</span>
                      )}
                    </div>
                    <div className="mt-3 flex items-baseline gap-1">
                      <span className="text-3xl font-bold tabular-nums">{p.price}</span>
                      <span className="text-xs text-[#747A75]">{p.period}</span>
                    </div>
                    <p className="mt-2 text-xs text-[#747A75]">{p.desc}</p>
                    <ul className="mt-5 space-y-2 text-sm">
                      {p.points.map((pt) => (
                        <li key={pt} className="flex items-center gap-2 text-xs font-medium">
                          <Layers className="h-3.5 w-3.5 text-[#566B52]" /> {pt}
                        </li>
                      ))}
                    </ul>
                  </div>
                  <Link
                    href="/get-started"
                    className={`mt-6 block rounded-md px-4 py-2.5 text-center text-sm font-semibold ${p.featured
                        ? "bg-[#C76E4A] text-white hover:bg-[#B45D3A]"
                        : "bg-[#202321] text-white hover:bg-[#323633]"
                      }`}
                  >
                    Get Started
                  </Link>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* 5. FAQ */}
        <section className="mx-auto max-w-3xl px-6 py-16">
          <h2 className="mb-8 text-center font-serif text-3xl font-semibold">Frequently Asked Questions</h2>
          <HomeFAQ />
        </section>

        {/* 6. Conversion Banner */}
        <section className="mx-auto max-w-6xl px-6 pb-16">
          <div className="rounded-lg bg-[#202321] px-8 py-12 text-center text-white">
            <h2 className="font-serif text-3xl font-semibold">Ready to run every table on one platform?</h2>
            <p className="mx-auto mt-3 max-w-xl text-sm text-[#E9E5DC]">
              Onboard your restaurant in under two minutes and launch collaborative QR ordering, KDS, and POS today.
            </p>
            <div className="mt-6 flex justify-center gap-3">
              <Link
                href="/get-started"
                className="inline-flex items-center gap-2 rounded-md bg-[#C76E4A] px-6 py-3 text-sm font-semibold text-white hover:bg-[#B45D3A]"
              >
                Start Free Onboarding <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
          </div>
        </section>
      </main>

      <PublicFooter />
    </div>
  );
}
