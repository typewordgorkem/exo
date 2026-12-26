import assert from "node:assert/strict";
import { test } from "node:test";
import { graphicsCardLabel } from "../src/lib/utils/graphics_card.ts";

test("the label is the card's short name", () => {
  assert.equal(graphicsCardLabel("NVIDIA GeForce RTX 5070 Ti"), "RTX 5070 Ti");
  assert.equal(graphicsCardLabel("NVIDIA GB10"), "GB10");
  assert.equal(graphicsCardLabel(undefined), "");
});

test("a chip name can't add markup to the page", () => {
  assert.doesNotMatch(graphicsCardLabel('<img src=x onerror="a()">'), /[<>"&]/);
});
