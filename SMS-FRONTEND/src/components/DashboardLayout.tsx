import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Megaphone, X } from "lucide-react";
import { SidebarProvider } from "@/components/ui/sidebar";
import { AppSidebar } from "@/components/AppSidebar";
import { TopNavbar } from "@/components/TopNavbar";
import { useAuth } from "@/contexts/AuthContext";
import api from "@/lib/api";

export function DashboardLayout({ children }: { children: React.ReactNode }) {
  const { user } = useAuth();
  const [platformAnn, setPlatformAnn] = useState<{ _id: string; title: string; content: string } | null>(null);

  useEffect(() => {
    if (!user || (user.role as string) === "platformadmin") return;
    api
      .get("/platform-announcements")
      .then((res) => {
        const list = res.data?.data || [];
        if (list.length > 0) {
          const latest = list[0];
          const dismissed = localStorage.getItem(`sms_dismissed_pa_${latest._id}`);
          if (!dismissed) setPlatformAnn(latest);
        }
      })
      .catch(() => {});
  }, [user]);

  const dismissAnnouncement = () => {
    if (platformAnn?._id) {
      localStorage.setItem(`sms_dismissed_pa_${platformAnn._id}`, "1");
    }
    setPlatformAnn(null);
  };

  return (
    <SidebarProvider>
      <div className="min-h-screen flex w-full bg-background">
        <AppSidebar />
        <div className="flex-1 flex flex-col min-w-0">
          <TopNavbar />
          {platformAnn && (
            <div className="bg-primary/10 border-b border-primary/20 px-6 py-2 flex items-center justify-between gap-3 text-xs">
              <div className="flex items-center gap-2 min-w-0">
                <Megaphone className="h-3.5 w-3.5 text-primary shrink-0" />
                <span className="font-semibold text-foreground shrink-0">Platform Announcement:</span>
                <span className="truncate text-muted-foreground">
                  <strong className="text-foreground">{platformAnn.title}</strong> — {platformAnn.content}
                </span>
              </div>
              <div className="flex items-center gap-3 shrink-0">
                <Link to="/notices" className="text-primary font-medium hover:underline">
                  View All
                </Link>
                <button
                  type="button"
                  onClick={dismissAnnouncement}
                  className="text-muted-foreground hover:text-foreground"
                  aria-label="Dismiss announcement"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          )}
          <main className="flex-1 p-6 overflow-auto">{children}</main>
        </div>
      </div>
    </SidebarProvider>
  );
}
