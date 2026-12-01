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
  primary: "bg-[#C76E4A] text-white hover:bg-[#B45D3A] border-transparent shadow-[0_1px_2px_rgba(199,110,74,0.25)]",
  secondary: "bg-[#202321] text-white hover:bg-[#323633] border-transparent",
  outline: "bg-white text-[#202321] border-[#E9E5DC] hover:bg-[#F8F6F1]",
  olive: "bg-[#566B52] text-white hover:bg-[#475A44] border-transparent",
  danger: "bg-[#C6534B] text-white hover:bg-[#B0453E] border-transparent",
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
      className={`inline-flex items-center justify-center gap-2 rounded-md border font-semibold transition-all duration-150 active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C76E4A]/40 disabled:opacity-60 disabled:cursor-not-allowed ${VARIANT_CLASSES[variant]} ${SIZE_CLASSES[size]} ${className}`}
      {...props}
    >
      {loading && <Loader2 className="h-4 w-4 animate-spin" />}
      {children}
    </button>
  );
}

export function Card({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return (
    <div className={`rounded-xl border border-[#E9E5DC] bg-white p-5 shadow-[0_2px_12px_rgba(32,35,33,0.04)] transition-all duration-200 ${className}`}>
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
    success: "bg-[#EDF6F1] text-[#32845B] border border-[#C8E4D4]",
    warning: "bg-[#FDF6E9] text-[#9E6E20] border border-[#F0DCB5]",
    error: "bg-[#FBEFEE] text-[#C6534B] border border-[#ECC6C3]",
    info: "bg-[#EEF4F8] text-[#537C9D] border border-[#CADCE9]",
    neutral: "bg-[#E9E5DC] text-[#202321] border border-[#DCD6CA]",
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
      className={`flex items-center justify-between gap-3 rounded-md border px-3.5 py-2.5 text-sm ${
        isError
          ? "border-[#E8C5C2] bg-[#FBEFEE] text-[#C6534B]"
          : "border-[#C2DFCE] bg-[#EDF6F1] text-[#32845B]"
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
    <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-[#87968A] bg-[#F8F6F1] px-6 py-10 text-center">
      <div className="mb-3 rounded-md bg-[#E9E5DC] p-2.5 text-[#202321]">
        <Inbox className="h-5 w-5" />
      </div>
      <h3 className="text-sm font-semibold text-[#202321]">{title}</h3>
      <p className="mt-1 max-w-sm text-xs text-[#747A75]">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
