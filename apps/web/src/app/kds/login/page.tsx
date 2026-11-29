import { PortalLogin } from "@/components/portal-login";

export default function KitchenLoginPage() {
  return (
    <PortalLogin
      portal="KITCHEN"
      title="Kitchen Display Login"
      subtitle="Sign in with your Kitchen Staff account created by your Restaurant Admin"
      redirectTo="/kds"
      dark
    />
  );
}
