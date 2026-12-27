import assert from "node:assert/strict";
import test from "node:test";
import { datasetPattern } from "./mentions.mjs";

test("matches whole dataset names and preserves the paper's spelling", () => {
  const pattern = datasetPattern("CIFAR-10");
  assert.deepEqual("cifar-10, CIFAR‑10 or CIFAR-100".split(pattern), [
    "",
    "cifar-10",
    ", ",
    "CIFAR‑10",
    " or CIFAR-100",
  ]);
});

test("matches literal identifiers and prefers the full name over an alias", () => {
  const pattern = datasetPattern("ABC", "ABC (v2)", "10.1234/x+y");
  assert.equal("ABC  (v2)".match(pattern)[1], "ABC  (v2)");
  assert.ok(pattern.test("doi:10.1234/x+y."));
  assert.ok(!pattern.test("10X1234/xy"));
  assert.equal(datasetPattern("", undefined), null);
});
