// Run with: npm test (node --test)
import { test } from "node:test";
import assert from "node:assert/strict";
import { hasBatchim, isRieul, correctForm, reasonText, PAIR_IDS, FRAMES } from "./korean.js";

const forms = (noun) => PAIR_IDS.map((id) => correctForm(noun, id));
// PAIR_IDS order: topic, subject, object, with-formal, with-spoken, copula, by-means

test("책 (consonant ㄱ)", () => {
  assert.deepEqual(forms("책"), ["은", "이", "을", "과", "이랑", "이에요", "으로"]);
});

test("물 (ㄹ: consonant forms except 로)", () => {
  assert.deepEqual(forms("물"), ["은", "이", "을", "과", "이랑", "이에요", "로"]);
  assert.match(reasonText("물", "by-means"), /ㄹ/);
  assert.equal(reasonText("물", "topic"), "물 ends in a consonant (ㄹ), so the topic marker is 은.");
});

test("커피 (vowel)", () => {
  assert.deepEqual(forms("커피"), ["는", "가", "를", "와", "랑", "예요", "로"]);
});

test("내일 ends in ㄹ", () => {
  assert.equal(correctForm("내일", "copula"), "이에요");
  assert.equal(correctForm("내일", "by-means"), "로");
});

test("화이트삭스 ends in a vowel", () => {
  assert.equal(correctForm("화이트삭스", "copula"), "예요");
});

test("edge cases", () => {
  assert.equal(hasBatchim("coffee"), null);
  assert.equal(hasBatchim(""), null);
  assert.equal(correctForm("pizza", "topic"), null);
  assert.equal(hasBatchim("가"), false);
  assert.equal(hasBatchim("힣"), true);
  assert.equal(isRieul("길"), true);
  assert.equal(isRieul("책"), false);
});

test("every pair has 2-3 frames with one noun slot and one blank", () => {
  for (const id of PAIR_IDS) {
    assert.ok(FRAMES[id].length >= 2 && FRAMES[id].length <= 3, id);
    for (const f of FRAMES[id]) assert.ok(f.includes("{N}__") && f.split("__").length === 2, f);
  }
});
