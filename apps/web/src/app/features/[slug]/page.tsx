import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ArrowLeft, BarChart3, Check, QrCode, Receipt } from "lucide-react";
import { SiteFooter } from "@/components/legal/site-footer";
import { SiteHeader } from "@/components/legal/site-header";

const FEATURE_DATA = {
  "qr-ordering": {
    title: "QR Ordering",
    summary: "Let guests scan, browse your menu, and order straight from their table.",
    icon: QrCode,
    points: [
      "Unique QR code generated for every table",
      "Printable A5 QR cards ready for download",
      "No app download or guest signup required",
      "Veg, Non-Veg, and Jain labels with variants & add-ons",
      "One-tap requests for water, waiter, or the bill",
    ],
  },
  "kitchen-billing": {
    title: "Kitchen & Billing",
    summary: "Send orders directly to the kitchen and close GST bills without delays.",
    icon: Receipt,
    points: [
      "Live kitchen queue with preparation timers",
      "Priority orders and delay alerts for managers",
      "Mobile-friendly waiter view to mark dishes served",
      "Split bills and split payments (Cash, UPI, Card)",
      "GST invoices, PDF receipts, and daily cash closing",
    ],
  },
  "stock-reports": {
    title: "Stock & Reports",
    summary: "Know what is selling, what is running low, and where money goes.",
    icon: BarChart3,
    points: [
      "Recipe-linked ingredient stock deductions",
      "Low-stock alerts and reorder suggestions",
      "Suppliers, purchase orders, and GRN tracking",
      "Daily expenses, tax summaries, and estimated profit",
      "Best-selling dishes, branch comparison & CSV export",
    ],
  },
} as const;

type FeatureSlug = keyof typeof FEATURE_DATA;

export async function generateStaticParams() {
  return Object.keys(FEATURE_DATA).map((slug) => ({ slug }));
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;
  const feature = FEATURE_DATA[slug as FeatureSlug];
  if (!feature) return { title: "Feature Not Found" };
  return {
    title: feature.title,
    description: feature.summary,
  };
}

export default async function FeatureDetailPage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  const feature = FEATURE_DATA[slug as FeatureSlug];
  if (!feature) {
    notFound();
  }

  const Icon = feature.icon;

  return (
    <div className="flex min-h-screen flex-col overflow-x-hidden bg-white">
      <SiteHeader />

      <main id="main-content" className="mx-auto w-full max-w-3xl flex-1 px-4 py-12 sm:px-6">
        <Link
          href="/#features"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-brand-muted transition-colors hover:text-brand-navy"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Back to Home
        </Link>

        <div className="mt-8 rounded-lg border border-brand-border bg-brand-surface p-6 sm:p-8">
          <span className="inline-flex h-11 w-11 items-center justify-center rounded-md border border-brand-border bg-white text-brand-blue">
            <Icon className="h-5 w-5" aria-hidden="true" />
          </span>
          <h1 className="mt-4 text-3xl font-semibold tracking-tight text-brand-navy">
            {feature.title}
          </h1>
          <p className="mt-2 text-base leading-relaxed text-brand-muted">{feature.summary}</p>

          <ul className="mt-6 space-y-3 border-t border-brand-border pt-6 text-sm text-brand-navy">
            {feature.points.map((point) => (
              <li key={point} className="flex items-start gap-2.5">
                <Check className="mt-0.5 h-4 w-4 shrink-0 text-brand-blue" aria-hidden="true" />
                <span>{point}</span>
              </li>
            ))}
          </ul>

          <div className="mt-8 flex flex-wrap items-center gap-3">
            <Link
              href="/onboard"
              className="inline-flex h-11 items-center justify-center rounded-md bg-brand-blue px-6 text-sm font-medium text-white transition-colors hover:bg-brand-blue-hover"
            >
              Get Started Free
            </Link>
            <Link
              href="/login"
              className="inline-flex h-11 items-center justify-center rounded-md border border-brand-border bg-white px-5 text-sm font-medium text-brand-navy transition-colors hover:bg-white/80"
            >
              Sign In
            </Link>
          </div>
        </div>
      </main>

      <SiteFooter />
    </div>
  );
}
