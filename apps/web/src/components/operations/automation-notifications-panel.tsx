"use client";

import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  Bell,
  Copy,
  FileText,
  PackageX,
  RefreshCw,
  Send,
  Zap,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { CardModal, SquareActionCard } from "@/components/ui/square-card";
import { apiRequest, type BranchRecord } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";

interface AutomationRule {
  id: string;
  name: string;
  trigger_event: string;
  action_type: string;
  is_active: boolean;
  requires_approval: boolean;
}

interface AutomationExecution {
  id: string;
  status: string;
  executed_at: string;
}

interface NotificationRow {
  id: string;
  channel: string;
  priority: string;
  title: string;
  body: string;
  is_read: boolean;
  delivery_status: string;
}

interface EodSummary {
  report_date: string;
  restaurant_name: string;
  total_orders: number;
  completed_orders: number;
  cancelled_orders: number;
  gross_revenue: string;
  discounts: string;
  net_revenue: string;
  cash_total: string;
  upi_total: string;
  card_total: string;
  low_stock_count: number;
  delayed_kds_count: number;
  top_items: Array<{ item_name: string; quantity_sold: number; revenue: string }>;
  whatsapp_message: string;
}

export function AutomationNotificationsPanel() {
  const { accessToken, user } = useAuth();
  const restaurantId = user?.restaurant_id ?? null;
  const isOwnerOrAdmin = user?.role === "OWNER" || user?.role === "SUPER_ADMIN";

  const [branches, setBranches] = useState<BranchRecord[]>([]);
  const [branchId, setBranchId] = useState("");
  const [rules, setRules] = useState<AutomationRule[]>([]);
  const [executions, setExecutions] = useState<AutomationExecution[]>([]);
  const [notifications, setNotifications] = useState<NotificationRow[]>([]);
  const [eod, setEod] = useState<EodSummary | null>(null);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [notice, setNotice] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [modal, setModal] = useState<null | "inbox" | "rules" | "eod">(null);

  const loadAll = useCallback(async () => {
    if (!accessToken) return;
    try {
      const notifs = await apiRequest<NotificationRow[]>("/notifications", { accessToken });
      setNotifications(notifs);
      if (restaurantId) {
        const branchRows = await apiRequest<BranchRecord[]>(
          `/restaurants/${restaurantId}/branches`,
          { accessToken },
        );
        setBranches(branchRows);
        setBranchId((prev) => prev || branchRows[0]?.id || "");

        if (isOwnerOrAdmin) {
          const [r, ex, summary] = await Promise.all([
            apiRequest<AutomationRule[]>(`/restaurants/${restaurantId}/automations/rules`, {
              accessToken,
            }),
            apiRequest<AutomationExecution[]>(
              `/restaurants/${restaurantId}/automations/executions`,
              { accessToken },
            ),
            apiRequest<EodSummary>(`/restaurants/${restaurantId}/reports/eod-summary`, {
              accessToken,
            }),
          ]);
          setRules(r);
          setExecutions(ex);
          setEod(summary);
        }
      }
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to load notifications & automations.",
      });
    }
  }, [accessToken, restaurantId, isOwnerOrAdmin]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleMarkRead = async (id: string) => {
    if (!accessToken) return;
    try {
      await apiRequest(`/notifications/${id}/read`, { method: "POST", accessToken });
      await loadAll();
    } catch {
      setNotice({ type: "error", text: "Unable to mark notification as read." });
    }
  };

  const handleToggleRule = async (id: string) => {
    if (!accessToken || !restaurantId) return;
    try {
      await apiRequest(`/restaurants/${restaurantId}/automations/rules/${id}/toggle`, {
        method: "PATCH",
        accessToken,
      });
      await loadAll();
    } catch {
      setNotice({ type: "error", text: "Unable to toggle automation rule." });
    }
  };

  const handleRunSlaCheck = async () => {
    if (!accessToken || !restaurantId || !branchId) return;
    setBusyAction("sla");
    setNotice(null);
    try {
      const res = await apiRequest<{
        delayed_count: number;
        alerts_sent: number;
        delayed_order_numbers: string[];
      }>(`/restaurants/${restaurantId}/branches/${branchId}/kds/check-sla`, {
        method: "POST",
        accessToken,
      });
      setNotice({
        type: "success",
        text:
          res.delayed_count === 0
            ? "All kitchen orders are within SLA."
            : `${res.delayed_count} delayed ticket(s) found. Sent ${res.alerts_sent} new alert(s).`,
      });
      await loadAll();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to run SLA check.",
      });
    } finally {
      setBusyAction(null);
    }
  };

  const handleSyncAuto86 = async () => {
    if (!accessToken || !restaurantId || !branchId) return;
    setBusyAction("auto86");
    setNotice(null);
    try {
      const res = await apiRequest<{
        disabled_items: string[];
        enabled_items: string[];
        notifications_sent: number;
      }>(`/restaurants/${restaurantId}/branches/${branchId}/inventory/sync-availability`, {
        method: "POST",
        accessToken,
      });
      setNotice({
        type: "success",
        text:
          res.disabled_items.length === 0 && res.enabled_items.length === 0
            ? "All mapped menu items match current stock."
            : `Paused: ${res.disabled_items.length}, Restored: ${res.enabled_items.length}.`,
      });
      await loadAll();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to sync menu availability.",
      });
    } finally {
      setBusyAction(null);
    }
  };

  const handleCopyEod = async () => {
    if (!eod) return;
    try {
      await navigator.clipboard.writeText(eod.whatsapp_message);
      setNotice({ type: "success", text: "EOD summary copied to clipboard." });
    } catch {
      setNotice({ type: "error", text: "Unable to copy summary." });
    }
  };

  const handleSendEodWhatsApp = () => {
    if (!eod) return;
    const url = `https://wa.me/?text=${encodeURIComponent(eod.whatsapp_message)}`;
    window.open(url, "_blank", "noopener,noreferrer");
  };

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  return (
    <div className="space-y-5">
      {branches.length > 0 ? (
        <div className="flex flex-wrap items-center gap-3">
          <select
            value={branchId}
            onChange={(e) => setBranchId(e.target.value)}
            className="h-10 rounded-md border border-brand-border bg-white px-3 text-sm text-brand-navy"
          >
            {branches.map((b) => (
              <option key={b.id} value={b.id}>
                {b.name} ({b.code})
              </option>
            ))}
          </select>
        </div>
      ) : null}

      {notice ? (
        <div
          role={notice.type === "error" ? "alert" : "status"}
          className={`rounded-md border px-4 py-3 text-sm ${
            notice.type === "error"
              ? "border-red-200 bg-red-50 text-red-700"
              : "border-green-200 bg-green-50 text-green-800"
          }`}
        >
          {notice.text}
        </div>
      ) : null}

      <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
        <SquareActionCard
          icon={Bell}
          title="Alert Inbox"
          subtitle={`${notifications.length} total`}
          badge={unreadCount > 0 ? `${unreadCount} unread` : "All read"}
          onClick={() => setModal("inbox")}
        />
        {isOwnerOrAdmin ? (
          <SquareActionCard
            icon={FileText}
            title="EOD Summary"
            subtitle={eod ? `INR ${eod.net_revenue} today` : "Daily digest"}
            badge="WhatsApp"
            onClick={() => setModal("eod")}
          />
        ) : null}
        <SquareActionCard
          icon={AlertTriangle}
          title="SLA Check"
          subtitle={busyAction === "sla" ? "Checking..." : "Escalate delayed"}
          onClick={() => void handleRunSlaCheck()}
        />
        <SquareActionCard
          icon={PackageX}
          title="Auto-86 Sync"
          subtitle={busyAction === "auto86" ? "Syncing..." : "Match stock & menu"}
          onClick={() => void handleSyncAuto86()}
        />
        {isOwnerOrAdmin ? (
          <SquareActionCard
            icon={Zap}
            title="Automation Rules"
            subtitle={`${rules.length} rules • ${executions.length} runs`}
            onClick={() => setModal("rules")}
          />
        ) : null}
        <SquareActionCard
          icon={RefreshCw}
          title="Refresh"
          subtitle="Reload alerts"
          onClick={() => void loadAll()}
        />
      </div>

      <CardModal
        open={modal === "inbox"}
        title={`Alert Inbox (${unreadCount} unread)`}
        onClose={() => setModal(null)}
      >
        {notifications.length === 0 ? (
          <p className="text-sm text-brand-muted">You have no notifications yet.</p>
        ) : (
          <ul className="divide-y divide-brand-border text-sm">
            {notifications.map((n) => (
              <li key={n.id} className="flex items-start justify-between gap-3 py-2.5">
                <div>
                  <p
                    className={`font-medium ${n.is_read ? "text-brand-muted" : "text-brand-navy"}`}
                  >
                    {n.title}
                  </p>
                  <p className="text-xs text-brand-muted">{n.body}</p>
                </div>
                {!n.is_read ? (
                  <Button size="sm" variant="outline" onClick={() => void handleMarkRead(n.id)}>
                    Read
                  </Button>
                ) : null}
              </li>
            ))}
          </ul>
        )}
      </CardModal>

      <CardModal
        open={modal === "eod"}
        title={`EOD Summary (${eod?.report_date ?? "Today"})`}
        subtitle={eod?.restaurant_name}
        onClose={() => setModal(null)}
      >
        {eod ? (
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-3">
              <div className="border border-brand-border bg-brand-surface p-3">
                <p className="text-xs text-brand-muted">Net Revenue</p>
                <p className="mt-0.5 font-semibold text-brand-navy">INR {eod.net_revenue}</p>
              </div>
              <div className="border border-brand-border bg-brand-surface p-3">
                <p className="text-xs text-brand-muted">Orders</p>
                <p className="mt-0.5 font-semibold text-brand-navy">
                  {eod.total_orders} ({eod.completed_orders} done)
                </p>
              </div>
              <div className="border border-brand-border bg-brand-surface p-3">
                <p className="text-xs text-brand-muted">Cash / UPI / Card</p>
                <p className="mt-0.5 font-semibold text-brand-navy">
                  {eod.cash_total} / {eod.upi_total} / {eod.card_total}
                </p>
              </div>
            </div>

            <pre className="max-h-56 overflow-y-auto whitespace-pre-wrap border border-brand-border bg-white p-3 text-xs text-brand-navy">
              {eod.whatsapp_message}
            </pre>

            <div className="flex flex-wrap gap-2">
              <Button size="sm" variant="outline" onClick={() => void handleCopyEod()}>
                <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                Copy Summary
              </Button>
              <Button size="sm" onClick={handleSendEodWhatsApp}>
                <Send className="h-3.5 w-3.5" aria-hidden="true" />
                Send on WhatsApp
              </Button>
            </div>
          </div>
        ) : (
          <p className="text-sm text-brand-muted">No summary data available yet.</p>
        )}
      </CardModal>

      <CardModal
        open={modal === "rules"}
        title={`Automation Rules (${rules.length})`}
        subtitle={`${executions.length} total executions`}
        onClose={() => setModal(null)}
      >
        {rules.length === 0 ? (
          <p className="text-sm text-brand-muted">No automation rules configured yet.</p>
        ) : (
          <ul className="divide-y divide-brand-border text-sm">
            {rules.map((r) => (
              <li key={r.id} className="flex items-center justify-between gap-2 py-2.5">
                <div>
                  <p className="font-medium text-brand-navy">{r.name}</p>
                  <p className="text-xs text-brand-muted">
                    {r.trigger_event} → {r.action_type}
                    {r.requires_approval ? " (Approval required)" : ""}
                  </p>
                </div>
                <Button size="sm" variant="outline" onClick={() => void handleToggleRule(r.id)}>
                  {r.is_active ? "Disable" : "Enable"}
                </Button>
              </li>
            ))}
          </ul>
        )}
      </CardModal>
    </div>
  );
}
