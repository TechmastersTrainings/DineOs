"use client";

import { useEffect, useState } from "react";
import {
  ArrowLeft,
  BellRing,
  ChefHat,
  ClipboardList,
  MessageSquare,
  QrCode,
  Receipt,
  ShieldCheck,
  Truck,
  Users,
  type LucideIcon,
} from "lucide-react";
import { AiAssistantPanel } from "@/components/assistant/ai-assistant-panel";
import { PortalGuard } from "@/components/auth/portal-guard";
import { PortalShell } from "@/components/auth/portal-shell";
import { SecurityPanels } from "@/components/auth/security-panels";
import { BillingPanel } from "@/components/billing/billing-panel";
import { KdsPanel } from "@/components/kds/kds-panel";
import { AutomationNotificationsPanel } from "@/components/operations/automation-notifications-panel";
import { CrmReservationsPanel } from "@/components/operations/crm-reservations-panel";
import { SuppliersEmployeesPanel } from "@/components/operations/suppliers-employees-panel";
import { OrdersBoardPanel } from "@/components/orders/orders-board-panel";
import { TablesAndQrPanel } from "@/components/tables/tables-qr-panel";
import { SquareActionCard } from "@/components/ui/square-card";
import { apiRequest, type BranchRecord } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";

type ManagerSection =
  | "kds"
  | "orders"
  | "billing"
  | "tables"
  | "suppliers"
  | "crm"
  | "automations"
  | "assistant"
  | "security";

const MANAGER_CARDS: Array<{
  id: ManagerSection;
  label: string;
  subtitle: string;
  icon: LucideIcon;
}> = [
  { id: "kds", label: "Kitchen (KDS)", subtitle: "Queue & prep timers", icon: ChefHat },
  { id: "orders", label: "Live Orders", subtitle: "Track & update orders", icon: ClipboardList },
  { id: "billing", label: "POS & Billing", subtitle: "Bills & cash closing", icon: Receipt },
  { id: "tables", label: "Tables & QR", subtitle: "Floor & QR codes", icon: QrCode },
  { id: "suppliers", label: "Suppliers & Team", subtitle: "POs & attendance", icon: Truck },
  { id: "crm", label: "CRM & Bookings", subtitle: "Guests & reservations", icon: Users },
  { id: "automations", label: "Alerts & Rules", subtitle: "Inbox & workflows", icon: BellRing },
  { id: "assistant", label: "AI Assistant", subtitle: "Operational Q&A", icon: MessageSquare },
  { id: "security", label: "Staff & Security", subtitle: "Waiters & sessions", icon: ShieldCheck },
];

export default function ManagerPortalPage() {
  const { accessToken, user } = useAuth();
  const [fallbackBranchId, setFallbackBranchId] = useState("");
  const primaryBranchId = user?.branch_ids?.[0] ?? fallbackBranchId;
  const [active, setActive] = useState<ManagerSection | null>(null);

  useEffect(() => {
    if (user?.branch_ids?.[0] || !accessToken || !user?.restaurant_id) return;
    void apiRequest<BranchRecord[]>(`/restaurants/${user.restaurant_id}/branches`, {
      accessToken,
    })
      .then((rows) => {
        if (rows[0]?.id) setFallbackBranchId(rows[0].id);
      })
      .catch(() => {
        // Ignore; backend enforces RBAC if no branch is accessible
      });
  }, [accessToken, user?.branch_ids, user?.restaurant_id]);

  const currentMeta = MANAGER_CARDS.find((c) => c.id === active);

  return (
    <PortalGuard allowedRole="MANAGER">
      <PortalShell
        role="MANAGER"
        title={currentMeta ? currentMeta.label : "Manager Operations"}
        subtitle={
          currentMeta
            ? currentMeta.subtitle
            : "Select any card below to open that operational tool."
        }
      >
        {!active ? (
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
            {MANAGER_CARDS.map((card) => (
              <SquareActionCard
                key={card.id}
                icon={card.icon}
                title={card.label}
                subtitle={card.subtitle}
                onClick={() => setActive(card.id)}
              />
            ))}
          </div>
        ) : (
          <div className="space-y-5">
            <button
              type="button"
              onClick={() => setActive(null)}
              className="inline-flex items-center gap-1.5 rounded-md border border-brand-border bg-white px-3 py-2 text-sm font-medium text-brand-navy transition-colors hover:bg-brand-surface"
            >
              <ArrowLeft className="h-4 w-4" aria-hidden="true" />
              All Tools
            </button>

            {active === "kds" ? <KdsPanel /> : null}
            {active === "orders" ? <OrdersBoardPanel allowCancel={true} /> : null}
            {active === "billing" ? <BillingPanel /> : null}
            {active === "tables" ? <TablesAndQrPanel allowManage={true} /> : null}
            {active === "suppliers" ? <SuppliersEmployeesPanel branchId={primaryBranchId} /> : null}
            {active === "crm" ? <CrmReservationsPanel branchId={primaryBranchId} /> : null}
            {active === "automations" ? <AutomationNotificationsPanel /> : null}
            {active === "assistant" ? <AiAssistantPanel branchId={primaryBranchId} /> : null}
            {active === "security" ? <SecurityPanels showUserManagement={true} /> : null}
          </div>
        )}
      </PortalShell>
    </PortalGuard>
  );
}
