"""Lesson tests. All content here is obviously fake demo data."""
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import app
from tests.test_curriculum import BASE, approve_all, make_curriculum, make_tree, post, session_as

LBASE = "/admin/lessons"
SECTIONS = [
    {"kind": "introduction", "title": "Hello", "body": "Demo introduction."},
    {"kind": "explanation", "body": "Demo explanation.\n\nSecond paragraph."},
]


@pytest.fixture
def admin(client, db_engine):
    return session_as(db_engine, "ladmin@example.com", "curriculum_admin")


def payload(sub, **over):
    return {"sub_strand_id": sub, "title": "Demo lesson", "sections": SECTIONS, **over}


def make_lesson(c, h, sub, **over):
    r = post(c, h, LBASE, payload(sub, **over))
    assert r.status_code == 201, r.text
    return r.json()["id"]


def review(c, h, lesson_id, status, comment=None):
    body = {"status": status}
    if comment is not None:
        body["comment"] = comment
    r = post(c, h, f"{LBASE}/{lesson_id}/review", body)
    assert r.status_code == 204, r.text


def publish_curriculum(c, h, ids):
    approve_all(c, h, ids)
    assert post(c, h, f"{BASE}/versions/{ids['version']}/publish", {}).status_code == 200


# ---------- permissions ----------

def test_lesson_endpoints_are_permission_protected(admin, db_engine):
    c, h = admin
    ids = make_tree(c, h, make_curriculum(c, h, "kenya-cbe"))
    lesson_id = make_lesson(c, h, ids["sub"])

    guardian, gh = session_as(db_engine, "g@example.com")
    assert guardian.get(f"{LBASE}?sub_strand_id={ids['sub']}").status_code == 403
    assert post(guardian, gh, LBASE, payload(ids["sub"])).status_code == 403
    assert TestClient(app).get(f"{LBASE}/{lesson_id}").status_code == 401

    reviewer, rh = session_as(db_engine, "rev@example.com", "content_reviewer")
    assert reviewer.get(f"{LBASE}?sub_strand_id={ids['sub']}").status_code == 200
    assert reviewer.get(f"{LBASE}/{lesson_id}").status_code == 200
    assert post(reviewer, rh, LBASE, payload(ids["sub"])).status_code == 403
    assert reviewer.patch(f"{LBASE}/{lesson_id}", headers=rh, json={"title": "Nope"}).status_code == 403
    assert post(reviewer, rh, f"{LBASE}/{lesson_id}/review", {"status": "approved"}).status_code == 204


# ---------- creating ----------

@pytest.mark.parametrize("override", [
    {"title": ""}, {"title": "   "}, {"sections": []},
    {"sections": [{"kind": "poem", "body": "x"}]},
    {"sections": [{"kind": "introduction", "body": "   "}]},
    {"origin": "human_magic"},
    {"sections": [{"kind": "activity", "body": "x"}] * 21},
])
def test_invalid_lessons_are_rejected(admin, override):
    c, h = admin
    ids = make_tree(c, h, make_curriculum(c, h))
    assert post(c, h, LBASE, payload(ids["sub"], **override)).status_code == 422


def test_a_lesson_needs_an_existing_sub_strand(admin):
    c, h = admin
    assert post(c, h, LBASE, payload(str(uuid.uuid4()))).status_code == 404


def test_positions_are_assigned_in_order_and_listing_is_sorted(admin):
    c, h = admin
    ids = make_tree(c, h, make_curriculum(c, h))
    a = make_lesson(c, h, ids["sub"], title="First")
    b = make_lesson(c, h, ids["sub"], title="Second")
    last = make_lesson(c, h, ids["sub"], title="Zero", position=0)
    titles = [x["title"] for x in c.get(f"{LBASE}?sub_strand_id={ids['sub']}").json()]
    assert titles[-1] == "Second" and set(titles) == {"First", "Second", "Zero"}
    positions = {x["id"]: x["position"] for x in c.get(f"{LBASE}?sub_strand_id={ids['sub']}").json()}
    assert positions[a] == 0 and positions[b] == 1 and positions[last] == 0


def test_ai_generated_origin_is_recorded_and_starts_as_draft(admin):
    c, h = admin
    ids = make_tree(c, h, make_curriculum(c, h))
    lesson_id = make_lesson(c, h, ids["sub"], origin="ai_generated")
    item = c.get(f"{LBASE}/{lesson_id}").json()
    assert item["origin"] == "ai_generated" and item["review_status"] == "draft"
    assert [s["kind"] for s in item["sections"]] == ["introduction", "explanation"]
    assert item["sub_strand"]["number"] == "1.1"


# ---------- editing and review ----------

def test_editing_replaces_sections_bumps_the_revision_and_resets_review(admin, db_engine):
    c, h = admin
    ids = make_tree(c, h, make_curriculum(c, h))
    lesson_id = make_lesson(c, h, ids["sub"])
    review(c, h, lesson_id, "approved")

    r = c.patch(f"{LBASE}/{lesson_id}", headers=h, json={
        "title": "Better title", "sections": [{"kind": "summary", "body": "Demo secret summary text."}]})
    assert r.status_code == 200 and r.json() == {"id": lesson_id, "revision": 2, "review_status": "draft"}
    item = c.get(f"{LBASE}/{lesson_id}").json()
    assert item["title"] == "Better title" and [s["kind"] for s in item["sections"]] == ["summary"]

    with db_engine.connect() as conn:
        details = conn.execute(text("SELECT details::text FROM audit_logs WHERE action = 'lesson.edited'")).scalar_one()
    assert "sections" in details and "secret summary" not in details  # field names only

    assert c.patch(f"{LBASE}/{lesson_id}", headers=h, json={}).status_code == 422
    assert c.patch(f"{LBASE}/{uuid.uuid4()}", headers=h, json={"title": "x"}).status_code == 404
    assert c.patch(f"{LBASE}/{lesson_id}", json={"title": "No csrf"}).status_code == 403


def test_review_sets_status_keeps_comments_and_validates(admin):
    c, h = admin
    ids = make_tree(c, h, make_curriculum(c, h))
    lesson_id = make_lesson(c, h, ids["sub"])
    review(c, h, lesson_id, "rejected", "Check the example")
    review(c, h, lesson_id, "approved")  # no comment: keep the earlier one
    item = c.get(f"{LBASE}/{lesson_id}").json()
    assert item["review_status"] == "approved" and item["review_comment"] == "Check the example"
    assert post(c, h, f"{LBASE}/{lesson_id}/review", {"status": "shipped"}).status_code == 422
    assert post(c, h, f"{LBASE}/{uuid.uuid4()}/review", {"status": "approved"}).status_code == 404


# ---------- what learners can see ----------

def test_learners_only_see_approved_lessons_of_a_published_version(admin, db_engine):
    c, h = admin
    ids = make_tree(c, h, make_curriculum(c, h, "kenya-cbe"))
    approved = make_lesson(c, h, ids["sub"], title="Approved lesson")
    draft = make_lesson(c, h, ids["sub"], title="Draft lesson")
    review(c, h, approved, "approved")
    guardian, _ = session_as(db_engine, "g2@example.com")
    list_url = f"/curriculum/sub-strands/{ids['sub']}/lessons"

    assert guardian.get(list_url).status_code == 404  # curriculum not published yet

    publish_curriculum(c, h, ids)
    items = guardian.get(list_url).json()
    assert [i["title"] for i in items] == ["Approved lesson"]
    assert "review_status" not in items[0] and items[0]["origin"] == "elimuai_authored"
    detail = guardian.get(f"/curriculum/lessons/{approved}").json()
    assert [s["kind"] for s in detail["sections"]] == ["introduction", "explanation"]
    assert detail["sub_strand"]["name"] == "Demo Sub-strand" and detail["area_id"] == ids["area"]
    assert "review_status" not in detail
    assert guardian.get(f"/curriculum/lessons/{draft}").status_code == 404

    late = make_lesson(c, h, ids["sub"], title="Written after publishing")  # lessons are not version-locked
    assert [i["title"] for i in guardian.get(list_url).json()] == ["Approved lesson"]
    review(c, h, late, "approved")
    assert len(guardian.get(list_url).json()) == 2


def test_staff_preview_shows_every_lesson_with_its_status(admin, db_engine):
    c, h = admin
    ids = make_tree(c, h, make_curriculum(c, h, "kenya-cbe"))
    make_lesson(c, h, ids["sub"], title="Draft lesson")
    reviewer, _ = session_as(db_engine, "rev2@example.com", "content_reviewer")
    guardian, _ = session_as(db_engine, "g3@example.com")
    v = ids["version"]
    url = f"/curriculum/sub-strands/{ids['sub']}/lessons?version_id={v}"
    items = reviewer.get(url).json()
    assert [(i["title"], i["review_status"]) for i in items] == [("Draft lesson", "draft")]
    assert reviewer.get(f"/curriculum/lessons/{items[0]['id']}?version_id={v}").json()["review_status"] == "draft"
    assert guardian.get(url).status_code == 403


def test_lessons_under_an_archived_learning_area_are_hidden(admin, db_engine):
    c, h = admin
    ids = make_tree(c, h, make_curriculum(c, h, "kenya-cbe"))
    other = post(c, h, f"{BASE}/grades/{ids['grade']}/learning-areas", {"name": "Second Area"}).json()
    strand = post(c, h, f"{BASE}/learning-areas/{other['id']}/strands", {"number": "9.0", "name": "S"}).json()
    sub2 = post(c, h, f"{BASE}/strands/{strand['id']}/sub-strands", {"number": "9.1", "name": "Hidden"}).json()
    hidden = make_lesson(c, h, sub2["id"], title="Hidden lesson")
    review(c, h, hidden, "approved")
    c.patch(f"{BASE}/learning-areas/{other['id']}", headers=h, json={"archived": True})
    publish_curriculum(c, h, ids)

    guardian, _ = session_as(db_engine, "g4@example.com")
    assert guardian.get(f"/curriculum/sub-strands/{sub2['id']}/lessons").json() == []
    assert guardian.get(f"/curriculum/lessons/{hidden}").status_code == 404
    reviewer, _ = session_as(db_engine, "rev3@example.com", "content_reviewer")
    v = ids["version"]
    assert reviewer.get(f"/curriculum/sub-strands/{sub2['id']}/lessons?version_id={v}").json() == []
