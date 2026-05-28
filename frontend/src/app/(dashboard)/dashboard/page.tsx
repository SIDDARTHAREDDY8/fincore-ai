"use client";

import { useQuery } from "@tanstack/react-query";
import { transactionsApi, accountsApi } from "@/lib/api";
import { StatCard } from "@/components/dashboard/StatCard";
import { AiChat } from "@/components/chat/AiChat";
import { formatCurrency, formatCategory, getCategoryColor } from "@/lib/utils";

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

  const totalBalance = accounts?.reduce(
    (sum: number, a: { current_balance: number }) => sum + a.current_balance,
    0
  ) ?? 0;

  const netSavings = Number(analytics?.net ?? 0);
  const maxCategoryTotal = analytics?.by_category?.[0]?.total ?? 1;

  return (
    <div className="space-y-8">
      {/* Page header */}
      <div className="flex items-end justify-between">
        <div>
          <h1 className="text-xl font-semibold text-zinc-900">Overview</h1>
          <p className="text-sm text-zinc-400 mt-0.5">
            {now.toLocaleString("default", { month: "long", year: "numeric" })}
          </p>
        </div>
        <p className="text-xs font-mono text-zinc-400">
          core-api · ai-service · kafka
        </p>
      </div>

      {/* Stat row */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          label="Total Balance"
          value={formatCurrency(totalBalance)}
          sub="across all accounts"
          trend="neutral"
        />
        <StatCard
          label="Monthly Spending"
          value={formatCurrency(Number(analytics?.total_spent ?? 0))}
          sub={analytics ? `${analytics.by_category?.length ?? 0} categories` : "—"}
          trend="neutral"
        />
        <StatCard
          label="Monthly Income"
          value={formatCurrency(Number(analytics?.total_income ?? 0))}
          trend="up"
        />
        <StatCard
          label="Net Savings"
          value={formatCurrency(netSavings)}
          trend={netSavings >= 0 ? "up" : "down"}
          sub={netSavings >= 0 ? "positive cash flow" : "spending exceeds income"}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Spending by category — horizontal bar chart */}
        <div className="card p-5">
          <p className="text-xs font-medium text-zinc-400 uppercase tracking-wider mb-4">
            Spending by Category
          </p>
          {analytics?.by_category && analytics.by_category.length > 0 ? (
            <div className="space-y-3">
              {analytics.by_category.slice(0, 7).map(
                (cat: { category: string; total: number; percentage: number }) => (
                  <div key={cat.category}>
                    <div className="flex items-center justify-between mb-1">
                      <span className="text-xs text-zinc-600 capitalize">
                        {formatCategory(cat.category)}
                      </span>
                      <span className="text-xs font-mono font-medium text-zinc-900">
                        {formatCurrency(cat.total)}
                      </span>
                    </div>
                    <div className="h-1.5 bg-zinc-100 rounded-full overflow-hidden">
                      <div
                        className="h-full rounded-full transition-all duration-500"
                        style={{
                          width: `${(cat.total / maxCategoryTotal) * 100}%`,
                          background: getCategoryColor(cat.category),
                        }}
                      />
                    </div>
                  </div>
                )
              )}
            </div>
          ) : (
            <p className="text-zinc-400 text-xs text-center py-8">No spending data yet</p>
          )}
        </div>

        {/* Recent transactions */}
        <div className="card lg:col-span-2 overflow-hidden">
          <div className="px-5 py-4 border-b border-zinc-100">
            <p className="text-xs font-medium text-zinc-400 uppercase tracking-wider">
              Recent Transactions
            </p>
          </div>
          <div className="divide-y divide-zinc-50">
            {recentTxns?.transactions?.slice(0, 8).map(
              (txn: {
                id: string;
                merchant_name?: string;
                description: string;
                category: string;
                transaction_date: string;
                amount: number;
              }) => (
                <div key={txn.id} className="flex items-center justify-between px-5 py-3 hover:bg-zinc-50 transition-colors">
                  <div className="flex items-center gap-3 min-w-0">
                    <div
                      className="w-7 h-7 rounded-sm flex items-center justify-center text-white text-xs font-semibold shrink-0"
                      style={{ background: getCategoryColor(txn.category) }}
                    >
                      {(txn.merchant_name || txn.description).charAt(0).toUpperCase()}
                    </div>
                    <div className="min-w-0">
                      <p className="text-sm text-zinc-900 truncate">
                        {txn.merchant_name || txn.description}
                      </p>
                      <p className="text-xs text-zinc-400 capitalize">
                        {formatCategory(txn.category)} · {txn.transaction_date}
                      </p>
                    </div>
                  </div>
                  <span className={txn.amount > 0 ? "amount-negative" : "amount-positive"}>
                    {txn.amount > 0 ? "−" : "+"}{formatCurrency(Math.abs(txn.amount))}
                  </span>
                </div>
              )
            )}
            {!recentTxns?.transactions?.length && (
              <p className="text-zinc-400 text-xs text-center py-10">
                No transactions yet — load demo data from Accounts
              </p>
            )}
          </div>
        </div>
      </div>

      {/* AI Chat */}
      <div>
        <div className="flex items-center gap-3 mb-3">
          <p className="text-xs font-medium text-zinc-400 uppercase tracking-wider">
            AI Financial Advisor
          </p>
          <div className="flex gap-1.5">
            <span className="badge">LangGraph</span>
            <span className="badge">RAG</span>
          </div>
        </div>
        <AiChat />
      </div>
    </div>
  );
}
