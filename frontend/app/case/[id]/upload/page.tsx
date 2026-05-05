"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useState } from "react";
import { getCase, uploadDocument } from "@/lib/api";

export default function UploadPage() {
  const params = useParams();
  const caseId = params.id as string;
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["case", caseId], queryFn: () => getCase(caseId) });
  const [drag, setDrag] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  const uploadMut = useMutation({
    mutationFn: (file: File) => uploadDocument(caseId, file),
    onSuccess: () => {
      setMsg("Uploaded — processing in background. Refresh status in a few seconds.");
      qc.invalidateQueries({ queryKey: ["case", caseId] });
    },
    onError: (e: Error) => setMsg(e.message),
  });

  const onFiles = useCallback(
    (files: FileList | null) => {
      if (!files?.length) return;
      setMsg(null);
      Array.from(files).forEach((f) => uploadMut.mutate(f));
    },
    [uploadMut],
  );

  return (
    <div className="mx-auto max-w-3xl p-8 font-[family-name:var(--font-geist-sans)]">
      <div className="mb-6 flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold">Upload documents</h1>
          <p className="text-sm text-zinc-400 mt-1">Case: {caseId}</p>
        </div>
        <Link href="/" className="text-sm text-emerald-400 hover:underline">
          ← Cases
        </Link>
      </div>

      <div
        className={`mb-8 rounded-lg border-2 border-dashed px-6 py-16 text-center transition-colors ${
          drag ? "border-emerald-500 bg-emerald-950/30" : "border-zinc-700 bg-zinc-900/40"
        }`}
        onDragOver={(e) => {
          e.preventDefault();
          setDrag(true);
        }}
        onDragLeave={() => setDrag(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDrag(false);
          onFiles(e.dataTransfer.files);
        }}
      >
        <p className="text-sm text-zinc-300 mb-4">Drop PDFs here or choose files</p>
        <input
          type="file"
          accept="application/pdf,.pdf"
          multiple
          className="hidden"
          id="file"
          onChange={(e) => onFiles(e.target.files)}
        />
        <label
          htmlFor="file"
          className="inline-block cursor-pointer rounded bg-zinc-100 px-4 py-2 text-sm font-medium text-zinc-900 hover:bg-white"
        >
          Choose PDFs
        </label>
      </div>

      {msg && <p className="text-sm text-zinc-300 mb-4">{msg}</p>}

      <section>
        <div className="flex items-center justify-between mb-2">
          <h2 className="text-sm font-medium text-zinc-300">Documents</h2>
          <button
            type="button"
            className="text-xs text-zinc-400 hover:text-zinc-200"
            onClick={() => qc.invalidateQueries({ queryKey: ["case", caseId] })}
          >
            Refresh
          </button>
        </div>
        {q.isLoading && <p className="text-sm text-zinc-500">Loading…</p>}
        <ul className="space-y-2">
          {(q.data?.documents ?? []).map((d) => (
            <li
              key={d.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded border border-zinc-800 bg-zinc-900/40 px-3 py-2 text-sm"
            >
              <span className="truncate max-w-[55%]">{d.original_filename}</span>
              <span className="text-xs text-zinc-500">{d.doc_type}</span>
              <span
                className={`text-xs font-medium ${
                  d.status === "parsed"
                    ? "text-emerald-400"
                    : d.status === "failed"
                      ? "text-red-400"
                      : "text-amber-300"
                }`}
              >
                {d.status}
              </span>
            </li>
          ))}
        </ul>
      </section>

      <div className="mt-10">
        <Link
          href={`/case/${caseId}/review`}
          className="text-sm text-emerald-400 hover:underline"
        >
          Go to review →
        </Link>
      </div>
    </div>
  );
}
