"use client";

import { useState, type FormEvent } from "react";
import { api } from "@/lib/api";
import { GENERIC_ERROR } from "@/lib/errors";
import {
  SECTION_KINDS, SECTION_LABEL, toPayloadSections, type DraftSection, type LessonDetail, type SectionKind,
} from "@/lib/lessons";

const FIELD = "w-full rounded-xl border-2 border-sage px-3 py-2 text-sm";

export default function LessonEditor({ subStrandId, csrf, initial, onSaved, onCancel }: {
  subStrandId: string; csrf: string; initial: LessonDetail | null; onSaved: () => void; onCancel: () => void;
}) {
  const [title, setTitle] = useState(initial?.title ?? "");
  const [sections, setSections] = useState<DraftSection[]>(
    initial
      ? initial.sections.map((s) => ({ kind: s.kind, title: s.title ?? "", body: s.body }))
      : [{ kind: "introduction", title: "", body: "" }],
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  function change(i: number, patch: Partial<DraftSection>) {
    setSections((all) => all.map((s, k) => (k === i ? { ...s, ...patch } : s)));
  }

  async function save(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError("");
    const payload = toPayloadSections(sections);
    if (!title.trim()) return setError("The lesson needs a title.");
    if (payload.length === 0) return setError("Write at least one section.");
    setBusy(true);
    const r = initial
      ? await api(`/admin/lessons/${initial.id}`, { method: "PATCH", csrf, body: { title: title.trim(), sections: payload } })
      : await api("/admin/lessons", { method: "POST", csrf, body: { sub_strand_id: subStrandId, title: title.trim(), sections: payload } });
    setBusy(false);
    if (!r.ok) return setError(r.error ?? GENERIC_ERROR);
    onSaved();
  }

  return (
    <form onSubmit={save} noValidate aria-label="Lesson editor" className="space-y-4 rounded-xl border-2 border-forest p-4">
      <p className="text-sm text-deep">
        {initial ? "Saving sends this lesson back to draft so it is reviewed again." : "New lessons start as drafts and are not shown to learners until a reviewer approves them."}
      </p>
      <div>
        <label htmlFor="lesson-title" className="block text-sm font-semibold text-ink">Lesson title</label>
        <input id="lesson-title" value={title} onChange={(e) => setTitle(e.target.value)} className={FIELD} />
      </div>
      {sections.map((s, i) => (
        <fieldset key={i} className="space-y-2 rounded-xl bg-sage/40 p-3">
          <legend className="px-1 text-sm font-bold text-forest">{"Section " + (i + 1)}</legend>
          <label htmlFor={`kind-${i}`} className="block text-xs font-semibold text-ink">{"Section " + (i + 1) + " type"}</label>
          <select id={`kind-${i}`} value={s.kind} onChange={(e) => change(i, { kind: e.target.value as SectionKind })} className={FIELD}>
            {SECTION_KINDS.map((k) => (
              <option key={k} value={k}>{SECTION_LABEL[k]}</option>
            ))}
          </select>
          <label htmlFor={`stitle-${i}`} className="block text-xs font-semibold text-ink">{"Section " + (i + 1) + " heading (optional)"}</label>
          <input id={`stitle-${i}`} value={s.title} onChange={(e) => change(i, { title: e.target.value })} className={FIELD} />
          <label htmlFor={`body-${i}`} className="block text-xs font-semibold text-ink">{"Section " + (i + 1) + " text"}</label>
          <textarea id={`body-${i}`} rows={5} value={s.body} onChange={(e) => change(i, { body: e.target.value })} className={FIELD} />
          <p className="text-xs text-muted">Plain text. Leave a blank line between paragraphs.</p>
          {sections.length > 1 ? (
            <button type="button" onClick={() => setSections((all) => all.filter((_, k) => k !== i))}
              className="rounded-full border-2 border-red-700 px-3 py-1 text-xs font-semibold text-red-800">
              {"Remove section " + (i + 1)}
            </button>
          ) : null}
        </fieldset>
      ))}
      {sections.length < 20 ? (
        <button type="button" onClick={() => setSections((all) => [...all, { kind: "explanation", title: "", body: "" }])}
          className="rounded-full border-2 border-forest px-4 py-2 text-sm font-semibold text-forest">
          Add section
        </button>
      ) : null}
      <div aria-live="assertive">{error ? <p className="text-sm text-red-800">{error}</p> : null}</div>
      <div className="flex gap-2">
        <button type="submit" disabled={busy} className="rounded-full bg-forest px-4 py-2 text-sm font-semibold text-white hover:bg-deep disabled:opacity-60">
          Save lesson
        </button>
        <button type="button" onClick={onCancel} className="rounded-full border-2 border-forest px-4 py-2 text-sm font-semibold text-forest">
          Cancel
        </button>
      </div>
    </form>
  );
}
