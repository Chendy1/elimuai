import { describe, expect, it } from "vitest";
import { ORIGIN_LABEL, SECTION_KINDS, SECTION_LABEL, splitParagraphs, toPayloadSections } from "../lib/lessons";

describe("lesson helpers", () => {
  it("splits text into paragraphs on blank lines", () => {
    expect(splitParagraphs("One.\n\n  Two  \n\n\nThree.")).toEqual(["One.", "Two", "Three."]);
    expect(splitParagraphs("   ")).toEqual([]);
  });
  it("has a label for every section kind and origin", () => {
    for (const k of SECTION_KINDS) expect(SECTION_LABEL[k]).toBeTruthy();
    expect(ORIGIN_LABEL.ai_generated).toMatch(/checked by a reviewer/);
  });
  it("drops empty sections and blank titles when saving", () => {
    expect(
      toPayloadSections([
        { kind: "introduction", title: " Hi ", body: " Body " },
        { kind: "summary", title: "  ", body: "Short" },
        { kind: "activity", title: "x", body: "   " },
      ]),
    ).toEqual([
      { kind: "introduction", title: "Hi", body: "Body" },
      { kind: "summary", title: null, body: "Short" },
    ]);
  });
});
