"use client";

import { PortalGuard } from "@/components/auth/portal-guard";
import { PortalShell } from "@/components/auth/portal-shell";
import { AdminRestaurantsWorkspace } from "@/components/restaurant/admin-restaurants-panel";

export default function AdminPortalPage() {
  return (
    <PortalGuard allowedRole="SUPER_ADMIN">
      <PortalShell
        role="SUPER_ADMIN"
        title="Techmasters Platform Administration"
        subtitle="Onboard and manage tenant restaurants, platform accounts, sessions, and global login history."
      >
        <AdminRestaurantsWorkspace />
      </PortalShell>
    </PortalGuard>
  );
}
