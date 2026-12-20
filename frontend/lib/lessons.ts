export type SectionKind = "introduction" | "explanation" | "example" | "kenyan_example" | "activity" | "summary";
export type Origin = "elimuai_authored" | "ai_generated";

export type LessonSection = { kind: SectionKind; title: string | null; body: string };
export type LessonSummary = {
  id: string; sub_strand_id: string; title: string; position: number; origin: Origin; revision: number;
  review_status: "draft" | "in_review" | "approved" | "rejected"; review_comment: string | null;
};
export type LessonDetail = LessonSummary & { sections: LessonSection[]; sub_strand: { id: string; number: string; name: string } };
export type LearnerLesson = { id: string; title: string; position: number; origin: Origin; review_status?: string };
export type LearnerLessonDetail = {
  id: string; title: string; origin: Origin; sections: LessonSection[];
  sub_strand: { id: string; number: string; name: string }; area_id: string; area_name: string; review_status?: string;
};

export const SECTION_KINDS: SectionKind[] = ["introduction", "explanation", "example", "kenyan_example", "activity", "summary"];

export const SECTION_LABEL: Record<SectionKind, string> = {
  introduction: "Introduction",
  explanation: "Explanation",
  example: "Example",
  kenyan_example: "A Kenyan example",
  activity: "Try it",
  summary: "Summary",
};

/** What a learner is told about where a lesson came from. Only approved lessons reach learners. */
export const ORIGIN_LABEL: Record<Origin, string> = {
  elimuai_authored: "Written by ElimuAI",
  ai_generated: "Drafted with AI and checked by a reviewer",
};

/** What staff see. An AI lesson is only "checked" once a reviewer has approved it, so don't say so here. */
export const STAFF_ORIGIN_LABEL: Record<Origin, string> = {
  elimuai_authored: "Written by ElimuAI",
  ai_generated: "AI-generated",
};

/** Plain text in, paragraphs out. Blank lines separate paragraphs; nothing is treated as HTML. */
export function splitParagraphs(body: string): string[] {
  return body.split(/\n\s*\n/).map((p) => p.trim()).filter(Boolean);
}

export type DraftSection = { kind: SectionKind; title: string; body: string };

export function toPayloadSections(sections: DraftSection[]): { kind: SectionKind; title: string | null; body: string }[] {
  return sections
    .filter((s) => s.body.trim() !== "")
    .map((s) => ({ kind: s.kind, title: s.title.trim() === "" ? null : s.title.trim(), body: s.body.trim() }));
}
