import type { Metadata } from "next";
import { DINEOS_BRAND } from "@dineos/shared";
import { SiteFooter } from "@/components/legal/site-footer";
import { SiteHeader } from "@/components/legal/site-header";
import { publicEnv } from "@/lib/env";

export const metadata: Metadata = {
  title: "Terms of Service",
  description:
    "Terms governing restaurant access, subscriptions, acceptable use, and service responsibilities on DineOS.",
};

export default function TermsPage() {
  return (
    <div className="flex min-h-screen flex-col bg-white">
      <SiteHeader />
      <main id="main-content" className="mx-auto w-full max-w-4xl flex-1 px-4 py-12 sm:px-6">
        <h1 className="text-3xl font-semibold tracking-tight text-brand-navy">Terms of Service</h1>
        <p className="mt-2 text-sm text-brand-muted">Last updated: December 25, 2026</p>

        <div className="mt-8 space-y-6 text-sm leading-relaxed text-brand-muted">
          <section>
            <h2 className="text-lg font-semibold text-brand-navy">1. Agreement</h2>
            <p className="mt-2">
              By creating a DineOS account or using the platform, you agree to these Terms with{" "}
              {DINEOS_BRAND.company}. You confirm you are authorized to bind the restaurant
              business you register.
            </p>
          </section>

          <section>
            <h2 className="text-lg font-semibold text-brand-navy">2. Accounts &amp; Roles</h2>
            <p className="mt-2">
              DineOS provides four portal roles: Owner, Manager, Waiter, and Techmasters Super
              Admin. Owners are responsible for maintaining accurate staff assignments and keeping
              login credentials confidential.
            </p>
          </section>

          <section>
            <h2 className="text-lg font-semibold text-brand-navy">3. Transparent Billing</h2>
            <p className="mt-2">
              Subscription pricing, branch limits, user limits, and applicable GST are shown
              before checkout. We do not charge hidden fees or use forced renewal traps.
            </p>
          </section>

          <section>
            <h2 className="text-lg font-semibold text-brand-navy">4. Acceptable Use</h2>
            <p className="mt-2">
              Users may not attempt to access another restaurant&apos;s tenant data, bypass role
              restrictions, abuse public QR endpoints, or upload malicious content. Violations may
              result in audited account suspension.
            </p>
          </section>

          <section>
            <h2 className="text-lg font-semibold text-brand-navy">5. Support &amp; Contact</h2>
            <p className="mt-2">
              For contractual or billing questions, reach{" "}
              <a
                href={`mailto:${publicEnv.NEXT_PUBLIC_SUPPORT_EMAIL}`}
                className="font-medium text-brand-blue hover:underline"
              >
                {publicEnv.NEXT_PUBLIC_SUPPORT_EMAIL}
              </a>
              .
            </p>
          </section>
        </div>
      </main>
      <SiteFooter />
    </div>
  );
}
