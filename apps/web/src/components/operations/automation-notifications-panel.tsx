"use client";

import { useCallback, useEffect, useState } from "react";
import { Bell, RefreshCw, Zap } from "lucide-react";
import { Button } from "@/components/ui/button";
import { CardModal, SquareActionCard } from "@/components/ui/square-card";
import { apiRequest } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";

interface AutomationRule {
  id: string;
  name: string;
  trigger_event: string;
  action_type: string;
  is_enabled: boolean;
  requires_approval: boolean;
}

interface AutomationExecution {
  id: string;
  status: string;
  created_at: string;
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

export function AutomationNotificationsPanel() {
  const { accessToken, user } = useAuth();
  const restaurantId = user?.restaurant_id ?? null;

  const [rules, setRules] = useState<AutomationRule[]>([]);
  const [executions, setExecutions] = useState<AutomationExecution[]>([]);
  const [notifications, setNotifications] = useState<NotificationRow[]>([]);
  const [notice, setNotice] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [modal, setModal] = useState<null | "inbox" | "rules">(null);

  const loadAll = useCallback(async () => {
    if (!accessToken) return;
    try {
      const notifs = await apiRequest<NotificationRow[]>("/notifications", { accessToken });
      setNotifications(notifs);
      if (restaurantId) {
        const [r, ex] = await Promise.all([
          apiRequest<AutomationRule[]>(`/restaurants/${restaurantId}/automation/rules`, {
            accessToken,
          }),
          apiRequest<AutomationExecution[]>(
            `/restaurants/${restaurantId}/automation/executions`,
            { accessToken },
          ),
        ]);
        setRules(r);
        setExecutions(ex);
      }
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to load notifications & automations.",
      });
    }
  }, [accessToken, restaurantId]);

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
      await apiRequest(`/restaurants/${restaurantId}/automation/rules/${id}/toggle`, {
        method: "PATCH",
        accessToken,
      });
      await loadAll();
    } catch {
      setNotice({ type: "error", text: "Unable to toggle automation rule." });
    }
  };

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  return (
    <div className="space-y-5">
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
        <SquareActionCard
          icon={Zap}
          title="Automation Rules"
          subtitle={`${rules.length} rules • ${executions.length} runs`}
          onClick={() => setModal("rules")}
        />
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
                  {r.is_enabled ? "Disable" : "Enable"}
                </Button>
              </li>
            ))}
          </ul>
        )}
      </CardModal>
    </div>
  );
}
