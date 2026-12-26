import assert from "node:assert/strict";
import { test } from "node:test";
import { modelMemoryGB } from "../src/lib/utils/model_size.ts";

test("a model that leaves part of its download on disk counts by memory", () => {
  const qwen4 = { storage_size_megabytes: 30720, memory_size_megabytes: 20480 };
  assert.equal(modelMemoryGB(qwen4), 20);
});

test("without a memory size, the download size stands in", () => {
  assert.equal(modelMemoryGB({ storage_size_megabytes: 2048 }), 2);
  assert.equal(modelMemoryGB({}), 0);
});
