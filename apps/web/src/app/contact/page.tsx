import { PublicFooter, PublicHeader } from "@/components/public-chrome";

export default function ContactPage() {
  return (
    <div className="flex min-h-screen flex-col bg-[#F7F4EE] text-[#171614]">
      <PublicHeader />
      <main className="mx-auto w-full max-w-4xl flex-1 px-6 py-16">
        <p className="text-xs font-semibold uppercase tracking-[0.16em] text-[#C84B31]">Contact</p>
        <h1 className="mt-2 font-serif text-5xl text-[#171614]">Techmasters Innovations</h1>
        <div className="mt-8 divide-y divide-[#E4DFD5] border-y border-[#E4DFD5] bg-white px-6 text-sm">
          <div className="flex justify-between py-4">
            <span className="font-semibold text-[#615D56]">Company</span>
            <span className="font-semibold text-[#171614]">Techmasters Innovations Pvt Ltd</span>
          </div>
          <div className="flex justify-between py-4">
            <span className="font-semibold text-[#615D56]">Sales &amp; Onboarding</span>
            <span className="font-mono font-semibold text-[#C84B31]">sales@dineos.in</span>
          </div>
          <div className="flex justify-between py-4">
            <span className="font-semibold text-[#615D56]">Support</span>
            <span className="font-mono font-semibold text-[#171614]">support@dineos.in</span>
          </div>
        </div>
      </main>
      <PublicFooter />
    </div>
  );
}
