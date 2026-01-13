"use client";

import React, { useMemo, useState } from "react";

type AnalyzeResult = {
  match_score: number;
  decision: "APPLY" | "APPLY_WITH_CAUTION" | "SKIP";
  must_have_match_pct: number;
  nice_to_have_match_pct: number;
  missing_must_have: string[];
  matched_must_have: string[];
  experience_ok: boolean | null;
  response_likelihood_estimate: number;
};

type AnalyzeResponse = {
  resume: any;
  jd: any;
  result: AnalyzeResult;
};

function decisionStyles(decision: AnalyzeResult["decision"]) {
  if (decision === "APPLY") {
    return {
      badge: "bg-emerald-100 text-emerald-950 border-emerald-200",
      title: "text-emerald-950",
      card: "border-emerald-200 bg-emerald-50",
      emoji: "✅",
      headline: "Apply",
      sub: "You look like a strong match. If the role is relevant, it’s worth applying.",
    };
  }
  if (decision === "APPLY_WITH_CAUTION") {
    return {
      badge: "bg-amber-100 text-amber-950 border-amber-200",
      title: "text-amber-950",
      card: "border-amber-200 bg-amber-50",
      emoji: "⚠️",
      headline: "Apply with caution",
      sub: "You match some key requirements, but there are gaps. Apply if you can tailor quickly.",
    };
  }
  return {
    badge: "bg-rose-100 text-rose-950 border-rose-200",
    title: "text-rose-950",
    card: "border-rose-200 bg-rose-50",
    emoji: "⛔",
    headline: "Skip",
    sub: "Low alignment with must-haves. Your time might be better spent on closer matches.",
  };
}

function Badge({ decision }: { decision: AnalyzeResult["decision"] }) {
  const s = decisionStyles(decision);
  return (
    <span
      className={`badge-pulse inline-flex items-center px-3 py-1 rounded-full border text-sm font-semibold ${s.badge}`}
      title="Recommendation"
    >
      {decision}
    </span>
  );
}

function DecisionModal({
  open,
  onClose,
  result,
}: {
  open: boolean;
  onClose: () => void;
  result: AnalyzeResult;
}) {
  const s = decisionStyles(result.decision);

  if (!open) return null;

  return (
    <div
      className="modal-backdrop"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
    >
      <div
        className={`modal-card rounded-2xl border ${s.card} shadow-xl`}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="p-6 sm:p-7">
          <div className="flex items-start justify-between gap-4">
            <div>
              <div className={`text-sm font-semibold ${s.title}`}>
                Decision alert
              </div>
              <div className="mt-2 flex items-center gap-3">
                <div className="text-2xl">{s.emoji}</div>
                <h3 className="text-xl sm:text-2xl font-bold text-gray-950">
                  {s.headline}
                </h3>
              </div>
              <p className="mt-2 text-sm sm:text-base text-gray-900/80">
                {s.sub}
              </p>
            </div>

            <button
              onClick={onClose}
              className="rounded-lg px-3 py-2 text-sm font-semibold text-gray-900 hover:bg-black/5"
            >
              Close
            </button>
          </div>

          <div className="mt-6 grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div className="rounded-xl border border-black/10 bg-white/70 p-4">
              <div className="text-xs font-medium text-gray-900/70">
                Match score
              </div>
              <div className="mt-1 text-2xl font-bold text-gray-950">
                {result.match_score}
              </div>
            </div>
            <div className="rounded-xl border border-black/10 bg-white/70 p-4">
              <div className="text-xs font-medium text-gray-900/70">
                Must-have match
              </div>
              <div className="mt-1 text-2xl font-bold text-gray-950">
                {result.must_have_match_pct}%
              </div>
            </div>
            <div className="rounded-xl border border-black/10 bg-white/70 p-4">
              <div className="text-xs font-medium text-gray-900/70">
                Response likelihood (est.)
              </div>
              <div className="mt-1 text-2xl font-bold text-gray-950">
                {result.response_likelihood_estimate}%
              </div>
            </div>
          </div>

          <div className="mt-6 flex flex-wrap items-center justify-between gap-3">
            <div className="text-sm text-gray-900/80">
              Missing must-haves:{" "}
              <span className="font-semibold text-gray-950">
                {result.missing_must_have?.length || 0}
              </span>
            </div>

            <button
              onClick={onClose}
              className="rounded-lg bg-gray-900 px-4 py-2 text-white text-sm font-semibold hover:bg-gray-800 transition-transform active:scale-[0.99]"
            >
              Got it
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

export default function Home() {
  const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "http://127.0.0.1:8000";

  // ✅ Your Google Form
  const FEEDBACK_URL = "https://forms.gle/bsD7b8V7YftYKZU28";

  const [file, setFile] = useState<File | null>(null);
  const [jdText, setJdText] = useState<string>("");
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [data, setData] = useState<AnalyzeResponse | null>(null);

  const [showModal, setShowModal] = useState(false);

  const canSubmit = useMemo(() => {
    return !!file && jdText.trim().length >= 50 && !loading;
  }, [file, jdText, loading]);

  async function onAnalyze() {
    setErr(null);
    setData(null);
    setShowModal(false);

    if (!file) {
      setErr("Please upload a resume PDF/DOCX.");
      return;
    }
    if (jdText.trim().length < 50) {
      setErr("Please paste a longer job description (at least ~50 characters).");
      return;
    }

    setLoading(true);
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("jd_text", jdText);

      const res = await fetch(`${API_BASE}/analyze`, {
        method: "POST",
        body: form,
      });

      if (!res.ok) {
        const j = await res.json().catch(() => null);
        const msg = j?.detail ? String(j.detail) : `Request failed: ${res.status}`;
        throw new Error(msg);
      }

      const out = (await res.json()) as AnalyzeResponse;
      setData(out);

      // Pop the decision alert modal
      setShowModal(true);
    } catch (e: any) {
      setErr(e?.message || "Something went wrong.");
    } finally {
      setLoading(false);
    }
  }

  const result = data?.result;

  return (
    <main className="min-h-screen bg-gray-50 text-gray-950">
      <div className="max-w-4xl mx-auto px-6 py-10">
        <div className="mb-8 fade-in">
          {/* ✅ Header row with feedback button */}
          <div className="flex items-start justify-between gap-4 flex-wrap">
            <div>
              <h1 className="text-3xl font-bold tracking-tight text-gray-950">
                SmartApply (MVP)
              </h1>
              <p className="mt-2 text-gray-900/80">
                Upload your resume + paste a JD → get an{" "}
                <span className="font-semibold text-gray-950">Apply / Skip</span>{" "}
                recommendation.
              </p>
            </div>

            <a
              href={FEEDBACK_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center justify-center rounded-lg border border-gray-200 bg-white px-4 py-2 text-sm font-semibold text-gray-950
                         hover:bg-gray-50 transition-transform duration-150 hover:scale-[1.01] active:scale-[0.99]"
              title="Open feedback form"
            >
              Share feedback
            </a>
          </div>
        </div>

        <div className="grid gap-6">
          {/* Inputs */}
          <div className="bg-white rounded-xl border border-gray-200 p-6 slide-up">
            <h2 className="text-lg font-semibold text-gray-950">Inputs</h2>

            <div className="mt-4 grid gap-4">
              <div>
                <label className="block text-sm font-semibold text-gray-950">
                  Resume (PDF/DOCX)
                </label>
                <input
                  type="file"
                  accept=".pdf,.docx"
                  className="mt-2 block w-full text-sm text-gray-950 file:mr-3 file:rounded-md file:border-0 file:bg-gray-900 file:px-3 file:py-1.5 file:text-white file:text-sm file:font-semibold hover:file:bg-gray-800"
                  onChange={(e) => setFile(e.target.files?.[0] || null)}
                />
                {file && (
                  <p className="mt-2 text-xs text-gray-900/70">
                    Selected:{" "}
                    <span className="font-semibold text-gray-950">
                      {file.name}
                    </span>{" "}
                    ({Math.round(file.size / 1024)} KB)
                  </p>
                )}
              </div>

              <div>
                <label className="block text-sm font-semibold text-gray-950">
                  Job description (paste text)
                </label>
                <textarea
                  className="mt-2 w-full min-h-[180px] rounded-lg border border-gray-200 bg-white px-3 py-2 text-sm text-gray-950 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-gray-900/15 focus:border-gray-300"
                  placeholder="Paste the job description here…"
                  value={jdText}
                  onChange={(e) => setJdText(e.target.value)}
                />
                <p className="mt-2 text-xs text-gray-900/60">
                  Tip: paste the whole JD including requirements & responsibilities.
                </p>
              </div>

              <button
                onClick={onAnalyze}
                disabled={!canSubmit}
                className="inline-flex w-fit items-center justify-center rounded-lg bg-gray-900 px-4 py-2 text-white text-sm font-semibold
                           transition-transform duration-150 hover:scale-[1.01] hover:bg-gray-800 active:scale-[0.99]
                           disabled:opacity-40 disabled:hover:scale-100"
              >
                {loading ? "Analyzing…" : "Check my chances"}
              </button>

              {err && (
                <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-950 fade-in">
                  {err}
                </div>
              )}
            </div>
          </div>

          {/* Results */}
          {result && !loading && (
            <div className="bg-white rounded-xl border border-gray-200 p-6 slide-up">
              <div className="flex items-center justify-between gap-4 flex-wrap">
                <h2 className="text-lg font-semibold text-gray-950">Result</h2>
                <div className="flex items-center gap-3">
                  <button
                    onClick={() => setShowModal(true)}
                    className="text-sm font-semibold text-gray-900 hover:underline"
                    title="Show decision alert"
                  >
                    View decision
                  </button>
                  <Badge decision={result.decision} />
                </div>
              </div>

              <div className="mt-4 grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div className="rounded-lg border border-gray-200 p-4 transition-shadow hover:shadow-sm">
                  <div className="text-sm text-gray-900/70">Match score</div>
                  <div className="mt-1 text-3xl font-bold text-gray-950">
                    {result.match_score}
                  </div>
                </div>
                <div className="rounded-lg border border-gray-200 p-4 transition-shadow hover:shadow-sm">
                  <div className="text-sm text-gray-900/70">Must-have match</div>
                  <div className="mt-1 text-3xl font-bold text-gray-950">
                    {result.must_have_match_pct}%
                  </div>
                </div>
                <div className="rounded-lg border border-gray-200 p-4 transition-shadow hover:shadow-sm">
                  <div className="text-sm text-gray-900/70">
                    Response likelihood (est.)
                  </div>
                  <div className="mt-1 text-3xl font-bold text-gray-950">
                    {result.response_likelihood_estimate}%
                  </div>
                </div>
              </div>

              <div className="mt-6 grid grid-cols-1 sm:grid-cols-2 gap-6">
                <div>
                  <h3 className="text-sm font-semibold text-gray-950">
                    Matched must-haves
                  </h3>
                  <ul className="mt-2 space-y-1 text-sm text-gray-950/90">
                    {result.matched_must_have?.length ? (
                      result.matched_must_have.map((x, i) => <li key={i}>✅ {x}</li>)
                    ) : (
                      <li className="text-gray-900/60">None</li>
                    )}
                  </ul>
                </div>

                <div>
                  <h3 className="text-sm font-semibold text-gray-950">
                    Missing must-haves
                  </h3>
                  <ul className="mt-2 space-y-1 text-sm text-gray-950/90">
                    {result.missing_must_have?.length ? (
                      result.missing_must_have.map((x, i) => <li key={i}>⚠️ {x}</li>)
                    ) : (
                      <li className="text-gray-900/60">None</li>
                    )}
                  </ul>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Loading skeleton (while analyzing) */}
        {loading && (
          <div className="bg-white rounded-xl border border-gray-200 p-6 slide-up mt-6">
            <div className="flex items-center justify-between gap-4 flex-wrap">
              <div className="skeleton h-6 w-28" />
              <div className="skeleton h-8 w-44" />
            </div>

            <div className="mt-4 grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div className="rounded-lg border border-gray-200 p-4">
                <div className="skeleton h-4 w-24" />
                <div className="mt-2 skeleton h-10 w-20" />
              </div>
              <div className="rounded-lg border border-gray-200 p-4">
                <div className="skeleton h-4 w-28" />
                <div className="mt-2 skeleton h-10 w-24" />
              </div>
              <div className="rounded-lg border border-gray-200 p-4">
                <div className="skeleton h-4 w-44" />
                <div className="mt-2 skeleton h-10 w-24" />
              </div>
            </div>

            <div className="mt-6 grid grid-cols-1 sm:grid-cols-2 gap-6">
              <div>
                <div className="skeleton h-4 w-40" />
                <div className="mt-3 space-y-2">
                  <div className="skeleton h-4 w-56" />
                  <div className="skeleton h-4 w-48" />
                  <div className="skeleton h-4 w-52" />
                </div>
              </div>

              <div>
                <div className="skeleton h-4 w-40" />
                <div className="mt-3 space-y-2">
                  <div className="skeleton h-4 w-56" />
                  <div className="skeleton h-4 w-48" />
                  <div className="skeleton h-4 w-52" />
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Decision modal popup */}
        {result && (
          <DecisionModal
            open={showModal}
            onClose={() => setShowModal(false)}
            result={result}
          />
        )}

        <div className="mt-10 text-xs text-gray-900/60 space-y-1">
          <p>
            Disclaimer: This is an estimate based on profile–role alignment. Not a hiring guarantee.
          </p>
          <p className="font-medium text-gray-900/70">
            Please share the feedback form above to help us improve!
          </p>
        </div>
      </div>
    </main>
  );
}
