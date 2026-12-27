"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { CalendarDays, MessageSquareWarning, Plus, RefreshCw, Users } from "lucide-react";
import { Button } from "@/components/ui/button";
import { CardModal, SquareActionCard } from "@/components/ui/square-card";
import { apiRequest } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";

interface CustomerRow {
  id: string;
  full_name: string;
  phone: string;
  loyalty_points: number;
  tier: string;
  visit_count: number;
  marketing_consent: boolean;
}

interface ComplaintRow {
  id: string;
  subject: string;
  status: string;
}

interface ReservationRow {
  id: string;
  confirmation_code: string | null;
  guest_name: string;
  guest_count: number;
  reserved_for: string;
  status: string;
}

export function CrmReservationsPanel({ branchId }: { branchId: string }) {
  const { accessToken, user } = useAuth();
  const restaurantId = user?.restaurant_id ?? null;

  const [customers, setCustomers] = useState<CustomerRow[]>([]);
  const [complaints, setComplaints] = useState<ComplaintRow[]>([]);
  const [reservations, setReservations] = useState<ReservationRow[]>([]);
  const [notice, setNotice] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [modal, setModal] = useState<
    null | "add_customer" | "customers" | "reservations" | "complaints"
  >(null);

  const [custName, setCustName] = useState("");
  const [custPhone, setCustPhone] = useState("");
  const [consent, setConsent] = useState(false);

  const loadAll = useCallback(async () => {
    if (!accessToken || !restaurantId) return;
    try {
      const [cust, comp] = await Promise.all([
        apiRequest<CustomerRow[]>(`/restaurants/${restaurantId}/crm/customers`, { accessToken }),
        apiRequest<ComplaintRow[]>(`/restaurants/${restaurantId}/crm/complaints`, { accessToken }),
      ]);
      setCustomers(cust);
      setComplaints(comp);
      if (branchId) {
        const res = await apiRequest<ReservationRow[]>(
          `/restaurants/${restaurantId}/branches/${branchId}/reservations`,
          { accessToken },
        );
        setReservations(res);
      }
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to load CRM & reservations.",
      });
    }
  }, [accessToken, restaurantId, branchId]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleAddCustomer = async (e: FormEvent) => {
    e.preventDefault();
    if (!accessToken || !restaurantId) return;
    setNotice(null);
    try {
      await apiRequest(`/restaurants/${restaurantId}/crm/customers`, {
        method: "POST",
        accessToken,
        body: JSON.stringify({
          full_name: custName.trim(),
          phone: custPhone.trim(),
          marketing_consent: consent,
        }),
      });
      setCustName("");
      setCustPhone("");
      setConsent(false);
      setModal(null);
      setNotice({ type: "success", text: "Customer profile added." });
      await loadAll();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to add customer.",
      });
    }
  };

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
          title="Add Customer"
          subtitle="Create profile"
          dashed
          onClick={() => setModal("add_customer")}
        />
        <SquareActionCard
          icon={Users}
          title="Customers"
          subtitle={`${customers.length} profiles`}
          onClick={() => setModal("customers")}
        />
        <SquareActionCard
          icon={CalendarDays}
          title="Reservations"
          subtitle={`${reservations.length} bookings`}
          onClick={() => setModal("reservations")}
        />
        <SquareActionCard
          icon={MessageSquareWarning}
          title="Complaints"
          subtitle={`${complaints.length} records`}
          onClick={() => setModal("complaints")}
        />
        <SquareActionCard
          icon={RefreshCw}
          title="Refresh"
          subtitle="Reload data"
          onClick={() => void loadAll()}
        />
      </div>

      <CardModal
        open={modal === "add_customer"}
        title="Add Customer Profile"
        onClose={() => setModal(null)}
      >
        <form onSubmit={handleAddCustomer} className="space-y-3">
          <input
            required
            placeholder="Full Name"
            value={custName}
            onChange={(e) => setCustName(e.target.value)}
            className="h-10 w-full rounded-md border border-brand-border bg-white px-3 text-sm"
          />
          <input
            required
            placeholder="Phone Number"
            value={custPhone}
            onChange={(e) => setCustPhone(e.target.value)}
            className="h-10 w-full rounded-md border border-brand-border bg-white px-3 text-sm"
          />
          <label className="flex items-center gap-2 text-xs text-brand-muted">
            <input
              type="checkbox"
              checked={consent}
              onChange={(e) => setConsent(e.target.checked)}
              className="h-4 w-4 rounded border-brand-border accent-brand-blue"
            />
            Explicit marketing opt-in consent received (unchecked by default)
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setModal(null)}>
              Cancel
            </Button>
            <Button type="submit">Save Customer</Button>
          </div>
        </form>
      </CardModal>

      <CardModal
        open={modal === "customers"}
        title={`Customers (${customers.length})`}
        onClose={() => setModal(null)}
      >
        {customers.length === 0 ? (
          <p className="text-sm text-brand-muted">No customer profiles yet.</p>
        ) : (
          <ul className="divide-y divide-brand-border text-sm">
            {customers.map((c) => (
              <li key={c.id} className="flex justify-between py-2">
                <div>
                  <p className="font-medium text-brand-navy">{c.full_name}</p>
                  <p className="text-xs text-brand-muted">
                    {c.phone} • {c.marketing_consent ? "Opted in" : "No marketing"}
                  </p>
                </div>
                <span className="text-xs font-medium text-brand-navy">
                  {c.tier} • {c.loyalty_points} pts
                </span>
              </li>
            ))}
          </ul>
        )}
      </CardModal>

      <CardModal
        open={modal === "reservations"}
        title={`Reservations (${reservations.length})`}
        onClose={() => setModal(null)}
      >
        {reservations.length === 0 ? (
          <p className="text-sm text-brand-muted">No reservations booked for this branch.</p>
        ) : (
          <ul className="divide-y divide-brand-border text-sm">
            {reservations.map((r) => (
              <li key={r.id} className="flex justify-between py-2">
                <div>
                  <p className="font-medium text-brand-navy">{r.guest_name}</p>
                  <p className="text-xs text-brand-muted">
                    {r.guest_count} guests • {new Date(r.reserved_for).toLocaleString()}
                  </p>
                </div>
                <span className="text-xs font-medium text-brand-muted">
                  {r.confirmation_code ?? r.status}
                </span>
              </li>
            ))}
          </ul>
        )}
      </CardModal>

      <CardModal
        open={modal === "complaints"}
        title={`Complaints (${complaints.length})`}
        onClose={() => setModal(null)}
      >
        {complaints.length === 0 ? (
          <p className="text-sm text-brand-muted">No customer complaints recorded.</p>
        ) : (
          <ul className="divide-y divide-brand-border text-sm">
            {complaints.map((c) => (
              <li key={c.id} className="flex justify-between py-2">
                <span className="text-brand-navy">{c.subject}</span>
                <span className="text-xs text-brand-muted">{c.status}</span>
              </li>
            ))}
          </ul>
        )}
      </CardModal>
    </div>
  );
}
