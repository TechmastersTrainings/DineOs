"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ChefHat, Lock, ShieldAlert } from "lucide-react";
import { DINEOS_BRAND, USER_ROLES, type UserRole } from "@dineos/shared";
import { Button } from "@/components/ui/button";
import { BrandLogo } from "@/components/ui/brand-logo";
import { ROLE_HOME_ROUTE, useAuth } from "@/lib/auth-context";

const PORTAL_DESCRIPTIONS: Record<UserRole, string> = {
  OWNER: "Full restaurant control, branches, finance, and access management.",
  MANAGER: "Daily operations, tables, kitchen, inventory, and team supervision.",
  WAITER: "Mobile-first table service, orders, and bill requests.",
  SUPER_ADMIN: "Techmasters SaaS platform administration and audits.",
};

export default function LoginPage() {
  const { login, logout } = useAuth();
  const router = useRouter();
  const [selectedPortal, setSelectedPortal] = useState<UserRole>("OWNER");
  const [kitchenMode, setKitchenMode] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const user = await login(email, password);
      if (kitchenMode) {
        if (!["OWNER", "MANAGER", "SUPER_ADMIN"].includes(user.role)) {
          await logout();
          setError("Kitchen Display requires a Manager or Owner account.");
          return;
        }
        router.replace("/kitchen");
        return;
      }
      if (user.role !== selectedPortal) {
        await logout();
        setError(
          `This account is a ${user.role.replace("_", " ")} account, not ${selectedPortal.replace("_", " ")}. Please switch to the ${user.role.replace("_", " ")} tab to sign in.`,
        );
        return;
      }
      router.replace(ROLE_HOME_ROUTE[user.role]);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to sign in. Please verify your credentials.",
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
          <Link href="/" className="text-sm font-medium text-brand-muted hover:text-brand-navy">
            Back to Home
          </Link>
        </div>
      </header>

      <main
        id="main-content"
        className="flex flex-1 items-center justify-center px-4 py-12 sm:px-6"
      >
        <div className="w-full max-w-md rounded-lg border border-brand-border bg-white p-6 sm:p-8">
          <div className="flex items-center gap-2 text-brand-navy">
            <Lock className="h-4 w-4 text-brand-blue" aria-hidden="true" />
            <p className="text-xs font-semibold uppercase tracking-wider text-brand-teal">
              Authorized Access Only
            </p>
          </div>
          <h1 className="mt-2 text-2xl font-semibold tracking-tight text-brand-navy">
            Sign in to {DINEOS_BRAND.name}
          </h1>
          <p className="mt-1.5 text-sm text-brand-muted">
            Select your portal context and enter your credentials. Access is always verified on the
            server.
          </p>

          <div
            role="group"
            aria-label="Portal context"
            className="mt-5 grid grid-cols-2 gap-2"
          >
            {USER_ROLES.map((role) => {
              const active = !kitchenMode && selectedPortal === role;
              return (
                <button
                  key={role}
                  type="button"
                  onClick={() => {
                    setKitchenMode(false);
                    setSelectedPortal(role);
                  }}
                  className={`h-10 rounded-md border px-3 text-xs font-semibold transition-colors ${
                    active
                      ? "border-brand-blue bg-brand-blue text-white"
                      : "border-brand-border bg-white text-brand-navy hover:bg-brand-surface"
                  }`}
                >
                  {role.replace("_", " ")}
                </button>
              );
            })}
            <button
              type="button"
              onClick={() => setKitchenMode(true)}
              className={`col-span-2 flex h-10 items-center justify-center gap-2 border px-3 text-xs font-semibold transition-colors ${
                kitchenMode
                  ? "border-brand-blue bg-brand-blue text-white"
                  : "border-brand-border bg-brand-surface text-brand-navy hover:border-brand-blue"
              }`}
            >
              <ChefHat className="h-4 w-4" aria-hidden="true" />
              KITCHEN DISPLAY (KDS)
            </button>
          </div>
          <p className="mt-2 text-xs text-brand-muted">
            {kitchenMode
              ? "Separate fullscreen Kitchen Display screen for orders and prep timers (Manager or Owner login)."
              : PORTAL_DESCRIPTIONS[selectedPortal]}
          </p>

          {error ? (
            <div
              role="alert"
              className="mt-5 flex items-start gap-2.5 rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800"
            >
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-brand-error" aria-hidden="true" />
              <span>{error}</span>
            </div>
          ) : null}

          <form onSubmit={(e) => void handleSubmit(e)} className="mt-5 space-y-4">
            <div>
              <label htmlFor="login-email" className="block text-xs font-medium text-brand-navy">
                Email Address
              </label>
              <input
                id="login-email"
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="mt-1.5 h-11 w-full rounded-md border border-brand-border bg-white px-3 text-sm text-brand-navy focus:border-brand-blue focus:outline-none"
              />
            </div>

            <div>
              <div className="flex items-center justify-between">
                <label
                  htmlFor="login-password"
                  className="block text-xs font-medium text-brand-navy"
                >
                  Password
                </label>
                <Link
                  href="/forgot-password"
                  className="text-xs font-medium text-brand-blue hover:underline"
                >
                  Forgot password?
                </Link>
              </div>
              <input
                id="login-password"
                type="password"
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="mt-1.5 h-11 w-full rounded-md border border-brand-border bg-white px-3 text-sm text-brand-navy focus:border-brand-blue focus:outline-none"
              />
            </div>

            <Button type="submit" className="w-full" disabled={submitting}>
              {submitting ? "Signing in..." : "Sign In to Portal"}
            </Button>
          </form>

          <p className="mt-5 text-center text-sm text-brand-muted">
            New to {DINEOS_BRAND.name}?{" "}
            <Link href="/onboard" className="font-medium text-brand-blue hover:underline">
              Onboard your restaurant
            </Link>
          </p>
        </div>
      </main>
    </div>
  );
}
