"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { MessageSquare, Send, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { apiRequest } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";

interface AssistantMetric {
  label: string;
  value: string;
  data_type: "ACTUAL" | "PREDICTION" | "RECOMMENDATION";
  detail: string | null;
}

interface AssistantAnswer {
  question: string;
  intent: string;
  answer: string;
  data_type: "ACTUAL" | "PREDICTION" | "RECOMMENDATION" | "MIXED";
  metrics: AssistantMetric[];
  sources: string[];
  disclaimer: string | null;
  read_only: boolean;
  generated_at: string;
}

interface PromptsPayload {
  prompts: string[];
  role: string;
  read_only: boolean;
}

export function AiAssistantPanel({ branchId }: { branchId?: string }) {
  const { accessToken, user } = useAuth();
  const restaurantId = user?.restaurant_id ?? null;

  const [prompts, setPrompts] = useState<string[]>([]);
  const [question, setQuestion] = useState("");
  const [history, setHistory] = useState<AssistantAnswer[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadPrompts = useCallback(async () => {
    if (!accessToken || !restaurantId) return;
    try {
      const res = await apiRequest<PromptsPayload>(
        `/restaurants/${restaurantId}/assistant/prompts`,
        { accessToken },
      );
      setPrompts(res.prompts);
    } catch {
      // Non-fatal; user can still type a question
    }
  }, [accessToken, restaurantId]);

  useEffect(() => {
    void loadPrompts();
  }, [loadPrompts]);

  const askQuestion = async (qText: string) => {
    const clean = qText.trim();
    if (!accessToken || !restaurantId || clean.length < 2) return;
    setLoading(true);
    setError(null);
    try {
      const answer = await apiRequest<AssistantAnswer>(
        `/restaurants/${restaurantId}/assistant/ask`,
        {
          method: "POST",
          accessToken,
          body: JSON.stringify({
            question: clean,
            branch_id: branchId || undefined,
          }),
        },
      );
      setHistory((prev) => [answer, ...prev]);
      setQuestion("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to answer that question.");
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    void askQuestion(question);
  };

  const badgeClasses = (kind: string) =>
    kind === "ACTUAL"
      ? "border-green-200 bg-green-50 text-green-800"
      : "border-amber-200 bg-amber-50 text-amber-800";

  return (
    <div className="space-y-5 rounded-md border border-brand-border bg-white p-5">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="flex items-center gap-2 text-base font-semibold text-brand-navy">
            <MessageSquare className="h-4 w-4 text-brand-blue" aria-hidden="true" />
            AI Business Assistant
          </h2>
          <p className="mt-0.5 text-sm text-brand-muted">
            Ask questions against live authorized data. Strictly read-only — cannot execute
            payments, refunds, or edits.
          </p>
        </div>
        <span className="inline-flex w-fit items-center gap-1.5 rounded-md border border-brand-border bg-brand-surface px-2.5 py-1 text-xs font-medium text-brand-navy">
          <ShieldCheck className="h-3.5 w-3.5 text-brand-teal" aria-hidden="true" />
          Read-Only &amp; Role-Scoped
        </span>
      </div>

      {prompts.length > 0 ? (
        <div className="flex flex-wrap gap-2">
          {prompts.map((p) => (
            <button
              key={p}
              type="button"
              disabled={loading}
              onClick={() => void askQuestion(p)}
              className="rounded-md border border-brand-border bg-brand-surface px-3 py-1.5 text-left text-xs font-medium text-brand-navy transition-colors hover:border-brand-blue hover:bg-white disabled:opacity-50"
            >
              {p}
            </button>
          ))}
        </div>
      ) : null}

      <form onSubmit={handleSubmit} className="flex flex-col gap-2 sm:flex-row">
        <label htmlFor="assistant-question" className="sr-only">
          Ask a business question
        </label>
        <input
          id="assistant-question"
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="e.g. Which dish sells the most? or Which ingredients are running low?"
          className="h-10 flex-1 rounded-md border border-brand-border bg-white px-3 text-sm text-brand-navy focus:border-brand-blue focus:outline-none focus:ring-2 focus:ring-brand-blue/20"
        />
        <Button type="submit" disabled={loading || question.trim().length < 2}>
          <Send className="mr-1.5 h-4 w-4" aria-hidden="true" />
          {loading ? "Checking..." : "Ask Assistant"}
        </Button>
      </form>

      {error ? (
        <div
          role="alert"
          className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
        >
          {error}
        </div>
      ) : null}

      {history.length === 0 ? (
        <div className="rounded-md border border-dashed border-brand-border bg-brand-surface px-4 py-8 text-center text-sm text-brand-muted">
          Select a starter question above or type your own to query live restaurant records.
        </div>
      ) : (
        <div className="space-y-4">
          {history.map((item, idx) => (
            <div
              key={`${item.generated_at}-${idx}`}
              className="rounded-md border border-brand-border bg-brand-surface p-4"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-xs font-semibold text-brand-muted">Q: {item.question}</p>
                <span
                  className={`rounded-md border px-2 py-0.5 text-[11px] font-semibold ${badgeClasses(item.data_type)}`}
                >
                  {item.data_type}
                </span>
              </div>
              <p className="mt-2 text-sm leading-relaxed text-brand-navy">{item.answer}</p>

              {item.metrics.length > 0 ? (
                <div className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                  {item.metrics.map((m) => (
                    <div
                      key={`${m.label}-${m.value}`}
                      className="rounded-md border border-brand-border bg-white p-3"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs text-brand-muted">{m.label}</span>
                        <span
                          className={`rounded border px-1.5 py-0.5 text-[10px] font-semibold ${badgeClasses(m.data_type)}`}
                        >
                          {m.data_type}
                        </span>
                      </div>
                      <p className="mt-1 text-sm font-semibold text-brand-navy">{m.value}</p>
                      {m.detail ? (
                        <p className="mt-0.5 text-xs text-brand-muted">{m.detail}</p>
                      ) : null}
                    </div>
                  ))}
                </div>
              ) : null}

              {item.disclaimer ? (
                <p className="mt-3 rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
                  {item.disclaimer}
                </p>
              ) : null}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
