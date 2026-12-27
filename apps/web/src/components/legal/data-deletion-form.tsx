"use client";

import { useState } from "react";
import { publicEnv } from "@/lib/env";

export function DataDeletionForm() {
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [restaurantName, setRestaurantName] = useState("");
  const [reason, setReason] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const [status, setStatus] = useState<"idle" | "error" | "success">("idle");
  const [message, setMessage] = useState("");

  function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!fullName.trim() || !email.trim()) {
      setStatus("error");
      setMessage("Please enter your full name and account email address.");
      return;
    }
    if (!confirmed) {
      setStatus("error");
      setMessage("Please confirm that you understand financial audit records may be retained as required by law.");
      return;
    }

    const subject = encodeURIComponent(`DineOS Data Deletion Request — ${email.trim()}`);
    const body = encodeURIComponent(
      [
        `Full Name: ${fullName.trim()}`,
        `Account Email: ${email.trim()}`,
        `Restaurant (optional): ${restaurantName.trim() || "N/A"}`,
        `Details: ${reason.trim() || "Please delete my personal data associated with this account."}`,
      ].join("\n"),
    );

    setStatus("success");
    setMessage(
      `Your deletion request has been prepared. Send it to ${publicEnv.NEXT_PUBLIC_SUPPORT_EMAIL} via your email client, and our privacy team will respond within 7 business days.`,
    );
    window.location.href = `mailto:${publicEnv.NEXT_PUBLIC_SUPPORT_EMAIL}?subject=${subject}&body=${body}`;
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-5" noValidate>
      <div>
        <label htmlFor="del-name" className="block text-sm font-medium text-brand-navy">
          Full Name *
        </label>
        <input
          id="del-name"
          type="text"
          required
          value={fullName}
          onChange={(e) => setFullName(e.target.value)}
          className="mt-1.5 h-11 w-full rounded-md border border-brand-border bg-white px-3 text-sm text-brand-navy focus:border-brand-blue focus:outline-none focus:ring-2 focus:ring-brand-blue/20"
        />
      </div>

      <div>
        <label htmlFor="del-email" className="block text-sm font-medium text-brand-navy">
          Email Address *
        </label>
        <input
          id="del-email"
          type="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          className="mt-1.5 h-11 w-full rounded-md border border-brand-border bg-white px-3 text-sm text-brand-navy focus:border-brand-blue focus:outline-none focus:ring-2 focus:ring-brand-blue/20"
        />
      </div>

      <div>
        <label htmlFor="del-rest" className="block text-sm font-medium text-brand-navy">
          Restaurant Name (optional)
        </label>
        <input
          id="del-rest"
          type="text"
          value={restaurantName}
          onChange={(e) => setRestaurantName(e.target.value)}
          className="mt-1.5 h-11 w-full rounded-md border border-brand-border bg-white px-3 text-sm text-brand-navy focus:border-brand-blue focus:outline-none focus:ring-2 focus:ring-brand-blue/20"
        />
      </div>

      <div>
        <label htmlFor="del-reason" className="block text-sm font-medium text-brand-navy">
          Request Details (optional)
        </label>
        <textarea
          id="del-reason"
          rows={3}
          value={reason}
          onChange={(e) => setReason(e.target.value)}
          className="mt-1.5 w-full rounded-md border border-brand-border bg-white px-3 py-2 text-sm text-brand-navy focus:border-brand-blue focus:outline-none focus:ring-2 focus:ring-brand-blue/20"
        />
      </div>

      <label className="flex items-start gap-3 text-sm text-brand-muted">
        <input
          type="checkbox"
          checked={confirmed}
          onChange={(e) => setConfirmed(e.target.checked)}
          className="mt-1 h-4 w-4 rounded border-brand-border accent-brand-blue"
        />
        <span>
          I confirm this request is for my own data. I understand statutory tax invoices and
          immutable security audit logs may be retained as required under applicable Indian law.
        </span>
      </label>

      {status === "error" ? (
        <div
          role="alert"
          className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
        >
          {message}
        </div>
      ) : null}

      {status === "success" ? (
        <div
          role="status"
          className="rounded-md border border-green-200 bg-green-50 px-4 py-3 text-sm text-green-800"
        >
          {message}
        </div>
      ) : null}

      <button
        type="submit"
        className="inline-flex h-11 items-center justify-center rounded-md bg-brand-blue px-5 text-sm font-medium text-white transition-colors hover:bg-brand-blue-hover"
      >
        Request Data Deletion
      </button>
    </form>
  );
}
