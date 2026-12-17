import { useAuth } from "@/contexts/AuthContext";
import Index from "./Index";
import TeacherDashboard from "./dashboards/TeacherDashboard";
import StudentDashboard from "./dashboards/StudentDashboard";
import ParentDashboard from "./dashboards/ParentDashboard";
import PlatformAdminPage from "./PlatformAdminPage";
import AccountantDashboard from "./dashboards/AccountantDashboard";
import ReceptionistDashboard from "./dashboards/ReceptionistDashboard";

export default function RoleDashboard() {
  const { user } = useAuth();
  
  switch (user?.role as string) {
    case "platformadmin":
      return <PlatformAdminPage />;
    case "teacher":
      return <TeacherDashboard />;
    case "student":
      return <StudentDashboard />;
    case "parent":
      return <ParentDashboard />;
    case "accountant":
      return <AccountantDashboard />;
    case "receptionist":
      return <ReceptionistDashboard />;
    case "school_admin":
    default:
      return <Index />;
  }
}
