"use client";

import { useEffect } from "react";
import Link from "next/link";
import { notFound, useParams, useRouter } from "next/navigation";
import { ArrowLeft } from "lucide-react";
import { PortalGuard } from "@/components/auth/portal-guard";
import { PortalShell } from "@/components/auth/portal-shell";
import { OwnerRestaurantWorkspace } from "@/components/restaurant/owner-restaurant-workspace";
import { getOwnerSection } from "@/components/restaurant/owner-sections";

export default function OwnerSectionPage() {
  const params = useParams<{ section: string }>();
  const router = useRouter();
  const slug = params?.section ?? "";
  const section = getOwnerSection(slug);

  useEffect(() => {
    if (slug === "kds") {
      router.replace("/kitchen");
    }
  }, [slug, router]);

  if (!section) {
    notFound();
  }

  if (slug === "kds") {
    return null;
  }

  return (
    <PortalGuard allowedRole="OWNER">
      <PortalShell role="OWNER" title={section.label} subtitle={section.description}>
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
          <nav aria-label="Breadcrumb" className="flex items-center gap-2 text-sm text-brand-muted">
            <Link href="/owner" className="font-medium text-brand-navy hover:underline">
              Owner Workspace
            </Link>
            <span aria-hidden="true">/</span>
            <span className="font-semibold text-brand-blue">{section.label}</span>
          </nav>
          <Link
            href="/owner"
            className="inline-flex items-center gap-1.5 rounded-md border border-brand-border bg-white px-3 py-2 text-sm font-medium text-brand-navy transition-colors hover:bg-brand-surface"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            All Modules
          </Link>
        </div>
        <OwnerRestaurantWorkspace activeTab={section.slug} />
      </PortalShell>
    </PortalGuard>
  );
}
