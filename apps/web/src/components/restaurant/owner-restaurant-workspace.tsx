"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Building2, CalendarDays, CheckCircle2, Clock, Layers, Plus, ShieldAlert } from "lucide-react";
import { Button } from "@/components/ui/button";
import { CardModal, SquareActionCard } from "@/components/ui/square-card";
import { AiAssistantPanel } from "@/components/assistant/ai-assistant-panel";
import { SecurityPanels } from "@/components/auth/security-panels";
import { BillingPanel } from "@/components/billing/billing-panel";
import { InventoryPanel } from "@/components/inventory/inventory-panel";
import { KdsPanel } from "@/components/kds/kds-panel";
import { MenuManagerPanel } from "@/components/menu/menu-manager-panel";
import { AutomationNotificationsPanel } from "@/components/operations/automation-notifications-panel";
import { CrmReservationsPanel } from "@/components/operations/crm-reservations-panel";
import { FinanceReportsPanel } from "@/components/operations/finance-reports-panel";
import { SuppliersEmployeesPanel } from "@/components/operations/suppliers-employees-panel";
import { OrdersBoardPanel } from "@/components/orders/orders-board-panel";
import { TablesAndQrPanel } from "@/components/tables/tables-qr-panel";
import {
  apiRequest,
  type BranchRecord,
  type BusinessHourRecord,
  type FloorRecord,
  type HolidayRecord,
  type RestaurantRecord,
} from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import type { OwnerTab } from "./owner-sections";

const DAY_LABELS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

export function OwnerRestaurantWorkspace({ activeTab = "settings" }: { activeTab?: OwnerTab }) {
  const { accessToken, user } = useAuth();
  const restaurantId = user?.restaurant_id ?? null;

  const tab: OwnerTab = activeTab;
  const [restaurant, setRestaurant] = useState<RestaurantRecord | null>(null);
  const [branches, setBranches] = useState<BranchRecord[]>([]);
  const [selectedBranchId, setSelectedBranchId] = useState<string>("");
  const [floors, setFloors] = useState<FloorRecord[]>([]);
  const [holidays, setHolidays] = useState<HolidayRecord[]>([]);
  const [hoursState, setHoursState] = useState<
    Array<{ day_of_week: number; open_time: string; close_time: string; is_closed: boolean }>
  >(
    DAY_LABELS.map((_, idx) => ({
      day_of_week: idx,
      open_time: "10:00",
      close_time: "22:30",
      is_closed: false,
    })),
  );

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState<{ type: "success" | "error"; text: string } | null>(null);

  // Branch creation form
  const [branchName, setBranchName] = useState("");
  const [branchCode, setBranchCode] = useState("");
  const [branchCity, setBranchCity] = useState("");
  const [branchCapacity, setBranchCapacity] = useState("40");

  // Floor creation form
  const [floorName, setFloorName] = useState("");
  const [floorNumber, setFloorNumber] = useState("0");
  const [floorCapacity, setFloorCapacity] = useState("24");

  // Holiday creation form
  const [holidayDate, setHolidayDate] = useState("");
  const [holidayName, setHolidayName] = useState("");
  const [branchModal, setBranchModal] = useState<
    null | "add_branch" | "floors" | "hours" | "holidays"
  >(null);

  const loadRestaurantAndBranches = useCallback(async () => {
    if (!accessToken || !restaurantId) return;
    setLoading(true);
    try {
      const [restData, branchRows] = await Promise.all([
        apiRequest<RestaurantRecord>(`/restaurants/${restaurantId}`, { accessToken }),
        apiRequest<BranchRecord[]>(`/restaurants/${restaurantId}/branches`, { accessToken }),
      ]);
      setRestaurant(restData);
      setBranches(branchRows);
      setSelectedBranchId((prev) => prev || branchRows[0]?.id || "");
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to load restaurant settings.",
      });
    } finally {
      setLoading(false);
    }
  }, [accessToken, restaurantId]);

  const loadBranchDetails = useCallback(async () => {
    if (!accessToken || !restaurantId || !selectedBranchId) return;
    try {
      const [floorRows, holidayRows, hourRows] = await Promise.all([
        apiRequest<FloorRecord[]>(
          `/restaurants/${restaurantId}/branches/${selectedBranchId}/floors`,
          { accessToken },
        ),
        apiRequest<HolidayRecord[]>(
          `/restaurants/${restaurantId}/branches/${selectedBranchId}/holidays`,
          { accessToken },
        ),
        apiRequest<BusinessHourRecord[]>(
          `/restaurants/${restaurantId}/branches/${selectedBranchId}/hours`,
          { accessToken },
        ),
      ]);
      setFloors(floorRows);
      setHolidays(holidayRows);
      if (hourRows.length > 0) {
        const byDay = new Map(hourRows.map((h) => [h.day_of_week, h]));
        setHoursState(
          DAY_LABELS.map((_, idx) => {
            const existing = byDay.get(idx);
            return {
              day_of_week: idx,
              open_time: existing?.open_time?.slice(0, 5) ?? "10:00",
              close_time: existing?.close_time?.slice(0, 5) ?? "22:30",
              is_closed: existing?.is_closed ?? false,
            };
          }),
        );
      }
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to load branch details.",
      });
    }
  }, [accessToken, restaurantId, selectedBranchId]);

  useEffect(() => {
    void loadRestaurantAndBranches();
  }, [loadRestaurantAndBranches]);

  useEffect(() => {
    void loadBranchDetails();
  }, [loadBranchDetails]);

  const handleSaveRestaurant = async (event: FormEvent) => {
    event.preventDefault();
    if (!accessToken || !restaurantId || !restaurant) return;
    setSaving(true);
    setNotice(null);
    try {
      const updated = await apiRequest<RestaurantRecord>(`/restaurants/${restaurantId}`, {
        method: "PATCH",
        accessToken,
        body: JSON.stringify({
          name: restaurant.name,
          legal_name: restaurant.legal_name,
          cuisine_type: restaurant.cuisine_type,
          contact_email: restaurant.contact_email,
          contact_phone: restaurant.contact_phone,
          address_line1: restaurant.address_line1,
          city: restaurant.city,
          state: restaurant.state,
          postal_code: restaurant.postal_code,
          country: restaurant.country,
          gst_registered: restaurant.gst_registered,
          gstin: restaurant.gstin || null,
          gst_state_code: restaurant.gst_state_code || null,
          currency_code: restaurant.currency_code,
          timezone: restaurant.timezone,
          service_charge_enabled: restaurant.service_charge_enabled,
          service_charge_percent: restaurant.service_charge_percent,
          service_charge_taxable: restaurant.service_charge_taxable,
          cgst_percent: restaurant.cgst_percent,
          sgst_percent: restaurant.sgst_percent,
          igst_percent: restaurant.igst_percent,
          prices_include_tax: restaurant.prices_include_tax,
          upi_id: restaurant.upi_id?.trim() || null,
          accepts_qr_ordering: restaurant.accepts_qr_ordering,
          accepts_takeaway: restaurant.accepts_takeaway,
          accepts_delivery: restaurant.accepts_delivery,
          auto_accept_orders: restaurant.auto_accept_orders,
          order_number_prefix: restaurant.order_number_prefix,
        }),
      });
      setRestaurant(updated);
      setNotice({ type: "success", text: "Restaurant settings saved successfully." });
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to save restaurant settings.",
      });
    } finally {
      setSaving(false);
    }
  };

  const handleCreateBranch = async (event: FormEvent) => {
    event.preventDefault();
    if (!accessToken || !restaurantId) return;
    setNotice(null);
    try {
      const created = await apiRequest<BranchRecord>(`/restaurants/${restaurantId}/branches`, {
        method: "POST",
        accessToken,
        body: JSON.stringify({
          name: branchName,
          code: branchCode,
          city: branchCity || null,
          seating_capacity: Number(branchCapacity) || 0,
        }),
      });
      setBranchName("");
      setBranchCode("");
      setBranchCity("");
      setSelectedBranchId(created.id);
      setNotice({ type: "success", text: `Branch ${created.name} created.` });
      await loadRestaurantAndBranches();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to create branch.",
      });
    }
  };

  const handleSaveHours = async () => {
    if (!accessToken || !restaurantId || !selectedBranchId) return;
    setNotice(null);
    try {
      await apiRequest(`/restaurants/${restaurantId}/branches/${selectedBranchId}/hours`, {
        method: "PUT",
        accessToken,
        body: JSON.stringify({
          hours: hoursState.map((h) => ({
            day_of_week: h.day_of_week,
            open_time: h.is_closed ? null : h.open_time,
            close_time: h.is_closed ? null : h.close_time,
            is_closed: h.is_closed,
          })),
        }),
      });
      setNotice({ type: "success", text: "Branch business hours updated." });
      await loadBranchDetails();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to save business hours.",
      });
    }
  };

  const handleAddHoliday = async (event: FormEvent) => {
    event.preventDefault();
    if (!accessToken || !restaurantId || !selectedBranchId) return;
    setNotice(null);
    try {
      await apiRequest(`/restaurants/${restaurantId}/branches/${selectedBranchId}/holidays`, {
        method: "POST",
        accessToken,
        body: JSON.stringify({
          holiday_date: holidayDate,
          name: holidayName,
          is_closed: true,
        }),
      });
      setHolidayDate("");
      setHolidayName("");
      setNotice({ type: "success", text: "Holiday added." });
      await loadBranchDetails();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to add holiday.",
      });
    }
  };

  const handleDeleteHoliday = async (holidayId: string) => {
    if (!accessToken || !restaurantId || !selectedBranchId) return;
    setNotice(null);
    try {
      await apiRequest(
        `/restaurants/${restaurantId}/branches/${selectedBranchId}/holidays/${holidayId}`,
        { method: "DELETE", accessToken },
      );
      setNotice({ type: "success", text: "Holiday removed." });
      await loadBranchDetails();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to delete holiday.",
      });
    }
  };

  const handleCreateFloor = async (event: FormEvent) => {
    event.preventDefault();
    if (!accessToken || !restaurantId || !selectedBranchId) return;
    setNotice(null);
    try {
      await apiRequest(`/restaurants/${restaurantId}/branches/${selectedBranchId}/floors`, {
        method: "POST",
        accessToken,
        body: JSON.stringify({
          name: floorName,
          floor_number: Number(floorNumber) || 0,
          seating_capacity: Number(floorCapacity) || 0,
        }),
      });
      setFloorName("");
      setNotice({ type: "success", text: "Floor created." });
      await loadBranchDetails();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to create floor.",
      });
    }
  };

  return (
    <div className="space-y-6">
      {notice ? (
        <div
          role={notice.type === "error" ? "alert" : "status"}
          className={`flex items-start gap-2.5 rounded-md border px-4 py-3 text-sm ${
            notice.type === "error"
              ? "border-red-200 bg-red-50 text-red-800"
              : "border-green-200 bg-green-50 text-green-800"
          }`}
        >
          {notice.type === "error" ? (
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-brand-error" />
          ) : (
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-brand-success" />
          )}
          <span>{notice.text}</span>
        </div>
      ) : null}

      {tab === "security" ? (
        <SecurityPanels showUserManagement={true} />
      ) : tab === "tables" ? (
        <TablesAndQrPanel allowManage={true} />
      ) : tab === "menu" ? (
        <MenuManagerPanel />
      ) : tab === "orders" ? (
        <OrdersBoardPanel allowCancel={true} />
      ) : tab === "kds" ? (
        <KdsPanel />
      ) : tab === "billing" ? (
        <BillingPanel />
      ) : tab === "inventory" ? (
        <InventoryPanel />
      ) : tab === "suppliers" ? (
        <SuppliersEmployeesPanel branchId={selectedBranchId} />
      ) : tab === "finance" ? (
        <FinanceReportsPanel branchId={selectedBranchId} />
      ) : tab === "crm" ? (
        <CrmReservationsPanel branchId={selectedBranchId} />
      ) : tab === "automations" ? (
        <AutomationNotificationsPanel />
      ) : tab === "assistant" ? (
        <AiAssistantPanel branchId={selectedBranchId} />
      ) : loading || !restaurant ? (
        <div className="rounded-lg border border-brand-border bg-white p-6 text-sm text-brand-muted">
          Loading restaurant configuration...
        </div>
      ) : tab === "settings" ? (
        <form
          onSubmit={(e) => void handleSaveRestaurant(e)}
          className="space-y-6 rounded-lg border border-brand-border bg-white p-5 sm:p-6"
        >
          <div className="flex items-center gap-2 border-b border-brand-border pb-4">
            <Building2 className="h-4 w-4 text-brand-blue" aria-hidden="true" />
            <h2 className="text-base font-semibold text-brand-navy">
              Profile, Business Info & Tax Configuration
            </h2>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="r-name" className="block text-xs font-medium text-brand-navy">
                Restaurant Name
              </label>
              <input
                id="r-name"
                required
                value={restaurant.name}
                onChange={(e) => setRestaurant({ ...restaurant, name: e.target.value })}
                className="mt-1.5 h-11 w-full rounded-md border border-brand-border px-3 text-sm"
              />
            </div>
            <div>
              <label htmlFor="r-legal" className="block text-xs font-medium text-brand-navy">
                Legal Business Name
              </label>
              <input
                id="r-legal"
                value={restaurant.legal_name ?? ""}
                onChange={(e) => setRestaurant({ ...restaurant, legal_name: e.target.value })}
                className="mt-1.5 h-11 w-full rounded-md border border-brand-border px-3 text-sm"
              />
            </div>
            <div>
              <label htmlFor="r-email" className="block text-xs font-medium text-brand-navy">
                Contact Email
              </label>
              <input
                id="r-email"
                type="email"
                value={restaurant.contact_email ?? ""}
                onChange={(e) => setRestaurant({ ...restaurant, contact_email: e.target.value })}
                className="mt-1.5 h-11 w-full rounded-md border border-brand-border px-3 text-sm"
              />
            </div>
            <div>
              <label htmlFor="r-phone" className="block text-xs font-medium text-brand-navy">
                Contact Phone
              </label>
              <input
                id="r-phone"
                value={restaurant.contact_phone ?? ""}
                onChange={(e) => setRestaurant({ ...restaurant, contact_phone: e.target.value })}
                className="mt-1.5 h-11 w-full rounded-md border border-brand-border px-3 text-sm"
              />
            </div>
            <div>
              <label htmlFor="r-currency" className="block text-xs font-medium text-brand-navy">
                Currency Code
              </label>
              <input
                id="r-currency"
                maxLength={3}
                value={restaurant.currency_code}
                onChange={(e) =>
                  setRestaurant({ ...restaurant, currency_code: e.target.value.toUpperCase() })
                }
                className="mt-1.5 h-11 w-full rounded-md border border-brand-border px-3 text-sm"
              />
            </div>
            <div>
              <label htmlFor="r-timezone" className="block text-xs font-medium text-brand-navy">
                Timezone (IANA)
              </label>
              <input
                id="r-timezone"
                value={restaurant.timezone}
                onChange={(e) => setRestaurant({ ...restaurant, timezone: e.target.value })}
                className="mt-1.5 h-11 w-full rounded-md border border-brand-border px-3 text-sm"
              />
            </div>
            <div>
              <label htmlFor="r-gstin" className="block text-xs font-medium text-brand-navy">
                GSTIN (15 characters)
              </label>
              <input
                id="r-gstin"
                maxLength={15}
                value={restaurant.gstin ?? ""}
                onChange={(e) =>
                  setRestaurant({ ...restaurant, gstin: e.target.value.toUpperCase() })
                }
                className="mt-1.5 h-11 w-full rounded-md border border-brand-border px-3 text-sm"
              />
            </div>
            <div>
              <label htmlFor="r-upi" className="block text-xs font-medium text-brand-navy">
                UPI ID (for Waiter QR Payments)
              </label>
              <input
                id="r-upi"
                placeholder="e.g. myrestaurant@okaxis"
                value={restaurant.upi_id ?? ""}
                onChange={(e) => setRestaurant({ ...restaurant, upi_id: e.target.value })}
                className="mt-1.5 h-11 w-full rounded-md border border-brand-border px-3 text-sm"
              />
            </div>
            <div>
              <label htmlFor="r-prefix" className="block text-xs font-medium text-brand-navy">
                Order Number Prefix
              </label>
              <input
                id="r-prefix"
                maxLength={12}
                value={restaurant.order_number_prefix}
                onChange={(e) =>
                  setRestaurant({ ...restaurant, order_number_prefix: e.target.value.toUpperCase() })
                }
                className="mt-1.5 h-11 w-full rounded-md border border-brand-border px-3 text-sm"
              />
            </div>
            <div>
              <label htmlFor="r-cgst" className="block text-xs font-medium text-brand-navy">
                CGST %
              </label>
              <input
                id="r-cgst"
                type="number"
                step="0.01"
                value={restaurant.cgst_percent}
                onChange={(e) => setRestaurant({ ...restaurant, cgst_percent: e.target.value })}
                className="mt-1.5 h-11 w-full rounded-md border border-brand-border px-3 text-sm"
              />
            </div>
            <div>
              <label htmlFor="r-sgst" className="block text-xs font-medium text-brand-navy">
                SGST %
              </label>
              <input
                id="r-sgst"
                type="number"
                step="0.01"
                value={restaurant.sgst_percent}
                onChange={(e) => setRestaurant({ ...restaurant, sgst_percent: e.target.value })}
                className="mt-1.5 h-11 w-full rounded-md border border-brand-border px-3 text-sm"
              />
            </div>
            <div>
              <label htmlFor="r-sc" className="block text-xs font-medium text-brand-navy">
                Service Charge %
              </label>
              <input
                id="r-sc"
                type="number"
                step="0.01"
                value={restaurant.service_charge_percent}
                onChange={(e) =>
                  setRestaurant({ ...restaurant, service_charge_percent: e.target.value })
                }
                className="mt-1.5 h-11 w-full rounded-md border border-brand-border px-3 text-sm"
              />
            </div>
          </div>

          <div className="grid gap-3 border-t border-brand-border pt-4 sm:grid-cols-2 lg:grid-cols-3">
            {[
              { key: "gst_registered", label: "GST Registered" },
              { key: "service_charge_enabled", label: "Enable Service Charge" },
              { key: "prices_include_tax", label: "Menu Prices Include Tax" },
              { key: "accepts_qr_ordering", label: "Accept QR Ordering" },
              { key: "accepts_takeaway", label: "Accept Takeaway" },
              { key: "accepts_delivery", label: "Accept Delivery" },
            ].map((item) => (
              <label key={item.key} className="inline-flex items-center gap-2 text-sm text-brand-navy">
                <input
                  type="checkbox"
                  checked={Boolean(restaurant[item.key as keyof RestaurantRecord])}
                  onChange={(e) =>
                    setRestaurant({ ...restaurant, [item.key]: e.target.checked })
                  }
                  className="h-4 w-4 rounded border-brand-border text-brand-blue"
                />
                {item.label}
              </label>
            ))}
          </div>

          <div>
            <Button type="submit" disabled={saving}>
              {saving ? "Saving Settings..." : "Save Restaurant Settings"}
            </Button>
          </div>
        </form>
      ) : (
        <div className="space-y-6">
          {branches.length > 0 ? (
            <div className="flex flex-wrap items-center gap-3">
              <label htmlFor="branch-select" className="text-sm font-medium text-brand-navy">
                Active Branch:
              </label>
              <select
                id="branch-select"
                value={selectedBranchId}
                onChange={(e) => setSelectedBranchId(e.target.value)}
                className="h-10 rounded-md border border-brand-border bg-white px-3 text-sm text-brand-navy"
              >
                {branches.map((branch) => (
                  <option key={branch.id} value={branch.id}>
                    {branch.name} ({branch.code})
                  </option>
                ))}
              </select>
            </div>
          ) : null}

          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
            <SquareActionCard
              icon={Plus}
              title="Add Branch"
              subtitle="Create a new location"
              dashed
              onClick={() => setBranchModal("add_branch")}
            />
            {branches.length > 0 ? (
              <>
                <SquareActionCard
                  icon={Layers}
                  title="Floors"
                  subtitle={`${floors.length} configured`}
                  onClick={() => setBranchModal("floors")}
                />
                <SquareActionCard
                  icon={Clock}
                  title="Business Hours"
                  subtitle="Weekly schedule"
                  onClick={() => setBranchModal("hours")}
                />
                <SquareActionCard
                  icon={CalendarDays}
                  title="Holidays"
                  subtitle={`${holidays.length} scheduled`}
                  onClick={() => setBranchModal("holidays")}
                />
              </>
            ) : null}
            {branches.map((branch) => (
              <SquareActionCard
                key={branch.id}
                icon={Building2}
                title={branch.name}
                subtitle={`${branch.code}${branch.city ? ` • ${branch.city}` : ""}`}
                badge={branch.id === selectedBranchId ? "Active" : `${branch.seating_capacity} seats`}
                badgeClassName={
                  branch.id === selectedBranchId
                    ? "border-brand-blue bg-brand-blue text-white"
                    : undefined
                }
                onClick={() => setSelectedBranchId(branch.id)}
              />
            ))}
          </div>

          <CardModal
            open={branchModal === "add_branch"}
            title="Create Branch"
            subtitle="Add a new restaurant location or outlet."
            onClose={() => setBranchModal(null)}
          >
            <form
              onSubmit={async (e) => {
                await handleCreateBranch(e);
                setBranchModal(null);
              }}
              className="space-y-3"
            >
              <input
                required
                placeholder="Branch name"
                value={branchName}
                onChange={(e) => setBranchName(e.target.value)}
                className="h-10 w-full rounded-md border border-brand-border px-3 text-sm"
              />
              <div className="grid grid-cols-2 gap-3">
                <input
                  required
                  placeholder="Code (e.g. MAIN)"
                  value={branchCode}
                  onChange={(e) => setBranchCode(e.target.value.toUpperCase())}
                  className="h-10 rounded-md border border-brand-border px-3 text-sm"
                />
                <input
                  type="number"
                  min={0}
                  placeholder="Seats"
                  value={branchCapacity}
                  onChange={(e) => setBranchCapacity(e.target.value)}
                  className="h-10 rounded-md border border-brand-border px-3 text-sm"
                />
              </div>
              <input
                placeholder="City"
                value={branchCity}
                onChange={(e) => setBranchCity(e.target.value)}
                className="h-10 w-full rounded-md border border-brand-border px-3 text-sm"
              />
              <div className="flex justify-end gap-2 pt-2">
                <Button type="button" variant="outline" onClick={() => setBranchModal(null)}>
                  Cancel
                </Button>
                <Button type="submit">Add Branch</Button>
              </div>
            </form>
          </CardModal>

          <CardModal
            open={branchModal === "floors"}
            title="Floors"
            subtitle="Manage seating zones and capacities."
            onClose={() => setBranchModal(null)}
          >
            <form onSubmit={(e) => void handleCreateFloor(e)} className="grid gap-3 sm:grid-cols-2">
              <input
                required
                placeholder="Floor name"
                value={floorName}
                onChange={(e) => setFloorName(e.target.value)}
                className="h-10 rounded-md border border-brand-border px-3 text-sm"
              />
              <input
                type="number"
                placeholder="Level"
                value={floorNumber}
                onChange={(e) => setFloorNumber(e.target.value)}
                className="h-10 rounded-md border border-brand-border px-3 text-sm"
              />
              <input
                type="number"
                min={0}
                placeholder="Capacity"
                value={floorCapacity}
                onChange={(e) => setFloorCapacity(e.target.value)}
                className="h-10 rounded-md border border-brand-border px-3 text-sm"
              />
              <Button type="submit" size="sm" className="h-10">
                Add Floor
              </Button>
            </form>
            <div className="mt-4 space-y-2">
              {floors.length === 0 ? (
                <p className="text-sm text-brand-muted">No floors configured yet.</p>
              ) : (
                floors.map((floor) => (
                  <div
                    key={floor.id}
                    className="flex items-center justify-between rounded-md border border-brand-border bg-brand-surface px-4 py-2.5 text-sm"
                  >
                    <span className="font-medium text-brand-navy">
                      {floor.name} (Level {floor.floor_number})
                    </span>
                    <span className="text-brand-muted">{floor.seating_capacity} seats</span>
                  </div>
                ))
              )}
            </div>
          </CardModal>

          <CardModal
            open={branchModal === "hours"}
            title="Business Hours"
            subtitle="Set opening and closing times for each day."
            onClose={() => setBranchModal(null)}
          >
            <div className="space-y-2.5">
              {hoursState.map((entry, idx) => (
                <div
                  key={entry.day_of_week}
                  className="flex flex-wrap items-center gap-3 rounded-md border border-brand-border bg-brand-surface px-3 py-2 text-sm"
                >
                  <span className="w-24 font-medium text-brand-navy">{DAY_LABELS[idx]}</span>
                  <label className="inline-flex items-center gap-1.5 text-xs text-brand-muted">
                    <input
                      type="checkbox"
                      checked={entry.is_closed}
                      onChange={(e) =>
                        setHoursState((prev) =>
                          prev.map((row, i) =>
                            i === idx ? { ...row, is_closed: e.target.checked } : row,
                          ),
                        )
                      }
                    />
                    Closed
                  </label>
                  {!entry.is_closed ? (
                    <>
                      <input
                        type="time"
                        value={entry.open_time}
                        onChange={(e) =>
                          setHoursState((prev) =>
                            prev.map((row, i) =>
                              i === idx ? { ...row, open_time: e.target.value } : row,
                            ),
                          )
                        }
                        className="h-9 rounded-md border border-brand-border bg-white px-2 text-xs"
                      />
                      <span className="text-xs text-brand-muted">to</span>
                      <input
                        type="time"
                        value={entry.close_time}
                        onChange={(e) =>
                          setHoursState((prev) =>
                            prev.map((row, i) =>
                              i === idx ? { ...row, close_time: e.target.value } : row,
                            ),
                          )
                        }
                        className="h-9 rounded-md border border-brand-border bg-white px-2 text-xs"
                      />
                    </>
                  ) : null}
                </div>
              ))}
              <div className="flex justify-end pt-2">
                <Button size="sm" onClick={() => void handleSaveHours()}>
                  Save Hours
                </Button>
              </div>
            </div>
          </CardModal>

          <CardModal
            open={branchModal === "holidays"}
            title="Holidays"
            subtitle="Schedule closed dates for this branch."
            onClose={() => setBranchModal(null)}
          >
            <form onSubmit={(e) => void handleAddHoliday(e)} className="flex flex-wrap gap-3">
              <input
                type="date"
                required
                value={holidayDate}
                onChange={(e) => setHolidayDate(e.target.value)}
                className="h-10 rounded-md border border-brand-border px-3 text-sm"
              />
              <input
                required
                placeholder="Holiday name"
                value={holidayName}
                onChange={(e) => setHolidayName(e.target.value)}
                className="h-10 flex-1 rounded-md border border-brand-border px-3 text-sm"
              />
              <Button type="submit" size="sm" className="h-10">
                Add Holiday
              </Button>
            </form>
            <div className="mt-4 space-y-2">
              {holidays.length === 0 ? (
                <p className="text-sm text-brand-muted">No holidays scheduled.</p>
              ) : (
                holidays.map((holiday) => (
                  <div
                    key={holiday.id}
                    className="flex items-center justify-between rounded-md border border-brand-border bg-brand-surface px-4 py-2.5 text-sm"
                  >
                    <span className="text-brand-navy">
                      <span className="font-medium">{holiday.name}</span> —{" "}
                      {holiday.holiday_date}
                    </span>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => void handleDeleteHoliday(holiday.id)}
                    >
                      Remove
                    </Button>
                  </div>
                ))
              )}
            </div>
          </CardModal>
        </div>
      )}
    </div>
  );
}
