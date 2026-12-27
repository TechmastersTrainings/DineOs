"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  AlertTriangle,
  Calendar,
  ClipboardList,
  Clock,
  LogIn,
  LogOut,
  Plus,
  Truck,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { CardModal, SquareActionCard } from "@/components/ui/square-card";
import { apiRequest } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";

interface SupplierRow {
  id: string;
  name: string;
  contact_person: string | null;
  phone: string | null;
}

interface PurchaseOrderRow {
  id: string;
  po_number: string;
  status: string;
  payment_status: string;
  total_amount: string;
}

interface ReorderSuggestion {
  ingredient_id: string;
  ingredient_name: string;
  unit: string;
  current_stock: string;
  min_stock_level: string;
  suggested_quantity: string;
}

interface AttendanceRow {
  id: string;
  user_id: string;
  work_date: string;
  check_in_at: string;
  check_out_at: string | null;
  hours_worked: string | null;
}

interface LeaveRow {
  id: string;
  user_id: string;
  start_date: string;
  end_date: string;
  reason: string;
  status: string;
}

export function SuppliersEmployeesPanel({ branchId }: { branchId: string }) {
  const { accessToken, user } = useAuth();
  const restaurantId = user?.restaurant_id ?? null;

  const [suppliers, setSuppliers] = useState<SupplierRow[]>([]);
  const [pos, setPos] = useState<PurchaseOrderRow[]>([]);
  const [suggestions, setSuggestions] = useState<ReorderSuggestion[]>([]);
  const [attendance, setAttendance] = useState<AttendanceRow[]>([]);
  const [leaves, setLeaves] = useState<LeaveRow[]>([]);
  const [notice, setNotice] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [modal, setModal] = useState<
    null | "add_supplier" | "suppliers" | "suggestions" | "pos" | "attendance" | "leaves"
  >(null);

  const [supplierName, setSupplierName] = useState("");
  const [supplierPhone, setSupplierPhone] = useState("");

  const loadAll = useCallback(async () => {
    if (!accessToken || !restaurantId || !branchId) return;
    try {
      const [sup, orders, sug, att, lv] = await Promise.all([
        apiRequest<SupplierRow[]>(`/restaurants/${restaurantId}/suppliers`, { accessToken }),
        apiRequest<PurchaseOrderRow[]>(
          `/restaurants/${restaurantId}/branches/${branchId}/purchases`,
          { accessToken },
        ),
        apiRequest<ReorderSuggestion[]>(
          `/restaurants/${restaurantId}/branches/${branchId}/purchases/suggestions`,
          { accessToken },
        ),
        apiRequest<AttendanceRow[]>(
          `/restaurants/${restaurantId}/branches/${branchId}/employees/attendance`,
          { accessToken },
        ),
        apiRequest<LeaveRow[]>(
          `/restaurants/${restaurantId}/branches/${branchId}/employees/leaves`,
          { accessToken },
        ),
      ]);
      setSuppliers(sup);
      setPos(orders);
      setSuggestions(sug);
      setAttendance(att);
      setLeaves(lv);
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to load suppliers & team data.",
      });
    }
  }, [accessToken, restaurantId, branchId]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleAddSupplier = async (e: FormEvent) => {
    e.preventDefault();
    if (!accessToken || !restaurantId) return;
    setNotice(null);
    try {
      await apiRequest(`/restaurants/${restaurantId}/suppliers`, {
        method: "POST",
        accessToken,
        body: JSON.stringify({
          name: supplierName.trim(),
          phone: supplierPhone.trim() || undefined,
        }),
      });
      setSupplierName("");
      setSupplierPhone("");
      setModal(null);
      setNotice({ type: "success", text: "Supplier added." });
      await loadAll();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Could not add supplier.",
      });
    }
  };

  const handleCheckIn = async () => {
    if (!accessToken || !restaurantId || !branchId) return;
    setNotice(null);
    try {
      await apiRequest(`/restaurants/${restaurantId}/branches/${branchId}/employees/check-in`, {
        method: "POST",
        accessToken,
      });
      setNotice({ type: "success", text: "Checked in successfully." });
      await loadAll();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Check-in failed.",
      });
    }
  };

  const handleCheckOut = async () => {
    if (!accessToken || !restaurantId || !branchId) return;
    setNotice(null);
    try {
      await apiRequest(`/restaurants/${restaurantId}/branches/${branchId}/employees/check-out`, {
        method: "POST",
        accessToken,
      });
      setNotice({ type: "success", text: "Checked out successfully." });
      await loadAll();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Check-out failed.",
      });
    }
  };

  if (!branchId) {
    return (
      <div className="rounded-md border border-brand-border bg-brand-surface p-5 text-sm text-brand-muted">
        Select a branch first to manage suppliers, purchases, and attendance.
      </div>
    );
  }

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
          icon={Plus}
          title="Add Supplier"
          subtitle="Create vendor"
          dashed
          onClick={() => setModal("add_supplier")}
        />
        <SquareActionCard
          icon={Truck}
          title="Suppliers"
          subtitle={`${suppliers.length} active`}
          onClick={() => setModal("suppliers")}
        />
        <SquareActionCard
          icon={AlertTriangle}
          title="Reorder Alerts"
          subtitle={`${suggestions.length} low stock`}
          onClick={() => setModal("suggestions")}
        />
        <SquareActionCard
          icon={ClipboardList}
          title="Purchase Orders"
          subtitle={`${pos.length} orders`}
          onClick={() => setModal("pos")}
        />
        <SquareActionCard
          icon={LogIn}
          title="Check In"
          subtitle="Start shift"
          onClick={() => void handleCheckIn()}
        />
        <SquareActionCard
          icon={LogOut}
          title="Check Out"
          subtitle="End shift"
          onClick={() => void handleCheckOut()}
        />
        <SquareActionCard
          icon={Clock}
          title="Attendance"
          subtitle={`${attendance.length} logs`}
          onClick={() => setModal("attendance")}
        />
        <SquareActionCard
          icon={Calendar}
          title="Leave Requests"
          subtitle={`${leaves.length} requests`}
          onClick={() => setModal("leaves")}
        />
      </div>

      <CardModal
        open={modal === "add_supplier"}
        title="Add Supplier"
        onClose={() => setModal(null)}
      >
        <form onSubmit={handleAddSupplier} className="space-y-3">
          <input
            required
            placeholder="Supplier Name"
            value={supplierName}
            onChange={(e) => setSupplierName(e.target.value)}
            className="h-10 w-full rounded-md border border-brand-border bg-white px-3 text-sm"
          />
          <input
            placeholder="Phone (optional)"
            value={supplierPhone}
            onChange={(e) => setSupplierPhone(e.target.value)}
            className="h-10 w-full rounded-md border border-brand-border bg-white px-3 text-sm"
          />
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setModal(null)}>
              Cancel
            </Button>
            <Button type="submit">Save Supplier</Button>
          </div>
        </form>
      </CardModal>

      <CardModal
        open={modal === "suppliers"}
        title={`Suppliers (${suppliers.length})`}
        onClose={() => setModal(null)}
      >
        {suppliers.length === 0 ? (
          <p className="text-sm text-brand-muted">No suppliers added yet.</p>
        ) : (
          <ul className="divide-y divide-brand-border text-sm">
            {suppliers.map((s) => (
              <li key={s.id} className="flex justify-between py-2">
                <span className="font-medium text-brand-navy">{s.name}</span>
                <span className="text-xs text-brand-muted">{s.phone ?? "-"}</span>
              </li>
            ))}
          </ul>
        )}
      </CardModal>

      <CardModal
        open={modal === "suggestions"}
        title="Low-Stock Reorder Suggestions"
        onClose={() => setModal(null)}
      >
        {suggestions.length === 0 ? (
          <p className="text-sm text-brand-muted">All ingredients above minimum stock.</p>
        ) : (
          <ul className="divide-y divide-brand-border text-sm">
            {suggestions.map((s) => (
              <li key={s.ingredient_id} className="flex justify-between py-2">
                <span className="text-brand-navy">{s.ingredient_name}</span>
                <span className="text-xs font-medium text-amber-800">
                  Order {s.suggested_quantity} {s.unit}
                </span>
              </li>
            ))}
          </ul>
        )}
      </CardModal>

      <CardModal
        open={modal === "pos"}
        title={`Purchase Orders (${pos.length})`}
        onClose={() => setModal(null)}
      >
        {pos.length === 0 ? (
          <p className="text-sm text-brand-muted">No purchase orders created yet.</p>
        ) : (
          <ul className="divide-y divide-brand-border text-sm">
            {pos.map((po) => (
              <li key={po.id} className="flex justify-between py-2">
                <span className="font-medium text-brand-navy">{po.po_number}</span>
                <span className="text-xs text-brand-muted">
                  {po.status} • ₹{po.total_amount}
                </span>
              </li>
            ))}
          </ul>
        )}
      </CardModal>

      <CardModal
        open={modal === "attendance"}
        title={`Recent Attendance (${attendance.length})`}
        onClose={() => setModal(null)}
      >
        {attendance.length === 0 ? (
          <p className="text-sm text-brand-muted">No attendance records yet.</p>
        ) : (
          <ul className="divide-y divide-brand-border text-sm">
            {attendance.map((a) => (
              <li key={a.id} className="flex justify-between py-2">
                <span className="text-brand-navy">{a.work_date}</span>
                <span className="text-xs text-brand-muted">
                  {a.hours_worked ? `${a.hours_worked} hrs` : "Active shift"}
                </span>
              </li>
            ))}
          </ul>
        )}
      </CardModal>

      <CardModal
        open={modal === "leaves"}
        title={`Leave Requests (${leaves.length})`}
        onClose={() => setModal(null)}
      >
        {leaves.length === 0 ? (
          <p className="text-sm text-brand-muted">No leave requests submitted.</p>
        ) : (
          <ul className="divide-y divide-brand-border text-sm">
            {leaves.map((l) => (
              <li key={l.id} className="flex justify-between py-2">
                <span className="text-brand-navy">
                  {l.start_date} – {l.end_date}
                </span>
                <span className="text-xs font-medium text-brand-muted">{l.status}</span>
              </li>
            ))}
          </ul>
        )}
      </CardModal>
    </div>
  );
}
