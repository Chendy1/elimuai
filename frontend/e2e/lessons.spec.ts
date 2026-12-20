import { expect, test, type Page } from "@playwright/test";
import type { VersionTree } from "../lib/types";

const json = (status: number, body: unknown) => ({
  status,
  contentType: "application/json",
  body: JSON.stringify(body),
});

const session = (roles: string[]) => ({
  user: { id: "u1", email: "person@example.com", display_name: "Person" },
  csrf_token: "csrf-test-token",
  roles,
});

const SECTIONS = [
  { kind: "introduction", title: "Hello", body: "Demo introduction." },
  { kind: "explanation", title: null, body: "Demo explanation.\n\nSecond paragraph." },
];

// ---------------- learner side ----------------

const AREA_TREE = {
  id: "a1", name: "Demo Mathematics",
  strands: [{
    id: "s1", number: "1.0", name: "Demo Strand",
    sub_strands: [{
      id: "x1", number: "1.1", name: "Demo Sub-strand", suggested_lessons: 5, topics: ["Demo topic"],
      outcomes: [{ code: "a", text: "Demo outcome one" }], inquiry_questions: ["What is a demo?"],
    }],
  }],
  sources: [{ title: "Demo design", publisher: "Demo publisher" }],
  version: { id: "v1", label: "Draft 2026", status: "published" },
};

async function mockLearner(page: Page, origin: "elimuai_authored" | "ai_generated") {
  await page.route("**/api/auth/me", (route) => route.fulfill(json(200, session(["guardian"]))));
  await page.route(/\/api\/(learners|curriculum)/, async (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path === "/api/learners") return route.fulfill(json(200, [{ id: "l1", nickname: "Zuri", grade: 6 }]));
    if (path === "/api/curriculum/grades/6/learning-areas") return route.fulfill(json(200, [{ id: "a1", name: "Demo Mathematics" }]));
    if (path === "/api/curriculum/learning-areas/a1") return route.fulfill(json(200, AREA_TREE));
    if (path === "/api/curriculum/sub-strands/x1/lessons")
      return route.fulfill(json(200, [{ id: "les1", title: "Demo lesson", position: 0, origin }]));
    if (path === "/api/curriculum/lessons/les1")
      return route.fulfill(json(200, {
        id: "les1", title: "Demo lesson", origin, sections: SECTIONS,
        sub_strand: { id: "x1", number: "1.1", name: "Demo Sub-strand" }, area_id: "a1", area_name: "Demo Mathematics",
      }));
    return route.fulfill(json(404, { detail: "Not found." }));
  });
}

test("a learner opens a lesson from the topic page and can go back", async ({ page }) => {
  await mockLearner(page, "elimuai_authored");
  await page.goto("/learn");
  await page.getByRole("link", { name: "Demo Mathematics" }).click();
  await page.getByRole("button", { name: /1\.1 Demo Sub-strand/ }).click();
  await page.getByRole("link", { name: "Demo lesson" }).click();

  await expect(page.getByRole("heading", { level: 1, name: "Demo lesson" })).toBeVisible();
  await expect(page.getByTestId("origin")).toHaveText("Written by ElimuAI");
  await expect(page.getByRole("heading", { name: "Hello" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Explanation" })).toBeVisible();
  await expect(page.getByText("Demo explanation.")).toBeVisible();
  await expect(page.getByText("Second paragraph.")).toBeVisible();
  await expect(page.getByRole("article").getByText(/not official curriculum material/)).toBeVisible();

  await page.getByRole("link", { name: /Back to 1\.1 Demo Sub-strand/ }).click();
  await expect(page).toHaveURL(/sub=x1/);
  await expect(page.getByRole("heading", { name: "1.1 Demo Sub-strand" })).toBeVisible();
});

test("AI-assisted lessons are labelled honestly", async ({ page }) => {
  await mockLearner(page, "ai_generated");
  await page.goto("/learn/lesson/les1");
  await expect(page.getByTestId("origin")).toHaveText("Drafted with AI and checked by a reviewer");
});

// ---------------- staff side ----------------

type Item = {
  id: string; sub_strand_id: string; title: string; position: number; origin: string; revision: number;
  review_status: string; review_comment: string | null; sections: typeof SECTIONS;
};

function adminTree(): VersionTree {
  return {
    id: "v1", label: "Draft 2026", status: "draft",
    grades: [{ id: "g1", level: 6, name: "Grade 6", learning_areas: [{
      id: "a1", name: "Demo Mathematics", sort_order: 0, archived: false,
      review_status: "draft", review_comment: null, source_page_id: null,
      strands: [{
        id: "s1", number: "1.0", name: "Demo Strand", unit_id: null, rubric: [],
        review_status: "draft", review_comment: null, source_page_id: null,
        sub_strands: [{
          id: "x1", number: "1.1", name: "Demo Sub-strand", suggested_lessons: 5, link_to_other_areas: null,
          topics: [], outcomes: [], experiences: [], inquiry_questions: [], competencies: [], values: [], pcis: [],
          review_status: "draft", review_comment: null, source_page_id: null,
        }],
      }],
    }] }],
  };
}

async function mockStaff(page: Page, roles: string[], initial: Item[] = [], draftFails: { status: number; detail: string } | null = null) {
  const state = {
    lessons: [...initial],
    created: [] as { body: Record<string, unknown>; csrf: string }[],
    reviews: [] as { body: Record<string, unknown>; csrf: string }[],
    drafts: [] as { body: Record<string, unknown>; csrf: string }[],
  };
  await page.route("**/api/auth/me", (route) => route.fulfill(json(200, session(roles))));
  await page.route(/\/api\/admin\//, async (route) => {
    const req = route.request();
    const path = new URL(req.url()).pathname;
    const method = req.method();
    if (path === "/api/admin/curriculum/versions/v1/tree") return route.fulfill(json(200, adminTree()));
    if (path === "/api/admin/lessons/draft" && method === "POST") {
      state.drafts.push({ body: req.postDataJSON() as Record<string, unknown>, csrf: req.headers()["x-csrf-token"] ?? "" });
      if (draftFails) return route.fulfill(json(draftFails.status, { detail: draftFails.detail }));
      const item: Item = {
        id: "les" + (state.lessons.length + 1), sub_strand_id: "x1", title: "Draft lesson: 1.1 Demo Sub-strand",
        position: state.lessons.length, origin: "ai_generated", revision: 1, review_status: "draft",
        review_comment: null, sections: SECTIONS,
      };
      state.lessons.push(item);
      return route.fulfill(json(201, { id: item.id, review_status: "draft", provider: "fake", model: "fake-1" }));
    }
    if (path === "/api/admin/lessons" && method === "GET")
      return route.fulfill(json(200, state.lessons.map(({ sections: _sections, ...summary }) => summary)));
    if (path === "/api/admin/lessons" && method === "POST") {
      const body = req.postDataJSON() as { title: string; sections: typeof SECTIONS };
      state.created.push({ body, csrf: req.headers()["x-csrf-token"] ?? "" });
      const item: Item = {
        id: "les" + (state.lessons.length + 1), sub_strand_id: "x1", title: body.title, position: state.lessons.length,
        origin: "elimuai_authored", revision: 1, review_status: "draft", review_comment: null, sections: body.sections,
      };
      state.lessons.push(item);
      return route.fulfill(json(201, { id: item.id, review_status: "draft" }));
    }
    const review = /^\/api\/admin\/lessons\/([^/]+)\/review$/.exec(path);
    if (review && method === "POST") {
      const body = req.postDataJSON() as { status: string };
      state.reviews.push({ body, csrf: req.headers()["x-csrf-token"] ?? "" });
      const item = state.lessons.find((l) => l.id === review[1]);
      if (item) item.review_status = body.status;
      return route.fulfill({ status: 204 });
    }
    const detail = /^\/api\/admin\/lessons\/([^/]+)$/.exec(path);
    if (detail && method === "GET") {
      const item = state.lessons.find((l) => l.id === detail[1]);
      return item
        ? route.fulfill(json(200, { ...item, sub_strand: { id: "x1", number: "1.1", name: "Demo Sub-strand" } }))
        : route.fulfill(json(404, { detail: "Not found." }));
    }
    return route.fulfill(json(404, { detail: "Not found." }));
  });
  return state;
}

test("a curriculum admin writes a lesson, then a reviewer-level action approves it", async ({ page }) => {
  const state = await mockStaff(page, ["curriculum_admin"]);
  await page.goto("/admin/curriculum/v1");
  await page.getByRole("button", { name: /1\.1 Demo Sub-strand/ }).click();
  const panel = page.getByRole("region", { name: "Lessons" });
  await expect(panel.getByText("No lessons yet.")).toBeVisible();

  await panel.getByRole("button", { name: "Add lesson" }).click();
  await panel.getByLabel("Lesson title").fill("Demo lesson");
  await panel.getByLabel("Section 1 text").fill("Demo intro text.");
  await panel.getByRole("button", { name: "Save lesson" }).click();

  await expect(panel.getByText("Demo lesson", { exact: true })).toBeVisible();
  expect(state.created[0].csrf).toBe("csrf-test-token");
  expect(state.created[0].body).toEqual({
    sub_strand_id: "x1", title: "Demo lesson",
    sections: [{ kind: "introduction", title: null, body: "Demo intro text." }],
  });

  await panel.getByRole("button", { name: "View Demo lesson" }).click();
  await expect(panel.getByText("Demo intro text.")).toBeVisible();
  await expect(panel.getByTestId("lesson-status")).toHaveText("Draft");
  await panel.getByRole("button", { name: "Approve lesson" }).click();
  await expect(panel.getByTestId("lesson-status")).toHaveText("Approved");
  expect(state.reviews[0].body).toEqual({ status: "approved" });
  expect(state.reviews[0].csrf).toBe("csrf-test-token");
});

test("the lesson form needs a title and some text before it calls the API", async ({ page }) => {
  const state = await mockStaff(page, ["curriculum_admin"]);
  await page.goto("/admin/curriculum/v1");
  await page.getByRole("button", { name: /1\.1 Demo Sub-strand/ }).click();
  const panel = page.getByRole("region", { name: "Lessons" });
  await panel.getByRole("button", { name: "Add lesson" }).click();
  await panel.getByRole("button", { name: "Save lesson" }).click();
  await expect(panel.getByText("The lesson needs a title.")).toBeVisible();
  await panel.getByLabel("Lesson title").fill("Demo lesson");
  await panel.getByRole("button", { name: "Save lesson" }).click();
  await expect(panel.getByText("Write at least one section.")).toBeVisible();
  expect(state.created).toHaveLength(0);
});

test("reviewers can review lessons but not write them", async ({ page }) => {
  const existing: Item = {
    id: "les1", sub_strand_id: "x1", title: "Existing lesson", position: 0, origin: "ai_generated", revision: 1,
    review_status: "draft", review_comment: null, sections: SECTIONS,
  };
  await mockStaff(page, ["content_reviewer"], [existing]);
  await page.goto("/admin/curriculum/v1");
  await page.getByRole("button", { name: /1\.1 Demo Sub-strand/ }).click();
  const panel = page.getByRole("region", { name: "Lessons" });
  await expect(panel.getByText(/AI-generated - revision 1/)).toBeVisible();
  await expect(panel.getByRole("button", { name: "Add lesson" })).toHaveCount(0);
  await panel.getByRole("button", { name: "View Existing lesson" }).click();
  await expect(panel.getByRole("button", { name: "Edit lesson" })).toHaveCount(0);
  await panel.getByRole("button", { name: "Lesson needs changes" }).click();
  await expect(panel.getByTestId("lesson-status")).toHaveText("Needs changes");
});

test("a curriculum admin can ask for an AI draft, which arrives as an unreviewed draft", async ({ page }) => {
  const state = await mockStaff(page, ["curriculum_admin"]);
  await page.goto("/admin/curriculum/v1");
  await page.getByRole("button", { name: /1\.1 Demo Sub-strand/ }).click();
  const panel = page.getByRole("region", { name: "Lessons" });
  await panel.getByRole("button", { name: "Draft with AI" }).click();

  await expect(panel.getByText(/Placeholder draft from the built-in test provider/)).toBeVisible();
  await expect(panel.getByText("AI-generated - revision 1")).toBeVisible();
  await expect(panel.getByTestId("lesson-status")).toHaveText("Draft");
  expect(state.drafts[0].body).toEqual({ sub_strand_id: "x1" });
  expect(state.drafts[0].csrf).toBe("csrf-test-token");
});

test("AI drafting problems are explained and nothing is added", async ({ page }) => {
  await mockStaff(page, ["curriculum_admin"], [], { status: 429, detail: "The monthly AI budget has been reached." });
  await page.goto("/admin/curriculum/v1");
  await page.getByRole("button", { name: /1\.1 Demo Sub-strand/ }).click();
  const panel = page.getByRole("region", { name: "Lessons" });
  await panel.getByRole("button", { name: "Draft with AI" }).click();
  await expect(panel.getByText("The monthly AI budget has been reached.")).toBeVisible();
  await expect(panel.getByText("No lessons yet.")).toBeVisible();
});

test("reviewers cannot ask for AI drafts", async ({ page }) => {
  await mockStaff(page, ["content_reviewer"]);
  await page.goto("/admin/curriculum/v1");
  await page.getByRole("button", { name: /1\.1 Demo Sub-strand/ }).click();
  await expect(page.getByRole("region", { name: "Lessons" }).getByRole("heading", { name: "Lessons for this topic" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Draft with AI" })).toHaveCount(0);
});
