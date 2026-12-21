import assert from "node:assert/strict";
import test from "node:test";

function buildQuery(path, query = {}) {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== null && value !== "") {
      params.set(key, String(value));
    }
  }
  const text = params.toString();
  return text ? `${path}?${text}` : path;
}

test("buildQuery omits undefined, null, and empty values", () => {
  assert.equal(buildQuery("/requests", { status: undefined, page: 1, q: "" }), "/requests?page=1");
  assert.equal(buildQuery("/offers", {}), "/offers");
  assert.equal(buildQuery("/notifications", { unread_only: true }), "/notifications?unread_only=true");
});
