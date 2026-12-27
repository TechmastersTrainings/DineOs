import Link from "next/link";
import { Mail, Phone } from "lucide-react";
import { DINEOS_BRAND } from "@dineos/shared";
import { publicEnv } from "@/lib/env";

const SUPPORT_PHONE_DISPLAY = "+91 80000 00000";
const SUPPORT_PHONE_HREF = "tel:+918000000000";

export function SiteFooter() {
  const currentYear = new Date().getFullYear();

  return (
    <footer className="border-t border-brand-border bg-white">
      <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
        <div className="grid gap-8 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <p className="text-sm font-semibold text-brand-navy">{DINEOS_BRAND.name}</p>
            <p className="mt-1 text-sm text-brand-muted">{DINEOS_BRAND.tagline}</p>
            <p className="mt-3 text-xs leading-relaxed text-brand-muted">
              Operated by {DINEOS_BRAND.company}, India. Multi-tenant restaurant operations
              software.
            </p>
          </div>

          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-brand-navy">
              Platform
            </p>
            <ul className="mt-3 space-y-2 text-sm text-brand-muted">
              <li>
                <Link href="/#modules" className="hover:text-brand-navy hover:underline">
                  Modules &amp; Portals
                </Link>
              </li>
              <li>
                <Link href="/#pricing" className="hover:text-brand-navy hover:underline">
                  Transparent Pricing
                </Link>
              </li>
              <li>
                <Link href="/onboard" className="hover:text-brand-navy hover:underline">
                  Onboard Your Restaurant
                </Link>
              </li>
              <li>
                <Link href="/login" className="hover:text-brand-navy hover:underline">
                  Staff Sign In
                </Link>
              </li>
            </ul>
          </div>

          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-brand-navy">
              Legal &amp; Privacy
            </p>
            <ul className="mt-3 space-y-2 text-sm text-brand-muted">
              <li>
                <Link href="/privacy" className="hover:text-brand-navy hover:underline">
                  Privacy Policy
                </Link>
              </li>
              <li>
                <Link href="/terms" className="hover:text-brand-navy hover:underline">
                  Terms of Service
                </Link>
              </li>
              <li>
                <Link href="/refund-policy" className="hover:text-brand-navy hover:underline">
                  Refund Policy
                </Link>
              </li>
              <li>
                <Link href="/cookie-policy" className="hover:text-brand-navy hover:underline">
                  Cookie Policy
                </Link>
              </li>
              <li>
                <Link href="/data-deletion" className="hover:text-brand-navy hover:underline">
                  Data Deletion Request
                </Link>
              </li>
            </ul>
          </div>

          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-brand-navy">
              Contact
            </p>
            <ul className="mt-3 space-y-2 text-sm text-brand-muted">
              <li>
                <a
                  href={`mailto:${publicEnv.NEXT_PUBLIC_SUPPORT_EMAIL}`}
                  className="inline-flex items-center gap-2 hover:text-brand-navy hover:underline"
                >
                  <Mail className="h-4 w-4 text-brand-blue" aria-hidden="true" />
                  <span>{publicEnv.NEXT_PUBLIC_SUPPORT_EMAIL}</span>
                </a>
              </li>
              <li>
                <a
                  href={SUPPORT_PHONE_HREF}
                  className="inline-flex items-center gap-2 hover:text-brand-navy hover:underline"
                >
                  <Phone className="h-4 w-4 text-brand-blue" aria-hidden="true" />
                  <span>{SUPPORT_PHONE_DISPLAY}</span>
                </a>
              </li>
            </ul>
          </div>
        </div>

        <div className="mt-8 flex flex-col gap-2 border-t border-brand-border pt-6 text-xs text-brand-muted sm:flex-row sm:items-center sm:justify-between">
          <p>
            © {currentYear} {DINEOS_BRAND.company}. All rights reserved.
          </p>
          <p>Update contact phone in production before commercial launch.</p>
        </div>
      </div>
    </footer>
  );
}
