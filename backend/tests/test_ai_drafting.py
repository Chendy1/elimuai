import uuid

import pytest
from sqlalchemy import text

from app.ai.base import AIError, LLMResult
from app.api.lessons_admin import provider_dependency
from app.main import app
from tests.test_curriculum import approve_all, make_curriculum, make_tree, post, session_as

LBASE = "/admin/lessons"


@pytest.fixture
def admin(client, db_engine):
    return session_as(db_engine, "aiadmin@example.com", "curriculum_admin")


def sub_id(c, h):
    return make_tree(c, h, make_curriculum(c, h, "kenya-cbe"))["sub"]


def usage_rows(db_engine):
    with db_engine.connect() as conn:
        return conn.execute(text(
            "SELECT provider, status, prompt_tokens, completion_tokens, estimated_cost_usd, error FROM ai_usage_logs ORDER BY created_at"
        )).all()


class Failing:
    name, model = "failing", "m"

    def generate(self, *, system, prompt, max_tokens):
        raise AIError("The AI provider could not be reached.")


class Garbage:
    name, model = "garbage", "m"

    def generate(self, *, system, prompt, max_tokens):
        return LLMResult(text="I cannot help with that", prompt_tokens=1000, completion_tokens=500, model="m")


def test_drafting_creates_an_ai_generated_draft_and_logs_usage(admin, db_engine):
    c, h = admin
    sub = sub_id(c, h)
    r = post(c, h, f"{LBASE}/draft", {"sub_strand_id": sub})
    assert r.status_code == 201
    body = r.json()
    assert body["review_status"] == "draft" and body["provider"] == "fake" and body["model"] == "fake-1"

    lesson = c.get(f"{LBASE}/{body['id']}").json()
    assert lesson["origin"] == "ai_generated" and lesson["review_status"] == "draft"
    assert "Demo Sub-strand" in lesson["title"]
    assert [s["kind"] for s in lesson["sections"]][0] == "introduction" and len(lesson["sections"]) == 5

    rows = usage_rows(db_engine)
    assert len(rows) == 1 and rows[0].provider == "fake" and rows[0].status == "ok"
    assert rows[0].prompt_tokens > 0 and float(rows[0].estimated_cost_usd) == 0.0
    with db_engine.connect() as conn:
        details = conn.execute(text("SELECT details::text FROM audit_logs WHERE action = 'lesson.ai_drafted'")).scalar_one()
    assert "FAKE AI DRAFT" not in details and "fake-1" in details  # metadata only, never the text


def test_ai_drafts_are_invisible_to_learners_until_approved(admin, db_engine):
    c, h = admin
    ids = make_tree(c, h, make_curriculum(c, h, "kenya-cbe"))
    lesson_id = post(c, h, f"{LBASE}/draft", {"sub_strand_id": ids["sub"]}).json()["id"]
    approve_all(c, h, ids)
    assert post(c, h, f"/admin/curriculum/versions/{ids['version']}/publish", {}).status_code == 200
    guardian, _ = session_as(db_engine, "g@example.com")
    assert guardian.get(f"/curriculum/sub-strands/{ids['sub']}/lessons").json() == []
    assert guardian.get(f"/curriculum/lessons/{lesson_id}").status_code == 404
    assert post(c, h, f"{LBASE}/{lesson_id}/review", {"status": "approved"}).status_code == 204
    shown = guardian.get(f"/curriculum/lessons/{lesson_id}").json()
    assert shown["origin"] == "ai_generated"


def test_drafting_is_permission_and_input_checked(admin, db_engine):
    c, h = admin
    sub = sub_id(c, h)
    reviewer, rh = session_as(db_engine, "rev@example.com", "content_reviewer")
    guardian, gh = session_as(db_engine, "g@example.com")
    assert post(reviewer, rh, f"{LBASE}/draft", {"sub_strand_id": sub}).status_code == 403
    assert post(guardian, gh, f"{LBASE}/draft", {"sub_strand_id": sub}).status_code == 403
    assert c.post(f"{LBASE}/draft", json={"sub_strand_id": sub}).status_code == 403  # no CSRF token
    assert post(c, h, f"{LBASE}/draft", {"sub_strand_id": str(uuid.uuid4())}).status_code == 404
    assert post(c, h, f"{LBASE}/draft", {}).status_code == 422
    assert usage_rows(db_engine) == []


def test_a_failing_provider_saves_nothing_and_logs_an_error(admin, db_engine):
    c, h = admin
    sub = sub_id(c, h)
    app.dependency_overrides[provider_dependency] = lambda: Failing()
    r = post(c, h, f"{LBASE}/draft", {"sub_strand_id": sub})
    assert r.status_code == 502 and "Nothing was saved" in r.json()["detail"]
    assert c.get(f"{LBASE}?sub_strand_id={sub}").json() == []
    rows = usage_rows(db_engine)
    assert len(rows) == 1 and rows[0].status == "error" and "reached" in rows[0].error


def test_unusable_output_is_rejected_but_its_cost_is_still_counted(admin, db_engine):
    c, h = admin
    sub = sub_id(c, h)
    app.dependency_overrides[provider_dependency] = lambda: Garbage()
    assert post(c, h, f"{LBASE}/draft", {"sub_strand_id": sub}).status_code == 502
    assert c.get(f"{LBASE}?sub_strand_id={sub}").json() == []
    rows = usage_rows(db_engine)
    assert rows[0].status == "error" and rows[0].prompt_tokens == 1000
    assert float(rows[0].estimated_cost_usd) == pytest.approx((1000 * 3.0 + 500 * 15.0) / 1_000_000)


def test_the_monthly_budget_stops_further_drafts(admin, db_engine):
    c, h = admin
    sub = sub_id(c, h)
    with db_engine.begin() as conn:
        conn.execute(text(
            "INSERT INTO ai_usage_logs (id, provider, model, purpose, status, estimated_cost_usd) "
            "VALUES (gen_random_uuid(), 'x', 'x', 'lesson_draft', 'ok', 100)"))
    r = post(c, h, f"{LBASE}/draft", {"sub_strand_id": sub})
    assert r.status_code == 429 and "budget" in r.json()["detail"]
    assert c.get(f"{LBASE}?sub_strand_id={sub}").json() == []
    assert len(usage_rows(db_engine)) == 1  # no new call was made or logged


def test_drafting_is_rate_limited_per_user(admin):
    c, h = admin
    sub = sub_id(c, h)
    codes = [post(c, h, f"{LBASE}/draft", {"sub_strand_id": sub}).status_code for _ in range(21)]
    assert codes[:20] == [201] * 20 and codes[20] == 429


def test_only_super_admins_can_read_the_usage_report(admin, db_engine):
    c, h = admin
    sub = sub_id(c, h)
    post(c, h, f"{LBASE}/draft", {"sub_strand_id": sub})
    assert c.get("/admin/ai/usage").status_code == 403  # curriculum admins lack ai:configure
    root, _ = session_as(db_engine, "root@example.com", "super_admin")
    report = root.get("/admin/ai/usage").json()
    assert report["calls_ok"] == 1 and report["calls_failed"] == 0
    assert report["budget_usd"] == 5.0 and report["provider"] == "fake"
    assert report["remaining_usd"] == 5.0 and report["prompt_tokens"] > 0
