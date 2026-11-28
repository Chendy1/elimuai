import type { Metadata } from "next";
import { Suspense } from "react";
import Container from "@/components/Container";
import LessonView from "@/components/learn/LessonView";

export const metadata: Metadata = { title: "Lesson", robots: { index: false } };

export default async function Page({ params }: { params: Promise<{ lessonId: string }> }) {
  const { lessonId } = await params;
  return (
    <Container className="py-12">
      <Suspense fallback={<p className="text-muted">Loading...</p>}>
        <LessonView lessonId={lessonId} />
      </Suspense>
    </Container>
  );
}
