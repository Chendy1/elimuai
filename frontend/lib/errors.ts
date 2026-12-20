export const GENERIC_ERROR = "Something went wrong. Please try again.";

/** Turns an API error body into one friendly sentence. */
export function errorMessage(data: unknown, status: number): string {
  if (data && typeof data === "object" && "detail" in data) {
    const detail = (data as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
    if (detail && typeof detail === "object" && !Array.isArray(detail) && "message" in detail) {
      const d = detail as { message: unknown; details?: { sources?: unknown; unapproved?: unknown } };
      let text = typeof d.message === "string" ? d.message : GENERIC_ERROR;
      if (Array.isArray(d.details?.sources)) text += " Sources: " + d.details.sources.join(", ") + ".";
      if (d.details?.unapproved && typeof d.details.unapproved === "object") {
        const parts = Object.entries(d.details.unapproved as Record<string, number>)
          .filter(([, n]) => n > 0)
          .map(([k, n]) => `${n} ${k.replace("_", " ")}`);
        if (parts.length) text += " Still to approve: " + parts.join(", ") + ".";
      }
      return text;
    }
    if (Array.isArray(detail) && detail.length > 0) {
      const first = detail[0] as { msg?: unknown; loc?: unknown };
      const loc = Array.isArray(first.loc) ? first.loc.map(String) : [];
      if (loc.includes("email")) return "Please enter a valid email address.";
      if (typeof first.msg === "string") return first.msg.replace(/^Value error, /, "");
    }
  }
  // A rate limit with no message of its own: waiting is the right advice.
  if (status === 429) return "Too many attempts. Please wait a few minutes and try again.";
  return GENERIC_ERROR;
}
