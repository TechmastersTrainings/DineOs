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

export interface OwnerSectionMeta {
  slug: OwnerTab;
  label: string;
  description: string;
  icon: LucideIcon;
}

export const OWNER_SECTIONS: OwnerSectionMeta[] = [
  {
    slug: "settings",
    label: "Restaurant Settings",
    description: "Profile, GST, taxes, currency, and ordering rules.",
    icon: Settings,
  },
  {
    slug: "branches",
    label: "Branches & Floors",
    description: "Manage locations, floors, business hours, and holidays.",
    icon: Building2,
  },
  {
    slug: "tables",
    label: "Tables & QR",
    description: "Tables, seating capacity, secure QR codes, and PDF prints.",
    icon: QrCode,
  },
  {
    slug: "menu",
    label: "Digital Menu",
    description: "Categories, items, variants, add-ons, and availability.",
    icon: BookOpen,
  },
  {
    slug: "orders",
    label: "Live Orders",
    description: "Track, update, assign, and manage active orders in real time.",
    icon: ClipboardList,
  },
  {
    slug: "kds",
    label: "Kitchen (KDS)",
    description: "Incoming kitchen queue, prep timers, and delay alerts.",
    icon: ChefHat,
  },
  {
    slug: "billing",
    label: "POS & Billing",
    description: "Invoices, split payments, refunds, and daily cash closing.",
    icon: Receipt,
  },
  {
    slug: "inventory",
    label: "Inventory",
    description: "Ingredients, recipes, stock movements, and low-stock alerts.",
    icon: Package,
  },
  {
    slug: "suppliers",
    label: "Suppliers & Team",
    description: "Vendors, purchase orders, reorder hints, and attendance.",
    icon: Truck,
  },
  {
    slug: "finance",
    label: "Finance & Reports",
    description: "Expenses, revenue, estimated profit, and CSV exports.",
    icon: BarChart3,
  },
  {
    slug: "crm",
    label: "CRM & Reservations",
    description: "Customers, loyalty points, complaints, and bookings.",
    icon: Users,
  },
  {
    slug: "automations",
    label: "Automations & Alerts",
    description: "Workflow rules, approvals, and notification inbox.",
    icon: BellRing,
  },
  {
    slug: "assistant",
    label: "AI Assistant",
    description: "Ask read-only questions against your live business data.",
    icon: MessageSquare,
  },
  {
    slug: "security",
    label: "Access & Security",
    description: "Staff accounts, active sessions, and login history.",
    icon: ShieldCheck,
  },
];

export function getOwnerSection(slug: string): OwnerSectionMeta | undefined {
  return OWNER_SECTIONS.find((s) => s.slug === slug);
}
