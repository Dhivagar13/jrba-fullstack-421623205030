process.env.TZ = "Asia/Kolkata";
const test=require("node:test"); const assert=require("node:assert"); const q=require("../static/quote.js");

test("slotLabel noon", () => {
  assert.strictEqual(q.slotLabel(12), "12 PM");
});

test("slotLabel morning", () => {
  assert.strictEqual(q.slotLabel(6), "6 AM");
});

test("slotLabel evening", () => {
  assert.strictEqual(q.slotLabel(18), "6 PM");
});

test("formatRupees thousands", () => {
  assert.strictEqual(q.formatRupees(3540), "₹3,540");
});

test("formatRupees Indian grouping", () => {
  assert.strictEqual(q.formatRupees(125000), "₹1,25,000");
});

test("buildQuoteUrl uses contract parameter names", () => {
  assert.strictEqual(
    q.buildQuoteUrl(1, "2026-12-12", 18, 2),
    "/api/quote?court_id=1&date=2026-12-12&start_hour=18&hours=2"
  );
});

test("quoteSummary uses total field from API contract", () => {
  assert.strictEqual(
    q.quoteSummary({ subtotal: 3200, gst: 576, total: 3776, lines: [{}, {}] }),
    "2 hours: ₹3,200 + GST ₹576 = ₹3,776"
  );
  assert.strictEqual(
    q.quoteSummary({ subtotal: 375, gst: 68, total: 443, lines: [{}] }),
    "1 hour: ₹375 + GST ₹68 = ₹443"
  );
});

test("todayISO returns date in India (IST)", () => {
  // 2026-12-12T20:00:00Z is 01:30 on 2026-12-13 in Asia/Kolkata
  assert.strictEqual(q.todayISO(new Date("2026-12-12T20:00:00Z")), "2026-12-13");
  assert.strictEqual(q.todayISO(new Date("2026-12-12T10:00:00Z")), "2026-12-12");
});
