"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  CheckCircle2,
  Copy,
  Download,
  Plus,
  QrCode,
  RefreshCw,
  ShieldAlert,
  X,
} from "lucide-react";
import { TABLE_STATES, type TableState } from "@dineos/shared";
import { Button } from "@/components/ui/button";
import {
  apiRequest,
  type BranchRecord,
  type FloorRecord,
  type TableRecord,
  type UserProfile,
} from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { publicEnv } from "@/lib/env";

const STATUS_BADGE_COLORS: Record<TableState, string> = {
  AVAILABLE: "text-brand-success bg-green-50 border-green-200",
  OCCUPIED: "text-brand-blue bg-orange-50 border-orange-200",
  RESERVED: "text-brand-warning bg-amber-50 border-amber-200",
  BILL_REQUESTED: "text-brand-warning bg-amber-50 border-amber-200",
  PAYMENT_PENDING: "text-brand-blue bg-orange-50 border-orange-200",
  CLEANING: "text-brand-muted bg-stone-50 border-stone-200",
};

export function TablesAndQrPanel({ allowManage }: { allowManage: boolean }) {
  const { accessToken, user } = useAuth();
  const restaurantId = user?.restaurant_id ?? null;

  const [branches, setBranches] = useState<BranchRecord[]>([]);
  const [branchId, setBranchId] = useState("");
  const [floors, setFloors] = useState<FloorRecord[]>([]);
  const [tables, setTables] = useState<TableRecord[]>([]);
  const [waiters, setWaiters] = useState<UserProfile[]>([]);
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [showAddModal, setShowAddModal] = useState(false);
  const [selectedTable, setSelectedTable] = useState<TableRecord | null>(null);

  const [tableNumber, setTableNumber] = useState("");
  const [label, setLabel] = useState("");
  const [capacity, setCapacity] = useState("4");
  const [floorId, setFloorId] = useState("");

  const loadBranches = useCallback(async () => {
    if (!accessToken || !restaurantId) return;
    setLoading(true);
    try {
      const branchRows = await apiRequest<BranchRecord[]>(
        `/restaurants/${restaurantId}/branches`,
        { accessToken },
      );
      setBranches(branchRows);
      setBranchId((prev) => prev || branchRows[0]?.id || "");
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to load branches.",
      });
    } finally {
      setLoading(false);
    }
  }, [accessToken, restaurantId]);

  const loadBranchTables = useCallback(async () => {
    if (!accessToken || !restaurantId || !branchId) return;
    try {
      const [tableRows, floorRows] = await Promise.all([
        apiRequest<TableRecord[]>(
          `/restaurants/${restaurantId}/branches/${branchId}/tables`,
          { accessToken },
        ),
        apiRequest<FloorRecord[]>(
          `/restaurants/${restaurantId}/branches/${branchId}/floors`,
          { accessToken },
        ),
      ]);
      setTables(tableRows);
      setFloors(floorRows);
      if (allowManage) {
        const staffRows = await apiRequest<UserProfile[]>("/users", { accessToken }).catch(() => []);
        setWaiters(staffRows.filter((u) => u.role === "WAITER" && u.is_active));
      }
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to load tables.",
      });
    }
  }, [accessToken, restaurantId, branchId, allowManage]);

  useEffect(() => {
    void loadBranches();
  }, [loadBranches]);

  useEffect(() => {
    void loadBranchTables();
    if (!accessToken || !restaurantId || !branchId) return;
    const timer = setInterval(() => {
      void loadBranchTables();
    }, 10000);
    return () => clearInterval(timer);
  }, [loadBranchTables, accessToken, restaurantId, branchId]);

  // Real-time WebSocket sync so table occupancy updates instantly (AVAILABLE -> OCCUPIED)
  useEffect(() => {
    if (!accessToken || !restaurantId || !branchId) return;
    let active = true;
    const wsBase = publicEnv.NEXT_PUBLIC_API_URL.replace(/^http/, "ws");
    const socket = new WebSocket(
      `${wsBase}/ws/restaurants/${restaurantId}/branches/${branchId}?token=${encodeURIComponent(accessToken)}`,
    );
    socket.onmessage = () => {
      if (active) void loadBranchTables();
    };
    return () => {
      active = false;
      socket.close();
    };
  }, [accessToken, restaurantId, branchId, loadBranchTables]);

  const handleCreateTable = async (event: FormEvent) => {
    event.preventDefault();
    if (!accessToken || !restaurantId || !branchId) return;
    setNotice(null);
    try {
      await apiRequest(`/restaurants/${restaurantId}/branches/${branchId}/tables`, {
        method: "POST",
        accessToken,
        body: JSON.stringify({
          table_number: tableNumber,
          label: label || null,
          capacity: Number(capacity) || 4,
          floor_id: floorId || null,
        }),
      });
      setTableNumber("");
      setLabel("");
      setNotice({ type: "success", text: "Table created with unique secure QR token." });
      await loadBranchTables();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to create table.",
      });
    }
  };

  const handleStatusChange = async (tableId: string, nextStatus: TableState) => {
    if (!accessToken || !restaurantId || !branchId) return;
    setNotice(null);
    try {
      await apiRequest(
        `/restaurants/${restaurantId}/branches/${branchId}/tables/${tableId}/status`,
        {
          method: "POST",
          accessToken,
          body: JSON.stringify({ status: nextStatus }),
        },
      );
      setNotice({ type: "success", text: `Table status updated to ${nextStatus}.` });
      await loadBranchTables();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to update table status.",
      });
    }
  };

  const handleAssignWaiter = async (tableId: string, waiterId: string | null) => {
    if (!accessToken || !restaurantId || !branchId) return;
    setNotice(null);
    try {
      await apiRequest(
        `/restaurants/${restaurantId}/branches/${branchId}/tables/${tableId}/assign-waiter`,
        {
          method: "POST",
          accessToken,
          body: JSON.stringify({ waiter_id: waiterId }),
        },
      );
      setSelectedTable((prev) =>
        prev && prev.id === tableId ? { ...prev, assigned_waiter_id: waiterId } : prev,
      );
      setNotice({
        type: "success",
        text: waiterId ? "Waiter assigned to table." : "Waiter unassigned from table.",
      });
      await loadBranchTables();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to assign waiter.",
      });
    }
  };

  const handleRotateQr = async (tableId: string) => {
    if (!accessToken || !restaurantId || !branchId) return;
    setNotice(null);
    try {
      await apiRequest(
        `/restaurants/${restaurantId}/branches/${branchId}/tables/${tableId}/rotate-qr`,
        { method: "POST", accessToken },
      );
      setNotice({
        type: "success",
        text: "QR token rotated. Previous printed QR codes are now invalid.",
      });
      await loadBranchTables();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to rotate QR token.",
      });
    }
  };

  const handleDownloadPdf = async (table: TableRecord) => {
    if (!accessToken || !restaurantId || !branchId) return;
    setNotice(null);
    try {
      const url = `${publicEnv.NEXT_PUBLIC_API_URL}/restaurants/${restaurantId}/branches/${branchId}/tables/${table.id}/qr-pdf`;
      const res = await fetch(url, {
        headers: { Authorization: `Bearer ${accessToken}` },
        credentials: "include",
      });
      if (!res.ok) throw new Error("Failed to generate QR PDF.");
      const blob = await res.blob();
      const objectUrl = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = objectUrl;
      a.download = `dineos-table-${table.table_number.toLowerCase()}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(objectUrl);
      setNotice({ type: "success", text: `Downloaded PDF QR card for Table ${table.table_number}.` });
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Could not download QR PDF.",
      });
    }
  };

  const handleDownloadBulkQrPdf = async () => {
    if (!accessToken || !restaurantId || !branchId) return;
    setNotice(null);
    try {
      const url = `${publicEnv.NEXT_PUBLIC_API_URL}/restaurants/${restaurantId}/branches/${branchId}/tables/qr-sheet.pdf`;
      const res = await fetch(url, {
        headers: { Authorization: `Bearer ${accessToken}` },
        credentials: "include",
      });
      if (!res.ok) throw new Error("Failed to generate bulk QR PDF sheet.");
      const blob = await res.blob();
      const obj = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = obj;
      a.download = "dineos-all-tables-qr.pdf";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(obj);
      setNotice({ type: "success", text: "Downloaded printable PDF sheet for all tables." });
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Could not download bulk QR PDF.",
      });
    }
  };

  const handleCopyQrLink = async (qrToken: string) => {
    const url = `${window.location.origin}/qr/${qrToken}`;
    try {
      await navigator.clipboard.writeText(url);
      setNotice({ type: "success", text: "Customer QR link copied to clipboard." });
    } catch {
      setNotice({ type: "error", text: "Unable to copy QR link." });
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

      {branches.length > 0 ? (
        <div className="flex flex-wrap items-center gap-3">
          <label htmlFor="qr-branch-select" className="text-sm font-medium text-brand-navy">
            Branch:
          </label>
          <select
            id="qr-branch-select"
            value={branchId}
            onChange={(e) => setBranchId(e.target.value)}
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

      <section className="rounded-lg border border-brand-border bg-white p-5 sm:p-6">
        <div className="flex items-center justify-between gap-2 border-b border-brand-border pb-4">
          <div className="flex items-center gap-2">
            <QrCode className="h-4 w-4 text-brand-blue" aria-hidden="true" />
            <h2 className="text-base font-semibold text-brand-navy">Tables &amp; QR Cards</h2>
          </div>
          <span className="text-xs text-brand-muted">{tables.length} tables</span>
        </div>

        {loading ? (
          <p className="mt-4 text-sm text-brand-muted">Loading tables...</p>
        ) : (
          <div className="mt-5 grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
            {allowManage && branchId ? (
              <>
                <button
                  type="button"
                  onClick={() => setShowAddModal(true)}
                  className="group flex aspect-square flex-col items-center justify-center border border-dashed border-brand-blue/50 bg-brand-surface p-4 text-center transition-colors hover:border-brand-blue hover:bg-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-blue"
                >
                  <span className="inline-flex h-10 w-10 items-center justify-center border border-brand-border bg-white text-brand-blue transition-colors group-hover:bg-brand-blue group-hover:text-white">
                    <Plus className="h-5 w-5" aria-hidden="true" />
                  </span>
                  <span className="mt-2.5 text-sm font-semibold text-brand-navy">Add Table</span>
                  <span className="mt-0.5 text-[11px] text-brand-muted">&amp; Generate QR</span>
                </button>
                {tables.length > 0 ? (
                  <button
                    type="button"
                    onClick={() => void handleDownloadBulkQrPdf()}
                    className="group flex aspect-square flex-col items-center justify-center border border-brand-border bg-white p-4 text-center transition-colors hover:border-brand-blue hover:bg-brand-surface focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-blue"
                  >
                    <span className="inline-flex h-10 w-10 items-center justify-center border border-brand-border bg-brand-surface text-brand-blue group-hover:bg-white">
                      <Download className="h-5 w-5" aria-hidden="true" />
                    </span>
                    <span className="mt-2.5 text-sm font-semibold text-brand-navy">
                      All QR Sheet
                    </span>
                    <span className="mt-0.5 text-[11px] text-brand-muted">Download A4 PDF</span>
                  </button>
                ) : null}
              </>
            ) : null}

            {tables.map((table) => (
              <button
                key={table.id}
                type="button"
                onClick={() => setSelectedTable(table)}
                className="group flex aspect-square flex-col items-center justify-center rounded-md border border-brand-border bg-white p-3 text-center transition-colors hover:border-brand-blue hover:bg-brand-surface focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-blue"
              >
                <span className="text-lg font-semibold text-brand-navy">
                  T{table.table_number}
                </span>
                <span className="mt-0.5 text-[11px] text-brand-muted">
                  Seats {table.capacity}
                  {table.label ? ` • ${table.label}` : ""}
                </span>
                <span
                  className={`mt-2.5 rounded-md border px-2 py-0.5 text-[10px] font-semibold ${STATUS_BADGE_COLORS[table.status]}`}
                >
                  {table.status.replace("_", " ")}
                </span>
              </button>
            ))}
          </div>
        )}
      </section>

      {/* Add Table Modal */}
      {showAddModal ? (
        <div
          className="fixed inset-0 z-50 flex items-end justify-center bg-black/40 p-0 sm:items-center sm:p-4"
          role="dialog"
          aria-modal="true"
          aria-label="Add Dining Table & QR"
        >
          <div className="w-full max-w-md rounded-lg border border-brand-border bg-white p-6 shadow-sm">
            <div className="flex items-center justify-between border-b border-brand-border pb-3">
              <h3 className="flex items-center gap-2 text-base font-semibold text-brand-navy">
                <QrCode className="h-4 w-4 text-brand-blue" aria-hidden="true" />
                Add Dining Table &amp; QR
              </h3>
              <button
                type="button"
                onClick={() => setShowAddModal(false)}
                className="rounded-md p-1 text-brand-muted hover:bg-brand-surface hover:text-brand-navy"
                aria-label="Close modal"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <form
              onSubmit={async (e) => {
                await handleCreateTable(e);
                setShowAddModal(false);
              }}
              className="mt-4 space-y-3"
            >
              <div>
                <label htmlFor="new-table-num" className="block text-xs font-medium text-brand-navy">
                  Table # *
                </label>
                <input
                  id="new-table-num"
                  required
                  placeholder="e.g. T1"
                  value={tableNumber}
                  onChange={(e) => setTableNumber(e.target.value)}
                  className="mt-1 h-10 w-full rounded-md border border-brand-border px-3 text-sm"
                />
              </div>
              <div>
                <label htmlFor="new-table-label" className="block text-xs font-medium text-brand-navy">
                  Label (optional)
                </label>
                <input
                  id="new-table-label"
                  placeholder="e.g. Window"
                  value={label}
                  onChange={(e) => setLabel(e.target.value)}
                  className="mt-1 h-10 w-full rounded-md border border-brand-border px-3 text-sm"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label htmlFor="new-table-cap" className="block text-xs font-medium text-brand-navy">
                    Seats
                  </label>
                  <input
                    id="new-table-cap"
                    type="number"
                    min={1}
                    max={50}
                    value={capacity}
                    onChange={(e) => setCapacity(e.target.value)}
                    className="mt-1 h-10 w-full rounded-md border border-brand-border px-3 text-sm"
                  />
                </div>
                <div>
                  <label htmlFor="new-table-floor" className="block text-xs font-medium text-brand-navy">
                    Floor
                  </label>
                  <select
                    id="new-table-floor"
                    value={floorId}
                    onChange={(e) => setFloorId(e.target.value)}
                    className="mt-1 h-10 w-full rounded-md border border-brand-border bg-white px-2 text-sm text-brand-navy"
                  >
                    <option value="">No floor</option>
                    {floors.map((floor) => (
                      <option key={floor.id} value={floor.id}>
                        {floor.name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <Button type="button" variant="outline" onClick={() => setShowAddModal(false)}>
                  Cancel
                </Button>
                <Button type="submit">Create Table &amp; Generate QR</Button>
              </div>
            </form>
          </div>
        </div>
      ) : null}

      {/* Selected Table Detail Modal */}
      {selectedTable ? (
        <div
          className="fixed inset-0 z-50 flex items-end justify-center bg-black/40 p-0 sm:items-center sm:p-4"
          role="dialog"
          aria-modal="true"
          aria-label={`Table ${selectedTable.table_number} details`}
        >
          <div className="w-full max-w-md rounded-lg border border-brand-border bg-white p-6 shadow-sm">
            <div className="flex items-start justify-between border-b border-brand-border pb-3">
              <div>
                <h3 className="text-base font-semibold text-brand-navy">
                  Table {selectedTable.table_number}
                </h3>
                <p className="text-xs text-brand-muted">
                  {selectedTable.label ? `${selectedTable.label} • ` : ""}
                  Seats {selectedTable.capacity}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setSelectedTable(null)}
                className="rounded-md p-1 text-brand-muted hover:bg-brand-surface hover:text-brand-navy"
                aria-label="Close modal"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="mt-4">
              <label
                htmlFor="modal-table-status"
                className="block text-xs font-medium uppercase text-brand-muted"
              >
                Status
              </label>
              <select
                id="modal-table-status"
                value={selectedTable.status}
                onChange={async (e) => {
                  const nextStatus = e.target.value as TableState;
                  await handleStatusChange(selectedTable.id, nextStatus);
                  setSelectedTable((prev) => (prev ? { ...prev, status: nextStatus } : null));
                }}
                className="mt-1 h-10 w-full rounded-md border border-brand-border bg-white px-3 text-sm text-brand-navy"
              >
                {TABLE_STATES.map((st) => (
                  <option key={st} value={st}>
                    {st.replace("_", " ")}
                  </option>
                ))}
              </select>
            </div>

            {allowManage ? (
              <div className="mt-4">
                <label
                  htmlFor="modal-table-waiter"
                  className="block text-xs font-medium uppercase text-brand-muted"
                >
                  Assigned Waiter
                </label>
                <select
                  id="modal-table-waiter"
                  value={selectedTable.assigned_waiter_id ?? ""}
                  onChange={(e) =>
                    void handleAssignWaiter(selectedTable.id, e.target.value || null)
                  }
                  className="mt-1 h-10 w-full rounded-md border border-brand-border bg-white px-3 text-sm text-brand-navy"
                >
                  <option value="">Unassigned</option>
                  {waiters.map((w) => (
                    <option key={w.id} value={w.id}>
                      {w.full_name} ({w.email})
                    </option>
                  ))}
                </select>
              </div>
            ) : null}

            <div className="mt-5 flex flex-wrap gap-2 border-t border-brand-border pt-4">
              <Button
                variant="outline"
                size="sm"
                onClick={() => void handleCopyQrLink(selectedTable.qr_token)}
              >
                <Copy className="h-3.5 w-3.5" />
                Copy QR Link
              </Button>
              <Button
                variant="outline"
                size="sm"
                onClick={() => void handleDownloadPdf(selectedTable)}
              >
                <Download className="h-3.5 w-3.5" />
                Download PDF
              </Button>
              {allowManage ? (
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => void handleRotateQr(selectedTable.id)}
                >
                  <RefreshCw className="h-3.5 w-3.5" />
                  Rotate QR
                </Button>
              ) : null}
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
