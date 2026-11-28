"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { learnHref, previewQuery } from "@/lib/learn";
import { ORIGIN_LABEL, SECTION_LABEL, splitParagraphs, type LearnerLessonDetail } from "@/lib/lessons";

export default function LessonView({ lessonId }: { lessonId: string }) {
  const router = useRouter();
  const params = useSearchParams();
  const version = params.get("version");
  const learner = params.get("learner");
  const [lesson, setLesson] = useState<LearnerLessonDetail | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    (async () => {
      const me = await api("/auth/me");
      if (cancelled) return;
      if (!me.ok) {
        router.replace("/login");
        return;
      }
      const r = await api<LearnerLessonDetail>(`/curriculum/lessons/${lessonId}${previewQuery(version)}`);
      if (cancelled) return;
      if (r.ok && r.data) setLesson(r.data);
      else setError(r.status === 404 ? "This lesson is not available." : (r.error ?? "Something went wrong."));
    })();
    return () => {
      cancelled = true;
    };
  }, [router, lessonId, version]);

  if (error) return <p className="rounded-xl bg-sage px-4 py-3 text-deep">{error}</p>;
  if (!lesson) return <p className="text-muted">Loading...</p>;

  const back = learnHref(`/learn/area/${lesson.area_id}`, { version, learner, sub: lesson.sub_strand.id });
  return (
    <article className="mx-auto max-w-2xl space-y-8">
      <div>
        <p className="text-sm">
          <Link href={back} className="font-semibold text-forest underline">
            {"Back to " + lesson.sub_strand.number + " " + lesson.sub_strand.name}
          </Link>
        </p>
        <h1 className="mt-2 text-4xl font-bold text-forest">{lesson.title}</h1>
        <p data-testid="origin" className="mt-2 inline-block rounded-full bg-sage px-3 py-1 text-sm font-semibold text-deep">
          {ORIGIN_LABEL[lesson.origin]}
        </p>
      </div>

      {version ? (
        <p className="rounded-xl bg-gold/20 px-4 py-3 text-sm text-deep">
          {"Staff preview. Review status: " + (lesson.review_status ?? "unknown") + ". Learners only see approved lessons."}
        </p>
      ) : null}

      {lesson.sections.map((s, i) => (
        <section key={i} className="space-y-3">
          <h2 className="text-2xl font-bold text-deep">{s.title ?? SECTION_LABEL[s.kind]}</h2>
          {splitParagraphs(s.body).map((p, k) => (
            <p key={k} className="text-lg leading-8 text-ink">{p}</p>
          ))}
        </section>
      ))}

      <p className="text-sm text-muted">
        This lesson was written by ElimuAI to help with the topic above. It is not official curriculum material.
      </p>
    </article>
  );
}
