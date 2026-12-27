"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Building2, CheckCircle2, Plus, ShieldAlert } from "lucide-react";
import { Button } from "@/components/ui/button";
import { SaasConsolePanel } from "@/components/admin/saas-console-panel";
import { SecurityPanels } from "@/components/auth/security-panels";
import { apiRequest, type RestaurantRecord } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";

type AdminTab = "restaurants" | "saas" | "accounts";

export function AdminRestaurantsWorkspace() {
  const { accessToken } = useAuth();
  const [tab, setTab] = useState<AdminTab>("restaurants");
  const [restaurants, setRestaurants] = useState<RestaurantRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [notice, setNotice] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const [name, setName] = useState("");
  const [cuisineType, setCuisineType] = useState("");
  const [contactEmail, setContactEmail] = useState("");
  const [city, setCity] = useState("");
  const [currencyCode, setCurrencyCode] = useState("INR");
  const [timezone, setTimezone] = useState("Asia/Kolkata");

  const loadRestaurants = useCallback(async () => {
    if (!accessToken) return;
    setLoading(true);
    try {
      const rows = await apiRequest<RestaurantRecord[]>("/restaurants", { accessToken });
      setRestaurants(rows);
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to load restaurants.",
      });
    } finally {
      setLoading(false);
    }
  }, [accessToken]);

  useEffect(() => {
    void loadRestaurants();
  }, [loadRestaurants]);

  const handleCreateRestaurant = async (event: FormEvent) => {
    event.preventDefault();
    if (!accessToken) return;
    setSubmitting(true);
    setNotice(null);
    try {
      await apiRequest<RestaurantRecord>("/restaurants", {
        method: "POST",
        accessToken,
        body: JSON.stringify({
          name,
          cuisine_type: cuisineType || null,
          contact_email: contactEmail || null,
          city: city || null,
          currency_code: currencyCode,
          timezone,
        }),
      });
      setName("");
      setCuisineType("");
      setContactEmail("");
      setCity("");
      setNotice({ type: "success", text: "Restaurant onboarded successfully." });
      await loadRestaurants();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to create restaurant.",
      });
    } finally {
      setSubmitting(false);
    }
  };

  const handleToggleStatus = async (restaurant: RestaurantRecord) => {
    if (!accessToken) return;
    setNotice(null);
    const action = restaurant.is_active ? "suspend" : "activate";
    try {
      await apiRequest(`/restaurants/${restaurant.id}/${action}`, {
        method: "POST",
        accessToken,
      });
      setNotice({
        type: "success",
        text: restaurant.is_active
          ? `${restaurant.name} has been suspended.`
          : `${restaurant.name} has been activated.`,
      });
      await loadRestaurants();
    } catch (err) {
      setNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Unable to update restaurant status.",
      });
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap gap-2 border-b border-brand-border pb-3">
        <Button
          variant={tab === "restaurants" ? "secondary" : "outline"}
          size="sm"
          onClick={() => setTab("restaurants")}
        >
          Restaurants
        </Button>
        <Button
          variant={tab === "saas" ? "secondary" : "outline"}
          size="sm"
          onClick={() => setTab("saas")}
        >
          SaaS Console
        </Button>
        <Button
          variant={tab === "accounts" ? "secondary" : "outline"}
          size="sm"
          onClick={() => setTab("accounts")}
        >
          Accounts & Security
        </Button>
      </div>

      {tab === "saas" ? (
        <SaasConsolePanel />
      ) : tab === "accounts" ? (
        <SecurityPanels showUserManagement={true} />
      ) : (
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

          <section className="rounded-lg border border-brand-border bg-white p-5 sm:p-6">
            <div className="flex items-center gap-2 border-b border-brand-border pb-4">
              <Plus className="h-4 w-4 text-brand-blue" aria-hidden="true" />
              <h2 className="text-base font-semibold text-brand-navy">Onboard New Restaurant</h2>
            </div>
            <form
              onSubmit={(e) => void handleCreateRestaurant(e)}
              className="mt-4 grid gap-4 sm:grid-cols-2"
            >
              <div>
                <label htmlFor="rest-name" className="block text-xs font-medium text-brand-navy">
                  Restaurant Name
                </label>
                <input
                  id="rest-name"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="mt-1.5 h-11 w-full rounded-md border border-brand-border px-3 text-sm text-brand-navy focus:border-brand-blue focus:outline-none"
                />
              </div>
              <div>
                <label htmlFor="rest-cuisine" className="block text-xs font-medium text-brand-navy">
                  Cuisine Type (Optional)
                </label>
                <input
                  id="rest-cuisine"
                  value={cuisineType}
                  onChange={(e) => setCuisineType(e.target.value)}
                  className="mt-1.5 h-11 w-full rounded-md border border-brand-border px-3 text-sm text-brand-navy focus:border-brand-blue focus:outline-none"
                />
              </div>
              <div>
                <label htmlFor="rest-email" className="block text-xs font-medium text-brand-navy">
                  Contact Email (Optional)
                </label>
                <input
                  id="rest-email"
                  type="email"
                  value={contactEmail}
                  onChange={(e) => setContactEmail(e.target.value)}
                  className="mt-1.5 h-11 w-full rounded-md border border-brand-border px-3 text-sm text-brand-navy focus:border-brand-blue focus:outline-none"
                />
              </div>
              <div>
                <label htmlFor="rest-city" className="block text-xs font-medium text-brand-navy">
                  City (Optional)
                </label>
                <input
                  id="rest-city"
                  value={city}
                  onChange={(e) => setCity(e.target.value)}
                  className="mt-1.5 h-11 w-full rounded-md border border-brand-border px-3 text-sm text-brand-navy focus:border-brand-blue focus:outline-none"
                />
              </div>
              <div>
                <label htmlFor="rest-currency" className="block text-xs font-medium text-brand-navy">
                  Currency (ISO 4217)
                </label>
                <input
                  id="rest-currency"
                  required
                  maxLength={3}
                  value={currencyCode}
                  onChange={(e) => setCurrencyCode(e.target.value.toUpperCase())}
                  className="mt-1.5 h-11 w-full rounded-md border border-brand-border px-3 text-sm text-brand-navy focus:border-brand-blue focus:outline-none"
                />
              </div>
              <div>
                <label htmlFor="rest-tz" className="block text-xs font-medium text-brand-navy">
                  Timezone (IANA)
                </label>
                <input
                  id="rest-tz"
                  required
                  value={timezone}
                  onChange={(e) => setTimezone(e.target.value)}
                  className="mt-1.5 h-11 w-full rounded-md border border-brand-border px-3 text-sm text-brand-navy focus:border-brand-blue focus:outline-none"
                />
              </div>
              <div className="sm:col-span-2">
                <Button type="submit" disabled={submitting}>
                  {submitting ? "Creating Restaurant..." : "Create Restaurant"}
                </Button>
              </div>
            </form>
          </section>

          <section className="rounded-lg border border-brand-border bg-white p-5 sm:p-6">
            <div className="flex items-center gap-2 border-b border-brand-border pb-4">
              <Building2 className="h-4 w-4 text-brand-gold" aria-hidden="true" />
              <h2 className="text-base font-semibold text-brand-navy">Onboarded Restaurants</h2>
            </div>
            <div className="mt-4 overflow-x-auto">
              {loading ? (
                <p className="text-sm text-brand-muted">Loading restaurants...</p>
              ) : restaurants.length === 0 ? (
                <p className="text-sm text-brand-muted">No restaurants onboarded yet.</p>
              ) : (
                <table className="w-full min-w-[680px] text-left text-sm">
                  <thead className="border-b border-brand-border text-xs uppercase text-brand-muted">
                    <tr>
                      <th className="py-2.5 pr-4 font-medium">Name</th>
                      <th className="py-2.5 pr-4 font-medium">Locale</th>
                      <th className="py-2.5 pr-4 font-medium">Tenant ID</th>
                      <th className="py-2.5 pr-4 font-medium">Status</th>
                      <th className="py-2.5 font-medium">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-brand-border">
                    {restaurants.map((row) => (
                      <tr key={row.id}>
                        <td className="py-3 pr-4 font-medium text-brand-navy">{row.name}</td>
                        <td className="py-3 pr-4 text-brand-muted">
                          {row.currency_code} | {row.timezone}
                        </td>
                        <td className="py-3 pr-4 font-mono text-xs text-brand-muted">{row.id}</td>
                        <td className="py-3 pr-4">
                          <span
                            className={`text-xs font-semibold ${
                              row.is_active ? "text-brand-success" : "text-brand-error"
                            }`}
                          >
                            {row.is_active ? "Active" : "Suspended"}
                          </span>
                        </td>
                        <td className="py-3">
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => void handleToggleStatus(row)}
                          >
                            {row.is_active ? "Suspend" : "Activate"}
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          </section>
        </div>
      )}
    </div>
  );
}
