"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import {
  ArrowRight,
  ChefHat,
  CreditCard,
  Eye,
  EyeOff,
  Lock,
  Mail,
  ShieldCheck,
  Utensils,
} from "lucide-react";
import { Alert, Button, Card } from "@/components/ui";
import { apiFetch, warmBackend } from "@/lib/api";
import { AuthUser, useAuthStore } from "@/stores/auth";

const loginSchema = z.object({
  email: z.string().email("Enter a valid email address"),
  password: z.string().min(1, "Password is required"),
});

type LoginForm = z.infer<typeof loginSchema>;

const PORTAL_META: Record<
  "ADMIN" | "WAITER" | "KITCHEN" | "CASHIER",
  {
    badge: string;
    headline: string;
    highlights: string[];
    icon: typeof Utensils;
  }
> = {
  WAITER: {
    badge: "Floor & Service Portal",
    headline: "Review shared carts, serve tables, and collect UPI or cash payments in seconds.",
    highlights: ["Live table & cart alerts", "1-tap Kitchen dispatch", "Instant UPI & Cash billing"],
    icon: Utensils,
  },
  KITCHEN: {
    badge: "Kitchen Display System",
    headline: "Track live order rounds, prep timers, and fire dishes to the pass on time.",
    highlights: ["Real-time WebSocket tickets", "SLA prep-time escalation", "1-tap Ready notifications"],
    icon: ChefHat,
  },
  CASHIER: {
    badge: "Billing & Settlement",
    headline: "Consolidated GST invoicing, split payments, and end-of-shift reconciliation.",
    highlights: ["Automated CGST + SGST", "UPI & Cash tracking", "Instant bill receipts"],
    icon: CreditCard,
  },
  ADMIN: {
    badge: "Restaurant Governance",
    headline: "Manage menus, live QR tables, staff accounts, and real-time analytics.",
    highlights: ["Permanent DINE-REST ID", "Role-based staff codes", "Live revenue & bills"],
    icon: ShieldCheck,
  },
};

export function PortalLogin({
  portal,
  title,
  subtitle,
  redirectTo,
  dark = false,
}: {
  portal: "ADMIN" | "WAITER" | "KITCHEN" | "CASHIER";
  title: string;
  subtitle: string;
  redirectTo: string;
  dark?: boolean;
}) {
  const router = useRouter();
  const setSession = useAuthStore((s) => s.setSession);
  const [serverError, setServerError] = useState<string | null>(null);
  const [showPassword, setShowPassword] = useState(false);

  useEffect(() => {
    warmBackend();
  }, []);

  const meta = PORTAL_META[portal];
  const PortalIcon = meta.icon;

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginForm>({ resolver: zodResolver(loginSchema) });

  const onSubmit = async (values: LoginForm) => {
    setServerError(null);
    try {
      const data = await apiFetch<{ access_token: string } & AuthUser>("/auth/login", {
        method: "POST",
        body: JSON.stringify({ ...values, portal }),
      });
      setSession(data.access_token, data);
      router.push(redirectTo);
    } catch (err) {
      setServerError(err instanceof Error ? err.message : "Login failed");
    }
  };

  return (
    <div className={`min-h-screen grid lg:grid-cols-2 ${dark ? "bg-[#070B14] text-white" : "bg-[#F7F4EE] text-[#171614]"}`}>
      {/* Left Brand & Live Portal Showcase */}
      <div className="relative hidden lg:flex flex-col justify-between overflow-hidden bg-[#171614] p-10 text-white">
        <div className="pointer-events-none absolute -top-24 -left-24 h-96 w-96 rounded-full bg-[#C84B31]/20 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-24 -right-24 h-96 w-96 rounded-full bg-[#059669]/25 blur-3xl" />

        <div className="relative z-10 flex items-center justify-between">
          <Link href="/" className="inline-flex items-center gap-2.5 text-xl font-bold">
            <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-[#2E332F] border border-[#1E293B]">
              <Utensils className="h-5 w-5 text-[#C84B31]" />
            </span>
            DineOS
          </Link>
          <span className="inline-flex items-center gap-1.5 rounded-full border border-[#1E293B] bg-[#2A2E2B] px-3 py-1 text-xs font-semibold text-[#6EE7B7]">
            <span className="h-2 w-2 rounded-full bg-[#34D399] animate-pulse" />
            Live Sync Ready
          </span>
        </div>

        <div className="relative z-10 max-w-md space-y-6">
          <div className="inline-flex items-center gap-2 rounded-full border border-[#C84B31]/40 bg-[#C84B31]/15 px-3.5 py-1 text-xs font-semibold text-[#FDBA74]">
            <PortalIcon className="h-3.5 w-3.5" />
            {meta.badge}
          </div>
          <h2 className="font-serif text-4xl font-semibold leading-tight tracking-tight">
            {meta.headline}
          </h2>
          <div className="space-y-3 rounded-xl border border-[#1E293B] bg-[#262A27]/90 p-5 animate-float-slow">
            {meta.highlights.map((item) => (
              <div key={item} className="flex items-center gap-3 text-sm text-[#E4DFD5]">
                <span className="h-2 w-2 rounded-full bg-[#C84B31]" />
                {item}
              </div>
            ))}
          </div>
        </div>

        <div className="relative z-10 flex items-center justify-between text-xs text-[#94A3B8]">
          <span>A Product of Techmasters Innovations Pvt Ltd</span>
          <div className="flex gap-3">
            <Link href="/waiter/login" className="hover:text-white">Waiter</Link>
            <Link href="/kds/login" className="hover:text-white">Kitchen</Link>
            <Link href="/login" className="hover:text-white">Owner</Link>
          </div>
        </div>
      </div>

      {/* Right Login Form */}
      <div className="flex flex-col justify-between px-6 py-10 sm:px-12">
        <div className="flex items-center justify-between lg:hidden">
          <Link href="/" className="inline-flex items-center gap-2 text-lg font-bold">
            <span className="flex h-8 w-8 items-center justify-center rounded-md bg-[#171614] border border-[#1E293B]">
              <Utensils className="h-4 w-4 text-[#C84B31]" />
            </span>
            DineOS
          </Link>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-[#ECFDF5] px-2.5 py-1 text-[11px] font-semibold text-[#059669]">
            <span className="h-1.5 w-1.5 rounded-full bg-[#059669] animate-pulse" />
            {meta.badge}
          </span>
        </div>

        <div className="mx-auto my-auto w-full max-w-md animate-fade-up">
          <div className="mb-6">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-[#E4DFD5] bg-white px-3 py-1 text-xs font-semibold text-[#059669]">
              <PortalIcon className="h-3.5 w-3.5 text-[#C84B31]" />
              {meta.badge}
            </span>
            <h1 className="mt-4 font-serif text-3xl font-semibold tracking-tight">{title}</h1>
            <p className={`mt-1.5 text-sm ${dark ? "text-[#94A3B8]" : "text-[#615D56]"}`}>{subtitle}</p>
          </div>

          <Card className="p-6 sm:p-7 text-[#171614] shadow-[0_12px_32px_rgba(32,35,33,0.06)]">
            <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
              {serverError && <Alert type="error" message={serverError} />}

              <div>
                <label className="mb-1.5 block text-xs font-semibold text-[#171614]">Staff Email</label>
                <div className="relative">
                  <Mail className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[#94A3B8]" />
                  <input
                    type="email"
                    {...register("email")}
                    placeholder="staff@restaurant.in"
                    className="h-10 w-full rounded-md border border-[#CBD5E1] bg-white pl-9 pr-3 text-sm transition-colors focus:border-[#C84B31] focus:outline-none"
                  />
                </div>
                {errors.email && <p className="mt-1 text-xs text-[#DC2626]">{errors.email.message}</p>}
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-semibold text-[#171614]">Password</label>
                <div className="relative">
                  <Lock className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[#94A3B8]" />
                  <input
                    type={showPassword ? "text" : "password"}
                    {...register("password")}
                    placeholder="••••••••"
                    className="h-10 w-full rounded-md border border-[#CBD5E1] bg-white pl-9 pr-10 text-sm transition-colors focus:border-[#C84B31] focus:outline-none"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((v) => !v)}
                    className="absolute right-2.5 top-2.5 rounded p-0.5 text-[#615D56] hover:text-[#171614]"
                    aria-label={showPassword ? "Hide password" : "Show password"}
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
                {errors.password && <p className="mt-1 text-xs text-[#DC2626]">{errors.password.message}</p>}
              </div>

              <Button type="submit" loading={isSubmitting} size="lg" className="w-full">
                Sign In to {portal === "ADMIN" ? "Dashboard" : portal.charAt(0) + portal.slice(1).toLowerCase()}
                <ArrowRight className="h-4 w-4" />
              </Button>
            </form>

            <div className="mt-5 border-t border-[#E4DFD5] pt-4 text-center text-xs text-[#615D56]">
              Credentials are created by your Restaurant Admin in <strong>Staff Accounts</strong>.
            </div>
          </Card>

          <div className="mt-5 flex flex-wrap items-center justify-center gap-3 text-xs text-[#615D56]">
            <span>Switch portal:</span>
            <Link href="/waiter/login" className="font-semibold hover:text-[#C84B31]">Waiter</Link>
            <span>•</span>
            <Link href="/kds/login" className="font-semibold hover:text-[#C84B31]">Kitchen (KDS)</Link>
            <span>•</span>
            <Link href="/login" className="font-semibold hover:text-[#C84B31]">Owner / Admin</Link>
          </div>
        </div>

        <p className="text-center text-xs text-[#94A3B8] lg:hidden">A Product of Techmasters Innovations Pvt Ltd</p>
      </div>
    </div>
  );
}
