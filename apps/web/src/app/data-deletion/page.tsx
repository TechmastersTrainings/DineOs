import type { Metadata } from "next";
import { DataDeletionForm } from "@/components/legal/data-deletion-form";
import { SiteFooter } from "@/components/legal/site-footer";
import { SiteHeader } from "@/components/legal/site-header";

export const metadata: Metadata = {
  title: "Data Deletion Request",
  description:
    "Submit a request to delete your personal account data from DineOS by Techmasters Innovations.",
};

export default function DataDeletionPage() {
  return (
    <div className="flex min-h-screen flex-col bg-white">
      <SiteHeader />
      <main id="main-content" className="mx-auto w-full max-w-2xl flex-1 px-4 py-12 sm:px-6">
        <h1 className="text-3xl font-semibold tracking-tight text-brand-navy">
          Data Deletion Request
        </h1>
        <p className="mt-2 text-sm leading-relaxed text-brand-muted">
          Use this minimal form to request deletion of your personal data. We respond within 7
          business days. Statutory tax records and security audit logs may be retained as required
          by applicable law.
        </p>

        <div className="mt-8 rounded-md border border-brand-border bg-brand-surface p-6">
          <DataDeletionForm />
        </div>
      </main>
      <SiteFooter />
    </div>
  );
}
