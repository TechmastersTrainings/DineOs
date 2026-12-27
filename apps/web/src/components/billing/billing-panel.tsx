"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  CheckCircle2,
  Download,
  IndianRupee,
  Plus,
  Receipt,
  RefreshCw,
  ShieldAlert,
  Wallet,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { CardModal, SquareActionCard } from "@/components/ui/square-card";
import {
  apiRequest,
  type BranchRecord,
  type InvoiceRecord,
  type ReconciliationRecord,
  type StaffOrderRecord,
} from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { publicEnv } from "@/lib/env";

export function BillingPanel() {
  const { accessToken, user } = useAuth();
  const restaurantId = user?.restaurant_id ?? null;

  const [branches, setBranches] = useState<BranchRecord[]>([]);
  const [branchId, setBranchId] = useState("");
  const [orders, setOrders] = useState<StaffOrderRecord[]>([]);
  const [invoices, setInvoices] = useState<InvoiceRecord[]>([]);
  const [recon, setRecon] = useState<ReconciliationRecord | null>(null);
  const [notice, setNotice] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [modal, setModal] = useState<null | "generate" | "closing">(null);
  const [selectedInv, setSelectedInv] = useState<InvoiceRecord | null>(null);

  const [orderId, setOrderId] = useState("");
  const [discount, setDiscount] = useState("0");
  const [orderType, setOrderType] = useState<"DINE_IN" | "TAKEAWAY" | "DELIVERY">("DINE_IN");
  const [actualCash, setActualCash] = useState("");

  const loadBranches = useCallback(async () => {
    if (!accessToken || !restaurantId) return;
    const rows = await apiRequest<BranchRecord[]>(`/restaurants/${restaurantId}/branches`, {
      accessToken,
    });
    setBranches(rows);
    setBranchId((prev) => prev || rows[0]?.id || "");
  }, [accessToken, restaurantId]);

  const loadBilling = useCallback(async () => {
    if (!accessToken || !restaurantId || !branchId) return;
    try {
      const [ordRows, invRows, reconData] = await Promise.all([
        apiRequest<StaffOrderRecord[]>(
          `/restaurants/${restaurantId}/branches/${branchId}/orders`,
          { accessToken },
        ),
        apiRequest<InvoiceRecord[]>(
          `/restaurants/${restaurantId}/branches/${branchId}/billing/invoices`,
          { accessToken },
        ),
        apiRequest<ReconciliationRecord>(
          `/restaurants/${restaurantId}/branches/${branchId}/billing/reconciliation`,
          { accessToken },
        ),
      ]);
      setOrders(ordRows.filter((o) => o.status !== "CANCELLED"));
      setInvoices(invRows);
      setRecon(reconData);
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to load billing records.",
      });
    }
  }, [accessToken, restaurantId, branchId]);

  useEffect(() => {
    void loadBranches();
  }, [loadBranches]);

  useEffect(() => {
    void loadBilling();
  }, [loadBilling]);

  const handleGenerateInvoice = async (event: FormEvent) => {
    event.preventDefault();
    if (!accessToken || !restaurantId || !branchId || !orderId) return;
    setNotice(null);
    try {
      await apiRequest(`/restaurants/${restaurantId}/branches/${branchId}/billing/invoices`, {
        method: "POST",
        accessToken,
        body: JSON.stringify({
          order_id: orderId,
          order_type: orderType,
          discount_amount: discount || "0.00",
        }),
      });
      setOrderId("");
      setDiscount("0");
      setModal(null);
      setNotice({ type: "success", text: "Invoice generated." });
      await loadBilling();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to generate invoice.",
      });
    }
  };

  const handlePayInvoice = async (inv: InvoiceRecord, method: "CASH" | "UPI" | "CARD") => {
    if (!accessToken || !restaurantId || !branchId) return;
    const balance = (Number(inv.total_amount) - Number(inv.paid_amount)).toFixed(2);
    setNotice(null);
    try {
      await apiRequest(
        `/restaurants/${restaurantId}/branches/${branchId}/billing/invoices/${inv.id}/payments`,
        {
          method: "POST",
          accessToken,
          body: JSON.stringify({
            method,
            amount: balance,
            transaction_ref: `PAY-${method}-${Date.now()}-${inv.invoice_number}`,
          }),
        },
      );
      setSelectedInv(null);
      setNotice({
        type: "success",
        text: `Payment recorded via ${method} for ${inv.invoice_number}.`,
      });
      await loadBilling();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to record payment.",
      });
    }
  };

  const handleDownloadReceipt = async (inv: InvoiceRecord) => {
    if (!accessToken || !restaurantId || !branchId) return;
    const url = `${publicEnv.NEXT_PUBLIC_API_URL}/restaurants/${restaurantId}/branches/${branchId}/billing/invoices/${inv.id}/receipt-pdf`;
    const res = await fetch(url, {
      headers: { Authorization: `Bearer ${accessToken}` },
      credentials: "include",
    });
    if (!res.ok) {
      setNotice({ type: "error", text: "Unable to download PDF receipt." });
      return;
    }
    const blob = await res.blob();
    const obj = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = obj;
    a.download = `${inv.invoice_number}.pdf`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(obj);
  };

  const handleCashClosing = async (event: FormEvent) => {
    event.preventDefault();
    if (!accessToken || !restaurantId || !branchId || !actualCash) return;
    setNotice(null);
    try {
      const res = await apiRequest<{ expected_cash: string; discrepancy: string }>(
        `/restaurants/${restaurantId}/branches/${branchId}/billing/cash-closing`,
        {
          method: "POST",
          accessToken,
          body: JSON.stringify({ actual_cash: actualCash }),
        },
      );
      setActualCash("");
      setModal(null);
      setNotice({
        type: "success",
        text: `Cash closing saved. Expected: ₹${res.expected_cash} | Discrepancy: ₹${res.discrepancy}`,
      });
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to save cash closing.",
      });
    }
  };

  return (
    <div className="space-y-5">
      {branches.length > 0 ? (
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
      ) : null}

      {notice ? (
        <div
          role={notice.type === "error" ? "alert" : "status"}
          className={`flex items-start gap-2.5 rounded-md border px-4 py-3 text-sm ${notice.type === "error"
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

      <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
        <SquareActionCard
          icon={Plus}
          title="Generate Bill"
          subtitle="Create GST invoice"
          dashed
          onClick={() => setModal("generate")}
        />
        <SquareActionCard
          icon={Wallet}
          title="Cash Closing"
          subtitle="Close daily drawer"
          onClick={() => setModal("closing")}
        />
        <SquareActionCard
          icon={IndianRupee}
          title="Invoiced"
          subtitle={recon ? `₹${recon.total_invoiced}` : "Loading..."}
          onClick={() => void loadBilling()}
        />
        <SquareActionCard
          icon={IndianRupee}
          title="Collected"
          subtitle={recon ? `₹${recon.total_collected}` : "Loading..."}
          badge={recon ? `Refund ₹${recon.total_refunded}` : undefined}
          onClick={() => void loadBilling()}
        />
        <SquareActionCard
          icon={RefreshCw}
          title="Refresh"
          subtitle="Reload bills"
          onClick={() => void loadBilling()}
        />

        {invoices.map((inv) => (
          <SquareActionCard
            key={inv.id}
            icon={Receipt}
            title={inv.invoice_number}
            subtitle={`₹${inv.total_amount} • Paid ₹${inv.paid_amount}`}
            badge={inv.status}
            onClick={() => setSelectedInv(inv)}
          />
        ))}
      </div>

      <CardModal
        open={modal === "generate"}
        title="Generate Invoice"
        onClose={() => setModal(null)}
      >
        <form onSubmit={(e) => void handleGenerateInvoice(e)} className="space-y-3">
          <select
            required
            value={orderId}
            onChange={(e) => setOrderId(e.target.value)}
            className="h-10 w-full rounded-md border border-brand-border bg-white px-3 text-sm"
          >
            <option value="">Select order...</option>
            {orders.map((o) => (
              <option key={o.id} value={o.id}>
                {o.order_number} (₹{o.total_amount})
              </option>
            ))}
          </select>
          <div className="grid grid-cols-2 gap-3">
            <select
              value={orderType}
              onChange={(e) =>
                setOrderType(e.target.value as "DINE_IN" | "TAKEAWAY" | "DELIVERY")
              }
              className="h-10 rounded-md border border-brand-border bg-white px-3 text-sm"
            >
              <option value="DINE_IN">Dine-In</option>
              <option value="TAKEAWAY">Takeaway</option>
              <option value="DELIVERY">Delivery</option>
            </select>
            <input
              type="number"
              min="0"
              step="0.01"
              placeholder="Discount (₹)"
              value={discount}
              onChange={(e) => setDiscount(e.target.value)}
              className="h-10 rounded-md border border-brand-border px-3 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setModal(null)}>
              Cancel
            </Button>
            <Button type="submit">Generate Bill</Button>
          </div>
        </form>
      </CardModal>

      <CardModal
        open={modal === "closing"}
        title="Daily Cash Closing"
        onClose={() => setModal(null)}
      >
        <form onSubmit={(e) => void handleCashClosing(e)} className="space-y-3">
          <input
            type="number"
            min="0"
            step="0.01"
            required
            placeholder="Actual cash in drawer (₹)"
            value={actualCash}
            onChange={(e) => setActualCash(e.target.value)}
            className="h-10 w-full rounded-md border border-brand-border px-3 text-sm"
          />
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setModal(null)}>
              Cancel
            </Button>
            <Button type="submit">Close Cash Drawer</Button>
          </div>
        </form>
      </CardModal>

      <CardModal
        open={Boolean(selectedInv)}
        title={selectedInv?.invoice_number ?? "Invoice"}
        subtitle={
          selectedInv
            ? `Total: ₹${selectedInv.total_amount} • Paid: ₹${selectedInv.paid_amount} • Tax: ₹${(Number(selectedInv.cgst_amount) + Number(selectedInv.sgst_amount)).toFixed(2)}`
            : undefined
        }
        onClose={() => setSelectedInv(null)}
      >
        {selectedInv ? (
          <div className="flex flex-wrap gap-2">
            {Number(selectedInv.total_amount) - Number(selectedInv.paid_amount) > 0 ? (
              <>
                <Button size="sm" onClick={() => void handlePayInvoice(selectedInv, "CASH")}>
                  Cash
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => void handlePayInvoice(selectedInv, "UPI")}
                >
                  UPI
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => void handlePayInvoice(selectedInv, "CARD")}
                >
                  Card
                </Button>
              </>
            ) : null}
            <Button
              size="sm"
              variant="outline"
              onClick={() => void handleDownloadReceipt(selectedInv)}
            >
              <Download className="h-3.5 w-3.5" />
              Receipt PDF
            </Button>
          </div>
        ) : null}
      </CardModal>
    </div>
  );
}
