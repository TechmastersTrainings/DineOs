import { PortalLogin } from "@/components/portal-login";

export default function WaiterLoginPage() {
  return (
    <PortalLogin
      portal="WAITER"
      title="Waiter Portal Login"
      subtitle="Sign in with your Waiter account created by your Restaurant Admin"
      redirectTo="/waiter"
    />
  );
}
