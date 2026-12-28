import { publicEnv } from "./env";
import type { UserRole } from "@dineos/shared";

export interface ApiErrorPayload {
  error?: {
    code?: string;
    message?: string;
    request_id?: string;
    details?: Array<{ field?: string; message?: string }>;
  };
}

export class ApiClientError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId?: string;
  readonly details?: Array<{ field?: string; message?: string }>;

  constructor(
    message: string,
    status: number,
    code = "REQUEST_FAILED",
    requestId?: string,
    details?: Array<{ field?: string; message?: string }>,
  ) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.code = code;
    this.requestId = requestId;
    this.details = details;
  }
}

export interface RequestOptions extends RequestInit {
  accessToken?: string | null;
}

export async function apiRequest<T>(path: string, init: RequestOptions = {}): Promise<T> {
  const { accessToken, ...fetchInit } = init;
  const url = `${publicEnv.NEXT_PUBLIC_API_URL}${path.startsWith("/") ? path : `/${path}`}`;
  const headers = new Headers(fetchInit.headers);
  if (!headers.has("Content-Type") && fetchInit.body) {
    headers.set("Content-Type", "application/json");
  }
  if (accessToken) {
    headers.set("Authorization", `Bearer ${accessToken}`);
  }

  let response: Response;
  try {
    response = await fetch(url, {
      ...fetchInit,
      headers,
      credentials: "include",
    });
  } catch {
    throw new ApiClientError(
      "Unable to reach the DineOS API server. Please ensure the backend service is running.",
      0,
      "NETWORK_ERROR",
    );
  }

  const contentType = response.headers.get("content-type") ?? "";
  const isJson = contentType.includes("application/json");

  if (!response.ok) {
    const payload = isJson ? ((await response.json()) as ApiErrorPayload) : null;
    throw new ApiClientError(
      payload?.error?.message ?? "Request failed. Please try again.",
      response.status,
      payload?.error?.code ?? `HTTP_${response.status}`,
      payload?.error?.request_id,
      payload?.error?.details,
    );
  }

  return (await response.json()) as T;
}

export interface HealthStatusResponse {
  status: string;
  service: string;
  version: string;
  environment: string;
  timestamp: string;
}

export interface ReadinessResponse extends HealthStatusResponse {
  checks: {
    database: string;
    redis: string;
  };
}

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  phone: string | null;
  role: UserRole;
  restaurant_id: string | null;
  branch_ids: string[];
  permissions: string[];
  is_active: boolean;
  last_login_at: string | null;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_at: string;
  user: UserProfile;
}

export interface MessageResponse {
  message: string;
}

export interface SessionRecord {
  id: string;
  ip_address: string | null;
  user_agent: string | null;
  created_at: string;
  expires_at: string;
  is_current: boolean;
}

export interface LoginHistoryRecord {
  id: string;
  user_id: string | null;
  email_attempted: string;
  success: boolean;
  failure_reason: string | null;
  ip_address: string | null;
  user_agent: string | null;
  created_at: string;
}

export interface RestaurantRecord {
  id: string;
  name: string;
  slug: string;
  is_active: boolean;
  legal_name: string | null;
  description: string | null;
  cuisine_type: string | null;
  website: string | null;
  contact_email: string | null;
  contact_phone: string | null;
  address_line1: string | null;
  address_line2: string | null;
  city: string | null;
  state: string | null;
  postal_code: string | null;
  country: string;
  gst_registered: boolean;
  gstin: string | null;
  gst_state_code: string | null;
  currency_code: string;
  timezone: string;
  service_charge_enabled: boolean;
  service_charge_percent: string;
  service_charge_taxable: boolean;
  cgst_percent: string;
  sgst_percent: string;
  igst_percent: string;
  prices_include_tax: boolean;
  upi_id: string | null;
  accepts_qr_ordering: boolean;
  accepts_takeaway: boolean;
  accepts_delivery: boolean;
  auto_accept_orders: boolean;
  order_number_prefix: string;
  created_at: string;
  updated_at: string;
}

export interface BranchRecord {
  id: string;
  restaurant_id: string;
  name: string;
  code: string;
  is_active: boolean;
  phone: string | null;
  email: string | null;
  address_line1: string | null;
  address_line2: string | null;
  city: string | null;
  state: string | null;
  postal_code: string | null;
  timezone_override: string | null;
  currency_override: string | null;
  seating_capacity: number;
  created_at: string;
  updated_at: string;
}

export interface BusinessHourRecord {
  id: string;
  day_of_week: number;
  open_time: string | null;
  close_time: string | null;
  is_closed: boolean;
}

export interface HolidayRecord {
  id: string;
  holiday_date: string;
  name: string;
  is_closed: boolean;
  open_time: string | null;
  close_time: string | null;
}

export interface FloorRecord {
  id: string;
  restaurant_id: string;
  branch_id: string;
  name: string;
  floor_number: number;
  seating_capacity: number;
  description: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface TableRecord {
  id: string;
  restaurant_id: string;
  branch_id: string;
  floor_id: string | null;
  table_number: string;
  label: string | null;
  capacity: number;
  status: "AVAILABLE" | "OCCUPIED" | "RESERVED" | "BILL_REQUESTED" | "PAYMENT_PENDING" | "CLEANING";
  qr_token: string;
  qr_rotated_at: string;
  assigned_waiter_id: string | null;
  merged_into_table_id: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface PublicQrTableInfo {
  restaurant_name: string;
  branch_name: string;
  table_number: string;
  label: string | null;
  capacity: number;
  status: string;
  accepts_qr_ordering: boolean;
  active_session_token: string | null;
}

export interface PublicQrSessionInfo {
  session_token: string;
  table_number: string;
  guest_count: number;
  status: string;
}

export type DietaryType = "VEG" | "NON_VEG" | "JAIN" | "EGG" | "VEGAN";

export interface MenuCategoryRecord {
  id: string;
  parent_category_id: string | null;
  name: string;
  description: string | null;
  sort_order: number;
  is_active: boolean;
}

export interface MenuItemVariantRecord {
  id: string;
  name: string;
  price_delta: string;
  is_default: boolean;
  is_available: boolean;
}

export interface MenuItemAddonRecord {
  id: string;
  name: string;
  price: string;
  is_available: boolean;
}

export interface MenuItemRecord {
  id: string;
  category_id: string;
  name: string;
  description: string | null;
  base_price: string;
  dietary_type: DietaryType;
  is_available: boolean;
  is_combo: boolean;
  available_from: string | null;
  available_until: string | null;
  sort_order: number;
  variants: MenuItemVariantRecord[];
  addons: MenuItemAddonRecord[];
}

export interface PublicMenuRecord {
  restaurant_name: string;
  branch_name: string;
  table_number: string;
  assigned_waiter_name?: string | null;
  active_session_token?: string | null;
  currency_code: string;
  accepts_qr_ordering: boolean;
  categories: MenuCategoryRecord[];
  items: MenuItemRecord[];
}

export interface QrOrderSummary {
  order_number: string;
  status: string;
  subtotal_amount: string;
  tax_amount: string;
  total_amount: string;
  created_at: string;
  items: Array<{
    item_name: string;
    variant_name: string | null;
    quantity: number;
    unit_price: string;
    line_total: string;
  }>;
}

export interface StaffOrderRecord {
  id: string;
  restaurant_id: string;
  branch_id: string;
  table_id: string | null;
  order_number: string;
  source: string;
  priority: string;
  status: "PENDING" | "ACCEPTED" | "PREPARING" | "READY" | "SERVED" | "COMPLETED" | "CANCELLED";
  assigned_waiter_id: string | null;
  cancellation_reason: string | null;
  subtotal_amount: string;
  tax_amount: string;
  total_amount: string;
  special_instructions: string | null;
  created_at: string;
  updated_at: string;
  items: Array<{
    id: string;
    item_name_snapshot: string;
    variant_name_snapshot: string | null;
    quantity: number;
    served_quantity: number;
    unit_price: string;
    line_total: string;
    special_instructions: string | null;
  }>;
  status_history: Array<{
    id: string;
    from_status: string | null;
    to_status: string;
    changed_by_user_id: string | null;
    reason: string | null;
    created_at: string;
  }>;
}

export interface BranchServiceRequestRecord {
  id: string;
  table_id: string;
  request_type: "WAITER" | "WATER" | "BILL";
  status: string;
  note: string | null;
  created_at: string;
}

export interface KdsItemRecord {
  id: string;
  item_name: string;
  variant_name: string | null;
  quantity: number;
  station: string;
  prep_status: "PENDING" | "PREPARING" | "READY";
  special_instructions: string | null;
}

export interface KdsOrderRecord {
  id: string;
  order_number: string;
  source: string;
  priority: string;
  status: "PENDING" | "ACCEPTED" | "PREPARING" | "READY" | "SERVED" | "COMPLETED" | "CANCELLED";
  created_at: string;
  prep_started_at: string | null;
  ready_at: string | null;
  elapsed_minutes: number;
  is_delayed: boolean;
  special_instructions: string | null;
  items: KdsItemRecord[];
}

export interface KdsPerformanceRecord {
  active_queue_count: number;
  delayed_order_count: number;
  ready_or_completed_count: number;
  average_prep_minutes: number;
  delay_threshold_minutes: number;
  station_counts: Record<string, number>;
}

export interface WaiterSummaryRecord {
  assigned_tables_count: number;
  available_tables_count: number;
  active_orders_count: number;
  ready_to_serve_count: number;
  open_service_requests_count: number;
  completed_or_served_count: number;
  average_service_minutes: number;
}

export interface InvoiceRecord {
  id: string;
  order_id: string;
  invoice_number: string;
  order_type: string;
  coupon_code: string | null;
  subtotal_amount: string;
  discount_amount: string;
  service_charge_amount: string;
  cgst_amount: string;
  sgst_amount: string;
  total_amount: string;
  paid_amount: string;
  refunded_amount: string;
  status: string;
  created_at: string;
}

export interface ReconciliationRecord {
  total_invoiced: string;
  total_collected: string;
  total_refunded: string;
  by_method: Record<string, string>;
}

export interface IngredientRecord {
  id: string;
  name: string;
  category: string;
  unit: string;
  current_stock: string;
  min_stock_level: string;
  unit_cost: string;
  expiry_date: string | null;
  is_active: boolean;
  is_low_stock: boolean;
}

export interface InventoryValuationRecord {
  total_ingredients: number;
  low_stock_count: number;
  total_stock_value: string;
}
