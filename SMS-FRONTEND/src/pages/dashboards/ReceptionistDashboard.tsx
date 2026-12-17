import React from "react";
import { Link } from "react-router-dom";
import { DashboardLayout } from "@/components/DashboardLayout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ClipboardList, Users, Megaphone, MessageSquare } from "lucide-react";

export default function ReceptionistDashboard() {
  const cards = [
    { title: "Front Office & Visitors", desc: "Check in visitors and issue gate passes.", to: "/front-office", icon: ClipboardList },
    { title: "Admission Enquiries", desc: "Log new enquiries and convert to students.", to: "/front-office?tab=enquiries", icon: Users },
    { title: "Notice Board", desc: "View and publish school notices.", to: "/notices", icon: Megaphone },
    { title: "Communication", desc: "Message parents, teachers, and staff.", to: "/communication", icon: MessageSquare },
  ];

  return (
    <DashboardLayout>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Receptionist Dashboard</h1>
          <p className="text-sm text-muted-foreground">Manage front-office visitors, admission enquiries, and notices.</p>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {cards.map((c) => (
            <Link key={c.to} to={c.to}>
              <Card className="hover:border-primary/50 transition-colors h-full">
                <CardHeader className="flex flex-row items-center gap-3 pb-2">
                  <c.icon className="h-5 w-5 text-primary" />
                  <CardTitle className="text-base">{c.title}</CardTitle>
                </CardHeader>
                <CardContent className="text-sm text-muted-foreground">{c.desc}</CardContent>
              </Card>
            </Link>
          ))}
        </div>
      </div>
    </DashboardLayout>
  );
}
