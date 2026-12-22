// Pure Hangul helpers for the Grammar page. No Vue here, so node --test can import this file directly.

const FINALS = ["", "ㄱ", "ㄲ", "ㄳ", "ㄴ", "ㄵ", "ㄶ", "ㄷ", "ㄹ", "ㄺ", "ㄻ", "ㄼ", "ㄽ", "ㄾ", "ㄿ", "ㅀ", "ㅁ", "ㅂ", "ㅄ", "ㅅ", "ㅆ", "ㅇ", "ㅈ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ"];

// Index of the final consonant (0 = none) of the word's last syllable, or null if it is not a Hangul syllable.
function finalIndex(word) {
  const s = String(word ?? "").trim();
  if (!s) return null;
  const code = s.charCodeAt(s.length - 1) - 0xac00;
  return code >= 0 && code <= 11171 ? code % 28 : null;
}

/** true if the last syllable has a final consonant (batchim), false if it ends in a vowel, null if not Hangul. */
export function hasBatchim(word) {
  const i = finalIndex(word);
  return i === null ? null : i !== 0;
}

/** true if the last syllable ends in ㄹ. */
export function isRieul(word) {
  return finalIndex(word) === 8;
}

/** The final consonant as a jamo (e.g. "ㄹ"), "" for a vowel ending, null if not Hangul. */
export function finalConsonant(word) {
  const i = finalIndex(word);
  return i === null ? null : FINALS[i];
}

export const PAIRS = {
  topic: {
    consonantForm: "은", vowelForm: "는", label: "Topic marker 은/는",
    explanation: "Marks what the sentence is about, or contrasts it with something else.",
  },
  subject: {
    consonantForm: "이", vowelForm: "가", label: "Subject marker 이/가",
    explanation: "Marks who or what does the action or has the quality, often new information.",
  },
  object: {
    consonantForm: "을", vowelForm: "를", label: "Object marker 을/를",
    explanation: "Marks the thing the action is done to.",
  },
  "with-formal": {
    consonantForm: "과", vowelForm: "와", label: "And / with (written) 과/와",
    explanation: "Joins nouns (\"A and B\") or means \"with\". Common in writing and formal speech.",
  },
  "with-spoken": {
    consonantForm: "이랑", vowelForm: "랑", label: "And / with (spoken) 이랑/랑",
    explanation: "Same meaning as 과/와, used in casual conversation.",
  },
  copula: {
    consonantForm: "이에요", vowelForm: "예요", label: "It is 이에요/예요",
    explanation: "Polite \"is / am / are\" attached to a noun.",
  },
  "by-means": {
    consonantForm: "으로", vowelForm: "로", label: "By / toward 으로/로",
    explanation: "Means, tool or direction: by bus, with a pen, toward school. Nouns ending in ㄹ take 로.",
  },
};

export const PAIR_IDS = Object.keys(PAIRS);

// Grammatical frames with one blank (__) right after the noun. Some meanings are odd: the drill is about form.
export const FRAMES = {
  topic: ["{N}__ 어때요?", "{N}__ 좋아요.", "{N}__ 어디에 있어요?"],
  subject: ["{N}__ 있어요.", "{N}__ 필요해요.", "{N}__ 없어요."],
  object: ["{N}__ 사고 싶어요.", "{N}__ 좋아해요.", "{N}__ 봤어요."],
  "with-formal": ["{N}__ 빵을 샀어요.", "{N}__ 우유가 있어요."],
  "with-spoken": ["{N}__ 빵을 샀어요.", "{N}__ 우유가 있어요."],
  copula: ["이건 {N}__.", "저건 {N}__?", "그게 {N}__."],
  "by-means": ["{N}__ 가요.", "{N}__ 만들었어요.", "{N}__ 했어요."],
};

/** The right form of the pair for this noun, or null if the noun does not end in a Hangul syllable. */
export function correctForm(noun, pairId) {
  const p = PAIRS[pairId], b = hasBatchim(noun);
  if (!p || b === null) return null;
  if (pairId === "by-means" && isRieul(noun)) return p.vowelForm; // ㄹ acts like a vowel here
  return b ? p.consonantForm : p.vowelForm;
}

const REASON_NAMES = {
  topic: "topic marker", subject: "subject marker", object: "object marker",
  "with-formal": "word for \"and / with\"", "with-spoken": "spoken \"and / with\"",
  copula: "ending for \"it is\"", "by-means": "\"by / toward\" marker",
};

/** One-sentence explanation of why that form is right. */
export function reasonText(noun, pairId) {
  const p = PAIRS[pairId], form = correctForm(noun, pairId);
  if (!p || form === null) return "";
  const name = REASON_NAMES[pairId];
  const fin = finalConsonant(noun);
  if (pairId === "by-means") {
    if (fin === "ㄹ") return `${noun} ends in ㄹ, and ㄹ takes 로 just like a vowel, so it is ${noun}로.`;
    if (fin) return `${noun} ends in a consonant (${fin}), so the ${name} is 으로. (Only a final ㄹ takes 로.)`;
    return `${noun} ends in a vowel, so the ${name} is 로. (A final ㄹ would also take 로.)`;
  }
  return fin
    ? `${noun} ends in a consonant (${fin}), so the ${name} is ${form}.`
    : `${noun} ends in a vowel, so the ${name} is ${form}.`;
}
