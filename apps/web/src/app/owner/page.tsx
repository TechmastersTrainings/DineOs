"use client";

import { useState } from "react";
import Link from "next/link";
import { ChevronDown, ChevronUp, Search } from "lucide-react";
import { PortalGuard } from "@/components/auth/portal-guard";
import { PortalShell } from "@/components/auth/portal-shell";
import { OWNER_SECTIONS, type OwnerSectionMeta } from "@/components/restaurant/owner-sections";

function SectionCard({ section }: { section: OwnerSectionMeta }) {
  const Icon = section.icon;
  return (
    <Link
      href={`/owner/${section.slug}`}
      className="group flex flex-col items-center justify-center border border-brand-border bg-white p-4 text-center transition-colors hover:border-brand-blue hover:bg-brand-surface focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-blue"
    >
      <span className="inline-flex h-10 w-10 items-center justify-center border border-brand-border bg-brand-surface text-brand-blue transition-colors group-hover:border-brand-blue/30 group-hover:bg-white">
        <Icon className="h-5 w-5" aria-hidden="true" />
      </span>
      <span className="mt-2.5 text-sm font-semibold text-brand-navy">{section.label}</span>
    </Link>
  );
}

export default function OwnerPortalPage() {
  const [query, setQuery] = useState("");
  const [showMore, setShowMore] = useState(false);

  // Kitchen (KDS) lives on its own dedicated /kitchen screen, not inside Owner Portal
  const ownerOnly = OWNER_SECTIONS.filter((s) => s.slug !== "kds");
  const q = query.trim().toLowerCase();

  const daily = ownerOnly.filter((s) => s.group === "daily");
  const manage = ownerOnly.filter((s) => s.group === "manage");
  const more = ownerOnly.filter((s) => s.group === "more");

  const searchMatches = q
    ? ownerOnly.filter(
        (s) => s.label.toLowerCase().includes(q) || s.description.toLowerCase().includes(q),
      )
    : [];

  return (
    <PortalGuard allowedRole="OWNER">
      <PortalShell
        role="OWNER"
        title="Owner Workspace"
        subtitle="Everything you need for daily service, clean and easy to find."
      >
        <div className="mb-6 max-w-sm">
          <div className="relative">
            <Search
              className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-brand-muted"
              aria-hidden="true"
            />
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search module (e.g. tables, menu, billing)..."
              className="h-10 w-full border border-brand-border bg-white pl-9 pr-3 text-sm text-brand-navy outline-none focus:border-brand-blue"
            />
          </div>
        </div>

        {q ? (
          searchMatches.length === 0 ? (
            <div className="border border-brand-border bg-white p-6 text-sm text-brand-muted">
              No modules match &ldquo;{query}&rdquo;.
            </div>
          ) : (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              {searchMatches.map((section) => (
                <SectionCard key={section.slug} section={section} />
              ))}
            </div>
          )
        ) : (
          <div className="space-y-7">
            <section>
              <h2 className="mb-3 text-xs font-semibold uppercase tracking-wider text-brand-muted">
                Daily Operations
              </h2>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                {daily.map((section) => (
                  <SectionCard key={section.slug} section={section} />
                ))}
              </div>
            </section>

            <section>
              <h2 className="mb-3 text-xs font-semibold uppercase tracking-wider text-brand-muted">
                Manage &amp; Reports
              </h2>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                {manage.map((section) => (
                  <SectionCard key={section.slug} section={section} />
                ))}
              </div>
            </section>

            <section className="border-t border-brand-border pt-5">
              <button
                type="button"
                onClick={() => setShowMore((prev) => !prev)}
                className="inline-flex items-center gap-1.5 border border-brand-border bg-white px-3.5 py-2 text-xs font-semibold text-brand-navy hover:bg-brand-surface"
              >
                {showMore ? "Hide More Tools" : `More Tools (${more.length})`}
                {showMore ? (
                  <ChevronUp className="h-3.5 w-3.5" aria-hidden="true" />
                ) : (
                  <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
                )}
              </button>

              {showMore ? (
                <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-5">
                  {more.map((section) => (
                    <SectionCard key={section.slug} section={section} />
                  ))}
                </div>
              ) : null}
            </section>
          </div>
        )}
      </PortalShell>
    </PortalGuard>
  );
}
