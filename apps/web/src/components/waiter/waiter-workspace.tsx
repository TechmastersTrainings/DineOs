"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  Banknote,
  Bell,
  CheckCircle2,
  ClipboardList,
  MessageCircle,
  Printer,
  QrCode,
  Receipt,
  ShieldAlert,
  UserCheck,
  UtensilsCrossed,
} from "lucide-react";
import { SecurityPanels } from "@/components/auth/security-panels";
import { OrdersBoardPanel } from "@/components/orders/orders-board-panel";
import { Button } from "@/components/ui/button";
import { CardModal, SquareActionCard } from "@/components/ui/square-card";
import {
  apiRequest,
  type BranchRecord,
  type TableRecord,
  type WaiterSummaryRecord,
} from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { playWaiterReadyChime } from "@/lib/chime";
import { publicEnv } from "@/lib/env";

type WaiterTab = "orders" | "tables" | "account";

interface OpenTableRecord {
  id: string;
  table_number: string;
  capacity: number;
  status: string;
  customer_name: string | null;
}

interface TableBillInfo {
  table_id: string;
  table_number: string;
  restaurant_name: string;
  upi_id: string | null;
  customer_name: string | null;
  customer_phone: string | null;
  unpaid_orders_count: number;
  subtotal_amount: string;
  tax_amount: string;
  total_amount: string;
  upi_uri: string | null;
  items: Array<{ name: string; qty: number; line_total: string }>;
}

interface CollectPaymentResult {
  table_id: string;
  table_number: string;
  payment_method: string;
  amount_collected: string;
  orders_settled: number;
  customer_name: string | null;
  customer_phone: string | null;
  receipt_text: string;
  whatsapp_url: string | null;
}

export function WaiterWorkspace() {
  const { accessToken, user } = useAuth();
  const restaurantId = user?.restaurant_id ?? null;

  const [tab, setTab] = useState<WaiterTab>("orders");
  const [branches, setBranches] = useState<BranchRecord[]>([]);
  const [branchId, setBranchId] = useState("");
  const [summary, setSummary] = useState<WaiterSummaryRecord | null>(null);
  const [myTables, setMyTables] = useState<TableRecord[]>([]);
  const [openTables, setOpenTables] = useState<OpenTableRecord[]>([]);
  const [claimingId, setClaimingId] = useState<string | null>(null);
  const prevWaitingCountRef = useRef<number>(0);
  const [notice, setNotice] = useState<{ type: "success" | "error"; text: string } | null>(null);

  // Payment & Free Table modal state
  const [activeTable, setActiveTable] = useState<{ id: string; table_number: string } | null>(null);
  const [billInfo, setBillInfo] = useState<TableBillInfo | null>(null);
  const [payMethod, setPayMethod] = useState<"CASH" | "UPI" | null>(null);
  const [qrBlobUrl, setQrBlobUrl] = useState<string | null>(null);
  const [custName, setCustName] = useState("");
  const [custPhone, setCustPhone] = useState("");
  const [processingPay, setProcessingPay] = useState(false);
  const [payError, setPayError] = useState<string | null>(null);
  const [receiptResult, setReceiptResult] = useState<CollectPaymentResult | null>(null);

  const loadBranches = useCallback(async () => {
    if (!accessToken || !restaurantId) return;
    try {
      const rows = await apiRequest<BranchRecord[]>(`/restaurants/${restaurantId}/branches`, {
        accessToken,
      });
      setBranches(rows);
      setBranchId((prev) => prev || rows[0]?.id || "");
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to load branches.",
      });
    }
  }, [accessToken, restaurantId]);

  const loadWaiterData = useCallback(async () => {
    if (!accessToken || !restaurantId || !branchId) return;
    try {
      const [sum, assigned, open] = await Promise.all([
        apiRequest<WaiterSummaryRecord>(
          `/restaurants/${restaurantId}/branches/${branchId}/waiter/summary`,
          { accessToken },
        ),
        apiRequest<TableRecord[]>(
          `/restaurants/${restaurantId}/branches/${branchId}/waiter/my-tables`,
          { accessToken },
        ),
        apiRequest<OpenTableRecord[]>(
          `/restaurants/${restaurantId}/branches/${branchId}/waiter/open-tables`,
          { accessToken },
        ),
      ]);
      const waitingNow = open.filter((t) => t.status !== "AVAILABLE" || Boolean(t.customer_name)).length;
      if (waitingNow > prevWaitingCountRef.current) {
        playWaiterReadyChime();
      }
      prevWaitingCountRef.current = waitingNow;
      setSummary(sum);
      setMyTables(assigned);
      setOpenTables(open);
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to load waiter activity.",
      });
    }
  }, [accessToken, restaurantId, branchId]);

  useEffect(() => {
    void loadBranches();
  }, [loadBranches]);

  useEffect(() => {
    void loadWaiterData();
    const timer = setInterval(() => {
      void loadWaiterData();
    }, 10000);
    return () => clearInterval(timer);
  }, [loadWaiterData]);

  const cleanupQrBlob = () => {
    if (qrBlobUrl) {
      URL.revokeObjectURL(qrBlobUrl);
      setQrBlobUrl(null);
    }
  };

  const closeTableModal = () => {
    cleanupQrBlob();
    setActiveTable(null);
    setBillInfo(null);
    setPayMethod(null);
    setPayError(null);
    setReceiptResult(null);
    setCustName("");
    setCustPhone("");
  };

  const openTableModal = async (table: { id: string; table_number: string }) => {
    setActiveTable(table);
    setPayMethod(null);
    setPayError(null);
    setReceiptResult(null);
    cleanupQrBlob();
    if (!accessToken || !restaurantId || !branchId) return;
    try {
      const info = await apiRequest<TableBillInfo>(
        `/restaurants/${restaurantId}/branches/${branchId}/waiter/tables/${table.id}/bill-info`,
        { accessToken },
      );
      setBillInfo(info);
      setActiveTable({ id: info.table_id, table_number: info.table_number });
      setCustName(info.customer_name ?? "");
      setCustPhone(info.customer_phone ?? "");
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to load table bill info.",
      });
    }
  };

  const handleSelectQrPayment = async () => {
    setPayMethod("UPI");
    if (!activeTable || !accessToken || !restaurantId || !branchId) return;
    cleanupQrBlob();
    try {
      const url = `${publicEnv.NEXT_PUBLIC_API_URL}/restaurants/${restaurantId}/branches/${branchId}/waiter/tables/${activeTable.id}/upi-qr.png`;
      const res = await fetch(url, {
        headers: { Authorization: `Bearer ${accessToken}` },
        credentials: "include",
      });
      if (!res.ok) throw new Error("Failed to generate payment QR.");
      const blob = await res.blob();
      setQrBlobUrl(URL.createObjectURL(blob));
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to load UPI QR code.",
      });
    }
  };

  const handlePaymentReceived = async () => {
    if (!activeTable || !payMethod || !accessToken || !restaurantId || !branchId) return;
    setProcessingPay(true);
    setPayError(null);
    setNotice(null);
    try {
      const result = await apiRequest<CollectPaymentResult>(
        `/restaurants/${restaurantId}/branches/${branchId}/waiter/tables/${activeTable.id}/collect-payment`,
        {
          method: "POST",
          accessToken,
          body: JSON.stringify({
            method: payMethod,
            customer_name: custName.trim() || null,
            customer_phone: custPhone.trim() || null,
          }),
        },
      );
      setReceiptResult(result);
      setNotice({
        type: "success",
        text: `Payment of ₹${result.amount_collected} (${result.payment_method}) collected for Table ${result.table_number}.`,
      });
      await loadWaiterData();
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Unable to mark payment received.";
      setPayError(msg);
      setNotice({ type: "error", text: msg });
    } finally {
      setProcessingPay(false);
    }
  };

  const handleClaimTable = async (table: OpenTableRecord) => {
    if (!accessToken || !restaurantId || !branchId) return;
    setClaimingId(table.id);
    setNotice(null);
    try {
      await apiRequest(
        `/restaurants/${restaurantId}/branches/${branchId}/waiter/tables/${table.id}/claim`,
        { method: "POST", accessToken },
      );
      setNotice({
        type: "success",
        text: `Table T${table.table_number} is now claimed by you.`,
      });
      await loadWaiterData();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to claim table.",
      });
      await loadWaiterData();
    } finally {
      setClaimingId(null);
    }
  };

  const handlePrintReceipt = () => {
    if (!receiptResult) return;
    const win = window.open("", "_blank", "width=380,height=640");
    if (!win) {
      window.print();
      return;
    }
    const escaped = receiptResult.receipt_text
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/\*/g, "");
    win.document.write(
      `<!doctype html><html><head><title>Bill - Table ${receiptResult.table_number}</title>` +
        `<style>body{font-family:monospace;padding:16px;font-size:13px;line-height:1.5;white-space:pre-wrap;color:#0c1118;}@media print{body{padding:0;}}</style>` +
        `</head><body>${escaped}</body></html>`,
    );
    win.document.close();
    win.focus();
    win.print();
  };

  const handleFreeTable = async (tableId: string, tableNumber: string) => {
    if (!accessToken || !restaurantId || !branchId) return;
    setNotice(null);
    try {
      await apiRequest(
        `/restaurants/${restaurantId}/branches/${branchId}/waiter/tables/${tableId}/free`,
        { method: "POST", accessToken },
      );
      setNotice({ type: "success", text: `Table ${tableNumber} is now FREE and AVAILABLE.` });
      closeTableModal();
      await loadWaiterData();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to free table.",
      });
    }
  };

  const handleRequestBill = async (table: { id: string; table_number: string }) => {
    if (!accessToken || !restaurantId || !branchId) return;
    setNotice(null);
    try {
      await apiRequest(
        `/restaurants/${restaurantId}/branches/${branchId}/waiter/tables/${table.id}/request-bill`,
        { method: "POST", accessToken, body: JSON.stringify({}) },
      );
      setNotice({ type: "success", text: `Bill requested for Table ${table.table_number}.` });
      await loadWaiterData();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to request bill.",
      });
    }
  };

  return (
    <div className="space-y-6">
      {branches.length > 1 ? (
        <select
          value={branchId}
          onChange={(e) => setBranchId(e.target.value)}
          className="h-11 rounded-md border border-brand-border bg-white px-3 text-sm text-brand-navy"
        >
          {branches.map((b) => (
            <option key={b.id} value={b.id}>
              {b.name} ({b.code})
            </option>
          ))}
        </select>
      ) : null}

      {summary ? (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div className="rounded-md border border-brand-border bg-white p-3.5">
            <p className="text-[11px] font-medium uppercase text-brand-muted">My Tables</p>
            <p className="mt-1 text-xl font-semibold text-brand-navy">
              {summary.assigned_tables_count}
            </p>
          </div>
          <div className="rounded-md border border-brand-border bg-white p-3.5">
            <p className="text-[11px] font-medium uppercase text-brand-muted">Ready to Serve</p>
            <p className="mt-1 text-xl font-semibold text-brand-blue">
              {summary.ready_to_serve_count}
            </p>
          </div>
          <div className="rounded-md border border-brand-border bg-white p-3.5">
            <p className="text-[11px] font-medium uppercase text-brand-muted">Open Requests</p>
            <p className="mt-1 text-xl font-semibold text-brand-warning">
              {summary.open_service_requests_count}
            </p>
          </div>
          <div className="rounded-md border border-brand-border bg-white p-3.5">
            <p className="text-[11px] font-medium uppercase text-brand-muted">Served</p>
            <p className="mt-1 text-xl font-semibold text-brand-success">
              {summary.completed_or_served_count}
            </p>
          </div>
        </div>
      ) : null}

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

      {/* Desktop/Tablet segmented bar */}
      <div className="hidden grid-cols-3 gap-2 border-b border-brand-border pb-3 sm:grid">
        <Button
          size="sm"
          variant={tab === "orders" ? "primary" : "outline"}
          className="h-11"
          onClick={() => setTab("orders")}
        >
          Live Orders
        </Button>
        <Button
          size="sm"
          variant={tab === "tables" ? "primary" : "outline"}
          className="h-11"
          onClick={() => setTab("tables")}
        >
          Tables
        </Button>
        <Button
          size="sm"
          variant={tab === "account" ? "primary" : "outline"}
          className="h-11"
          onClick={() => setTab("account")}
        >
          Activity
        </Button>
      </div>

      {/* Native-style sticky bottom app navigation on phones */}
      <nav
        aria-label="Waiter navigation"
        className="pb-safe fixed bottom-0 left-0 right-0 z-40 grid grid-cols-3 border-t border-brand-border bg-white sm:hidden"
      >
        <button
          type="button"
          onClick={() => setTab("orders")}
          className={`flex flex-col items-center justify-center gap-1 py-2.5 text-[11px] font-semibold transition-colors ${
            tab === "orders"
              ? "border-t-2 border-t-brand-blue bg-brand-surface text-brand-blue"
              : "text-brand-muted"
          }`}
        >
          <ClipboardList className="h-5 w-5" aria-hidden="true" />
          Orders
        </button>
        <button
          type="button"
          onClick={() => setTab("tables")}
          className={`flex flex-col items-center justify-center gap-1 py-2.5 text-[11px] font-semibold transition-colors ${
            tab === "tables"
              ? "border-t-2 border-t-brand-blue bg-brand-surface text-brand-blue"
              : "text-brand-muted"
          }`}
        >
          <UtensilsCrossed className="h-5 w-5" aria-hidden="true" />
          Tables
        </button>
        <button
          type="button"
          onClick={() => setTab("account")}
          className={`flex flex-col items-center justify-center gap-1 py-2.5 text-[11px] font-semibold transition-colors ${
            tab === "account"
              ? "border-t-2 border-t-brand-blue bg-brand-surface text-brand-blue"
              : "text-brand-muted"
          }`}
        >
          <UserCheck className="h-5 w-5" aria-hidden="true" />
          Activity
        </button>
      </nav>

      {openTables.filter((t) => t.status !== "AVAILABLE" || Boolean(t.customer_name)).length > 0 ? (
        <section className="space-y-2">
          {openTables
            .filter((t) => t.status !== "AVAILABLE" || Boolean(t.customer_name))
            .map((table) => (
              <div
                key={table.id}
                className="flex flex-wrap items-center justify-between gap-3 border border-orange-300 bg-orange-50 px-4 py-3 text-sm text-brand-navy"
              >
                <div className="flex items-center gap-2.5">
                  <Bell className="h-4 w-4 shrink-0 text-brand-blue" aria-hidden="true" />
                  <div>
                    <p className="font-semibold">
                      New Guest: {table.customer_name || "Guest"} — Table T{table.table_number}
                    </p>
                    <p className="text-xs text-brand-muted">
                      First waiter to accept will be assigned to this table.
                    </p>
                  </div>
                </div>
                <Button
                  size="sm"
                  disabled={claimingId === table.id}
                  onClick={() => void handleClaimTable(table)}
                >
                  {claimingId === table.id ? "Accepting..." : "Accept Table"}
                </Button>
              </div>
            ))}
        </section>
      ) : null}

      {tab === "orders" ? (
        <OrdersBoardPanel
          allowCancel={false}
          onCompletePayment={(tableId) => {
            const match = myTables.find((t) => t.id === tableId);
            void openTableModal(match ?? { id: tableId, table_number: "" });
          }}
        />
      ) : tab === "tables" ? (
        <div className="space-y-6">
          {openTables.length > 0 ? (
            <section className="space-y-3">
              <h2 className="text-base font-semibold text-brand-navy">
                Open Tables — Claim Now ({openTables.length})
              </h2>
              <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
                {openTables.map((table) => (
                  <SquareActionCard
                    key={table.id}
                    icon={UserCheck}
                    title={`T${table.table_number}`}
                    subtitle={
                      claimingId === table.id
                        ? "Accepting..."
                        : table.customer_name
                          ? `Guest: ${table.customer_name}`
                          : `Tap to accept • Seats ${table.capacity}`
                    }
                    badge={table.status === "AVAILABLE" ? "Open" : "Waiting!"}
                    badgeClassName={
                      table.status === "AVAILABLE"
                        ? "border-sky-200 bg-sky-50 text-sky-800"
                        : "border-orange-300 bg-orange-100 text-brand-blue"
                    }
                    onClick={() => void handleClaimTable(table)}
                  />
                ))}
              </div>
            </section>
          ) : null}

          <section className="space-y-3">
            <h2 className="text-base font-semibold text-brand-navy">
              My Tables ({myTables.length})
            </h2>
            {myTables.length === 0 ? (
              <div className="border border-brand-border bg-white p-5 text-sm text-brand-muted">
                No tables assigned to you yet. Tap any open table above to claim it.
              </div>
            ) : (
              <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
                {myTables.map((table) => (
                  <SquareActionCard
                    key={table.id}
                    icon={UtensilsCrossed}
                    title={`T${table.table_number}`}
                    subtitle={`Seats ${table.capacity}`}
                    badge={table.status.replace("_", " ")}
                    badgeClassName={
                      table.status === "AVAILABLE"
                        ? "border-green-200 bg-green-50 text-green-800"
                        : "border-orange-200 bg-orange-50 text-brand-blue"
                    }
                    onClick={() => void openTableModal(table)}
                  />
                ))}
              </div>
            )}
          </section>
        </div>
      ) : (
        <SecurityPanels showUserManagement={false} />
      )}

      {/* Table Payment (Cash / QR) + WhatsApp Receipt + Free Table Modal */}
      <CardModal
        open={Boolean(activeTable)}
        title={activeTable ? `Table ${activeTable.table_number}` : "Table"}
        subtitle={
          billInfo
            ? billInfo.unpaid_orders_count > 0
              ? `Pending Bill: ₹${billInfo.total_amount} (${billInfo.unpaid_orders_count} order(s))`
              : "No pending unpaid orders"
            : "Loading bill..."
        }
        onClose={closeTableModal}
      >
        {activeTable ? (
          <div className="space-y-4">
            {payError ? (
              <div
                role="alert"
                className="flex items-start gap-2 border border-red-200 bg-red-50 px-3 py-2.5 text-xs text-red-800"
              >
                <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-brand-error" />
                <span>{payError}</span>
              </div>
            ) : null}
            {receiptResult ? (
              <div className="space-y-4">
                <div className="border border-green-200 bg-green-50 p-3 text-sm text-green-800">
                  Paid ₹{receiptResult.amount_collected} via {receiptResult.payment_method}. Table{" "}
                  {receiptResult.table_number} is now <strong>FREE &amp; AVAILABLE</strong>.
                </div>
                <pre className="max-h-60 overflow-y-auto whitespace-pre-wrap border border-brand-border bg-brand-surface p-3 font-mono text-xs text-brand-navy">
                  {receiptResult.receipt_text.replace(/\*/g, "")}
                </pre>
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  <Button
                    variant="outline"
                    className="h-11 w-full"
                    onClick={handlePrintReceipt}
                  >
                    <Printer className="h-4 w-4" aria-hidden="true" />
                    Print Bill
                  </Button>
                  {receiptResult.whatsapp_url ? (
                    <a
                      href={receiptResult.whatsapp_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex h-11 w-full items-center justify-center gap-2 bg-brand-blue px-4 text-sm font-semibold text-white transition-colors hover:bg-brand-blue-hover"
                    >
                      <MessageCircle className="h-4 w-4" aria-hidden="true" />
                      Send on WhatsApp
                    </a>
                  ) : (
                    <Button variant="outline" className="h-11 w-full" disabled>
                      No WhatsApp Number
                    </Button>
                  )}
                </div>
                {receiptResult.customer_phone ? (
                  <p className="text-center text-xs text-brand-muted">
                    Sending bill to {receiptResult.customer_name || "Guest"} (
                    {receiptResult.customer_phone})
                  </p>
                ) : null}
              </div>
            ) : (
              <>
                {billInfo && billInfo.unpaid_orders_count > 0 ? (
                  <>
                    <div className="grid gap-2 sm:grid-cols-2">
                      <input
                        placeholder="Customer Name"
                        value={custName}
                        onChange={(e) => setCustName(e.target.value)}
                        className="h-10 rounded-md border border-brand-border bg-white px-3 text-sm"
                      />
                      <input
                        type="tel"
                        placeholder="WhatsApp Number"
                        value={custPhone}
                        onChange={(e) => setCustPhone(e.target.value)}
                        className="h-10 rounded-md border border-brand-border bg-white px-3 text-sm"
                      />
                    </div>

                    <div className="grid grid-cols-2 gap-3">
                      <button
                        type="button"
                        onClick={() => {
                          cleanupQrBlob();
                          setPayMethod("CASH");
                        }}
                        className={`flex flex-col items-center justify-center rounded-md border p-4 text-sm font-semibold transition-colors ${
                          payMethod === "CASH"
                            ? "border-brand-blue bg-brand-surface text-brand-blue"
                            : "border-brand-border bg-white text-brand-navy hover:bg-brand-surface"
                        }`}
                      >
                        <Banknote className="h-5 w-5" aria-hidden="true" />
                        <span className="mt-1.5">Cash</span>
                      </button>

                      <button
                        type="button"
                        onClick={() => void handleSelectQrPayment()}
                        className={`flex flex-col items-center justify-center rounded-md border p-4 text-sm font-semibold transition-colors ${
                          payMethod === "UPI"
                            ? "border-brand-blue bg-brand-surface text-brand-blue"
                            : "border-brand-border bg-white text-brand-navy hover:bg-brand-surface"
                        }`}
                      >
                        <QrCode className="h-5 w-5" aria-hidden="true" />
                        <span className="mt-1.5">Show QR (UPI)</span>
                      </button>
                    </div>

                    {payMethod === "UPI" ? (
                      <div className="flex flex-col items-center rounded-md border border-brand-border bg-brand-surface p-4 text-center">
                        {qrBlobUrl ? (
                          // eslint-disable-next-line @next/next/no-img-element
                          <img
                            src={qrBlobUrl}
                            alt={`UPI payment QR for Table ${activeTable.table_number}`}
                            className="h-48 w-48 rounded-md border border-brand-border bg-white p-2"
                          />
                        ) : (
                          <p className="py-6 text-xs text-brand-muted">Generating payment QR...</p>
                        )}
                        <p className="mt-2 text-sm font-semibold text-brand-navy">
                          Scan to pay ₹{billInfo.total_amount}
                        </p>
                        {!billInfo.upi_id ? (
                          <p className="mt-1 text-[11px] text-amber-800">
                            Tip: Owner can add a real UPI ID in Restaurant Settings for direct bank
                            payments.
                          </p>
                        ) : (
                          <p className="mt-0.5 text-[11px] text-brand-muted">{billInfo.upi_id}</p>
                        )}
                      </div>
                    ) : null}

                    {payMethod ? (
                      <Button
                        className="h-11 w-full"
                        disabled={processingPay}
                        onClick={() => void handlePaymentReceived()}
                      >
                        {processingPay
                          ? "Recording Payment..."
                          : `Payment Collected (${payMethod})`}
                      </Button>
                    ) : null}
                  </>
                ) : null}

                <div className="flex flex-wrap gap-2 border-t border-brand-border pt-3">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => void handleRequestBill(activeTable)}
                  >
                    <Receipt className="h-3.5 w-3.5" />
                    Notify Bill Request
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => void handleFreeTable(activeTable.id, activeTable.table_number)}
                  >
                    Make Table Free
                  </Button>
                </div>
              </>
            )}
          </div>
        ) : null}
      </CardModal>
    </div>
  );
}
