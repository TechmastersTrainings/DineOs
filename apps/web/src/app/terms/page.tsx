import { PublicFooter, PublicHeader } from "@/components/public-chrome";
import { Card } from "@/components/ui";

export default function TermsPage() {
  return (
    <div className="min-h-screen flex flex-col bg-[#F8F6F1]">
      <PublicHeader />
      <main className="mx-auto flex-1 max-w-4xl px-6 py-14">
        <h1 className="font-serif text-4xl font-semibold">Terms &amp; Conditions</h1>
        <Card className="mt-6 space-y-3 text-sm text-[#747A75]">
          <p>DineOS is a commercial SaaS platform provided by Techmasters Innovations Pvt Ltd. Restaurant tenants are responsible for menu pricing, GST tax configuration, and authorized staff role assignments.</p>
          <p>Subscription billing, refunds, and account deletion requests are governed by your active DineOS subscription agreement.</p>
        </Card>
      </main>
      <PublicFooter />
    </div>
  );
}
