"use client";

import Link from "next/link";
import { ChefHat, LogOut } from "lucide-react";
import { KdsPanel } from "@/components/kds/kds-panel";
import { BrandLogo } from "@/components/ui/brand-logo";
import { useAuth } from "@/lib/auth-context";

export default function KitchenPortalPage() {
  const { user, initializing, logout } = useAuth();

  if (initializing) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-brand-surface text-sm text-brand-muted">
        Loading Kitchen Display...
      </div>
    );
  }

  if (!user || !["OWNER", "MANAGER", "SUPER_ADMIN"].includes(user.role)) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-brand-surface px-4 text-center">
        <div className="max-w-sm border border-brand-border bg-white p-6">
          <ChefHat className="mx-auto h-8 w-8 text-brand-blue" aria-hidden="true" />
          <h1 className="mt-3 text-lg font-semibold text-brand-navy">Kitchen Display Login</h1>
          <p className="mt-1.5 text-sm text-brand-muted">
            Sign in with a Manager or Owner account to open the Kitchen screen.
          </p>
          <Link
            href="/login?next=/kitchen"
            className="mt-5 inline-flex h-10 w-full items-center justify-center bg-brand-blue px-4 text-sm font-semibold text-white hover:opacity-90"
          >
            Go to Kitchen Login
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-brand-surface">
      <header className="sticky top-0 z-20 border-t-[3px] border-t-brand-blue border-b border-brand-border bg-white">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <BrandLogo compact />
            <span className="border-l border-brand-border pl-3 text-sm font-semibold text-brand-navy">
              Kitchen Display (KDS)
            </span>
          </div>
          <div className="flex items-center gap-3">
            <div className="hidden text-right sm:block">
              <p className="text-xs font-semibold text-brand-navy">{user.full_name}</p>
              <p className="text-[11px] text-brand-muted">{user.email}</p>
            </div>
            <button
              type="button"
              onClick={() => void logout()}
              className="inline-flex h-9 items-center gap-1.5 border border-brand-border bg-white px-3 text-xs font-semibold text-brand-navy hover:bg-brand-surface"
            >
              <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
              Sign Out
            </button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        <KdsPanel />
      </main>
    </div>
  );
}
