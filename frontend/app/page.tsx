"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";
import { createCase, listCases } from "@/lib/api";

export default function HomePage() {
  const qc = useQueryClient();
  const [name, setName] = useState("My tax year review");
  const q = useQuery({ queryKey: ["cases"], queryFn: listCases });
  const m = useMutation({
    mutationFn: () => createCase(name),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["cases"] }),
  });

  return (
    <div className="mx-auto max-w-3xl p-8 font-[family-name:var(--font-geist-sans)]">
      <header className="mb-10">
        <h1 className="text-2xl font-semibold tracking-tight">Taxchecker</h1>
        <p className="mt-2 text-sm text-zinc-400">
          Local-only reconciliation. Backend + Ollama stay on this machine — no cloud model calls.
        </p>
      </header>

      <section className="rounded-lg border border-zinc-800 bg-zinc-900/50 p-4 mb-8">
        <h2 className="text-sm font-medium text-zinc-300 mb-3">New case</h2>
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <input
            className="flex-1 rounded border border-zinc-700 bg-zinc-950 px-3 py-2 text-sm"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Case name"
          />
          <button
            type="button"
            className="rounded bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-500 disabled:opacity-50"
            disabled={m.isPending}
            onClick={() => m.mutate()}
          >
            {m.isPending ? "Creating…" : "Create case"}
          </button>
        </div>
        {m.isError && (
          <p className="mt-2 text-sm text-red-400">{(m.error as Error).message}</p>
        )}
      </section>

      <section>
        <h2 className="text-sm font-medium text-zinc-300 mb-3">Cases</h2>
        {q.isLoading && <p className="text-sm text-zinc-500">Loading…</p>}
        {q.isError && (
          <p className="text-sm text-red-400">
            Could not load cases. Is the API running at{" "}
            <code className="text-zinc-300">127.0.0.1:8000</code>?
          </p>
        )}
        <ul className="space-y-2">
          {(q.data ?? []).map((c) => (
            <li
              key={c.id}
              className="flex items-center justify-between rounded border border-zinc-800 bg-zinc-900/40 px-4 py-3"
            >
              <div>
                <div className="font-medium">{c.name}</div>
                <div className="text-xs text-zinc-500">{c.id}</div>
              </div>
              <div className="flex gap-2">
                <Link
                  className="rounded border border-zinc-700 px-3 py-1.5 text-xs hover:bg-zinc-800"
                  href={`/case/${c.id}/upload`}
                >
                  Upload
                </Link>
                <Link
                  className="rounded border border-zinc-700 px-3 py-1.5 text-xs hover:bg-zinc-800"
                  href={`/case/${c.id}/review`}
                >
                  Review
                </Link>
              </div>
            </li>
          ))}
        </ul>
        {q.data?.length === 0 && !q.isLoading && (
          <p className="text-sm text-zinc-500">No cases yet. Create one above.</p>
        )}
      </section>
    </div>
  );
}
