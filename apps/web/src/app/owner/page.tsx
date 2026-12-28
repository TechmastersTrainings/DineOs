"use client";

import { useState } from "react";
import Link from "next/link";
import { ArrowRight, Search } from "lucide-react";
import { PortalGuard } from "@/components/auth/portal-guard";
import { PortalShell } from "@/components/auth/portal-shell";
import { OWNER_SECTIONS } from "@/components/restaurant/owner-sections";

export default function OwnerPortalPage() {
  const [query, setQuery] = useState("");
  const q = query.trim().toLowerCase();
  const visibleSections = q
    ? OWNER_SECTIONS.filter(
        (s) => s.label.toLowerCase().includes(q) || s.description.toLowerCase().includes(q),
      )
    : OWNER_SECTIONS;

  return (
    <PortalGuard allowedRole="OWNER">
      <PortalShell
        role="OWNER"
        title="Owner Workspace"
        subtitle="Select any card below to open that module on its own page."
      >
        <div className="mb-5 max-w-sm">
          <div className="relative">
            <Search
              className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-brand-muted"
              aria-hidden="true"
            />
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Jump to module (e.g. tables, menu, billing)..."
              className="h-10 w-full border border-brand-border bg-white pl-9 pr-3 text-sm text-brand-navy outline-none focus:border-brand-blue"
            />
          </div>
        </div>
        {visibleSections.length === 0 ? (
          <div className="border border-brand-border bg-white p-6 text-sm text-brand-muted">
            No modules match &ldquo;{query}&rdquo;.
          </div>
        ) : (
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
            {visibleSections.map(({ slug, label, icon: Icon }) => (
              <Link
                key={slug}
                href={`/owner/${slug}`}
                className="group flex aspect-square flex-col items-center justify-center rounded-md border border-brand-border bg-white p-4 text-center transition-colors hover:border-brand-blue hover:bg-brand-surface focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-blue"
              >
                <span className="inline-flex h-11 w-11 items-center justify-center rounded-md border border-brand-border bg-brand-surface text-brand-blue transition-colors group-hover:border-brand-blue/30 group-hover:bg-white">
                  <Icon className="h-5 w-5" aria-hidden="true" />
                </span>
                <span className="mt-3 text-sm font-semibold leading-snug text-brand-navy">
                  {label}
                </span>
                <span className="mt-1 inline-flex items-center gap-1 text-xs font-medium text-brand-blue opacity-0 transition-opacity group-hover:opacity-100">
                  Open <ArrowRight className="h-3 w-3" aria-hidden="true" />
                </span>
              </Link>
            ))}
          </div>
        )}
      </PortalShell>
    </PortalGuard>
  );
}
