"use client";

import type { ReactNode } from "react";
import { X, type LucideIcon } from "lucide-react";

interface SquareActionCardProps {
  icon: LucideIcon;
  title: string;
  subtitle?: string;
  badge?: string;
  badgeClassName?: string;
  dashed?: boolean;
  onClick: () => void;
}

export function SquareActionCard({
  icon: Icon,
  title,
  subtitle,
  badge,
  badgeClassName,
  dashed = false,
  onClick,
}: SquareActionCardProps) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`group flex aspect-square w-full flex-col items-center justify-center rounded-md border p-3 text-center transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-blue ${
        dashed
          ? "border-dashed border-brand-blue/50 bg-brand-surface hover:border-brand-blue hover:bg-white"
          : "border-brand-border bg-white hover:border-brand-blue hover:bg-brand-surface"
      }`}
    >
      <span
        className={`inline-flex h-10 w-10 items-center justify-center rounded-md border transition-colors ${
          dashed
            ? "border-brand-border bg-white text-brand-blue group-hover:bg-brand-blue group-hover:text-white"
            : "border-brand-border bg-brand-surface text-brand-blue group-hover:bg-white"
        }`}
      >
        <Icon className="h-5 w-5" aria-hidden="true" />
      </span>
      <span className="mt-2.5 text-sm font-semibold leading-snug text-brand-navy">{title}</span>
      {subtitle ? (
        <span className="mt-0.5 line-clamp-2 text-[11px] leading-tight text-brand-muted">
          {subtitle}
        </span>
      ) : null}
      {badge ? (
        <span
          className={`mt-2 rounded-md border px-2 py-0.5 text-[10px] font-semibold ${
            badgeClassName ?? "border-brand-border bg-brand-surface text-brand-navy"
          }`}
        >
          {badge}
        </span>
      ) : null}
    </button>
  );
}

interface CardModalProps {
  open: boolean;
  title: string;
  subtitle?: string;
  onClose: () => void;
  children: ReactNode;
  maxWidthClass?: string;
}

export function CardModal({
  open,
  title,
  subtitle,
  onClose,
  children,
  maxWidthClass = "max-w-lg",
}: CardModalProps) {
  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-end justify-center bg-black/40 p-0 sm:items-center sm:p-4"
      role="dialog"
      aria-modal="true"
      aria-label={title}
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        className={`pb-safe max-h-[90dvh] w-full overflow-y-auto border-t border-brand-border bg-white p-4 shadow-sm sm:border sm:p-6 ${maxWidthClass}`}
      >
        <div className="flex items-start justify-between gap-3 border-b border-brand-border pb-3">
          <div>
            <h3 className="text-base font-semibold text-brand-navy">{title}</h3>
            {subtitle ? <p className="mt-0.5 text-xs text-brand-muted">{subtitle}</p> : null}
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md p-1 text-brand-muted transition-colors hover:bg-brand-surface hover:text-brand-navy"
            aria-label="Close modal"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="mt-4">{children}</div>
      </div>
    </div>
  );
}
