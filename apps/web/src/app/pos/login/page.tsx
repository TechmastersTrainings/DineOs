import { PortalLogin } from "@/components/portal-login";

export default function CashierLoginPage() {
  return (
    <PortalLogin
      portal="CASHIER"
      title="Cashier POS Login"
      subtitle="Sign in with your Cashier account created by your Restaurant Admin"
      redirectTo="/pos"
    />
  );
}
