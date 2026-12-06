"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Loader2, ShieldAlert } from "lucide-react";
import { Card } from "@/components/ui";
import { refreshAccessToken } from "@/lib/api";
import { portalLabelForRole, portalPathForRole } from "@/lib/portal";
import { useAuthStore } from "@/stores/auth";

export function PortalGuard({
  allowedRoles,
  portalName,
  loginPath = "/login",
  dark = false,
  children,
}: {
  allowedRoles: string[];
  portalName: string;
  loginPath?: string;
  dark?: boolean;
  children: React.ReactNode;
}) {
  const user = useAuthStore((s) => s.user);
  const hasHydrated = useAuthStore((s) => s.hasHydrated);
  const [checkingRefresh, setCheckingRefresh] = useState(false);
  const [refreshAttempted, setRefreshAttempted] = useState(false);

  useEffect(() => {
    if (!hasHydrated || user || refreshAttempted) return;
    let cancelled = false;
    setCheckingRefresh(true);
    refreshAccessToken()
      .catch(() => null)
      .finally(() => {
        if (!cancelled) {
          setCheckingRefresh(false);
          setRefreshAttempted(true);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [hasHydrated, user, refreshAttempted]);

  if (!hasHydrated || (!user && checkingRefresh)) {
    return (
      <div className={`min-h-screen flex items-center justify-center p-6 ${dark ? "bg-[#070B14] text-white" : "bg-[#F7F4EE] text-[#171614]"}`}>
        <div className="flex items-center gap-2.5 text-sm font-medium opacity-80">
          <Loader2 className="h-4 w-4 animate-spin" />
          Restoring session...
        </div>
      </div>
    );
  }

  if (!user) {
    return (
      <div className={`min-h-screen flex items-center justify-center p-6 ${dark ? "bg-[#070B14] text-white" : "bg-[#F7F4EE] text-[#171614]"}`}>
        <Card className="max-w-md w-full text-center text-[#171614]">
          <h1 className="text-lg font-bold">{portalName}</h1>
          <p className="mt-1 text-sm text-[#615D56]">Sign in with an authorized account to access this portal.</p>
          <Link
            href={loginPath}
            className="mt-5 inline-block w-full rounded-md bg-[#C84B31] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#A83B24]"
          >
            Sign In
          </Link>
        </Card>
      </div>
    );
  }

  if (!allowedRoles.includes(user.role)) {
    return (
      <div className={`min-h-screen flex items-center justify-center p-6 ${dark ? "bg-[#070B14] text-white" : "bg-[#F7F4EE] text-[#171614]"}`}>
        <Card className="max-w-md w-full text-center text-[#171614]">
          <ShieldAlert className="mx-auto h-8 w-8 text-[#DC2626]" />
          <h1 className="mt-3 text-lg font-bold">Separate Portal Access</h1>
          <p className="mt-1 text-sm text-[#615D56]">
            Your account (<strong>{user.role}</strong>) is scoped to <strong>{portalLabelForRole(user.role)}</strong>, not {portalName}.
          </p>
          <Link
            href={portalPathForRole(user.role)}
            className="mt-5 inline-block w-full rounded-md bg-[#171614] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#1E293B]"
          >
            Go to {portalLabelForRole(user.role)}
          </Link>
        </Card>
      </div>
    );
  }

  return <>{children}</>;
}
