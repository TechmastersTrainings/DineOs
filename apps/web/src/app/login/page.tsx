"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { ShieldCheck, Utensils } from "lucide-react";
import { Alert, Button, Card } from "@/components/ui";
import { apiFetch, warmBackend } from "@/lib/api";
import { portalPathForRole } from "@/lib/portal";
import { AuthUser, useAuthStore } from "@/stores/auth";

const loginSchema = z.object({
  email: z.string().email("Enter a valid email address"),
  password: z.string().min(1, "Password is required"),
});

type LoginForm = z.infer<typeof loginSchema>;

export default function LoginPage() {
  const router = useRouter();
  const setSession = useAuthStore((s) => s.setSession);
  const [serverError, setServerError] = useState<string | null>(null);

  useEffect(() => {
    warmBackend();
  }, []);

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
        body: JSON.stringify({ ...values, portal: "ADMIN" }),
      });
      setSession(data.access_token, data);
      router.push(portalPathForRole(data.role));
    } catch (err) {
      setServerError(err instanceof Error ? err.message : "Login failed");
    }
  };

  return (
    <div className="min-h-screen grid lg:grid-cols-2 bg-[#F7F4EE]">
      <div className="hidden lg:flex flex-col justify-between bg-[#171614] p-12 text-[#F7F4EE]">
        <Link href="/" className="inline-flex items-center gap-2.5 text-xl font-bold">
          <span className="flex h-9 w-9 items-center justify-center rounded-md bg-[#2E332F]">
            <Utensils className="h-4 w-4 text-[#C84B31]" />
          </span>
          DineOS
        </Link>

        <div className="max-w-md space-y-5">
          <span className="inline-block rounded border border-[#1E293B] px-3 py-1 text-xs font-semibold text-[#94A3B8]">
            Role-Routed Workspace Access
          </span>
          <h1 className="font-serif text-4xl font-semibold leading-tight text-white">
            Every Table. Every Order. One Platform.
          </h1>
          <p className="text-sm leading-relaxed text-[#E4DFD5]/80">
            Sign in once—DineOS automatically routes Owners, Waiters, Kitchen Staff, Cashiers, and Platform Admins to
            their dedicated, isolated portal.
          </p>
          <div className="space-y-2 pt-2 text-xs text-[#E4DFD5]">
            <div className="flex items-center gap-2"><ShieldCheck className="h-4 w-4 text-[#059669]" /> Owners &amp; Managers → Admin Dashboard</div>
            <div className="flex items-center gap-2"><ShieldCheck className="h-4 w-4 text-[#059669]" /> Waiters → Waiter Control Centre</div>
            <div className="flex items-center gap-2"><ShieldCheck className="h-4 w-4 text-[#059669]" /> Kitchen Staff → Kitchen Display (KDS)</div>
            <div className="flex items-center gap-2"><ShieldCheck className="h-4 w-4 text-[#059669]" /> Cashiers → POS &amp; GST Billing</div>
          </div>
        </div>

        <p className="text-xs text-[#94A3B8]">A Product of Techmasters Innovations Pvt Ltd</p>
      </div>

      <div className="flex flex-col justify-between px-6 py-12">
        <div className="lg:hidden text-center">
          <Link href="/" className="text-xl font-bold text-[#171614]">DineOS</Link>
        </div>

        <div className="mx-auto w-full max-w-md my-auto">
          <div className="mb-6">
            <h2 className="font-serif text-3xl font-semibold text-[#171614]">Sign in to DineOS</h2>
            <p className="mt-1 text-sm text-[#615D56]">Enter your restaurant or staff credentials</p>
          </div>

          <Card className="p-6">
            <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
              {serverError && <Alert type="error" message={serverError} />}

              <div>
                <label className="mb-1.5 block text-xs font-semibold text-[#171614]">Email Address</label>
                <input
                  type="email"
                  {...register("email")}
                  placeholder="staff@restaurant.in"
                  className="h-10 w-full rounded-md border border-[#CBD5E1] bg-white px-3 text-sm focus:border-[#059669] focus:outline-none"
                />
                {errors.email && <p className="mt-1 text-xs text-[#DC2626]">{errors.email.message}</p>}
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-semibold text-[#171614]">Password</label>
                <input
                  type="password"
                  {...register("password")}
                  placeholder="••••••••"
                  className="h-10 w-full rounded-md border border-[#CBD5E1] bg-white px-3 text-sm focus:border-[#059669] focus:outline-none"
                />
                {errors.password && <p className="mt-1 text-xs text-[#DC2626]">{errors.password.message}</p>}
              </div>

              <Button type="submit" loading={isSubmitting} size="lg" className="w-full">
                Sign In to Portal
              </Button>
            </form>

            <div className="mt-4 rounded-md bg-[#F7F4EE] p-3 text-xs text-[#615D56]">
              <strong className="text-[#171614]">Staff Portals (Separate Login):</strong>{" "}
              <Link href="/waiter/login" className="font-semibold text-[#C84B31] hover:underline">Waiter Login</Link> •{" "}
              <Link href="/kds/login" className="font-semibold text-[#C84B31] hover:underline">Kitchen Login</Link> •{" "}
              <Link href="/pos/login" className="font-semibold text-[#C84B31] hover:underline">Cashier Login</Link>
            </div>

            <p className="mt-4 text-center text-xs text-[#615D56]">
              New restaurant?{" "}
              <Link href="/get-started" className="font-semibold text-[#C84B31] hover:underline">
                Onboard on DineOS
              </Link>
            </p>
          </Card>
        </div>

        <p className="text-center text-xs text-[#615D56] lg:hidden">A Product of Techmasters Innovations Pvt Ltd</p>
      </div>
    </div>
  );
}
