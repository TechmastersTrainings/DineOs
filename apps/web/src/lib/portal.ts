export function portalPathForRole(role: string): string {
  switch (role) {
    case "WAITER":
      return "/waiter";
    case "KITCHEN":
      return "/kds";
    case "CASHIER":
      return "/pos";
    case "SUPER_ADMIN":
      return "/admin";
    case "OWNER":
    case "MANAGER":
    default:
      return "/dashboard";
  }
}

export function portalLabelForRole(role: string): string {
  switch (role) {
    case "WAITER":
      return "Waiter Portal";
    case "KITCHEN":
      return "Kitchen Display System";
    case "CASHIER":
      return "Cashier POS";
    case "SUPER_ADMIN":
      return "Platform Super Admin";
    case "MANAGER":
      return "Manager Workspace";
    case "OWNER":
    default:
      return "Owner Admin Portal";
  }
}
