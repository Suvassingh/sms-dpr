import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Route, Routes, Navigate } from "react-router-dom";
import { Toaster as Sonner } from "@/components/ui/sonner";
import { Toaster } from "@/components/ui/toaster";
import { TooltipProvider } from "@/components/ui/tooltip";
import { AuthProvider, useAuth } from "@/contexts/AuthContext";
import { PermissionsProvider } from "@/contexts/PermissionsContext";
import Login from "./pages/Login";
import RoleDashboard from "./pages/RoleDashboard";
import Students from "./pages/Students";
import StudentProfile from "./pages/StudentProfile";
import Teachers from "./pages/Teachers";
import Classes from "./pages/Classes";
import Attendance from "./pages/Attendance";
import Fees from "./pages/Fees";
import Notices from "./pages/Notices";
import Homework from "./pages/Homework";
import Reports from "./pages/Reports";
import SettingsPage from "./pages/SettingsPage";
import ProgressPage from "./pages/ProgressPage";
import CommunicationPage from "./pages/CommunicationPage";
import LibraryPage from "./pages/LibraryPage";
import BookLibraryPage from "./pages/BookLibraryPage";
import AcademicPlanningPage from "./pages/AcademicPlanningPage";
import ForgotPasswordPage from "./pages/ForgotPasswordPage";
import ResetPasswordPage from "./pages/ResetPasswordPage";
import AcceptInvitePage from "./pages/AcceptInvitePage";
import Timetable from "./pages/Timetable";
import AiPage from "./pages/AiPage";
import RolesPermissions from "./pages/RolesPermissions";
import SubjectClassAssignment from "./pages/SubjectClassAssignment";
import TestExamPage from "./pages/TestExamPage";
import StudentExamsPage from "./pages/StudentExamsPage";
import ParentFeesPage from "./pages/ParentFeesPage";
import ParentResultsPage from "./pages/ParentResultsPage";
import ParentAttendancePage from "./pages/ParentAttendancePage";
import PlatformAdminPage from "./pages/PlatformAdminPage";
import OperationsFinancePage from "./pages/OperationsFinancePage";
import StaffHRPage from "./pages/StaffHRPage";
import FrontOfficePage from "./pages/FrontOfficePage";
import AlumniPage from "./pages/AlumniPage";
import HostelPage from "./pages/HostelPage";
import InventoryPage from "./pages/InventoryPage";
import TransportPage from "./pages/TransportPage";
import ParentPortalPage from "./pages/ParentPortalPage";
import StudentPortalPage from "./pages/StudentPortalPage";
import MyHRPage from "./pages/MyHRPage";
import VerifyQrPage from "./pages/VerifyQrPage";
import QrScannerPage from "./pages/QrScannerPage";
import BooksLibraryPage from "./pages/BooksLibraryPage";
import NotFound from "./pages/NotFound";

const queryClient = new QueryClient();

function ProtectedRoute({ children, allowedRoles }: { children: React.ReactNode; allowedRoles?: string[] }) {
  const { isAuthenticated, user } = useAuth();
  if (!isAuthenticated) return <Navigate to="/login" replace />;
  if (allowedRoles && user?.role && !allowedRoles.includes(user.role)) {
    return <Navigate to="/" replace />;
  }
  return <>{children}</>;
}

const ADMIN_ROLES = ["school_admin", "schooladmin", "platformadmin"];

function AppRoutes() {
  const { isAuthenticated } = useAuth();

  return (
    <Routes>
      <Route path="/login" element={isAuthenticated ? <Navigate to="/" replace /> : <Login />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route path="/accept-invite" element={<AcceptInvitePage />} />
      <Route path="/verify/:kind/:id" element={<VerifyQrPage />} />
      <Route path="/" element={<ProtectedRoute><RoleDashboard /></ProtectedRoute>} />
      <Route path="/students" element={<ProtectedRoute allowedRoles={[...ADMIN_ROLES, "teacher", "receptionist"]}><Students /></ProtectedRoute>} />
      <Route path="/students/:id" element={<ProtectedRoute allowedRoles={[...ADMIN_ROLES, "teacher", "receptionist"]}><StudentProfile /></ProtectedRoute>} />
      <Route path="/teachers" element={<ProtectedRoute allowedRoles={ADMIN_ROLES}><Teachers /></ProtectedRoute>} />
      <Route path="/classes" element={<ProtectedRoute allowedRoles={[...ADMIN_ROLES, "teacher"]}><Classes /></ProtectedRoute>} />
      <Route path="/attendance" element={<ProtectedRoute allowedRoles={[...ADMIN_ROLES, "teacher", "student"]}><Attendance /></ProtectedRoute>} />
      <Route path="/exams" element={<Navigate to="/test-exams" replace />} />
      <Route path="/fees" element={<ProtectedRoute allowedRoles={[...ADMIN_ROLES, "accountant"]}><Fees /></ProtectedRoute>} />
      <Route path="/notices" element={<ProtectedRoute><Notices /></ProtectedRoute>} />
      <Route path="/homework" element={<ProtectedRoute><Homework /></ProtectedRoute>} />
      <Route path="/reports" element={<ProtectedRoute><Reports /></ProtectedRoute>} />
      <Route path="/settings" element={<ProtectedRoute><SettingsPage /></ProtectedRoute>} />
      <Route path="/progress" element={<ProtectedRoute><ProgressPage /></ProtectedRoute>} />
      <Route path="/communication" element={<ProtectedRoute><CommunicationPage /></ProtectedRoute>} />
      <Route path="/library" element={<ProtectedRoute><BookLibraryPage /></ProtectedRoute>} />
      <Route path="/academics" element={<ProtectedRoute><AcademicPlanningPage /></ProtectedRoute>} />
      <Route path="/study-materials" element={<ProtectedRoute><LibraryPage /></ProtectedRoute>} />
      <Route path="/timetable" element={<ProtectedRoute><Timetable /></ProtectedRoute>} />
      <Route path="/ai" element={<ProtectedRoute><AiPage /></ProtectedRoute>} />
      <Route path="/roles-permissions" element={<ProtectedRoute><RolesPermissions /></ProtectedRoute>} />
      <Route path="/subject-class" element={<ProtectedRoute><SubjectClassAssignment /></ProtectedRoute>} />
      <Route path="/test-exams" element={<ProtectedRoute><TestExamPage /></ProtectedRoute>} />
      <Route path="/student-exams" element={<ProtectedRoute><StudentExamsPage /></ProtectedRoute>} />
      <Route path="/parent-fees"        element={<ProtectedRoute><ParentFeesPage /></ProtectedRoute>} />
      <Route path="/parent-results"     element={<ProtectedRoute><ParentResultsPage /></ProtectedRoute>} />
      <Route path="/parent-attendance"  element={<ProtectedRoute><ParentAttendancePage /></ProtectedRoute>} />
      <Route path="/parent-portal"      element={<ProtectedRoute><ParentPortalPage /></ProtectedRoute>} />
      <Route path="/student-portal"     element={<ProtectedRoute><StudentPortalPage /></ProtectedRoute>} />
      <Route path="/my-hr"              element={<ProtectedRoute><MyHRPage /></ProtectedRoute>} />
      <Route path="/qr-scanner"         element={<ProtectedRoute><QrScannerPage /></ProtectedRoute>} />
      <Route path="/books"              element={<ProtectedRoute allowedRoles={[...ADMIN_ROLES, "teacher"]}><BooksLibraryPage /></ProtectedRoute>} />
      <Route path="/platform"           element={<ProtectedRoute><PlatformAdminPage /></ProtectedRoute>} />
      <Route path="/operations"         element={<ProtectedRoute><OperationsFinancePage /></ProtectedRoute>} />
      <Route path="/hr"                 element={<ProtectedRoute><StaffHRPage /></ProtectedRoute>} />
      <Route path="/front-office"       element={<ProtectedRoute><FrontOfficePage /></ProtectedRoute>} />
      <Route path="/alumni"             element={<ProtectedRoute><AlumniPage /></ProtectedRoute>} />
      <Route path="/hostel"             element={<ProtectedRoute><HostelPage /></ProtectedRoute>} />
      <Route path="/inventory"          element={<ProtectedRoute><InventoryPage /></ProtectedRoute>} />
      <Route path="/transport"          element={<ProtectedRoute><TransportPage /></ProtectedRoute>} />
      <Route path="*" element={<NotFound />} />
    </Routes>
  );
}

const App = () => (
  <QueryClientProvider client={queryClient}>
    <TooltipProvider>
      <Toaster />
      <Sonner />
      <AuthProvider>
        <PermissionsProvider>
          <BrowserRouter>
            <AppRoutes />
          </BrowserRouter>
        </PermissionsProvider>
      </AuthProvider>
    </TooltipProvider>
  </QueryClientProvider>
);

export default App;
