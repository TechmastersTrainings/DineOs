"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Utensils } from "lucide-react";
import { Alert, Button, Card } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { AuthUser, useAuthStore } from "@/stores/auth";

const loginSchema = z.object({
  email: z.string().email("Enter a valid email address"),
  password: z.string().min(1, "Password is required"),
});

type LoginForm = z.infer<typeof loginSchema>;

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
    <div className={`min-h-screen flex flex-col justify-between px-4 py-12 ${dark ? "bg-[#171918] text-white" : "bg-[#F8F6F1] text-[#202321]"}`}>
      <div className="mx-auto w-full max-w-md my-auto">
        <div className="mb-6 text-center">
          <Link href="/" className="inline-flex items-center gap-2 text-xl font-bold">
            <span className="flex h-9 w-9 items-center justify-center rounded-md bg-[#202321] border border-[#3A3F3B]">
              <Utensils className="h-4 w-4 text-[#C76E4A]" />
            </span>
            DineOS
          </Link>
          <h1 className="mt-4 font-serif text-3xl font-semibold">{title}</h1>
          <p className={`mt-1 text-sm ${dark ? "text-[#87968A]" : "text-[#747A75]"}`}>{subtitle}</p>
        </div>

        <Card className="p-6 text-[#202321]">
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            {serverError && <Alert type="error" message={serverError} />}

            <div>
              <label className="mb-1.5 block text-xs font-semibold">Staff Email</label>
              <input
                type="email"
                {...register("email")}
                placeholder="staff@restaurant.in"
                className="h-10 w-full rounded-md border border-[#D5CFC4] bg-white px-3 text-sm focus:border-[#566B52] focus:outline-none"
              />
              {errors.email && <p className="mt-1 text-xs text-[#C6534B]">{errors.email.message}</p>}
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-semibold">Password</label>
              <input
                type="password"
                {...register("password")}
                placeholder="••••••••"
                className="h-10 w-full rounded-md border border-[#D5CFC4] bg-white px-3 text-sm focus:border-[#566B52] focus:outline-none"
              />
              {errors.password && <p className="mt-1 text-xs text-[#C6534B]">{errors.password.message}</p>}
            </div>

            <Button type="submit" loading={isSubmitting} size="lg" className="w-full">
              Sign In
            </Button>
          </form>
          <p className="mt-4 text-center text-xs text-[#747A75]">
            Credentials are created by your Restaurant Admin in Staff Accounts.
          </p>
        </Card>
      </div>

      <p className="text-center text-xs text-[#87968A]">A Product of Techmasters Innovations Pvt Ltd</p>
    </div>
  );
}
