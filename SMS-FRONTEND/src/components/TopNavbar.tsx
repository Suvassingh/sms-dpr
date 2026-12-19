import { useEffect, useState } from "react";
import { Search, Bell, ChevronDown, CheckCheck, Building2 } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Avatar, AvatarImage, AvatarFallback } from "@/components/ui/avatar";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import { SidebarTrigger } from "@/components/ui/sidebar";
import { useAuth } from "@/contexts/AuthContext";
import api from "@/lib/api";

interface NotifItem {
  _id: string;
  title: string;
  message: string;
  category: string;
  channel: string;
  isRead: boolean;
  link?: string;
  createdAt: string;
}

export function TopNavbar() {
  const { user } = useAuth();
  const [sessionName, setSessionName] = useState<string>("");
  const [cfgSchoolName, setCfgSchoolName] = useState("");
  const [schoolLogo, setSchoolLogo] = useState("");
  const [logoErr, setLogoErr] = useState(false);
  const [notifs, setNotifs] = useState<NotifItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [notifOpen, setNotifOpen] = useState(false);
  const [branches, setBranches] = useState<{ _id: string; name: string; code: string; isMain?: boolean }[]>([]);
  const [assignedBranch, setAssignedBranch] = useState<{ _id: string; name: string; code: string } | null>(null);
  const [activeBranch, setActiveBranch] = useState<string>(() => localStorage.getItem("sms_active_branch") || "all");

  const loadNotifications = () => {
    if (!user || user.role === "platformadmin") return;
    api
      .get("/notifications")
      .then((res) => {
        const d = res.data?.data || {};
        setNotifs(d.items || []);
        setUnreadCount(d.unreadCount ?? 0);
      })
      .catch(() => {});
  };

  const loadSchoolConfig = () => {
    if (!user || (user.role as string) === "platformadmin") return;
    api
      .get("/school/config")
      .then((res) => {
        const d = res.data?.data;
        if (d?.currentSession?.name) setSessionName(d.currentSession.name);
        if (d?.schoolName || d?.name) setCfgSchoolName(d.schoolName || d.name);
        setSchoolLogo(d?.logo || "");
        setLogoErr(false);
        setBranches(Array.isArray(d?.branches) ? d.branches : []);
        setAssignedBranch(d?.assignedBranch || null);
        if (d?.assignedBranch?._id) {
          localStorage.removeItem("sms_active_branch");
          setActiveBranch("all");
        }
      })
      .catch(() => {});
  };

  const handleBranchChange = (branchId: string) => {
    setActiveBranch(branchId);
    if (!branchId || branchId === "all") {
      localStorage.removeItem("sms_active_branch");
    } else {
      localStorage.setItem("sms_active_branch", branchId);
    }
    window.dispatchEvent(new CustomEvent("sms:branch-changed", { detail: branchId }));
  };

  useEffect(() => {
    if (!user || (user.role as string) === "platformadmin") return;
    loadSchoolConfig();
    loadNotifications();
    window.addEventListener("sms:school-config-updated", loadSchoolConfig);
    const timer = window.setInterval(loadNotifications, 30000);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener("sms:school-config-updated", loadSchoolConfig);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user]);

  const markOneRead = async (n: NotifItem) => {
    if (!n.isRead) {
      try {
        await api.patch(`/notifications/${n._id}/read`, {});
        setNotifs((prev) => prev.map((x) => (x._id === n._id ? { ...x, isRead: true } : x)));
        setUnreadCount((c) => Math.max(0, c - 1));
      } catch {
        // ignore
      }
    }
  };

  const markAllRead = async () => {
    try {
      await api.post("/notifications/read-all", {});
      setNotifs((prev) => prev.map((x) => ({ ...x, isRead: true })));
      setUnreadCount(0);
    } catch {
      // ignore
    }
  };

  const schoolName =
    cfgSchoolName ||
    user?.schoolName ||
    (typeof user?.school === "object" ? user?.school?.schoolName : undefined) ||
    "My School";

  return (
    <header className="glass-navbar sticky top-0 z-30 flex h-16 items-center justify-between gap-4 px-6">
      <div className="flex items-center gap-4">
        <SidebarTrigger className="text-muted-foreground hover:text-primary transition-colors" />
        <div className="relative hidden md:block">
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            placeholder="Search students, classes..."
            className="w-80 pl-9 bg-white border-[#FFE8D6] text-sm placeholder:text-muted-foreground focus:ring-2 focus:ring-primary/20 focus:border-primary"
          />
        </div>
      </div>

      <div className="flex items-center gap-3">
        {assignedBranch ? (
          <div
            className="hidden sm:flex items-center gap-1.5 rounded-lg border border-primary/30 bg-primary/5 px-2.5 py-1 text-xs font-medium text-primary"
            title="Your account is scoped to this campus branch"
          >
            <Building2 className="h-3.5 w-3.5" />
            <span>{assignedBranch.name}</span>
          </div>
        ) : (user?.role === "school_admin" || user?.role === "schooladmin") && branches.length > 0 ? (
          <Select value={activeBranch} onValueChange={handleBranchChange}>
            <SelectTrigger className="hidden sm:flex h-8 w-44 bg-white border-[#FFE8D6] text-xs">
              <div className="flex items-center gap-1.5 truncate">
                <Building2 className="h-3.5 w-3.5 text-primary shrink-0" />
                <SelectValue placeholder="All Campuses" />
              </div>
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">All Campuses</SelectItem>
              {branches.map((b) => (
                <SelectItem key={b._id} value={b._id}>
                  {b.name} {b.isMain ? "(Main)" : ""}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        ) : null}

        <Popover
          open={notifOpen}
          onOpenChange={(o) => {
            setNotifOpen(o);
            if (o) loadNotifications();
          }}
        >
          <PopoverTrigger asChild>
            <Button
              variant="ghost"
              size="icon"
              className="relative text-muted-foreground hover:text-primary hover:bg-secondary"
              title="Notifications"
            >
              <Bell className="h-4 w-4" />
              {unreadCount > 0 && (
                <span className="absolute -right-0.5 -top-0.5 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-primary px-1 text-[10px] font-bold text-white">
                  {unreadCount > 99 ? "99+" : unreadCount}
                </span>
              )}
            </Button>
          </PopoverTrigger>
          <PopoverContent align="end" className="w-80 p-0">
            <div className="flex items-center justify-between border-b px-3.5 py-2.5">
              <div className="flex items-center gap-2">
                <span className="text-sm font-semibold">Notifications</span>
                {unreadCount > 0 && (
                  <Badge variant="secondary" className="text-[10px]">
                    {unreadCount} unread
                  </Badge>
                )}
              </div>
              {unreadCount > 0 && (
                <button
                  type="button"
                  onClick={markAllRead}
                  className="inline-flex items-center gap-1 text-xs text-primary hover:underline"
                >
                  <CheckCheck className="h-3.5 w-3.5" /> Mark all read
                </button>
              )}
            </div>
            <div className="max-h-80 overflow-y-auto divide-y">
              {notifs.length === 0 ? (
                <p className="py-8 text-center text-xs text-muted-foreground">
                  No notifications yet.
                </p>
              ) : (
                notifs.map((n) => (
                  <button
                    key={n._id}
                    type="button"
                    onClick={() => markOneRead(n)}
                    className={`w-full text-left px-3.5 py-2.5 hover:bg-muted/50 transition-colors ${
                      !n.isRead ? "bg-primary/5" : ""
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <span className="text-xs font-semibold text-foreground line-clamp-1">
                        {n.title}
                      </span>
                      {!n.isRead && (
                        <span className="mt-1 h-2 w-2 shrink-0 rounded-full bg-primary" />
                      )}
                    </div>
                    <p className="mt-0.5 text-xs text-muted-foreground line-clamp-2">
                      {n.message}
                    </p>
                    <div className="mt-1 flex items-center justify-between text-[10px] text-muted-foreground">
                      <span className="uppercase">{n.category}</span>
                      <span>
                        {n.createdAt ? new Date(n.createdAt).toLocaleString() : ""}
                      </span>
                    </div>
                  </button>
                ))
              )}
            </div>
          </PopoverContent>
        </Popover>

        <div className="hidden sm:flex items-center gap-2 rounded-lg border border-[#FFE8D6] bg-white px-3 py-1.5 text-sm cursor-pointer hover:bg-secondary transition-colors">
          {schoolLogo && !logoErr ? (
            <img
              src={schoolLogo}
              alt={schoolName}
              className="h-5 w-5 rounded object-cover"
              onError={() => setLogoErr(true)}
            />
          ) : (
            <SchoolIcon className="h-4 w-4 text-primary" />
          )}
          <span className="text-foreground font-medium">{schoolName}</span>
          {sessionName && (
            <span className="rounded bg-primary/10 px-1.5 py-0.5 text-[11px] font-medium text-primary">
              {sessionName}
            </span>
          )}
          <ChevronDown className="h-3 w-3 text-muted-foreground" />
        </div>

        <div className="flex items-center gap-2 cursor-pointer">
          <Avatar className="h-8 w-8 ring-2 ring-primary/20">
            <AvatarImage src={user?.avatar} alt={user?.name} />
            <AvatarFallback className="orange-icon-bg text-primary text-xs font-medium">
              {user?.name?.split(" ").map((w) => w[0]).join("") || "U"}
            </AvatarFallback>
          </Avatar>
        </div>
      </div>
    </header>
  );
}

function SchoolIcon(props: React.SVGProps<SVGSVGElement> & { className?: string }) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" {...props}>
      <path d="M14 22v-4a2 2 0 1 0-4 0v4"/><path d="m18 10 4 2v8a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2v-8l4-2"/><path d="M18 5v17"/><path d="m4 6 8-4 8 4"/><path d="M6 5v17"/><circle cx="12" cy="9" r="2"/>
    </svg>
  );
}
