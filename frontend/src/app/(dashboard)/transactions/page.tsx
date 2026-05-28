"use client";

import { useQuery } from "@tanstack/react-query";
import { transactionsApi } from "@/lib/api";
import { formatCurrency, formatCategory } from "@/lib/utils";
import { useState } from "react";

const CATEGORIES = [
  "all", "food_dining", "shopping", "transportation",
  "entertainment", "utilities", "healthcare", "income", "transfer", "other",
];

interface Transaction {
  id: string;
  merchant_name?: string;
  description: string;
  category: string;
  transaction_date: string;
  amount: number;
  currency: string;
  is_pending: boolean;
  payment_channel?: string;
}

export default function TransactionsPage() {
  const [page, setPage] = useState(1);
  const [category, setCategory] = useState("all");

  const { data, isLoading } = useQuery({
    queryKey: ["transactions", page, category],
    queryFn: () =>
      transactionsApi
        .list({ page, size: 25, ...(category !== "all" && { category }) })
        .then((r) => r.data),
  });

  const transactions: Transaction[] = data?.transactions ?? [];
  const total: number = data?.total ?? 0;
  const totalPages = Math.ceil(total / 25);

  return (
    <div className="space-y-6">
      <div className="flex items-end justify-between">
        <div>
          <h1 className="text-xl font-semibold text-zinc-900">Transactions</h1>
          <p className="text-sm text-zinc-400 mt-0.5">
            {total > 0 ? `${total.toLocaleString()} records` : "No transactions yet"}
          </p>
        </div>
      </div>

      {/* Category filter */}
      <div className="flex flex-wrap gap-1.5">
        {CATEGORIES.map((cat) => (
          <button
            key={cat}
            onClick={() => { setCategory(cat); setPage(1); }}
            className={`px-3 py-1 rounded-sm text-xs font-medium capitalize transition-colors ${
              category === cat
                ? "bg-zinc-900 text-white"
                : "bg-white text-zinc-500 border border-zinc-200 hover:border-zinc-400 hover:text-zinc-900"
            }`}
          >
            {cat === "all" ? "All" : formatCategory(cat)}
          </button>
        ))}
      </div>

      {/* Table */}
      <div className="card overflow-hidden">
        <table className="w-full">
          <thead>
            <tr className="border-b border-zinc-200 bg-zinc-50">
              <th className="text-left px-5 py-3 section-label">Merchant</th>
              <th className="text-left px-5 py-3 section-label">Category</th>
              <th className="text-left px-5 py-3 section-label">Date</th>
              <th className="text-left px-5 py-3 section-label">Channel</th>
              <th className="text-right px-5 py-3 section-label">Amount</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-zinc-50">
            {isLoading ? (
              Array.from({ length: 8 }).map((_, i) => (
                <tr key={i} className="animate-pulse">
                  <td className="px-5 py-3"><div className="h-3.5 bg-zinc-100 rounded w-32" /></td>
                  <td className="px-5 py-3"><div className="h-3.5 bg-zinc-100 rounded w-20" /></td>
                  <td className="px-5 py-3"><div className="h-3.5 bg-zinc-100 rounded w-24" /></td>
                  <td className="px-5 py-3"><div className="h-3.5 bg-zinc-100 rounded w-16" /></td>
                  <td className="px-5 py-3"><div className="h-3.5 bg-zinc-100 rounded w-16 ml-auto" /></td>
                </tr>
              ))
            ) : transactions.length === 0 ? (
              <tr>
                <td colSpan={5} className="px-5 py-16 text-center text-zinc-400 text-sm">
                  No transactions found. Load demo data from Accounts first.
                </td>
              </tr>
            ) : (
              transactions.map((txn) => (
                <tr key={txn.id} className="hover:bg-zinc-50 transition-colors">
                  <td className="px-5 py-3">
                    <div>
                      <p className="text-sm text-zinc-900">
                        {txn.merchant_name || txn.description}
                      </p>
                      {txn.is_pending && (
                        <span className="text-xs text-zinc-400">pending</span>
                      )}
                    </div>
                  </td>
                  <td className="px-5 py-3">
                    <span className="badge capitalize">{formatCategory(txn.category)}</span>
                  </td>
                  <td className="px-5 py-3 text-sm text-zinc-500 font-mono whitespace-nowrap">
                    {txn.transaction_date}
                  </td>
                  <td className="px-5 py-3 text-sm text-zinc-400 capitalize">
                    {txn.payment_channel || "—"}
                  </td>
                  <td className="px-5 py-3 text-right">
                    <span className={txn.amount > 0 ? "amount-negative" : "amount-positive"}>
                      {txn.amount > 0 ? "−" : "+"}{formatCurrency(Math.abs(txn.amount))}
                    </span>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>

        {/* Pagination */}
        {totalPages > 1 && (
          <div className="px-5 py-3 border-t border-zinc-200 flex items-center justify-between">
            <p className="text-xs text-zinc-400 font-mono">
              page {page} / {totalPages}
            </p>
            <div className="flex gap-2">
              <button
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                disabled={page === 1}
                className="btn-secondary px-3 py-1 text-xs"
              >
                ← prev
              </button>
              <button
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                disabled={page === totalPages}
                className="btn-secondary px-3 py-1 text-xs"
              >
                next →
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
