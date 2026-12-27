import Image from "next/image";
import { DINEOS_BRAND } from "@dineos/shared";

export function BrandLogo({
  subtitle,
  compact = false,
}: {
  subtitle?: string;
  compact?: boolean;
}) {
  return (
    <span className="inline-flex items-center gap-2.5">
      <Image
        src="/dineos-logo.png"
        alt={`${DINEOS_BRAND.name} logo`}
        width={compact ? 54 : 68}
        height={compact ? 36 : 45}
        priority
        className={compact ? "h-9 w-auto object-contain" : "h-11 w-auto object-contain"}
      />
      {subtitle ? (
        <span className="hidden border-l border-brand-border pl-2.5 text-xs font-medium text-brand-muted sm:inline">
          {subtitle}
        </span>
      ) : null}
    </span>
  );
}
