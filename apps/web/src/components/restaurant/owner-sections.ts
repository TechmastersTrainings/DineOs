import {
  BarChart3,
  BellRing,
  BookOpen,
  Building2,
  ChefHat,
  ClipboardList,
  MessageSquare,
  Package,
  QrCode,
  Receipt,
  Settings,
  ShieldCheck,
  Truck,
  Users,
  type LucideIcon,
} from "lucide-react";

export type OwnerTab =
  | "settings"
  | "branches"
  | "tables"
  | "menu"
  | "orders"
  | "kds"
  | "billing"
  | "inventory"
  | "suppliers"
  | "finance"
  | "crm"
  | "automations"
  | "assistant"
  | "security";

export type OwnerGroup = "daily" | "manage" | "more";

export interface OwnerSectionMeta {
  slug: OwnerTab;
  label: string;
  description: string;
  icon: LucideIcon;
  group: OwnerGroup;
}

export const OWNER_SECTIONS: OwnerSectionMeta[] = [
  {
    slug: "orders",
    label: "Live Orders",
    description: "Track and manage active orders in real time.",
    icon: ClipboardList,
    group: "daily",
  },
  {
    slug: "tables",
    label: "Tables & QR",
    description: "Tables, waiter assignment, and printable QR codes.",
    icon: QrCode,
    group: "daily",
  },
  {
    slug: "menu",
    label: "Digital Menu",
    description: "Categories, dishes, photo scan, and availability.",
    icon: BookOpen,
    group: "daily",
  },
  {
    slug: "billing",
    label: "POS & Billing",
    description: "Bills, payments, refunds, and daily cash closing.",
    icon: Receipt,
    group: "daily",
  },
  {
    slug: "finance",
    label: "Finance & Reports",
    description: "Sales analytics, expenses, and CSV exports.",
    icon: BarChart3,
    group: "manage",
  },
  {
    slug: "inventory",
    label: "Inventory",
    description: "Ingredients, recipes, and low-stock alerts.",
    icon: Package,
    group: "manage",
  },
  {
    slug: "security",
    label: "Staff & Access",
    description: "Create Waiter/Manager logins and view sessions.",
    icon: ShieldCheck,
    group: "manage",
  },
  {
    slug: "settings",
    label: "Settings",
    description: "Restaurant profile, GST, UPI ID, and ordering rules.",
    icon: Settings,
    group: "manage",
  },
  {
    slug: "branches",
    label: "Branches & Floors",
    description: "Locations, floors, hours, and holidays.",
    icon: Building2,
    group: "more",
  },
  {
    slug: "suppliers",
    label: "Suppliers & Team",
    description: "Vendors, purchase orders, and attendance.",
    icon: Truck,
    group: "more",
  },
  {
    slug: "crm",
    label: "CRM & Bookings",
    description: "Customers, loyalty, and table reservations.",
    icon: Users,
    group: "more",
  },
  {
    slug: "automations",
    label: "Alerts & EOD",
    description: "SLA alerts, Auto-86 sync, and EOD WhatsApp summary.",
    icon: BellRing,
    group: "more",
  },
  {
    slug: "assistant",
    label: "AI Assistant",
    description: "Ask questions against your live business data.",
    icon: MessageSquare,
    group: "more",
  },
  {
    slug: "kds",
    label: "Kitchen (KDS)",
    description: "Moved to standalone /kitchen screen.",
    icon: ChefHat,
    group: "more",
  },
];

export function getOwnerSection(slug: string): OwnerSectionMeta | undefined {
  return OWNER_SECTIONS.find((s) => s.slug === slug);
}
