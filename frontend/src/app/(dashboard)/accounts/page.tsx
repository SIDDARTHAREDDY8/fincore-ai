"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { accountsApi, api } from "@/lib/api";
import { useAuthStore } from "@/store/auth";
import { formatCurrency } from "@/lib/utils";
import { useState } from "react";

interface Account {
  id: string;
  institution_name: string;
  account_name: string;
  account_type: string;
  mask: string | null;
  current_balance: number;
  available_balance: number;
  currency: string;
}

export default function AccountsPage() {
  const user = useAuthStore((s) => s.user);
  const queryClient = useQueryClient();
  const [demoMsg, setDemoMsg] = useState("");

  const { data: accounts, isLoading } = useQuery<Account[]>({
    queryKey: ["accounts"],
    queryFn: () => accountsApi.list().then((r) => r.data),
  });

  const seedDemo = useMutation({
    mutationFn: () => api.post("/demo/seed"),
    onSuccess: (res) => {
      const d = res.data;
      if (d.already_seeded) {
        setDemoMsg("Demo data already loaded — check your dashboard!");
      } else {
        setDemoMsg(`✓ Loaded ${d.transactions_created} transactions across ${d.date_range}`);
        queryClient.invalidateQueries({ queryKey: ["accounts"] });
        queryClient.invalidateQueries({ queryKey: ["transactions"] });
        queryClient.invalidateQueries({ queryKey: ["analytics"] });
      }
    },
    onError: () => setDemoMsg("Failed to load demo data. Make sure you're logged in."),
  });

  const typeColor: Record<string, string> = {
    checking: "bg-blue-100 text-blue-700",
    savings: "bg-green-100 text-green-700",
    credit: "bg-purple-100 text-purple-700",
    investment: "bg-amber-100 text-amber-700",
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Accounts</h1>
        <p className="text-slate-500 text-sm mt-1">Manage your connected bank accounts</p>
      </div>

      {/* Demo Mode Banner */}
      <div className="card p-6 border-2 border-dashed border-brand-200 dark:border-brand-800 bg-brand-50 dark:bg-brand-900/20">
        <div className="flex items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 mb-1">
              <span className="text-lg">✦</span>
              <h2 className="font-semibold text-slate-900 dark:text-white">Demo Mode</h2>
              <span className="text-xs bg-brand-600 text-white px-2 py-0.5 rounded-full">Recommended</span>
            </div>
            <p className="text-sm text-slate-600 dark:text-slate-300">
              Load 90 days of realistic transactions across all categories — food, shopping, income, utilities, and more.
              Powers the full AI chat and analytics dashboard instantly. No bank connection needed.
            </p>
            {demoMsg && (
              <p className="mt-2 text-sm font-medium text-brand-600 dark:text-brand-400">{demoMsg}</p>
            )}
          </div>
          <button
            onClick={() => seedDemo.mutate()}
            disabled={seedDemo.isPending}
            className="btn-primary shrink-0 whitespace-nowrap"
          >
            {seedDemo.isPending ? "Loading..." : "Load Demo Data"}
          </button>
        </div>
      </div>

      {/* Accounts List */}
      {isLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {[1, 2].map((i) => (
            <div key={i} className="card p-6 animate-pulse">
              <div className="h-4 bg-slate-200 rounded w-1/2 mb-3" />
              <div className="h-8 bg-slate-200 rounded w-1/3" />
            </div>
          ))}
        </div>
      ) : accounts && accounts.length > 0 ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {accounts.map((account) => (
            <div key={account.id} className="card p-6">
              <div className="flex items-start justify-between mb-4">
                <div>
                  <div className="flex items-center gap-2 mb-1">
                    <span className="text-xl">🏦</span>
                    <span className="text-sm font-medium text-slate-500">{account.institution_name}</span>
                  </div>
                  <h3 className="font-semibold text-slate-900 dark:text-white">{account.account_name}</h3>
                </div>
                <span className={`text-xs font-medium px-2.5 py-1 rounded-full capitalize ${typeColor[account.account_type] || "bg-slate-100 text-slate-600"}`}>
                  {account.account_type}
                </span>
              </div>

              <div className="space-y-2">
                <div className="flex justify-between text-sm">
                  <span className="text-slate-500">Current Balance</span>
                  <span className="font-bold text-slate-900 dark:text-white text-lg">
                    {formatCurrency(account.current_balance)}
                  </span>
                </div>
                <div className="flex justify-between text-sm">
                  <span className="text-slate-500">Available</span>
                  <span className="text-slate-700 dark:text-slate-300">
                    {formatCurrency(account.available_balance)}
                  </span>
                </div>
              </div>

              <div className="mt-4 pt-4 border-t border-slate-100 dark:border-slate-700 flex items-center justify-between">
                <span className="text-xs text-slate-400">
                  {account.mask ? `••••${account.mask}` : "No mask"}
                </span>
                <span className="text-xs text-slate-400">{account.currency}</span>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="card p-12 text-center">
          <p className="text-4xl mb-3">🏦</p>
          <h3 className="font-semibold text-slate-900 dark:text-white mb-1">No accounts yet</h3>
          <p className="text-slate-500 text-sm">Click &quot;Load Demo Data&quot; above to get started instantly.</p>
        </div>
      )}
    </div>
  );
}
