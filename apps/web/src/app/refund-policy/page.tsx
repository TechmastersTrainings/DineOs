import type { Metadata } from "next";
import { DINEOS_BRAND } from "@dineos/shared";
import { SiteFooter } from "@/components/legal/site-footer";
import { SiteHeader } from "@/components/legal/site-header";
import { publicEnv } from "@/lib/env";

export const metadata: Metadata = {
  title: "Refund Policy",
  description:
    "Clear subscription cancellation and refund terms for DineOS restaurant plans operated by Techmasters Innovations.",
};

export default function RefundPolicyPage() {
  return (
    <div className="flex min-h-screen flex-col bg-white">
      <SiteHeader />
      <main id="main-content" className="mx-auto w-full max-w-4xl flex-1 px-4 py-12 sm:px-6">
        <h1 className="text-3xl font-semibold tracking-tight text-brand-navy">Refund Policy</h1>
        <p className="mt-2 text-sm text-brand-muted">Last updated: December 25, 2026</p>

        <div className="mt-8 space-y-6 text-sm leading-relaxed text-brand-muted">
          <section>
            <h2 className="text-lg font-semibold text-brand-navy">1. Free Trial Period</h2>
            <p className="mt-2">
              New restaurants may evaluate DineOS during the trial period with no card required
              upfront and no automatic surprise charges.
            </p>
          </section>

          <section>
            <h2 className="text-lg font-semibold text-brand-navy">2. Subscription Cancellations</h2>
            <p className="mt-2">
              You may cancel your subscription at any time before the next renewal date. Access
              continues until the end of the current paid billing cycle.
            </p>
          </section>

          <section>
            <h2 className="text-lg font-semibold text-brand-navy">3. Eligible Refunds</h2>
            <p className="mt-2">
              Duplicate payments, verified billing errors, or annual plans cancelled within 14
              calendar days of initial purchase are eligible for a full refund. Requests are
              processed within 7–10 business days to the original payment method.
            </p>
          </section>

          <section>
            <h2 className="text-lg font-semibold text-brand-navy">4. How to Request a Refund</h2>
            <p className="mt-2">
              Email {DINEOS_BRAND.company} billing support at{" "}
              <a
                href={`mailto:${publicEnv.NEXT_PUBLIC_SUPPORT_EMAIL}`}
                className="font-medium text-brand-blue hover:underline"
              >
                {publicEnv.NEXT_PUBLIC_SUPPORT_EMAIL}
              </a>{" "}
              with your restaurant name, invoice number, and payment transaction reference.
            </p>
          </section>
        </div>
      </main>
      <SiteFooter />
    </div>
  );
}
