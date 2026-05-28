"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { accountsApi, api } from "@/lib/api";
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
        setDemoMsg("Demo data already loaded — check your dashboard.");
      } else {
        setDemoMsg(
          `Loaded ${d.transactions_created} transactions across ${d.date_range}.`
        );
        queryClient.invalidateQueries({ queryKey: ["accounts"] });
        queryClient.invalidateQueries({ queryKey: ["transactions"] });
        queryClient.invalidateQueries({ queryKey: ["analytics"] });
      }
    },
    onError: () => setDemoMsg("Failed to load demo data. Make sure you are logged in."),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-zinc-900">Accounts</h1>
        <p className="text-sm text-zinc-400 mt-0.5">Connected bank accounts</p>
      </div>

      {/* Demo mode banner */}
      <div className="card p-5 border-dashed border-2 border-zinc-200">
        <div className="flex items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 mb-1">
              <span className="badge">Demo Mode</span>
              <span className="text-xs text-zinc-400">No bank connection required</span>
            </div>
            <p className="text-sm text-zinc-600 mt-1">
              Seeds 128 realistic transactions across 90 days — food, transport, utilities, income.
              Immediately powers the AI advisor and analytics dashboard.
            </p>
            {demoMsg && (
              <p className="mt-2 text-sm font-mono text-zinc-700">{demoMsg}</p>
            )}
          </div>
          <button
            onClick={() => seedDemo.mutate()}
            disabled={seedDemo.isPending}
            className="btn-primary shrink-0 whitespace-nowrap"
          >
            {seedDemo.isPending ? "Loading…" : "Load Demo Data"}
          </button>
        </div>
      </div>

      {/* Accounts */}
      {isLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {[1, 2].map((i) => (
            <div key={i} className="card p-5 animate-pulse">
              <div className="h-4 bg-zinc-100 rounded w-1/2 mb-3" />
              <div className="h-7 bg-zinc-100 rounded w-1/3" />
            </div>
          ))}
        </div>
      ) : accounts && accounts.length > 0 ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {accounts.map((account) => (
            <div key={account.id} className="card p-5">
              <div className="flex items-start justify-between mb-4">
                <div>
                  <p className="text-xs text-zinc-400 mb-0.5">{account.institution_name}</p>
                  <p className="font-medium text-zinc-900 text-sm">{account.account_name}</p>
                </div>
                <span className="badge capitalize">{account.account_type}</span>
              </div>

              <div className="space-y-2">
                <div className="flex justify-between items-baseline">
                  <span className="text-xs text-zinc-400">Current Balance</span>
                  <span className="text-xl font-semibold text-zinc-900 tabular-nums font-mono">
                    {formatCurrency(account.current_balance)}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-xs text-zinc-400">Available</span>
                  <span className="text-sm text-zinc-600 font-mono">
                    {formatCurrency(account.available_balance)}
                  </span>
                </div>
              </div>

              <div className="mt-4 pt-3 border-t border-zinc-100 flex items-center justify-between">
                <span className="text-xs text-zinc-400 font-mono">
                  {account.mask ? `••••${account.mask}` : "no mask"}
                </span>
                <span className="text-xs text-zinc-400 font-mono">{account.currency}</span>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="card p-12 text-center">
          <p className="text-4xl mb-3 text-zinc-200">⊟</p>
          <p className="font-medium text-zinc-900 text-sm mb-1">No accounts connected</p>
          <p className="text-zinc-400 text-xs">
            Click &quot;Load Demo Data&quot; above to get started instantly.
          </p>
        </div>
      )}
    </div>
  );
}
