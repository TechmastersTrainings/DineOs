"use client";

import Link from "next/link";
import { ShieldAlert } from "lucide-react";
import { Card } from "@/components/ui";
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

  if (!user) {
    return (
      <div className={`min-h-screen flex items-center justify-center p-6 ${dark ? "bg-[#171918] text-white" : "bg-[#F8F6F1] text-[#202321]"}`}>
        <Card className="max-w-md w-full text-center text-[#202321]">
          <h1 className="text-lg font-bold">{portalName}</h1>
          <p className="mt-1 text-sm text-[#747A75]">Sign in with an authorized account to access this portal.</p>
          <Link
            href={loginPath}
            className="mt-5 inline-block w-full rounded-md bg-[#C76E4A] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#B45D3A]"
          >
            Sign In
          </Link>
        </Card>
      </div>
    );
  }

  if (!allowedRoles.includes(user.role)) {
    return (
      <div className={`min-h-screen flex items-center justify-center p-6 ${dark ? "bg-[#171918] text-white" : "bg-[#F8F6F1] text-[#202321]"}`}>
        <Card className="max-w-md w-full text-center text-[#202321]">
          <ShieldAlert className="mx-auto h-8 w-8 text-[#C6534B]" />
          <h1 className="mt-3 text-lg font-bold">Separate Portal Access</h1>
          <p className="mt-1 text-sm text-[#747A75]">
            Your account (<strong>{user.role}</strong>) is scoped to <strong>{portalLabelForRole(user.role)}</strong>, not {portalName}.
          </p>
          <Link
            href={portalPathForRole(user.role)}
            className="mt-5 inline-block w-full rounded-md bg-[#202321] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#323633]"
          >
            Go to {portalLabelForRole(user.role)}
          </Link>
        </Card>
      </div>
    );
  }

  return <>{children}</>;
}
