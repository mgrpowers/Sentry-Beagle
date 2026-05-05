const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ?? "http://127.0.0.1:8000";

export type Case = {
  id: string;
  name: string;
  tax_year: number | null;
  created_at: string;
};

export type DocumentRow = {
  id: string;
  case_id: string;
  original_filename: string;
  doc_type: string;
  status: string;
  confidence: number | null;
  error_message: string | null;
};

export type CaseDetail = Case & { documents: DocumentRow[] };

export type AuditFinding = {
  id: string;
  code: string;
  title: string;
  severity: "pass" | "warn" | "fail";
  source: "rule" | "llm";
  message: string;
  expected?: string | number | null;
  actual?: string | number | null;
  delta?: number | null;
  related_doc_ids: string[];
  return_line_refs: string[];
};

export type AuditReport = {
  case_id: string;
  generated_at: string;
  tolerance_dollars: number;
  findings: AuditFinding[];
  case_snapshot: Record<string, unknown>;
};

async function parseJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const t = await res.text();
    throw new Error(t || res.statusText);
  }
  return res.json() as Promise<T>;
}

export async function listCases(): Promise<Case[]> {
  const res = await fetch(`${API_BASE}/api/cases`, { cache: "no-store" });
  return parseJson(res);
}

export async function createCase(name: string, taxYear?: number): Promise<Case> {
  const res = await fetch(`${API_BASE}/api/cases`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, tax_year: taxYear ?? null }),
  });
  return parseJson(res);
}

export async function getCase(id: string): Promise<CaseDetail> {
  const res = await fetch(`${API_BASE}/api/cases/${id}`, { cache: "no-store" });
  return parseJson(res);
}

export async function uploadDocument(caseId: string, file: File): Promise<DocumentRow> {
  const fd = new FormData();
  fd.append("file", file);
  const res = await fetch(`${API_BASE}/api/cases/${caseId}/documents`, {
    method: "POST",
    body: fd,
  });
  return parseJson(res);
}

export async function runAudit(caseId: string, includeLlm = true): Promise<{ report: AuditReport }> {
  const q = includeLlm ? "include_llm=true" : "include_llm=false";
  const res = await fetch(`${API_BASE}/api/cases/${caseId}/audit?${q}`, {
    method: "POST",
  });
  return parseJson(res);
}
