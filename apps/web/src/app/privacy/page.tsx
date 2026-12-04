import { PublicFooter, PublicHeader } from "@/components/public-chrome";
import { Card } from "@/components/ui";

export default function PrivacyPage() {
  return (
    <div className="min-h-screen flex flex-col bg-[#F7F4EE]">
      <PublicHeader />
      <main className="mx-auto flex-1 max-w-4xl px-6 py-14">
        <h1 className="font-serif text-4xl font-semibold">Privacy Policy</h1>
        <Card className="mt-6 space-y-3 text-sm text-[#615D56]">
          <p>Techmasters Innovations Pvt Ltd processes restaurant operational data with strict multi-tenant isolation in alignment with applicable Indian data protection standards (DPDP Act).</p>
          <p>Customer QR table sessions require no app installation or personal account creation. Payment verification is performed server-side via Razorpay without storing raw card credentials.</p>
        </Card>
      </main>
      <PublicFooter />
    </div>
  );
}
