import React from "react";
import { Link } from "react-router-dom";
import { DashboardLayout } from "@/components/DashboardLayout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { DollarSign, Wallet, BarChart3, Package } from "lucide-react";

export default function AccountantDashboard() {
  const cards = [
    { title: "Fee Management", desc: "Collect fees, track dues, and print receipts.", to: "/fees", icon: DollarSign },
    { title: "Operations & Finance", desc: "Manage expenses, income, and fee structures.", to: "/operations", icon: Wallet },
    { title: "Payroll & Salaries", desc: "Run monthly payroll and view payslips.", to: "/hr?tab=payroll", icon: Wallet },
    { title: "Financial Reports", desc: "Export Excel & PDF financial summaries.", to: "/reports", icon: BarChart3 },
    { title: "Inventory", desc: "Track stock and purchase items.", to: "/inventory", icon: Package },
  ];

  return (
    <DashboardLayout>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Accountant Dashboard</h1>
          <p className="text-sm text-muted-foreground">Manage school fees, payroll, expenses, and financial reports.</p>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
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
