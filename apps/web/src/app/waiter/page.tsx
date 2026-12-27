"use client";

import { PortalGuard } from "@/components/auth/portal-guard";
import { PortalShell } from "@/components/auth/portal-shell";
import { WaiterWorkspace } from "@/components/waiter/waiter-workspace";

export default function WaiterPortalPage() {
  return (
    <PortalGuard allowedRole="WAITER">
      <PortalShell
        role="WAITER"
        title="Waiter Service Portal"
        subtitle="Mobile-first workspace for assigned tables, live orders, and bill requests. Financial reports and owner settings are restricted."
      >
        <WaiterWorkspace />
      </PortalShell>
    </PortalGuard>
  );
}
