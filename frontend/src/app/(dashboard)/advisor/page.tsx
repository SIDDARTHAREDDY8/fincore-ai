"use client";

import { useQuery } from "@tanstack/react-query";
import { AiChat } from "@/components/chat/AiChat";
import { transactionsApi } from "@/lib/api";
import { aiChatApi } from "@/lib/api";
import { useAuthStore } from "@/store/auth";
import { formatCurrency, getCategoryColor } from "@/lib/utils";
import { useState } from "react";

interface BudgetAlert {
  category: string;
  spent: number;
  budget: number;
  pct_over: number;
  severity: string;
}

export default function AdvisorPage() {
  const user = useAuthStore((s) => s.user);
  const [budgetReport, setBudgetReport] = useState<{ report: string; alerts: BudgetAlert[] } | null>(null);
  const [loadingReport, setLoadingReport] = useState(false);

  const now = new Date();
  const { data: analytics } = useQuery({
    queryKey: ["analytics", now.getFullYear(), now.getMonth() + 1],
    queryFn: () =>
      transactionsApi.monthlyAnalytics(now.getFullYear(), now.getMonth() + 1).then((r) => r.data),
  });

  const runBudgetMonitor = async () => {
    if (!user || !analytics?.by_category) return;
    setLoadingReport(true);
    try {
      const res = await aiChatApi.budgetReport(
        user.id,
        analytics.by_category.map((c: { category: string; total: number; count: number }) => ({
          category: c.category,
          total: c.total,
          count: c.count,
        }))
      );
      setBudgetReport(res.data);
    } finally {
      setLoadingReport(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">AI Financial Advisor</h1>
        <p className="text-slate-500 text-sm mt-1">
          Powered by Claude + LangGraph · Grounded in your real transaction data via RAG
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Chat — main column */}
        <div className="lg:col-span-2">
          <AiChat />
        </div>

        {/* Right panel */}
        <div className="space-y-4">
          {/* Budget Monitor */}
          <div className="card p-5">
            <div className="flex items-center justify-between mb-3">
              <h3 className="font-semibold text-slate-900 dark:text-white text-sm">Budget Monitor Agent</h3>
              <span className="text-xs bg-emerald-100 text-emerald-700 px-2 py-0.5 rounded-full">LangGraph</span>
            </div>
            <p className="text-xs text-slate-500 mb-4">
              Run the autonomous budget agent to analyze this month&apos;s spending against your limits.
            </p>
            <button
              onClick={runBudgetMonitor}
              disabled={loadingReport || !analytics?.by_category?.length}
              className="btn-primary w-full text-sm py-2"
            >
              {loadingReport ? "Analyzing..." : "Run Budget Analysis"}
            </button>

            {budgetReport && (
              <div className="mt-4 space-y-3">
                {budgetReport.alerts.length > 0 && (
                  <div className="space-y-2">
                    {budgetReport.alerts.map((alert) => (
                      <div
                        key={alert.category}
                        className={`p-3 rounded-lg text-xs ${
                          alert.severity === "high"
                            ? "bg-red-50 border border-red-200 text-red-700"
                            : "bg-amber-50 border border-amber-200 text-amber-700"
                        }`}
                      >
                        <div className="flex justify-between font-semibold capitalize mb-0.5">
                          <span>{alert.category.replace("_", " ")}</span>
                          <span>{alert.pct_over}% over</span>
                        </div>
                        <div className="flex justify-between text-xs opacity-75">
                          <span>Spent: {formatCurrency(alert.spent)}</span>
                          <span>Budget: {formatCurrency(alert.budget)}</span>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
                <div className="p-3 bg-slate-50 dark:bg-slate-800 rounded-lg text-xs text-slate-700 dark:text-slate-300 leading-relaxed">
                  {budgetReport.report}
                </div>
              </div>
            )}
          </div>

          {/* This month's spending */}
          {analytics?.by_category && analytics.by_category.length > 0 && (
            <div className="card p-5">
              <h3 className="font-semibold text-slate-900 dark:text-white text-sm mb-3">
                This Month
              </h3>
              <div className="space-y-2">
                {analytics.by_category.slice(0, 6).map((cat: { category: string; total: number; percentage: number }) => (
                  <div key={cat.category} className="flex items-center gap-2">
                    <div className="w-2.5 h-2.5 rounded-full shrink-0" style={{ background: getCategoryColor(cat.category) }} />
                    <span className="text-xs text-slate-600 dark:text-slate-300 capitalize flex-1 truncate">
                      {cat.category.replace("_", " ")}
                    </span>
                    <span className="text-xs font-semibold text-slate-900 dark:text-white">
                      {formatCurrency(cat.total)}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* How it works */}
          <div className="card p-5">
            <h3 className="font-semibold text-slate-900 dark:text-white text-sm mb-3">How It Works</h3>
            <div className="space-y-3 text-xs text-slate-500">
              <div className="flex gap-2">
                <span className="text-brand-500 font-bold shrink-0">1.</span>
                <span>Your question is embedded with OpenAI and matched against your transactions using pgvector similarity search (RAG)</span>
              </div>
              <div className="flex gap-2">
                <span className="text-brand-500 font-bold shrink-0">2.</span>
                <span>LangGraph runs a 3-step agent: retrieve → analyze → advise</span>
              </div>
              <div className="flex gap-2">
                <span className="text-brand-500 font-bold shrink-0">3.</span>
                <span>Claude generates advice grounded only in your real transaction history</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
