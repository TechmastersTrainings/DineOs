import Image from "next/image";
import { DINEOS_BRAND } from "@dineos/shared";

export function BrandLogo({
  subtitle,
  compact = false,
  size,
}: {
  subtitle?: string;
  compact?: boolean;
  size?: "sm" | "md" | "lg";
}) {
  const resolved = size ?? (compact ? "sm" : "md");
  const dims =
    resolved === "lg"
      ? { width: 96, height: 64, cls: "h-14 w-auto object-contain sm:h-16" }
      : resolved === "sm"
        ? { width: 54, height: 36, cls: "h-9 w-auto object-contain" }
        : { width: 72, height: 48, cls: "h-12 w-auto object-contain" };

  return (
    <span className="inline-flex items-center gap-2.5">
      <Image
        src="/dineos-logo.png"
        alt={`${DINEOS_BRAND.name} logo`}
        width={dims.width}
        height={dims.height}
        priority
        className={dims.cls}
      />
      {subtitle ? (
        <span className="hidden border-l border-brand-border pl-2.5 text-xs font-medium text-brand-muted sm:inline">
          {subtitle}
        </span>
      ) : null}
    </span>
  );
}
