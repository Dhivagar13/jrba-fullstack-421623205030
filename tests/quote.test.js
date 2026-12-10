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
