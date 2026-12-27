import type { Metadata } from "next";
import Link from "next/link";
import { DINEOS_BRAND } from "@dineos/shared";
import { SiteFooter } from "@/components/legal/site-footer";
import { SiteHeader } from "@/components/legal/site-header";
import { publicEnv } from "@/lib/env";

export const metadata: Metadata = {
  title: "Privacy Policy",
  description:
    "How DineOS by Techmasters Innovations collects, protects, and minimizes personal and restaurant business data.",
};

export default function PrivacyPage() {
  return (
    <div className="flex min-h-screen flex-col bg-white">
      <SiteHeader />
      <main id="main-content" className="mx-auto w-full max-w-4xl flex-1 px-4 py-12 sm:px-6">
        <h1 className="text-3xl font-semibold tracking-tight text-brand-navy">Privacy Policy</h1>
        <p className="mt-2 text-sm text-brand-muted">Last updated: December 25, 2026</p>

        <div className="mt-8 space-y-6 text-sm leading-relaxed text-brand-muted">
          <section>
            <h2 className="text-lg font-semibold text-brand-navy">1. Who We Are</h2>
            <p className="mt-2">
              DineOS is operated by {DINEOS_BRAND.company}, India. For privacy inquiries, contact{" "}
              <a
                href={`mailto:${publicEnv.NEXT_PUBLIC_SUPPORT_EMAIL}`}
                className="font-medium text-brand-blue hover:underline"
              >
                {publicEnv.NEXT_PUBLIC_SUPPORT_EMAIL}
              </a>
              .
            </p>
          </section>

          <section>
            <h2 className="text-lg font-semibold text-brand-navy">2. Data Minimization</h2>
            <p className="mt-2">
              We collect only the information required to operate restaurant accounts, process QR
              and POS orders, generate GST invoices, and maintain security audit trails: name,
              work email, optional phone number, role, restaurant/branch configuration, and
              transactional records.
            </p>
          </section>

          <section>
            <h2 className="text-lg font-semibold text-brand-navy">3. Customer QR Ordering</h2>
            <p className="mt-2">
              Diners do not need an account to scan a table QR code and place an order. Marketing
              communications require explicit opt-in consent and include an unsubscribe option.
            </p>
          </section>

          <section>
            <h2 className="text-lg font-semibold text-brand-navy">4. Children&apos;s Privacy</h2>
            <p className="mt-2">
              DineOS staff and owner accounts are intended for business users aged 18 and older. We
              do not knowingly collect personal data from children under 18 without verifiable
              parental consent.
            </p>
          </section>

          <section>
            <h2 className="text-lg font-semibold text-brand-navy">
              5. Multi-Tenant Isolation &amp; Security
            </h2>
            <p className="mt-2">
              Each restaurant&apos;s data is logically isolated at the API and database query layer.
              Passwords are stored using Argon2id hashing. We do not sell personal data or embed
              third-party advertising SDKs.
            </p>
          </section>

          <section>
            <h2 className="text-lg font-semibold text-brand-navy">6. Data Deletion Requests</h2>
            <p className="mt-2">
              You may request deletion of your personal data at any time via our{" "}
              <Link href="/data-deletion" className="font-medium text-brand-blue hover:underline">
                Data Deletion Request
              </Link>{" "}
              page. Statutory tax invoices and immutable security audit logs may be retained where
              legally required.
            </p>
          </section>
        </div>
      </main>
      <SiteFooter />
    </div>
  );
}
