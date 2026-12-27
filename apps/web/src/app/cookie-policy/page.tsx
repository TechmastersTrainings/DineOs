import type { Metadata } from "next";
import { SiteFooter } from "@/components/legal/site-footer";
import { SiteHeader } from "@/components/legal/site-header";

export const metadata: Metadata = {
  title: "Cookie Policy",
  description:
    "Details on strictly necessary authentication cookies and optional preference storage used by DineOS.",
};

export default function CookiePolicyPage() {
  return (
    <div className="flex min-h-screen flex-col bg-white">
      <SiteHeader />
      <main id="main-content" className="mx-auto w-full max-w-4xl flex-1 px-4 py-12 sm:px-6">
        <h1 className="text-3xl font-semibold tracking-tight text-brand-navy">Cookie Policy</h1>
        <p className="mt-2 text-sm text-brand-muted">Last updated: December 25, 2026</p>

        <div className="mt-8 space-y-6 text-sm leading-relaxed text-brand-muted">
          <section>
            <h2 className="text-lg font-semibold text-brand-navy">1. Essential Cookies</h2>
            <p className="mt-2">
              DineOS sets a strictly necessary, HttpOnly refresh-token cookie (
              <code className="rounded bg-brand-surface px-1.5 py-0.5 text-xs text-brand-navy">
                dineos_refresh_token
              </code>
              ) solely to keep signed-in staff sessions secure and rotate tokens safely.
            </p>
          </section>

          <section>
            <h2 className="text-lg font-semibold text-brand-navy">2. Preference Storage</h2>
            <p className="mt-2">
              Your cookie consent choice is stored locally in your browser (
              <code className="rounded bg-brand-surface px-1.5 py-0.5 text-xs text-brand-navy">
                dineos_cookie_consent_v1
              </code>
              ) so the banner does not repeatedly interrupt you.
            </p>
          </section>

          <section>
            <h2 className="text-lg font-semibold text-brand-navy">3. No Ad Trackers</h2>
            <p className="mt-2">
              DineOS does not use cross-site advertising cookies, behavioral profiling pixels, or
              third-party data brokers.
            </p>
          </section>
        </div>
      </main>
      <SiteFooter />
    </div>
  );
}
