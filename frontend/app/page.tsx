"use client";

import { Suspense, useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { api, ApiError } from "@/lib/api";
import { translateNow } from "@/lib/i18n";
import type { Job, Meta, Source } from "@/lib/types";
import { SearchPanel } from "@/components/SearchPanel";
import { ResultsSection } from "@/components/ResultsSection";

function Dashboard() {
  const params = useSearchParams();
  const [sources, setSources] = useState<Source[]>([]);
  const [meta, setMeta] = useState<Meta | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const lastRefresh = useRef(0);

  useEffect(() => {
    Promise.all([api.sources(), api.meta()])
      .then(([s, m]) => {
        setSources(s);
        setMeta(m);
      })
      .catch((e) => setError(e instanceof ApiError ? e.message : translateNow("初期データを読み込めませんでした。")));
  }, []);

  // Refresh the results table while a job is producing data (at most every 4 s).
  const onJobUpdate = useCallback((job: Job) => {
    const now = Date.now();
    const finished = job.status === "completed" || job.status === "failed" || job.status === "cancelled";
    if (finished || now - lastRefresh.current > 4000) {
      lastRefresh.current = now;
      setRefreshKey((k) => k + 1);
    }
    if (finished) api.sources().then(setSources).catch(() => {});
  }, []);

  const jobId = params.get("job_id") || undefined;

  return (
    <div className="space-y-6">
      {error && <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">{error}</div>}
      <SearchPanel sources={sources} meta={meta} onJobUpdate={onJobUpdate} />
      <ResultsSection key={jobId || "all"} sources={sources} refreshKey={refreshKey} initialFilters={jobId ? { job_id: jobId } : undefined} />
    </div>
  );
}

export default function Page() {
  return (
    <Suspense fallback={null}>
      <Dashboard />
    </Suspense>
  );
}
