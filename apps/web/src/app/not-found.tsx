import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Page Not Found",
  description: "The page you requested could not be found in DineOS.",
};

export default function NotFound() {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center bg-brand-surface px-4 py-16 text-center">
      <div className="w-full max-w-md rounded-lg border border-brand-border bg-white p-8">
        <p className="text-xs font-semibold uppercase tracking-wider text-brand-gold">
          Error 404
        </p>
        <h1 className="mt-2 text-2xl font-semibold text-brand-navy">Page not found</h1>
        <p className="mt-3 text-sm leading-relaxed text-brand-muted">
          The address you opened does not exist or may have moved. Return to the DineOS home page
          to continue.
        </p>
        <Link
          href="/"
          className="mt-6 inline-flex h-11 items-center justify-center gap-2 rounded-md bg-brand-blue px-5 text-sm font-medium text-white transition-colors hover:bg-brand-blue-hover"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Back to DineOS Home
        </Link>
      </div>
    </main>
  );
}
