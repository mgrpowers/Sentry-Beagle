"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useMemo, useState } from "react";
import { type AuditFinding, getCase, runAudit } from "@/lib/api";

type SortKey = "severity" | "code" | "source";

export default function ReviewPage() {
  const params = useParams();
  const caseId = params.id as string;
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["case", caseId], queryFn: () => getCase(caseId) });
  const [report, setReport] = useState<Awaited<ReturnType<typeof runAudit>>["report"] | null>(null);
  const [selected, setSelected] = useState<AuditFinding | null>(null);
  const [sortKey, setSortKey] = useState<SortKey>("severity");
  const [includeLlm, setIncludeLlm] = useState(true);

  const auditMut = useMutation({
    mutationFn: () => runAudit(caseId, includeLlm),
    onSuccess: (r) => setReport(r.report),
  });

  const sorted = useMemo(() => {
    const f = [...(report?.findings ?? [])];
    const sevOrder = { fail: 0, warn: 1, pass: 2 };
    f.sort((a, b) => {
      if (sortKey === "severity") {
        return (sevOrder[a.severity] ?? 9) - (sevOrder[b.severity] ?? 9);
      }
      if (sortKey === "code") return a.code.localeCompare(b.code);
      return a.source.localeCompare(b.source);
    });
    return f;
  }, [report, sortKey]);

  const docName = (id: string) =>
    q.data?.documents.find((d) => d.id === id)?.original_filename ?? id.slice(0, 8);

  return (
    <div className="mx-auto max-w-6xl p-6 font-[family-name:var(--font-geist-sans)]">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold">Reconciliation</h1>
          <p className="text-sm text-zinc-400 mt-1">Case: {caseId}</p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <label className="flex items-center gap-2 text-xs text-zinc-400">
            <input
              type="checkbox"
              checked={includeLlm}
              onChange={(e) => setIncludeLlm(e.target.checked)}
            />
            Include Ollama second opinion
          </label>
          <button
            type="button"
            className="rounded bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-500 disabled:opacity-50"
            disabled={auditMut.isPending}
            onClick={() => auditMut.mutate()}
          >
            {auditMut.isPending ? "Running…" : "Run audit"}
          </button>
          <Link href={`/case/${caseId}/upload`} className="text-sm text-zinc-400 hover:text-zinc-200">
            Upload
          </Link>
          <Link href="/" className="text-sm text-emerald-400 hover:underline">
            Cases
          </Link>
        </div>
      </div>

      {auditMut.isError && (
        <p className="text-sm text-red-400 mb-4">{(auditMut.error as Error).message}</p>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-lg border border-zinc-800 bg-zinc-900/40 overflow-hidden">
          <div className="flex items-center justify-between border-b border-zinc-800 px-3 py-2">
            <span className="text-xs font-medium text-zinc-400">Findings</span>
            <select
              className="bg-zinc-950 border border-zinc-700 rounded text-xs px-2 py-1"
              value={sortKey}
              onChange={(e) => setSortKey(e.target.value as SortKey)}
            >
              <option value="severity">Sort: severity</option>
              <option value="code">Sort: code</option>
              <option value="source">Sort: source</option>
            </select>
          </div>
          <div className="max-h-[70vh] overflow-auto">
            <table className="w-full text-left text-xs">
              <thead className="sticky top-0 bg-zinc-950/95 text-zinc-500">
                <tr>
                  <th className="p-2">Sev</th>
                  <th className="p-2">Src</th>
                  <th className="p-2">Code</th>
                  <th className="p-2">Title</th>
                </tr>
              </thead>
              <tbody>
                {sorted.map((f) => (
                  <tr
                    key={f.id}
                    className={`cursor-pointer border-t border-zinc-800 hover:bg-zinc-800/50 ${
                      selected?.id === f.id ? "bg-zinc-800/70" : ""
                    }`}
                    onClick={() => setSelected(f)}
                  >
                    <td className="p-2 font-medium text-zinc-300">{f.severity}</td>
                    <td className="p-2 text-zinc-500">{f.source}</td>
                    <td className="p-2 text-emerald-400/90">{f.code}</td>
                    <td className="p-2 text-zinc-300">{f.title}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {!report && (
              <p className="p-4 text-sm text-zinc-500">Run an audit to see rule + LLM findings.</p>
            )}
          </div>
        </div>

        <div className="rounded-lg border border-zinc-800 bg-zinc-900/40 p-4 min-h-[320px]">
          {!selected ? (
            <p className="text-sm text-zinc-500">Select a finding for details.</p>
          ) : (
            <div className="space-y-4 text-sm">
              <div>
                <h3 className="font-semibold text-zinc-100">{selected.title}</h3>
                <p className="text-xs text-zinc-500 mt-1">
                  {selected.code} · {selected.source} · {selected.severity}
                </p>
              </div>
              <p className="text-zinc-300 leading-relaxed">{selected.message}</p>
              <div className="grid grid-cols-2 gap-3 text-xs">
                <div className="rounded border border-zinc-800 p-2">
                  <div className="text-zinc-500 mb-1">Expected</div>
                  <div className="font-mono text-zinc-200">{String(selected.expected ?? "—")}</div>
                </div>
                <div className="rounded border border-zinc-800 p-2">
                  <div className="text-zinc-500 mb-1">Actual</div>
                  <div className="font-mono text-zinc-200">{String(selected.actual ?? "—")}</div>
                </div>
                <div className="rounded border border-zinc-800 p-2 col-span-2">
                  <div className="text-zinc-500 mb-1">Delta</div>
                  <div className="font-mono text-zinc-200">{selected.delta ?? "—"}</div>
                </div>
              </div>
              {selected.return_line_refs?.length > 0 && (
                <div>
                  <div className="text-xs text-zinc-500 mb-1">Return lines</div>
                  <div className="flex flex-wrap gap-1">
                    {selected.return_line_refs.map((r) => (
                      <span key={r} className="rounded bg-zinc-800 px-2 py-0.5 text-xs">
                        {r}
                      </span>
                    ))}
                  </div>
                </div>
              )}
              {selected.related_doc_ids?.length > 0 && (
                <div>
                  <div className="text-xs text-zinc-500 mb-1">Related uploads</div>
                  <ul className="list-disc list-inside text-xs text-zinc-300">
                    {selected.related_doc_ids.map((id) => (
                      <li key={id}>{docName(id)}</li>
                    ))}
                  </ul>
                </div>
              )}
              <button
                type="button"
                className="text-xs text-emerald-400 hover:underline"
                onClick={() => qc.invalidateQueries({ queryKey: ["case", caseId] })}
              >
                Refresh document list
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
