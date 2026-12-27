import Link from "next/link";
import { ArrowRight, BarChart3, Check, QrCode, Receipt, UtensilsCrossed } from "lucide-react";
import { SiteFooter } from "@/components/legal/site-footer";
import { SiteHeader } from "@/components/legal/site-header";

const features = [
  {
    slug: "qr-ordering",
    icon: QrCode,
    title: "QR Ordering",
  },
  {
    slug: "kitchen-billing",
    icon: Receipt,
    title: "Kitchen & Billing",
  },
  {
    slug: "stock-reports",
    icon: BarChart3,
    title: "Stock & Reports",
  },
];

const plans = [
  {
    name: "DineOS Standard",
    price: "₹1,499",
    note: "first month • then ₹999 / month",
    points: [
      "Complete onboarding & QR table setup",
      "QR ordering, digital menu & AI helper",
      "Waiter, Kitchen (KDS) & Owner portals",
      "WhatsApp receipts, inventory & reports",
    ],
    cta: "Get Started",
  },
  {
    name: "Monthly Renewal",
    price: "₹999",
    note: "per month • from month 2 onwards",
    points: [
      "Unlimited table QR orders",
      "Real-time kitchen & waiter alerts",
      "Auto-86 stock sync & EOD summary",
      "GST billing, analytics & support",
    ],
    cta: "Start Now",
  },
  {
    name: "Enterprise",
    price: "Custom",
    note: "for larger chains",
    points: ["Unlimited branch options", "Multi-branch reports", "Priority support"],
    cta: "Contact Us",
  },
];

const faqs = [
  {
    q: "Do customers need to install an app?",
    a: "No. They scan the QR code on their table and order right from their phone browser.",
  },
  {
    q: "Can I manage multiple branches?",
    a: "Yes. You can add branches, staff, menus, and view reports from a single owner account.",
  },
  {
    q: "How does DineOS pricing work?",
    a: "It is ₹1,499 for your first month (includes onboarding & setup), and ₹999 per month after that.",
  },
];

export default function HomePage() {
  return (
    <div className="flex min-h-screen flex-col overflow-x-hidden bg-white">
      <SiteHeader />

      <main id="main-content" className="flex-1">
        {/* Hero */}
        <section className="border-b border-brand-border bg-brand-surface py-14 sm:py-20">
          <div className="mx-auto grid max-w-5xl items-center gap-10 px-4 sm:px-6 lg:grid-cols-12">
            <div className="lg:col-span-6">
              <h1 className="text-3xl font-semibold tracking-tight text-brand-navy sm:text-5xl sm:leading-tight">
                Run your restaurant from one simple place.
              </h1>
              <p className="mt-4 text-base leading-relaxed text-brand-muted sm:text-lg">
                QR ordering, kitchen orders, GST billing, inventory, and sales reports — built for
                restaurants, cafés, and chains.
              </p>
              <div className="mt-8 flex flex-wrap items-center gap-4">
                <Link
                  href="/onboard"
                  className="inline-flex h-11 items-center justify-center rounded-md bg-brand-blue px-6 text-sm font-medium text-white transition-colors hover:bg-brand-blue-hover"
                >
                  Get Started Free
                </Link>
                <Link
                  href="/login"
                  className="text-sm font-medium text-brand-navy hover:text-brand-blue hover:underline"
                >
                  Already have an account? Sign In
                </Link>
              </div>
              <p className="mt-3 text-xs text-brand-muted">
                No credit card required. Cancel anytime.
              </p>
            </div>

            {/* Minimal themed product visual */}
            <div className="lg:col-span-6" aria-hidden="true">
              <div className="relative mx-auto max-w-md rounded-lg border border-brand-border bg-white p-4 shadow-sm sm:p-5">
                <div className="flex items-center justify-between border-b border-brand-border pb-3">
                  <div className="flex items-center gap-2">
                    <span className="inline-flex h-7 w-7 items-center justify-center rounded-md bg-brand-surface text-brand-blue">
                      <UtensilsCrossed className="h-4 w-4" />
                    </span>
                    <span className="text-sm font-semibold text-brand-navy">Floor &amp; Kitchen</span>
                  </div>
                  <span className="rounded-md bg-brand-surface px-2 py-0.5 text-[11px] font-medium text-brand-blue">
                    Live View
                  </span>
                </div>

                {/* Minimal Table Grid */}
                <div className="mt-4 grid grid-cols-4 gap-2">
                  {[
                    { id: "T1", active: true },
                    { id: "T2", active: false },
                    { id: "T3", active: true },
                    { id: "T4", active: false },
                    { id: "T5", active: false },
                    { id: "T6", active: true },
                    { id: "T7", active: true },
                    { id: "T8", active: false },
                  ].map((t) => (
                    <div
                      key={t.id}
                      className={`flex h-11 items-center justify-center rounded-md border text-xs font-semibold ${
                        t.active
                          ? "border-brand-blue bg-brand-blue text-white"
                          : "border-brand-border bg-brand-surface text-brand-navy"
                      }`}
                    >
                      {t.id}
                    </div>
                  ))}
                </div>

                {/* Bottom Split: Kitchen Ticket + Mini Chart */}
                <div className="mt-4 grid grid-cols-2 gap-3">
                  <div className="rounded-md border border-brand-border bg-brand-surface p-3">
                    <p className="text-[11px] font-medium text-brand-muted">Kitchen Queue</p>
                    <div className="mt-2 space-y-1.5">
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-medium text-brand-navy">Table T1</span>
                        <span className="text-brand-blue">Preparing</span>
                      </div>
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-medium text-brand-navy">Table T3</span>
                        <span className="text-green-700">Ready</span>
                      </div>
                    </div>
                  </div>

                  <div className="flex flex-col justify-between rounded-md border border-brand-border bg-white p-3">
                    <p className="text-[11px] font-medium text-brand-muted">Shift Activity</p>
                    <div className="mt-2 flex h-10 items-end gap-1.5">
                      <span className="h-4 flex-1 rounded-sm bg-brand-border" />
                      <span className="h-6 flex-1 rounded-sm bg-orange-200" />
                      <span className="h-5 flex-1 rounded-sm bg-orange-200" />
                      <span className="h-8 flex-1 rounded-sm bg-orange-400" />
                      <span className="h-10 flex-1 rounded-sm bg-brand-blue" />
                      <span className="h-7 flex-1 rounded-sm bg-orange-400" />
                    </div>
                  </div>
                </div>

                {/* Floating QR Card */}
                <div className="mt-3 flex items-center justify-between rounded-md border border-brand-border bg-brand-surface px-3 py-2.5">
                  <div className="flex items-center gap-2.5">
                    <span className="inline-flex h-8 w-8 items-center justify-center rounded-md border border-brand-border bg-white text-brand-blue">
                      <QrCode className="h-4 w-4" />
                    </span>
                    <div>
                      <p className="text-xs font-semibold text-brand-navy">Table QR Ordering</p>
                      <p className="text-[11px] text-brand-muted">Scan, browse menu &amp; order</p>
                    </div>
                  </div>
                  <span className="h-2.5 w-2.5 rounded-sm bg-brand-blue" />
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Features — small clickable square cards */}
        <section id="features" className="mx-auto max-w-5xl px-4 py-14 sm:px-6">
          <h2 className="text-xl font-semibold text-brand-navy">Everything you need</h2>
          <p className="mt-1 text-sm text-brand-muted">Click any card to learn more.</p>
          <div className="mt-6 grid grid-cols-2 gap-4 sm:flex sm:flex-wrap">
            {features.map(({ slug, icon: Icon, title }) => (
              <Link
                key={slug}
                href={`/features/${slug}`}
                className="group flex aspect-square w-full flex-col items-center justify-center rounded-md border border-brand-border bg-white p-4 text-center transition-colors hover:border-brand-blue hover:bg-brand-surface sm:w-44"
              >
                <span className="inline-flex h-10 w-10 items-center justify-center rounded-md bg-brand-surface text-brand-blue transition-colors group-hover:bg-white">
                  <Icon className="h-5 w-5" aria-hidden="true" />
                </span>
                <span className="mt-3 text-sm font-semibold text-brand-navy">{title}</span>
                <span className="mt-1 inline-flex items-center gap-1 text-xs font-medium text-brand-blue opacity-80 group-hover:opacity-100">
                  Open <ArrowRight className="h-3 w-3" aria-hidden="true" />
                </span>
              </Link>
            ))}
          </div>
        </section>

        {/* Pricing */}
        <section id="pricing" className="border-t border-brand-border bg-brand-surface py-16">
          <div className="mx-auto max-w-5xl px-4 sm:px-6">
            <h2 className="text-xl font-semibold text-brand-navy">Simple pricing</h2>
            <p className="mt-1 text-sm text-brand-muted">Prices exclude GST. No hidden fees.</p>
            <div className="mt-6 grid gap-5 sm:grid-cols-3">
              {plans.map((plan) => (
                <div
                  key={plan.name}
                  className="flex flex-col rounded-md border border-brand-border bg-white p-6"
                >
                  <h3 className="text-base font-semibold text-brand-navy">{plan.name}</h3>
                  <p className="mt-3 text-2xl font-semibold text-brand-navy">{plan.price}</p>
                  <p className="text-xs text-brand-muted">{plan.note}</p>
                  <ul className="mt-5 flex-1 space-y-2 text-sm text-brand-muted">
                    {plan.points.map((point) => (
                      <li key={point} className="flex items-center gap-2">
                        <Check className="h-4 w-4 shrink-0 text-brand-blue" aria-hidden="true" />
                        <span>{point}</span>
                      </li>
                    ))}
                  </ul>
                  <Link
                    href="/onboard"
                    className="mt-6 inline-flex h-10 items-center justify-center rounded-md border border-brand-border bg-white px-4 text-sm font-medium text-brand-navy transition-colors hover:bg-brand-surface"
                  >
                    {plan.cta}
                  </Link>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* FAQ */}
        <section id="faq" className="mx-auto max-w-3xl px-4 py-16 sm:px-6">
          <h2 className="text-xl font-semibold text-brand-navy">Common questions</h2>
          <div className="mt-6 divide-y divide-brand-border rounded-md border border-brand-border bg-white">
            {faqs.map((item) => (
              <div key={item.q} className="p-5">
                <h3 className="text-sm font-semibold text-brand-navy">{item.q}</h3>
                <p className="mt-1.5 text-sm leading-relaxed text-brand-muted">{item.a}</p>
              </div>
            ))}
          </div>
        </section>
      </main>

      <SiteFooter />
    </div>
  );
}
