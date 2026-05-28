"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { AiChat } from "@/components/chat/AiChat";
import { transactionsApi, aiChatApi, budgetsApi } from "@/lib/api";
import { useAuthStore } from "@/store/auth";
import { formatCurrency, formatCategory } from "@/lib/utils";
import { useState } from "react";

interface BudgetAlert {
  category: string;
  spent: number;
  budget: number;
  pct_over: number;
  severity: string;
}

interface BudgetItem {
  category: string;
  monthly_limit: number;
}

// Pipeline architecture — shows the real system visibly
function ArchitecturePanel() {
  return (
    <div className="card p-5">
      <p className="section-label mb-4">Pipeline Architecture</p>
      <div className="space-y-0 font-mono text-xs">
        <div className="flex items-start gap-2">
          <span className="text-zinc-300 mt-0.5">┌</span>
          <div>
            <span className="text-zinc-900 font-medium">Kafka consumer</span>
            <p className="text-zinc-400">txn.processed topic</p>
          </div>
        </div>
        <div className="flex items-start gap-2">
          <span className="text-zinc-200">│</span>
          <p className="text-zinc-400">OpenAI embed → pgvector store</p>
        </div>
        <div className="flex items-start gap-2 mb-3">
          <span className="text-zinc-300">└</span>
          <p className="text-zinc-400">fallback: PostgreSQL FTS index</p>
        </div>
        <div className="border-t border-zinc-100 my-3" />
        <div className="flex items-start gap-2">
          <span className="text-zinc-300 mt-0.5">┌</span>
          <div>
            <span className="text-zinc-900 font-medium">User query</span>
          </div>
        </div>
        <div className="flex items-start gap-2">
          <span className="text-zinc-200">│</span>
          <div>
            <span className="text-zinc-700">LangGraph StateGraph</span>
            <div className="ml-2 mt-1 space-y-0.5">
              <p className="text-zinc-400">├ retrieve_context (RAG)</p>
              <p className="text-zinc-400">├ analyze_spending (LLM)</p>
              <p className="text-zinc-400">└ generate_advice (LLM)</p>
            </div>
          </div>
        </div>
        <div className="flex items-start gap-2">
          <span className="text-zinc-300">└</span>
          <p className="text-zinc-400">grounded response + trace</p>
        </div>
        <div className="border-t border-zinc-100 my-3" />
        <p className="text-zinc-400 mb-1">Services</p>
        <p className="text-zinc-500">core-api    :8000  FastAPI</p>
        <p className="text-zinc-500">ai-service  :8001  FastAPI</p>
        <p className="text-zinc-500">ingestion   :8080  Spring Boot</p>
        <p className="text-zinc-500">postgres    :5432  pgvector</p>
        <p className="text-zinc-500">kafka       :9092  Confluent</p>
      </div>
    </div>
  );
}

function BudgetEditor({ budgets, onChange }: {
  budgets: BudgetItem[];
  onChange: (b: BudgetItem[]) => void;
}) {
  const setLimit = (category: string, value: string) => {
    const n = parseFloat(value);
    if (isNaN(n) || n <= 0) return;
    onChange(budgets.map((b) => b.category === category ? { ...b, monthly_limit: n } : b));
  };

  return (
    <div className="space-y-2">
      {budgets.map((b) => (
        <div key={b.category} className="flex items-center gap-2">
          <span className="text-xs text-zinc-600 w-28 shrink-0">
            {formatCategory(b.category)}
          </span>
          <div className="flex items-center flex-1 border border-zinc-200 rounded-sm overflow-hidden">
            <span className="px-2 text-xs text-zinc-400 border-r border-zinc-200 bg-zinc-50">$</span>
            <input
              type="number"
              min={1}
              step={50}
              value={b.monthly_limit}
              onChange={(e) => setLimit(b.category, e.target.value)}
              className="flex-1 px-2 py-1 text-xs font-mono text-zinc-900 bg-white outline-none"
            />
            <span className="px-2 text-xs text-zinc-400 border-l border-zinc-200 bg-zinc-50">/mo</span>
          </div>
        </div>
      ))}
    </div>
  );
}

export default function AdvisorPage() {
  const user = useAuthStore((s) => s.user);
  const queryClient = useQueryClient();
  const [budgetReport, setBudgetReport] = useState<{ report: string; alerts: BudgetAlert[] } | null>(null);
  const [loadingReport, setLoadingReport] = useState(false);
  const [backfilling, setBackfilling] = useState(false);
  const [backfillResult, setBackfillResult] = useState<{ embedded: number; model: string } | null>(null);
  const [localBudgets, setLocalBudgets] = useState<BudgetItem[] | null>(null);
  const [saved, setSaved] = useState(false);

  // ── Budgets ──────────────────────────────────────────────────────────────
  const { data: budgetsData } = useQuery({
    queryKey: ["budgets"],
    queryFn: () => budgetsApi.get().then((r) => r.data.budgets as BudgetItem[]),
    enabled: !!user,
    onSuccess: (data: BudgetItem[]) => {
      // Initialise local editable state once
      if (!localBudgets) setLocalBudgets(data);
    },
  } as Parameters<typeof useQuery>[0]);

  const saveMutation = useMutation({
    mutationFn: (budgets: BudgetItem[]) => budgetsApi.update(budgets),
    onSuccess: () => {
      setSaved(true);
      queryClient.invalidateQueries({ queryKey: ["budgets"] });
      setTimeout(() => setSaved(false), 2000);
    },
  });

  const displayBudgets = localBudgets ?? budgetsData ?? [];

  // ── Embedding status ─────────────────────────────────────────────────────
  const { data: embStatus, refetch: refetchStatus } = useQuery({
    queryKey: ["embedding-status", user?.id],
    queryFn: () => aiChatApi.embeddingStatus(user!.id).then((r) => r.data),
    enabled: !!user,
    refetchInterval: backfilling ? 3000 : false,
  });

  const runBackfill = async () => {
    if (!user) return;
    setBackfilling(true);
    setBackfillResult(null);
    try {
      const res = await aiChatApi.backfillEmbeddings(user.id);
      setBackfillResult(res.data);
      refetchStatus();
      queryClient.invalidateQueries({ queryKey: ["embedding-status"] });
    } catch {
      /* ignore */
    } finally {
      setBackfilling(false);
    }
  };

  // ── Analytics ────────────────────────────────────────────────────────────
  const now = new Date();
  const { data: analytics } = useQuery({
    queryKey: ["analytics", now.getFullYear(), now.getMonth() + 1],
    queryFn: () =>
      transactionsApi.monthlyAnalytics(now.getFullYear(), now.getMonth() + 1).then((r) => r.data),
  });

  // ── Budget monitor ───────────────────────────────────────────────────────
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
        })),
        displayBudgets,   // pass the user's actual saved limits
      );
      setBudgetReport(res.data);
    } finally {
      setLoadingReport(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-end justify-between">
        <div>
          <h1 className="text-xl font-semibold text-zinc-900">AI Advisor</h1>
          <p className="text-sm text-zinc-400 mt-0.5">
            Claude + LangGraph · grounded in your transaction data via RAG
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Chat — main column */}
        <div className="lg:col-span-2">
          <AiChat />
        </div>

        {/* Right panel */}
        <div className="space-y-4">

          {/* ── Monthly budget limits ────────────────────────────────── */}
          <div className="card p-5">
            <div className="flex items-center justify-between mb-3">
              <p className="section-label">Monthly Budgets</p>
              {saved && (
                <span className="text-xs font-mono text-green-700">saved</span>
              )}
            </div>
            <p className="text-xs text-zinc-400 mb-4">
              Set your own limits. The budget monitor uses these values.
            </p>

            {displayBudgets.length > 0 ? (
              <>
                <BudgetEditor
                  budgets={displayBudgets}
                  onChange={setLocalBudgets}
                />
                <button
                  onClick={() => saveMutation.mutate(displayBudgets)}
                  disabled={saveMutation.isPending}
                  className="btn-primary w-full mt-4 text-xs py-1.5"
                >
                  {saveMutation.isPending ? "Saving…" : "Save Limits"}
                </button>
              </>
            ) : (
              <p className="text-xs text-zinc-400">Loading…</p>
            )}
          </div>

          {/* ── Budget monitor agent ─────────────────────────────────── */}
          <div className="card p-5">
            <div className="flex items-center justify-between mb-2">
              <p className="section-label">Budget Monitor Agent</p>
              <span className="badge">LangGraph</span>
            </div>
            <p className="text-xs text-zinc-500 mb-4">
              Compares this month&apos;s spending against your limits above
              and generates a remediation plan via Claude.
            </p>
            <button
              onClick={runBudgetMonitor}
              disabled={loadingReport || !analytics?.by_category?.length}
              className="btn-primary w-full"
            >
              {loadingReport ? "Analyzing…" : "Run Budget Analysis"}
            </button>

            {budgetReport && (
              <div className="mt-4 space-y-2">
                {budgetReport.alerts.length === 0 && (
                  <p className="text-xs text-zinc-500 italic">
                    All categories within budget.
                  </p>
                )}
                {budgetReport.alerts.map((alert) => (
                  <div
                    key={alert.category}
                    className={`p-3 rounded-sm text-xs border ${
                      alert.severity === "high"
                        ? "bg-red-50 border-red-200 text-red-700"
                        : "bg-zinc-50 border-zinc-200 text-zinc-700"
                    }`}
                  >
                    <div className="flex justify-between font-medium capitalize mb-0.5">
                      <span>{formatCategory(alert.category)}</span>
                      <span>{alert.pct_over}% over</span>
                    </div>
                    <div className="flex justify-between text-xs opacity-70 font-mono">
                      <span>spent {formatCurrency(alert.spent)}</span>
                      <span>limit {formatCurrency(alert.budget)}</span>
                    </div>
                  </div>
                ))}
                {budgetReport.report && (
                  <div className="p-3 bg-zinc-50 border border-zinc-200 rounded-sm text-xs leading-relaxed">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>
                      {budgetReport.report}
                    </ReactMarkdown>
                  </div>
                )}
              </div>
            )}
          </div>

          {/* ── Vector RAG status ────────────────────────────────────── */}
          <div className="card p-5">
            <div className="flex items-center justify-between mb-2">
              <p className="section-label">Vector RAG Status</p>
              <span className={`badge ${embStatus?.rag_mode === "vector" ? "border-green-300 text-green-700 bg-green-50" : ""}`}>
                {embStatus?.rag_mode === "vector" ? "pgvector" : "FTS fallback"}
              </span>
            </div>

            {embStatus && (
              <div className="font-mono text-xs space-y-1 mb-3">
                <div className="flex justify-between">
                  <span className="text-zinc-400">transactions</span>
                  <span className="text-zinc-700">{embStatus.total_transactions}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-zinc-400">embedded</span>
                  <span className={embStatus.embedded > 0 ? "text-green-700" : "text-zinc-400"}>
                    {embStatus.embedded}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-zinc-400">missing</span>
                  <span className={embStatus.missing > 0 ? "text-zinc-900 font-medium" : "text-zinc-400"}>
                    {embStatus.missing}
                  </span>
                </div>
                <div className="mt-2 h-1.5 bg-zinc-100 rounded-full overflow-hidden">
                  <div
                    className="h-full bg-zinc-900 transition-all duration-500"
                    style={{ width: `${embStatus.pct}%` }}
                  />
                </div>
                <p className="text-zinc-400">{embStatus.pct}% covered</p>
              </div>
            )}

            {embStatus?.missing > 0 && (
              <>
                <p className="text-xs text-zinc-500 mb-3">
                  Demo data was seeded directly to Postgres, bypassing Kafka.
                  Backfill creates OpenAI embeddings so pgvector semantic search activates.
                </p>
                <button
                  onClick={runBackfill}
                  disabled={backfilling}
                  className="btn-primary w-full text-xs py-2"
                >
                  {backfilling ? "Embedding via OpenAI…" : "Backfill Embeddings (OpenAI)"}
                </button>
              </>
            )}

            {backfillResult && (
              <p className="mt-2 text-xs font-mono text-green-700">
                {backfillResult.embedded} transactions embedded via {backfillResult.model}
              </p>
            )}

            {embStatus?.rag_mode === "vector" && (
              <p className="text-xs font-mono text-green-700">
                pgvector active — semantic search enabled
              </p>
            )}
          </div>

          {/* ── This month ───────────────────────────────────────────── */}
          {analytics?.by_category && analytics.by_category.length > 0 && (
            <div className="card p-5">
              <p className="section-label mb-3">This Month</p>
              <div className="space-y-2">
                {analytics.by_category.slice(0, 6).map(
                  (cat: { category: string; total: number; percentage: number }) => (
                    <div key={cat.category} className="flex items-center justify-between">
                      <span className="text-xs text-zinc-600 capitalize">
                        {formatCategory(cat.category)}
                      </span>
                      <div className="flex items-center gap-2">
                        <span className="text-xs text-zinc-400 font-mono">{cat.percentage}%</span>
                        <span className="text-xs font-mono font-medium text-zinc-900">
                          {formatCurrency(cat.total)}
                        </span>
                      </div>
                    </div>
                  )
                )}
              </div>
            </div>
          )}

          <ArchitecturePanel />
        </div>
      </div>
    </div>
  );
}
