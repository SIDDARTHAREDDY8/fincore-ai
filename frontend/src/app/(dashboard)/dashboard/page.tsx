"use client";

import { useQuery } from "@tanstack/react-query";
import { transactionsApi, accountsApi } from "@/lib/api";
import { StatCard } from "@/components/dashboard/StatCard";
import { AiChat } from "@/components/chat/AiChat";
import { formatCurrency, getCategoryColor } from "@/lib/utils";
import { PieChart, Pie, Cell, AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer } from "recharts";

export default function DashboardPage() {
  const now = new Date();
  const year = now.getFullYear();
  const month = now.getMonth() + 1;

  const { data: accounts } = useQuery({
    queryKey: ["accounts"],
    queryFn: () => accountsApi.list().then((r) => r.data),
  });

  const { data: analytics } = useQuery({
    queryKey: ["analytics", year, month],
    queryFn: () => transactionsApi.monthlyAnalytics(year, month).then((r) => r.data),
  });

  const { data: recentTxns } = useQuery({
    queryKey: ["transactions"],
    queryFn: () => transactionsApi.list({ size: 10 }).then((r) => r.data),
  });

  const totalBalance = accounts?.reduce((sum: number, a: { current_balance: number }) => sum + a.current_balance, 0) ?? 0;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Overview</h1>
        <p className="text-slate-500 text-sm mt-1">Your financial snapshot for {now.toLocaleString("default", { month: "long", year: "numeric" })}</p>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          label="Total Balance"
          value={formatCurrency(totalBalance)}
          change="+2.4% vs last month"
          changeType="positive"
        />
        <StatCard
          label="Monthly Spending"
          value={formatCurrency(Number(analytics?.total_spent ?? 0))}
          change={analytics ? `${analytics.by_category?.length} categories` : ""}
          changeType="neutral"
        />
        <StatCard
          label="Monthly Income"
          value={formatCurrency(Number(analytics?.total_income ?? 0))}
          changeType="positive"
        />
        <StatCard
          label="Net Savings"
          value={formatCurrency(Number(analytics?.net ?? 0))}
          changeType={Number(analytics?.net ?? 0) >= 0 ? "positive" : "negative"}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Spending by Category */}
        <div className="card p-6">
          <h2 className="text-base font-semibold text-slate-900 dark:text-white mb-4">Spending by Category</h2>
          {analytics?.by_category && analytics.by_category.length > 0 ? (
            <>
              <ResponsiveContainer width="100%" height={200}>
                <PieChart>
                  <Pie data={analytics.by_category} dataKey="total" nameKey="category" cx="50%" cy="50%" outerRadius={80}>
                    {analytics.by_category.map((entry: { category: string }, i: number) => (
                      <Cell key={i} fill={getCategoryColor(entry.category)} />
                    ))}
                  </Pie>
                  <Tooltip formatter={(v: number) => formatCurrency(v)} />
                </PieChart>
              </ResponsiveContainer>
              <div className="space-y-2 mt-4">
                {analytics.by_category.slice(0, 5).map((cat: { category: string; total: number; percentage: number }) => (
                  <div key={cat.category} className="flex items-center justify-between text-sm">
                    <div className="flex items-center gap-2">
                      <div className="w-3 h-3 rounded-full" style={{ background: getCategoryColor(cat.category) }} />
                      <span className="text-slate-600 dark:text-slate-300 capitalize">{cat.category.replace("_", " ")}</span>
                    </div>
                    <div className="text-right">
                      <span className="font-medium text-slate-900 dark:text-white">{formatCurrency(cat.total)}</span>
                      <span className="text-slate-400 ml-2 text-xs">{cat.percentage}%</span>
                    </div>
                  </div>
                ))}
              </div>
            </>
          ) : (
            <p className="text-slate-400 text-sm text-center py-8">No spending data yet</p>
          )}
        </div>

        {/* Recent Transactions */}
        <div className="card p-6 lg:col-span-2">
          <h2 className="text-base font-semibold text-slate-900 dark:text-white mb-4">Recent Transactions</h2>
          <div className="space-y-3">
            {recentTxns?.transactions?.slice(0, 8).map((txn: {
              id: string; merchant_name?: string; description: string;
              category: string; transaction_date: string; amount: number;
            }) => (
              <div key={txn.id} className="flex items-center justify-between py-2 border-b border-slate-100 dark:border-slate-700 last:border-0">
                <div className="flex items-center gap-3">
                  <div className="w-9 h-9 rounded-full flex items-center justify-center text-white text-xs font-bold"
                    style={{ background: getCategoryColor(txn.category) }}>
                    {(txn.merchant_name || txn.description).charAt(0).toUpperCase()}
                  </div>
                  <div>
                    <p className="text-sm font-medium text-slate-900 dark:text-white">
                      {txn.merchant_name || txn.description}
                    </p>
                    <p className="text-xs text-slate-400 capitalize">{txn.category.replace("_", " ")} · {txn.transaction_date}</p>
                  </div>
                </div>
                <span className={txn.amount > 0 ? "amount-negative" : "amount-positive"}>
                  {txn.amount > 0 ? "-" : "+"}{formatCurrency(Math.abs(txn.amount))}
                </span>
              </div>
            ))}
            {!recentTxns?.transactions?.length && (
              <p className="text-slate-400 text-sm text-center py-8">No transactions yet. Connect a bank account to get started.</p>
            )}
          </div>
        </div>
      </div>

      {/* AI Chat */}
      <div>
        <h2 className="text-base font-semibold text-slate-900 dark:text-white mb-4">AI Financial Advisor</h2>
        <AiChat />
      </div>
    </div>
  );
}
