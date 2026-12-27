"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Building2, ShieldAlert } from "lucide-react";
import { DINEOS_BRAND } from "@dineos/shared";
import { Button } from "@/components/ui/button";
import { BrandLogo } from "@/components/ui/brand-logo";
import { useAuth } from "@/lib/auth-context";

export default function OnboardRestaurantPage() {
  const { onboardRestaurant } = useAuth();
  const router = useRouter();

  const [restaurantName, setRestaurantName] = useState("");
  const [cuisineType, setCuisineType] = useState("");
  const [city, setCity] = useState("");
  const [branchName, setBranchName] = useState("Main Branch");
  const [ownerName, setOwnerName] = useState("");
  const [ownerEmail, setOwnerEmail] = useState("");
  const [ownerPhone, setOwnerPhone] = useState("");
  const [ownerPassword, setOwnerPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await onboardRestaurant({
        restaurant_name: restaurantName,
        cuisine_type: cuisineType || null,
        city: city || null,
        branch_name: branchName,
        owner_full_name: ownerName,
        owner_email: ownerEmail,
        owner_phone: ownerPhone || null,
        owner_password: ownerPassword,
      });
      router.replace("/owner");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to onboard restaurant. Please try again.",
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col bg-brand-surface">
      <header className="border-t-[3px] border-t-brand-blue border-b border-brand-border bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-4 sm:px-6">
          <Link href="/" className="inline-flex items-center text-brand-navy">
            <BrandLogo compact />
          </Link>
          <Link href="/login" className="text-sm font-medium text-brand-blue hover:underline">
            Already have an account? Sign In
          </Link>
        </div>
      </header>

      <main
        id="main-content"
        className="flex flex-1 items-center justify-center px-4 py-10 sm:px-6"
      >
        <div className="w-full max-w-xl rounded-lg border border-brand-border bg-white p-6 sm:p-8">
          <div className="flex items-center gap-2 text-brand-teal">
            <Building2 className="h-4 w-4" aria-hidden="true" />
            <p className="text-xs font-semibold uppercase tracking-wider">
              Restaurant Onboarding
            </p>
          </div>
          <h1 className="mt-2 text-2xl font-semibold tracking-tight text-brand-navy">
            Onboard your restaurant on {DINEOS_BRAND.name}
          </h1>
          <p className="mt-1.5 text-sm text-brand-muted">
            Create your isolated restaurant workspace, primary branch, and owner account in one
            step.
          </p>

          {error ? (
            <div
              role="alert"
              className="mt-5 flex items-start gap-2.5 rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800"
            >
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-brand-error" />
              <span>{error}</span>
            </div>
          ) : null}

          <form onSubmit={(e) => void handleSubmit(e)} className="mt-6 space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="sm:col-span-2">
                <label htmlFor="ob-rest-name" className="block text-xs font-medium text-brand-navy">
                  Restaurant Name
                </label>
                <input
                  id="ob-rest-name"
                  required
                  value={restaurantName}
                  onChange={(e) => setRestaurantName(e.target.value)}
                  className="mt-1.5 h-11 w-full rounded-md border border-brand-border px-3 text-sm text-brand-navy focus:border-brand-blue focus:outline-none"
                />
              </div>

              <div>
                <label htmlFor="ob-branch" className="block text-xs font-medium text-brand-navy">
                  First Branch Name
                </label>
                <input
                  id="ob-branch"
                  required
                  value={branchName}
                  onChange={(e) => setBranchName(e.target.value)}
                  className="mt-1.5 h-11 w-full rounded-md border border-brand-border px-3 text-sm text-brand-navy focus:border-brand-blue focus:outline-none"
                />
              </div>

              <div>
                <label htmlFor="ob-city" className="block text-xs font-medium text-brand-navy">
                  City (Optional)
                </label>
                <input
                  id="ob-city"
                  value={city}
                  onChange={(e) => setCity(e.target.value)}
                  className="mt-1.5 h-11 w-full rounded-md border border-brand-border px-3 text-sm text-brand-navy focus:border-brand-blue focus:outline-none"
                />
              </div>

              <div className="sm:col-span-2">
                <label htmlFor="ob-cuisine" className="block text-xs font-medium text-brand-navy">
                  Cuisine Type (Optional)
                </label>
                <input
                  id="ob-cuisine"
                  value={cuisineType}
                  onChange={(e) => setCuisineType(e.target.value)}
                  className="mt-1.5 h-11 w-full rounded-md border border-brand-border px-3 text-sm text-brand-navy focus:border-brand-blue focus:outline-none"
                />
              </div>

              <div className="sm:col-span-2 border-t border-brand-border pt-4">
                <p className="text-xs font-semibold uppercase tracking-wider text-brand-muted">
                  Owner Account Details
                </p>
              </div>

              <div>
                <label htmlFor="ob-owner-name" className="block text-xs font-medium text-brand-navy">
                  Full Name
                </label>
                <input
                  id="ob-owner-name"
                  required
                  value={ownerName}
                  onChange={(e) => setOwnerName(e.target.value)}
                  className="mt-1.5 h-11 w-full rounded-md border border-brand-border px-3 text-sm text-brand-navy focus:border-brand-blue focus:outline-none"
                />
              </div>

              <div>
                <label htmlFor="ob-owner-phone" className="block text-xs font-medium text-brand-navy">
                  Phone (Optional)
                </label>
                <input
                  id="ob-owner-phone"
                  value={ownerPhone}
                  onChange={(e) => setOwnerPhone(e.target.value)}
                  className="mt-1.5 h-11 w-full rounded-md border border-brand-border px-3 text-sm text-brand-navy focus:border-brand-blue focus:outline-none"
                />
              </div>

              <div>
                <label htmlFor="ob-owner-email" className="block text-xs font-medium text-brand-navy">
                  Work Email
                </label>
                <input
                  id="ob-owner-email"
                  type="email"
                  autoComplete="email"
                  required
                  value={ownerEmail}
                  onChange={(e) => setOwnerEmail(e.target.value)}
                  className="mt-1.5 h-11 w-full rounded-md border border-brand-border px-3 text-sm text-brand-navy focus:border-brand-blue focus:outline-none"
                />
              </div>

              <div>
                <label
                  htmlFor="ob-owner-password"
                  className="block text-xs font-medium text-brand-navy"
                >
                  Password (10+ chars, Aa1)
                </label>
                <input
                  id="ob-owner-password"
                  type="password"
                  autoComplete="new-password"
                  required
                  minLength={10}
                  value={ownerPassword}
                  onChange={(e) => setOwnerPassword(e.target.value)}
                  className="mt-1.5 h-11 w-full rounded-md border border-brand-border px-3 text-sm text-brand-navy focus:border-brand-blue focus:outline-none"
                />
              </div>
            </div>

            <Button type="submit" className="w-full" disabled={submitting}>
              {submitting ? "Creating Restaurant Workspace..." : "Create Restaurant Account"}
            </Button>
          </form>
        </div>
      </main>
    </div>
  );
}
