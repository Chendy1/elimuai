"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { GENERIC_ERROR } from "@/lib/errors";
import { SECTION_LABEL, STAFF_ORIGIN_LABEL, splitParagraphs, type LessonDetail, type LessonSummary } from "@/lib/lessons";
import type { ReviewStatus } from "@/lib/types";
import LessonEditor from "./LessonEditor";
import StatusBadge from "./StatusBadge";

const BTN = "rounded-full px-3 py-1 text-sm font-semibold disabled:opacity-60";

export default function LessonsPanel({ subStrandId, csrf, canManage, canReview }: {
  subStrandId: string; csrf: string; canManage: boolean; canReview: boolean;
}) {
  const [lessons, setLessons] = useState<LessonSummary[] | null>(null);
  const [open, setOpen] = useState<LessonDetail | null>(null);
  const [editor, setEditor] = useState<"new" | "edit" | null>(null);
  const [comment, setComment] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [drafting, setDrafting] = useState(false);
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    const r = await api<LessonSummary[]>(`/admin/lessons?sub_strand_id=${subStrandId}`);
    if (r.ok && r.data) setLessons(r.data);
    else setError(r.error ?? GENERIC_ERROR);
  }, [subStrandId]);

  useEffect(() => {
    load();
  }, [load]);

  async function view(id: string) {
    const r = await api<LessonDetail>(`/admin/lessons/${id}`);
    if (r.ok && r.data) {
      setOpen(r.data);
      setEditor(null);
      setError("");
    } else setError(r.error ?? GENERIC_ERROR);
  }

  async function review(status: ReviewStatus) {
    if (!open) return;
    setBusy(true);
    setError("");
    const body: Record<string, unknown> = { status };
    if (comment.trim()) body.comment = comment.trim();
    const r = await api(`/admin/lessons/${open.id}/review`, { method: "POST", csrf, body });
    setBusy(false);
    if (!r.ok) return setError(r.error ?? GENERIC_ERROR);
    setComment("");
    await load();
    await view(open.id);
  }

  async function draftWithAi() {
    setDrafting(true);
    setError("");
    setNotice("");
    const r = await api<{ id: string; provider: string; model: string }>("/admin/lessons/draft", {
      method: "POST",
      csrf,
      body: { sub_strand_id: subStrandId },
    });
    setDrafting(false);
    if (!r.ok || !r.data) return setError(r.error ?? GENERIC_ERROR);
    setNotice(
      r.data.provider === "fake"
        ? "Placeholder draft from the built-in test provider. Replace the text before approving."
        : `AI draft created with ${r.data.model}. It is a draft: check every line before approving.`,
    );
    await load();
    await view(r.data.id);
  }

  async function saved() {
    const id = open?.id;
    setEditor(null);
    await load();
    if (id && editor === "edit") await view(id);
    else setOpen(null);
  }

  return (
    <section aria-label="Lessons" className="space-y-4 rounded-xl bg-white p-5 shadow-card">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-lg font-bold text-forest">Lessons for this topic</h3>
        {canManage && editor === null ? (
          <div className="flex gap-2">
            <button type="button" disabled={drafting} onClick={draftWithAi} className={`${BTN} border-2 border-forest text-forest hover:bg-sage`}>
              {drafting ? "Drafting..." : "Draft with AI"}
            </button>
            <button type="button" onClick={() => { setEditor("new"); setOpen(null); }} className={`${BTN} border-2 border-forest text-forest hover:bg-sage`}>
              Add lesson
            </button>
          </div>
        ) : null}
      </div>
      <div aria-live="assertive">
        {error ? <p className="text-sm text-red-800">{error}</p> : null}
        {notice ? <p className="rounded-xl bg-gold/20 px-3 py-2 text-sm text-deep">{notice}</p> : null}
      </div>

      {editor === "new" ? (
        <LessonEditor subStrandId={subStrandId} csrf={csrf} initial={null} onSaved={saved} onCancel={() => setEditor(null)} />
      ) : null}
      {editor === "edit" && open ? (
        <LessonEditor subStrandId={subStrandId} csrf={csrf} initial={open} onSaved={saved} onCancel={() => setEditor(null)} />
      ) : null}

      {lessons === null ? <p className="text-sm text-muted">Loading lessons...</p> : null}
      {lessons && lessons.length === 0 ? <p className="text-sm text-muted">No lessons yet.</p> : null}
      {lessons && lessons.length > 0 ? (
        <ul aria-label="Lesson list" className="space-y-2">
          {lessons.map((l) => (
            <li key={l.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-sage/40 px-3 py-2">
              <div>
                <p className="font-semibold text-ink">{l.title}</p>
                <p className="text-xs text-muted">{STAFF_ORIGIN_LABEL[l.origin] + " - revision " + l.revision}</p>
              </div>
              <div className="flex items-center gap-2">
                <StatusBadge status={l.review_status} />
                <button type="button" onClick={() => view(l.id)} className={`${BTN} border-2 border-forest text-forest`}>
                  {"View " + l.title}
                </button>
              </div>
            </li>
          ))}
        </ul>
      ) : null}

      {open && editor === null ? (
        <div className="space-y-3 rounded-xl border-2 border-sage p-4">
          <div className="flex flex-wrap items-center gap-2">
            <h4 className="text-base font-bold text-forest">{open.title}</h4>
            <StatusBadge status={open.review_status} testId="lesson-status" />
          </div>
          {open.review_comment ? <p className="whitespace-pre-line text-sm text-ink">{open.review_comment}</p> : null}
          {open.sections.map((s, i) => (
            <div key={i}>
              <p className="text-sm font-bold text-deep">{s.title ?? SECTION_LABEL[s.kind]}</p>
              {splitParagraphs(s.body).map((p, k) => (
                <p key={k} className="mt-1 text-sm text-ink">{p}</p>
              ))}
            </div>
          ))}
          {canManage ? (
            <button type="button" onClick={() => setEditor("edit")} className={`${BTN} border-2 border-forest text-forest hover:bg-sage`}>
              Edit lesson
            </button>
          ) : null}
          {canReview ? (
            <div className="space-y-2">
              <label htmlFor="lesson-comment" className="block text-xs font-semibold text-ink">Lesson review comment</label>
              <textarea id="lesson-comment" rows={2} value={comment} onChange={(e) => setComment(e.target.value)}
                className="w-full rounded-xl border-2 border-sage px-3 py-2 text-sm" />
              <div className="flex flex-wrap gap-2">
                <button type="button" disabled={busy} onClick={() => review("approved")} className={`${BTN} bg-forest text-white hover:bg-deep`}>
                  Approve lesson
                </button>
                <button type="button" disabled={busy} onClick={() => review("rejected")} className={`${BTN} border-2 border-red-700 text-red-800`}>
                  Lesson needs changes
                </button>
                <button type="button" disabled={busy} onClick={() => review("in_review")} className={`${BTN} border-2 border-forest text-forest`}>
                  Mark lesson in review
                </button>
              </div>
            </div>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
