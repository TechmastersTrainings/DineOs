"use client";

import { useEffect, type ReactNode } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ShieldAlert } from "lucide-react";
import type { UserRole } from "@dineos/shared";
import { ROLE_HOME_ROUTE, useAuth } from "@/lib/auth-context";

const ROLE_NAMES: Record<UserRole, string> = {
  OWNER: "Owner Portal",
  MANAGER: "Manager Portal",
  WAITER: "Waiter Portal",
  SUPER_ADMIN: "Super Admin Portal",
};

export function PortalGuard({
  allowedRole,
  children,
}: {
  allowedRole: UserRole;
  children: ReactNode;
}) {
  const { user, initializing } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (initializing) return;
    if (!user) {
      router.replace("/login");
    }
  }, [initializing, user, router]);

  if (initializing) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-brand-surface px-4">
        <div className="border border-brand-border bg-white px-6 py-4 text-sm text-brand-muted">
          Verifying session...
        </div>
      </div>
    );
  }

  if (!user) {
    return null;
  }

  if (user.role !== allowedRole) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-brand-surface px-4">
        <div className="w-full max-w-md border border-brand-border bg-white p-6 text-center">
          <ShieldAlert className="mx-auto h-8 w-8 text-brand-error" aria-hidden="true" />
          <h1 className="mt-3 text-lg font-semibold text-brand-navy">Access Restricted</h1>
          <p className="mt-2 text-sm text-brand-muted">
            Your account is assigned to the{" "}
            <strong className="text-brand-navy">{ROLE_NAMES[user.role]}</strong> and cannot open
            the <strong className="text-brand-navy">{ROLE_NAMES[allowedRole]}</strong>.
          </p>
          <Link
            href={ROLE_HOME_ROUTE[user.role]}
            className="mt-5 inline-flex h-10 items-center justify-center bg-brand-blue px-5 text-sm font-medium text-white transition-colors hover:bg-brand-blue-hover"
          >
            Go to {ROLE_NAMES[user.role]}
          </Link>
        </div>
      </div>
    );
  }

  return <>{children}</>;
}
