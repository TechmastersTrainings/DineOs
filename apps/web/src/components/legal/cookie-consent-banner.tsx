"use client";

import { useEffect, useState } from "react";
import Link from "next/link";

const CONSENT_KEY = "dineos_cookie_consent_v1";

export function CookieConsentBanner() {
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    try {
      const saved = window.localStorage.getItem(CONSENT_KEY);
      if (!saved) {
        setVisible(true);
      }
    } catch {
      // If storage is unavailable, avoid breaking rendering
    }
  }, []);

  function saveChoice(choice: "essential" | "all") {
    try {
      window.localStorage.setItem(
        CONSENT_KEY,
        JSON.stringify({ choice, savedAt: new Date().toISOString() }),
      );
    } catch {
      // ignore storage errors
    }
    setVisible(false);
  }

  if (!visible) return null;

  return (
    <div
      role="region"
      aria-label="Cookie consent"
      className="fixed bottom-0 left-0 right-0 z-50 border-t border-brand-border bg-white shadow-sm"
    >
      <div className="mx-auto flex max-w-6xl flex-col gap-4 px-4 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-6">
        <p className="text-sm leading-relaxed text-brand-muted">
          DineOS uses strictly necessary cookies for secure sign-in sessions and optional
          preferences. We do not sell personal data or run third-party advertising trackers. Read
          our{" "}
          <Link href="/cookie-policy" className="font-medium text-brand-blue hover:underline">
            Cookie Policy
          </Link>
          .
        </p>
        <div className="flex shrink-0 flex-wrap gap-2">
          <button
            type="button"
            onClick={() => saveChoice("essential")}
            className="inline-flex h-10 items-center justify-center rounded-md border border-brand-border bg-white px-4 text-sm font-medium text-brand-navy transition-colors hover:bg-brand-surface"
          >
            Essential Only
          </button>
          <button
            type="button"
            onClick={() => saveChoice("all")}
            className="inline-flex h-10 items-center justify-center rounded-md bg-brand-blue px-4 text-sm font-medium text-white transition-colors hover:bg-brand-blue-hover"
          >
            Accept All
          </button>
        </div>
      </div>
    </div>
  );
}
