"use client";

import { useEffect, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import type { UserRole } from "@dineos/shared";
import { ROLE_HOME_ROUTE, useAuth } from "@/lib/auth-context";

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
      return;
    }
    if (user.role !== allowedRole) {
      router.replace(ROLE_HOME_ROUTE[user.role]);
    }
  }, [initializing, user, allowedRole, router]);

  if (initializing) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-brand-surface px-4">
        <div className="rounded-md border border-brand-border bg-white px-6 py-4 text-sm text-brand-muted">
          Verifying session...
        </div>
      </div>
    );
  }

  if (!user || user.role !== allowedRole) {
    return null;
  }

  return <>{children}</>;
}
