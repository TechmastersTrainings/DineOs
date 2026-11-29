import { PublicFooter, PublicHeader } from "@/components/public-chrome";
import { Card } from "@/components/ui";

export default function ContactPage() {
  return (
    <div className="min-h-screen flex flex-col bg-[#F8F6F1]">
      <PublicHeader />
      <main className="mx-auto flex-1 max-w-3xl px-6 py-14">
        <h1 className="font-serif text-4xl font-semibold">Contact Techmasters Innovations</h1>
        <Card className="mt-6 space-y-2 text-sm">
          <p><strong>Company:</strong> Techmasters Innovations Pvt Ltd</p>
          <p><strong>Sales &amp; Onboarding:</strong> sales@dineos.in</p>
          <p><strong>Support:</strong> support@dineos.in</p>
        </Card>
      </main>
      <PublicFooter />
    </div>
  );
}
