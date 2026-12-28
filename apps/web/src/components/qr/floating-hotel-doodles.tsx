"use client";

import {
  ChefHat,
  Coffee,
  Cookie,
  Croissant,
  CupSoda,
  Flame,
  Salad,
  Soup,
  Utensils,
  UtensilsCrossed,
  Wine,
} from "lucide-react";

const DOODLES = [
  { Icon: UtensilsCrossed, className: "left-[4%] top-[6%] h-9 w-9 rotate-[-14deg]", delay: "0s", duration: "11s" },
  { Icon: Coffee, className: "right-[6%] top-[9%] h-8 w-8 rotate-[12deg]", delay: "1.2s", duration: "13s" },
  { Icon: ChefHat, className: "left-[10%] top-[24%] h-10 w-10 rotate-[8deg]", delay: "0.6s", duration: "14s" },
  { Icon: Croissant, className: "right-[12%] top-[28%] h-8 w-8 rotate-[-10deg]", delay: "2.1s", duration: "12s" },
  { Icon: Soup, className: "left-[3%] top-[44%] h-10 w-10 rotate-[-6deg]", delay: "1.5s", duration: "15s" },
  { Icon: Wine, className: "right-[4%] top-[47%] h-9 w-9 rotate-[15deg]", delay: "0.3s", duration: "11.5s" },
  { Icon: Salad, className: "left-[12%] top-[63%] h-8 w-8 rotate-[11deg]", delay: "2.4s", duration: "13.5s" },
  { Icon: Cookie, className: "right-[11%] top-[66%] h-8 w-8 rotate-[-18deg]", delay: "0.9s", duration: "12.5s" },
  { Icon: Utensils, className: "left-[5%] top-[82%] h-9 w-9 rotate-[14deg]", delay: "1.8s", duration: "14.5s" },
  { Icon: CupSoda, className: "right-[7%] top-[84%] h-9 w-9 rotate-[-9deg]", delay: "0.5s", duration: "13s" },
  { Icon: Flame, className: "left-[48%] top-[16%] h-7 w-7 rotate-[6deg]", delay: "2.8s", duration: "16s" },
  { Icon: Coffee, className: "left-[52%] top-[74%] h-7 w-7 rotate-[-12deg]", delay: "1.1s", duration: "15.5s" },
] as const;

export function FloatingHotelDoodles() {
  return (
    <div
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 z-0 overflow-hidden"
    >
      {DOODLES.map(({ Icon, className, delay, duration }, idx) => (
        <div
          key={idx}
          style={{
            animationDelay: delay,
            animationDuration: duration,
          }}
          className={`qr-doodle-float absolute text-[#D8BFA9]/70 ${className}`}
        >
          <Icon className="h-full w-full" strokeWidth={1.25} />
        </div>
      ))}
    </div>
  );
}
