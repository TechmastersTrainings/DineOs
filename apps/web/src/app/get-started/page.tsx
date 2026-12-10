"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Check, Utensils } from "lucide-react";
import { Alert, Button, Card } from "@/components/ui";
import { apiFetch, warmBackend } from "@/lib/api";
import { AuthUser, useAuthStore } from "@/stores/auth";

const onboardSchema = z.object({
  restaurant_name: z.string().min(2, "Restaurant name is required"),
  branch_name: z.string().min(2, "Primary branch name is required"),
  branch_city: z.string().optional(),
  owner_name: z.string().min(2, "Owner name is required"),
  owner_email: z.string().email("Valid email required"),
  owner_phone: z.string().optional(),
  password: z.string().min(8, "Password must be at least 8 characters"),
});

type OnboardForm = z.infer<typeof onboardSchema>;

export default function GetStartedPage() {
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
  } = useForm<OnboardForm>({
    resolver: zodResolver(onboardSchema),
    defaultValues: { branch_name: "Main Branch" },
  });

  const onSubmit = async (values: OnboardForm) => {
    setServerError(null);
    try {
      const data = await apiFetch<{ access_token: string } & AuthUser>("/auth/onboard", {
        method: "POST",
        body: JSON.stringify(values),
      });
      setSession(data.access_token, data);
      router.push("/dashboard");
    } catch (err) {
      setServerError(err instanceof Error ? err.message : "Onboarding failed");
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
          <span className="inline-block rounded border border-[#1E293B] px-3 py-1 text-xs font-semibold text-[#C84B31]">
            2-Minute Onboarding
          </span>
          <h1 className="font-serif text-4xl font-semibold leading-tight text-white">
            Launch your restaurant operating system.
          </h1>
          <ul className="space-y-2.5 text-sm text-[#E4DFD5]">
            <li className="flex items-center gap-2"><Check className="h-4 w-4 text-[#059669]" /> Instant isolated tenant workspace &amp; primary branch</li>
            <li className="flex items-center gap-2"><Check className="h-4 w-4 text-[#059669]" /> Downloadable live table QR codes &amp; shared carts</li>
            <li className="flex items-center gap-2"><Check className="h-4 w-4 text-[#059669]" /> Separate staff portals for Waiter &amp; Kitchen</li>
          </ul>
          <div className="rounded-lg border border-white/15 bg-white/5 px-4 py-3 text-xs text-[#E4DFD5]">
            <strong className="text-white">DineOS All-Access:</strong> ₹1,499/- for first month &amp; onboarding, then ₹999/month.
          </div>
        </div>

        <p className="text-xs text-[#94A3B8]">A Product of Techmasters Innovations Pvt Ltd</p>
      </div>

      <div className="flex flex-col justify-between px-6 py-10">
        <div className="mx-auto w-full max-w-lg my-auto">
          <div className="mb-6">
            <h2 className="font-serif text-3xl font-semibold text-[#171614]">Create Restaurant Account</h2>
            <p className="mt-1 text-sm text-[#615D56]">Set up your Owner account and primary branch</p>
          </div>

          <Card className="p-6">
            <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
              {serverError && <Alert type="error" message={serverError} />}

              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1.5 block text-xs font-semibold">Restaurant Name</label>
                  <input
                    {...register("restaurant_name")}
                    placeholder="Cafe Aroma"
                    className="h-10 w-full rounded-md border border-[#CBD5E1] bg-white px-3 text-sm focus:border-[#059669] focus:outline-none"
                  />
                  {errors.restaurant_name && <p className="mt-1 text-xs text-[#DC2626]">{errors.restaurant_name.message}</p>}
                </div>

                <div>
                  <label className="mb-1.5 block text-xs font-semibold">Primary Branch</label>
                  <input
                    {...register("branch_name")}
                    className="h-10 w-full rounded-md border border-[#CBD5E1] bg-white px-3 text-sm focus:border-[#059669] focus:outline-none"
                  />
                  {errors.branch_name && <p className="mt-1 text-xs text-[#DC2626]">{errors.branch_name.message}</p>}
                </div>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1.5 block text-xs font-semibold">City</label>
                  <input
                    {...register("branch_city")}
                    placeholder="Bengaluru"
                    className="h-10 w-full rounded-md border border-[#CBD5E1] bg-white px-3 text-sm focus:border-[#059669] focus:outline-none"
                  />
                </div>

                <div>
                  <label className="mb-1.5 block text-xs font-semibold">Owner Full Name</label>
                  <input
                    {...register("owner_name")}
                    placeholder="Aarav Mehta"
                    className="h-10 w-full rounded-md border border-[#CBD5E1] bg-white px-3 text-sm focus:border-[#059669] focus:outline-none"
                  />
                  {errors.owner_name && <p className="mt-1 text-xs text-[#DC2626]">{errors.owner_name.message}</p>}
                </div>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1.5 block text-xs font-semibold">Work Email</label>
                  <input
                    type="email"
                    {...register("owner_email")}
                    placeholder="owner@cafearoma.in"
                    className="h-10 w-full rounded-md border border-[#CBD5E1] bg-white px-3 text-sm focus:border-[#059669] focus:outline-none"
                  />
                  {errors.owner_email && <p className="mt-1 text-xs text-[#DC2626]">{errors.owner_email.message}</p>}
                </div>

                <div>
                  <label className="mb-1.5 block text-xs font-semibold">Password</label>
                  <input
                    type="password"
                    {...register("password")}
                    placeholder="Min 8 characters"
                    className="h-10 w-full rounded-md border border-[#CBD5E1] bg-white px-3 text-sm focus:border-[#059669] focus:outline-none"
                  />
                  {errors.password && <p className="mt-1 text-xs text-[#DC2626]">{errors.password.message}</p>}
                </div>
              </div>

              <Button type="submit" loading={isSubmitting} size="lg" className="w-full">
                Create Restaurant Workspace
              </Button>
            </form>

            <p className="mt-5 text-center text-xs text-[#615D56]">
              Already registered?{" "}
              <Link href="/login" className="font-semibold text-[#C84B31] hover:underline">
                Sign in
              </Link>
            </p>
          </Card>
        </div>
      </div>
    </div>
  );
}
