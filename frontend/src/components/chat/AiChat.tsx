"use client";

import { useState, useRef, useEffect } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { aiChatApi } from "@/lib/api";
import { useAuthStore } from "@/store/auth";
import { cn } from "@/lib/utils";

// ─── Types ──────────────────────────────────────────────────────────────────

interface TraceStep {
  node: string;
  method?: string;
  docs?: number;
  model?: string;
  chars?: number;
  ms: number;
}

interface RetrievedDoc {
  content: string;
  similarity: number;
  method: string;
}

interface Message {
  role: "user" | "assistant";
  content: string;
  contextUsed?: number;
  retrievalMethod?: "vector" | "fulltext" | "none";
  executionTrace?: TraceStep[];
  retrievedDocs?: RetrievedDoc[];
}

const SUGGESTED_QUERIES = [
  "Where am I overspending this month?",
  "How can I reduce my food expenses?",
  "Give me 3 tips to save more money",
  "What is my biggest spending category?",
];

// ─── Markdown renderer ───────────────────────────────────────────────────────

function MarkdownContent({ content }: { content: string }) {
  return (
    <ReactMarkdown
      remarkPlugins={[remarkGfm]}
      components={{
        h1: ({ children }) => (
          <h1 className="text-sm font-semibold text-zinc-900 mt-4 mb-2 first:mt-0 pb-1 border-b border-zinc-100">{children}</h1>
        ),
        h2: ({ children }) => (
          <h2 className="text-sm font-semibold text-zinc-900 mt-3 mb-1.5 first:mt-0">{children}</h2>
        ),
        h3: ({ children }) => (
          <h3 className="text-xs font-semibold text-zinc-700 mt-2.5 mb-1 first:mt-0 uppercase tracking-wide">{children}</h3>
        ),
        p: ({ children }) => (
          <p className="text-sm text-zinc-700 leading-relaxed mb-2 last:mb-0">{children}</p>
        ),
        ul: ({ children }) => <ul className="my-1.5 space-y-1">{children}</ul>,
        ol: ({ children }) => <ol className="my-1.5 space-y-1 list-decimal list-inside">{children}</ol>,
        li: ({ children }) => (
          <li className="text-sm text-zinc-700 flex gap-2">
            <span className="text-zinc-300 shrink-0 mt-0.5 font-mono">—</span>
            <span>{children}</span>
          </li>
        ),
        table: ({ children }) => (
          <div className="my-3 overflow-x-auto border border-zinc-200 rounded-sm">
            <table className="w-full text-xs">{children}</table>
          </div>
        ),
        thead: ({ children }) => <thead className="bg-zinc-50 border-b border-zinc-200">{children}</thead>,
        th: ({ children }) => (
          <th className="px-3 py-2 text-left font-medium text-zinc-500 uppercase tracking-wide text-xs whitespace-nowrap">{children}</th>
        ),
        tbody: ({ children }) => <tbody className="divide-y divide-zinc-100">{children}</tbody>,
        td: ({ children }) => <td className="px-3 py-2 text-zinc-700 font-mono">{children}</td>,
        hr: () => <hr className="my-3 border-zinc-100" />,
        strong: ({ children }) => <strong className="font-semibold text-zinc-900">{children}</strong>,
        em: ({ children }) => <em className="italic text-zinc-500">{children}</em>,
        code: ({ children }) => (
          <code className="bg-zinc-100 text-zinc-800 px-1.5 py-0.5 rounded-sm text-xs font-mono">{children}</code>
        ),
        blockquote: ({ children }) => (
          <blockquote className="border-l-2 border-zinc-300 pl-3 my-2 text-zinc-500 italic text-sm">{children}</blockquote>
        ),
      }}
    >
      {content}
    </ReactMarkdown>
  );
}

// ─── Execution trace panel ───────────────────────────────────────────────────

function PipelineTrace({
  trace,
  docsCount,
  method,
}: {
  trace: TraceStep[];
  docsCount: number;
  method: string;
}) {
  const [open, setOpen] = useState(false);
  const totalMs = trace.reduce((s, t) => s + t.ms, 0);

  const shortModel = (m?: string) =>
    m ? m.replace("claude-", "").split("-").slice(0, 2).join("-") : "";

  return (
    <div className="mt-3 border-t border-zinc-100 pt-2.5">
      <button
        onClick={() => setOpen((v) => !v)}
        className="flex items-center gap-1.5 text-xs text-zinc-400 hover:text-zinc-600 transition-colors w-full text-left group"
      >
        <span className="font-mono text-zinc-300 group-hover:text-zinc-500">{open ? "▾" : "▸"}</span>
        <span className="font-mono text-zinc-400">
          retrieve → analyze → advise
        </span>
        <span className="ml-auto flex items-center gap-2 shrink-0">
          {method !== "none" && (
            <span className="badge">{method}</span>
          )}
          {docsCount > 0 && (
            <span className="text-zinc-400">{docsCount} docs</span>
          )}
          <span className="text-zinc-300">·</span>
          <span className="font-mono text-zinc-500">{(totalMs / 1000).toFixed(1)}s</span>
        </span>
      </button>

      {open && (
        <div className="mt-2 bg-zinc-50 border border-zinc-200 rounded-sm overflow-hidden">
          <table className="w-full text-xs font-mono">
            <tbody>
              {trace.map((step, i) => (
                <tr key={i} className="border-b border-zinc-100 last:border-0">
                  <td className="px-3 py-2 text-zinc-900 whitespace-nowrap w-36">{step.node}</td>
                  <td className="px-3 py-2 text-zinc-500 flex-1">
                    {step.method != null
                      ? `${step.method} · ${step.docs ?? 0} docs`
                      : `${shortModel(step.model)} · ${step.chars?.toLocaleString() ?? 0} chars`}
                  </td>
                  <td className="px-3 py-2 text-zinc-700 text-right whitespace-nowrap">
                    {step.ms.toLocaleString()}ms
                  </td>
                </tr>
              ))}
              <tr className="bg-zinc-100">
                <td className="px-3 py-1.5 text-zinc-400 font-medium" colSpan={2}>total</td>
                <td className="px-3 py-1.5 text-zinc-700 font-semibold text-right">
                  {totalMs.toLocaleString()}ms
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

// ─── Retrieved context panel ─────────────────────────────────────────────────

function ContextPanel({ docs, total }: { docs: RetrievedDoc[]; total: number }) {
  const [open, setOpen] = useState(false);

  if (!docs.length) return null;

  return (
    <div className="mt-1 border-t border-zinc-100 pt-2.5">
      <button
        onClick={() => setOpen((v) => !v)}
        className="flex items-center gap-1.5 text-xs text-zinc-400 hover:text-zinc-600 transition-colors w-full text-left group"
      >
        <span className="font-mono text-zinc-300 group-hover:text-zinc-500">{open ? "▾" : "▸"}</span>
        <span>Retrieved context</span>
        <span className="ml-1 text-zinc-300">·</span>
        <span className="font-mono">{total} transactions</span>
        <span className="ml-1 text-zinc-300">·</span>
        <span className="badge ml-0.5">{docs[0]?.method || "rag"}</span>
      </button>

      {open && (
        <div className="mt-2 space-y-1">
          {docs.map((doc, i) => (
            <div
              key={i}
              className="bg-zinc-50 border border-zinc-200 rounded-sm px-3 py-2"
            >
              <p className="text-xs font-mono text-zinc-700 leading-snug">{doc.content}</p>
              {doc.similarity > 0 && (
                <p className="text-xs text-zinc-400 mt-0.5 font-mono">
                  score: {doc.similarity.toFixed(4)}
                </p>
              )}
            </div>
          ))}
          {total > docs.length && (
            <p className="text-xs text-zinc-400 pl-1 font-mono">
              +{total - docs.length} more documents used in generation
            </p>
          )}
        </div>
      )}
    </div>
  );
}

// ─── Main component ───────────────────────────────────────────────────────────

export function AiChat() {
  const user = useAuthStore((s) => s.user);
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  const sendMessage = async (query: string) => {
    if (!query.trim() || !user || loading) return;

    const userMsg: Message = { role: "user", content: query };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setLoading(true);

    try {
      const res = await aiChatApi.chat(
        user.id,
        query,
        messages.map((m) => ({ role: m.role, content: m.content }))
      );
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: res.data.answer,
          contextUsed: res.data.context_used,
          retrievalMethod: res.data.retrieval_method,
          executionTrace: res.data.execution_trace,
          retrievedDocs: res.data.retrieved_docs,
        },
      ]);
    } catch {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: "Connection error. Please try again.",
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex flex-col h-[640px] card overflow-hidden">
      {/* Header */}
      <div className="px-4 py-3 border-b border-zinc-200 bg-white flex items-center justify-between shrink-0">
        <div className="flex items-center gap-2.5">
          <div className="w-6 h-6 bg-zinc-900 rounded-sm flex items-center justify-center">
            <span className="text-white text-xs font-bold font-mono">AI</span>
          </div>
          <div>
            <p className="text-sm font-semibold text-zinc-900">FinCore AI Advisor</p>
            <div className="flex items-center gap-1.5">
              <span className="w-1.5 h-1.5 bg-green-500 rounded-full" />
              <p className="text-xs text-zinc-400">ai-service · port 8001</p>
            </div>
          </div>
        </div>
        <div className="flex items-center gap-1.5">
          <span className="badge">LangGraph</span>
          <span className="badge">RAG</span>
          <span className="badge">pgvector</span>
        </div>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-4 py-4 space-y-4 bg-zinc-50">
        {messages.length === 0 && (
          <div className="h-full flex flex-col items-center justify-center gap-5 py-4">
            <div className="text-center">
              <p className="text-sm font-semibold text-zinc-900">
                LangGraph · RAG · Claude
              </p>
              <p className="text-xs text-zinc-400 mt-1 font-mono">
                retrieve_context → analyze_spending → generate_advice
              </p>
            </div>
            <div className="grid grid-cols-2 gap-2 w-full max-w-sm">
              {SUGGESTED_QUERIES.map((q) => (
                <button
                  key={q}
                  onClick={() => sendMessage(q)}
                  className="text-xs text-left p-3 border border-zinc-200 bg-white
                             hover:border-zinc-400 hover:bg-white
                             text-zinc-600 transition-all duration-100 rounded-sm"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg, i) => (
          <div key={i} className={cn("flex gap-2", msg.role === "user" ? "justify-end" : "justify-start")}>
            {/* AI label */}
            {msg.role === "assistant" && (
              <div className="w-6 h-6 bg-zinc-900 rounded-sm flex items-center justify-center text-white text-xs font-mono font-bold shrink-0 mt-1">
                AI
              </div>
            )}

            <div className={cn("max-w-[88%] text-sm", {
              "bg-zinc-900 text-white px-4 py-3 rounded-sm": msg.role === "user",
              "bg-white border border-zinc-200 px-4 py-3 rounded-sm": msg.role === "assistant",
            })}>
              {msg.role === "user" ? (
                <p className="text-sm leading-relaxed text-white">{msg.content}</p>
              ) : (
                <>
                  <MarkdownContent content={msg.content} />

                  {/* Execution trace */}
                  {msg.executionTrace && msg.executionTrace.length > 0 && (
                    <PipelineTrace
                      trace={msg.executionTrace}
                      docsCount={msg.contextUsed ?? 0}
                      method={msg.retrievalMethod ?? "none"}
                    />
                  )}

                  {/* Retrieved context */}
                  {msg.retrievedDocs && msg.retrievedDocs.length > 0 && (
                    <ContextPanel
                      docs={msg.retrievedDocs}
                      total={msg.contextUsed ?? msg.retrievedDocs.length}
                    />
                  )}
                </>
              )}
            </div>

            {/* User label */}
            {msg.role === "user" && (
              <div className="w-6 h-6 bg-zinc-200 rounded-sm flex items-center justify-center text-zinc-600 text-xs font-semibold shrink-0 mt-1">
                {user?.full_name?.charAt(0).toUpperCase() ?? "U"}
              </div>
            )}
          </div>
        ))}

        {/* Typing indicator */}
        {loading && (
          <div className="flex gap-2 justify-start">
            <div className="w-6 h-6 bg-zinc-900 rounded-sm flex items-center justify-center text-white text-xs font-mono font-bold shrink-0 mt-1">
              AI
            </div>
            <div className="bg-white border border-zinc-200 px-4 py-3 rounded-sm">
              <div className="flex gap-1 items-center h-4">
                {[0, 1, 2].map((i) => (
                  <div
                    key={i}
                    className="w-1.5 h-1.5 bg-zinc-400 rounded-full animate-bounce"
                    style={{ animationDelay: `${i * 0.18}s` }}
                  />
                ))}
              </div>
            </div>
          </div>
        )}

        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <div className="px-4 py-3 border-t border-zinc-200 bg-white shrink-0">
        <form
          onSubmit={(e) => { e.preventDefault(); sendMessage(input); }}
          className="flex gap-2"
        >
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about your finances…"
            className="input-field flex-1 text-sm"
            disabled={loading}
            autoComplete="off"
          />
          <button
            type="submit"
            disabled={loading || !input.trim()}
            className="btn-primary px-5 shrink-0"
          >
            Send
          </button>
        </form>
      </div>
    </div>
  );
}
