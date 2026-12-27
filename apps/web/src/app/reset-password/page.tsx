"use client";

import { Suspense, useState, type FormEvent } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { CheckCircle2, ShieldAlert } from "lucide-react";
import { DINEOS_BRAND } from "@dineos/shared";
import { Button } from "@/components/ui/button";
import { apiRequest, type MessageResponse } from "@/lib/api-client";

function ResetPasswordForm() {
  const params = useSearchParams();
  const initialToken = params.get("token") ?? "";

  const [token, setToken] = useState(initialToken);
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setSuccessMessage(null);
    setErrorMessage(null);

    if (newPassword !== confirmPassword) {
      setErrorMessage("Passwords do not match.");
      return;
    }

    setSubmitting(true);
    try {
      const response = await apiRequest<MessageResponse>("/auth/reset-password", {
        method: "POST",
        body: JSON.stringify({
          token,
          new_password: newPassword,
        }),
      });
      setSuccessMessage(response.message);
      setNewPassword("");
      setConfirmPassword("");
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Unable to reset password.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="w-full max-w-md rounded-lg border border-brand-border bg-white p-6 sm:p-8">
      <h1 className="text-2xl font-semibold tracking-tight text-brand-navy">
        Set a new password
      </h1>
      <p className="mt-2 text-sm text-brand-muted">
        Use at least 10 characters with an uppercase letter, a lowercase letter, and a number.
      </p>

      {successMessage ? (
        <div
          role="status"
          className="mt-5 flex items-start gap-2.5 rounded-md border border-green-200 bg-green-50 px-4 py-3 text-sm text-green-800"
        >
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-brand-success" />
          <span>
            {successMessage}{" "}
            <Link href="/login" className="font-semibold underline">
              Sign in now
            </Link>
          </span>
        </div>
      ) : null}

      {errorMessage ? (
        <div
          role="alert"
          className="mt-5 flex items-start gap-2.5 rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800"
        >
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-brand-error" />
          <span>{errorMessage}</span>
        </div>
      ) : null}

      <form onSubmit={(e) => void handleSubmit(e)} className="mt-5 space-y-4">
        <div>
          <label htmlFor="reset-token" className="block text-xs font-medium text-brand-navy">
            Reset Token
          </label>
          <input
            id="reset-token"
            required
            value={token}
            onChange={(e) => setToken(e.target.value)}
            className="mt-1.5 h-11 w-full rounded-md border border-brand-border bg-white px-3 text-sm text-brand-navy focus:border-brand-blue focus:outline-none"
          />
        </div>
        <div>
          <label htmlFor="reset-new-password" className="block text-xs font-medium text-brand-navy">
            New Password
          </label>
          <input
            id="reset-new-password"
            type="password"
            required
            minLength={10}
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
            className="mt-1.5 h-11 w-full rounded-md border border-brand-border bg-white px-3 text-sm text-brand-navy focus:border-brand-blue focus:outline-none"
          />
        </div>
        <div>
          <label
            htmlFor="reset-confirm-password"
            className="block text-xs font-medium text-brand-navy"
          >
            Confirm New Password
          </label>
          <input
            id="reset-confirm-password"
            type="password"
            required
            minLength={10}
            value={confirmPassword}
            onChange={(e) => setConfirmPassword(e.target.value)}
            className="mt-1.5 h-11 w-full rounded-md border border-brand-border bg-white px-3 text-sm text-brand-navy focus:border-brand-blue focus:outline-none"
          />
        </div>
        <Button type="submit" className="w-full" disabled={submitting}>
          {submitting ? "Updating Password..." : "Update Password"}
        </Button>
      </form>
    </div>
  );
}

export default function ResetPasswordPage() {
  return (
    <div className="flex min-h-screen flex-col bg-brand-surface">
      <header className="border-b border-brand-border bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-4 sm:px-6">
          <Link href="/" className="inline-flex items-center gap-2.5 text-brand-navy">
            <span className="flex h-8 w-8 items-center justify-center rounded-md bg-brand-navy text-sm font-bold text-white">
              D
            </span>
            <span className="text-base font-semibold tracking-tight">{DINEOS_BRAND.name}</span>
          </Link>
          <Link href="/login" className="text-sm font-medium text-brand-blue hover:underline">
            Back to Sign In
          </Link>
        </div>
      </header>

      <main
        id="main-content"
        className="flex flex-1 items-center justify-center px-4 py-12 sm:px-6"
      >
        <Suspense
          fallback={
            <div className="rounded-md border border-brand-border bg-white px-6 py-4 text-sm text-brand-muted">
              Loading reset form...
            </div>
          }
        >
          <ResetPasswordForm />
        </Suspense>
      </main>
    </div>
  );
}
