import { PortalLogin } from "@/components/portal-login";

export default function ManagerLoginPage() {
  return (
    <PortalLogin
      portal="ADMIN"
      title="Manager Portal Login"
      subtitle="Sign in with your Manager account created by your Restaurant Owner"
      redirectTo="/dashboard"
    />
  );
}
