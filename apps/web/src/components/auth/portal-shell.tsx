"use client";

import { useState, type ReactNode } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { LogOut, Menu, X } from "lucide-react";
import { DINEOS_BRAND, type UserRole } from "@dineos/shared";
import { Button } from "@/components/ui/button";
import { BrandLogo } from "@/components/ui/brand-logo";
import { ROLE_HOME_ROUTE, useAuth } from "@/lib/auth-context";

const ROLE_LABELS: Record<UserRole, string> = {
  OWNER: "Owner Portal",
  MANAGER: "Manager Portal",
  WAITER: "Waiter Portal",
  SUPER_ADMIN: "Techmasters Super Admin",
};

export function PortalShell({
  role,
  title,
  subtitle,
  children,
}: {
  role: UserRole;
  title: string;
  subtitle: string;
  children: ReactNode;
}) {
  const { user, logout } = useAuth();
  const router = useRouter();
  const [menuOpen, setMenuOpen] = useState(false);
  const [signingOut, setSigningOut] = useState(false);
  const currentYear = new Date().getFullYear();

  const handleLogout = async () => {
    setSigningOut(true);
    try {
      await logout();
      router.replace("/login");
    } finally {
      setSigningOut(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col bg-brand-surface">
      <header className="sticky top-0 z-40 border-t-[3px] border-t-brand-blue border-b border-brand-border bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-3 py-3 sm:px-6 sm:py-3.5">
          <div className="flex items-center gap-3">
            <Link
              href={ROLE_HOME_ROUTE[role]}
              className="inline-flex items-center text-brand-navy"
              aria-label={`DineOS ${ROLE_LABELS[role]}`}
            >
              <BrandLogo subtitle={ROLE_LABELS[role]} compact />
            </Link>
          </div>

          <div className="hidden items-center gap-4 sm:flex">
            {user ? (
              <div className="text-right leading-tight">
                <p className="text-sm font-medium text-brand-navy">{user.full_name}</p>
                <p className="text-xs text-brand-muted">{user.email}</p>
              </div>
            ) : null}
            <Button
              variant="outline"
              size="sm"
              className="h-10"
              onClick={() => void handleLogout()}
              disabled={signingOut}
            >
              <LogOut className="h-4 w-4" aria-hidden="true" />
              {signingOut ? "Signing out..." : "Sign Out"}
            </Button>
          </div>

          <button
            type="button"
            onClick={() => setMenuOpen((prev) => !prev)}
            className="inline-flex h-10 w-10 items-center justify-center rounded-md border border-brand-border text-brand-navy sm:hidden"
            aria-label={menuOpen ? "Close menu" : "Open menu"}
            aria-expanded={menuOpen}
          >
            {menuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>

        {menuOpen ? (
          <div className="border-t border-brand-border bg-white px-4 py-4 sm:hidden">
            {user ? (
              <div className="mb-3">
                <p className="text-sm font-medium text-brand-navy">{user.full_name}</p>
                <p className="text-xs text-brand-muted">{user.email}</p>
              </div>
            ) : null}
            <Button
              variant="outline"
              className="w-full"
              onClick={() => void handleLogout()}
              disabled={signingOut}
            >
              <LogOut className="h-4 w-4" aria-hidden="true" />
              {signingOut ? "Signing out..." : "Sign Out"}
            </Button>
          </div>
        ) : null}
      </header>

      <main
        id="main-content"
        className="mx-auto w-full max-w-6xl flex-1 px-3 py-5 pb-24 sm:px-6 sm:py-8 sm:pb-10"
      >
        <div className="mb-5 sm:mb-6">
          <h1 className="text-xl font-semibold tracking-tight text-brand-navy sm:text-2xl">
            {title}
          </h1>
          <p className="mt-1 text-xs text-brand-muted sm:text-sm">{subtitle}</p>
        </div>
        {children}
      </main>

      <footer className="hidden border-t border-brand-border bg-white py-5 sm:block">
        <div className="mx-auto flex max-w-6xl flex-col gap-2 px-4 text-xs text-brand-muted sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <p>
            © {currentYear} {DINEOS_BRAND.company}. All rights reserved.
          </p>
          <p>{DINEOS_BRAND.tagline}</p>
        </div>
      </footer>
    </div>
  );
}
