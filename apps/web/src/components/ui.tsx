import React from "react";
import { AlertCircle, CheckCircle2, Inbox, Loader2 } from "lucide-react";

type ButtonVariant = "primary" | "secondary" | "outline" | "olive" | "danger";
type ButtonSize = "sm" | "md" | "lg";

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  loading?: boolean;
}

const VARIANT_CLASSES: Record<ButtonVariant, string> = {
  primary: "bg-[#C84B31] text-white hover:bg-[#A83B24] border-transparent shadow-xs",
  secondary: "bg-[#171614] text-white hover:bg-[#2E2B27] border-transparent",
  outline: "bg-white text-[#171614] border-[#E4DFD5] hover:bg-[#F7F4EE]",
  olive: "bg-[#2D6A4F] text-white hover:bg-[#23533D] border-transparent",
  danger: "bg-[#B91C1C] text-white hover:bg-[#991B1B] border-transparent",
};

const SIZE_CLASSES: Record<ButtonSize, string> = {
  sm: "px-3 py-1.5 text-xs",
  md: "px-4 py-2 text-sm",
  lg: "px-5 py-3 text-base",
};

export function Button({
  variant = "primary",
  size = "md",
  loading = false,
  disabled,
  className = "",
  children,
  ...props
}: ButtonProps) {
  return (
    <button
      disabled={disabled || loading}
      className={`inline-flex items-center justify-center gap-2 rounded-lg border font-semibold transition-colors duration-150 active:scale-[0.99] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C84B31]/40 disabled:cursor-not-allowed disabled:opacity-60 ${VARIANT_CLASSES[variant]} ${SIZE_CLASSES[size]} ${className}`}
      {...props}
    >
      {loading && <Loader2 className="h-4 w-4 animate-spin" />}
      {children}
    </button>
  );
}

export function Card({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return (
    <div className={`rounded-xl border border-[#E4DFD5] bg-white p-5 shadow-[0_1px_4px_rgba(23,22,20,0.04)] transition-colors duration-150 ${className}`}>
      {children}
    </div>
  );
}

export function Badge({
  children,
  tone = "neutral",
}: {
  children: React.ReactNode;
  tone?: "success" | "warning" | "error" | "info" | "neutral";
}) {
  const tones = {
    success: "bg-emerald-50 text-[#2D6A4F] border border-emerald-200",
    warning: "bg-amber-50 text-[#92400E] border border-amber-200",
    error: "bg-red-50 text-[#B91C1C] border border-red-200",
    info: "bg-sky-50 text-[#0369A1] border border-sky-200",
    neutral: "bg-[#F7F4EE] text-[#171614] border border-[#E4DFD5]",
  };
  return (
    <span className={`inline-flex items-center rounded px-2 py-0.5 text-xs font-semibold ${tones[tone]}`}>
      {children}
    </span>
  );
}

export function Alert({
  type,
  message,
  onRetry,
}: {
  type: "error" | "success";
  message: string;
  onRetry?: () => void;
}) {
  const isError = type === "error";
  return (
    <div
      role="alert"
      className={`flex items-center justify-between gap-3 rounded-lg border px-3.5 py-2.5 text-sm ${isError
        ? "border-red-200 bg-red-50 text-[#B91C1C]"
        : "border-emerald-200 bg-emerald-50 text-[#2D6A4F]"
        }`}
    >
      <div className="flex items-center gap-2">
        {isError ? <AlertCircle className="h-4 w-4 shrink-0" /> : <CheckCircle2 className="h-4 w-4 shrink-0" />}
        <span>{message}</span>
      </div>
      {onRetry && (
        <button onClick={onRetry} className="font-semibold underline">
          Retry
        </button>
      )}
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-[#D5CEC2] bg-[#F7F4EE] px-6 py-10 text-center">
      <div className="mb-3 rounded-lg bg-[#E4DFD5] p-2.5 text-[#171614]">
        <Inbox className="h-5 w-5" />
      </div>
      <h3 className="text-sm font-semibold text-[#171614]">{title}</h3>
      <p className="mt-1 max-w-sm text-xs text-[#615D56]">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
