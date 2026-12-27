/**
 * DineOS — Locked Design Tokens (Premium Luxury Bright Mode)
 * Exact colours from the official DineOS logo:
 * - Signature Logo Orange (#F05400 / hover #D14800) from "Os", cloche, fork & knife
 * - Steam Orange-Amber (#F57C00) from the rising steam wisps
 * - Deep Logo Ink (#0C1118) from "Dine"
 * Strictly no dark mode, no purple gradients, no pill buttons.
 */
export const DINEOS_COLORS = {
  backgroundPrimary: "#FFFFFF",
  backgroundSecondary: "#FFF8F3",
  textPrimary: "#0C1118",
  textSecondary: "#52525B",
  primaryOrange: "#F05400",
  primaryOrangeHover: "#D14800",
  accentWarm: "#F05400",
  accentAmber: "#F57C00",
  border: "#F1E3D8",
  borderStrong: "#E6CBB6",
  success: "#16A34A",
  warning: "#D97706",
  error: "#DC2626",
} as const;

export const DINEOS_BRAND = {
  name: "DineOS",
  tagline: "Run Smarter. Serve Better.",
  company: "Techmasters Innovations",
  supportEmail: "support@techmasters.in",
} as const;

/** Locked login portals — do not add separate cashier, kitchen, or accountant portals. */
export const USER_ROLES = [
  "OWNER",
  "MANAGER",
  "WAITER",
  "SUPER_ADMIN",
] as const;

export type UserRole = (typeof USER_ROLES)[number];

export const ORDER_STATUSES = [
  "PENDING",
  "ACCEPTED",
  "PREPARING",
  "READY",
  "SERVED",
  "COMPLETED",
  "CANCELLED",
] as const;

export type OrderStatus = (typeof ORDER_STATUSES)[number];

export const TABLE_STATES = [
  "AVAILABLE",
  "OCCUPIED",
  "RESERVED",
  "BILL_REQUESTED",
  "PAYMENT_PENDING",
  "CLEANING",
] as const;

export type TableState = (typeof TABLE_STATES)[number];
