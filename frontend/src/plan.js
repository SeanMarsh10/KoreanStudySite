// The study plan shown on the Goals page. Word targets are the total number of cards in your collection.
export const MILESTONES = [
  { month: 2, words: 500, label: "Introduce yourself and describe your day" },
  { month: 4, words: 800, label: "TOPIK Level 1 practice test (80 of 200)" },
  { month: 6, words: 1100, label: "5-minute conversation; Level 2 practice test as a baseline (140 of 200)" },
  { month: 12, words: 2000, label: "Sit TOPIK I Level 2 (140 of 200)" },
  { month: 18, words: 2800, label: "Intermediate listening and reading" },
  { month: 24, words: 3500, label: "Sit TOPIK II Level 3 (120 of 300)" },
];

const g = (phase, items) => items.map(([id, text]) => ({ id: `${phase}.${id}`, text }));

export const PHASES = [
  { id: "p1", title: "Months 1 to 2: finish the basics", from: 0, to: 2,
    goals: ["About 500 cards by month 2", "Introduce yourself and describe your day in 8 to 10 sentences", "Type Hangul without looking at the keyboard"],
    grammar: g("p1", [
      ["particles", "Particles: 은/는, 이/가, 을/를, 에, 에서, 와/과, 도"],
      ["copula", "이에요 / 예요"],
      ["tenses", "Past and future tense (-았/었어요, -(으)ㄹ 거예요)"],
      ["goko", "-고 (and), -고 있어요, -고 싶어요"],
      ["because", "-아/어서 (because) and -(으)려고 (in order to)"],
      ["numbers", "Numbers, dates and time words"],
    ]),
    check: "Check: say a one-minute introduction and a description of your day out loud." },
  { id: "p2", title: "Months 3 to 6: build everyday ability", from: 2, to: 6,
    goals: ["About 800 cards by month 4 and 1,100 by month 6", "A 5-minute conversation with your tutor on familiar topics", "Journal entries of 7 to 10 sentences"],
    grammar: g("p2", [
      ["nikka", "-(으)니까 (because, for suggestions and commands)"],
      ["can", "-(으)ㄹ 수 있다/없다 (can / can't)"],
      ["must", "-아/어야 해요 (must)"],
      ["neg", "안 and 못 (not / can't)"],
      ["but", "-지만 (but) and -는데 (background, contrast)"],
      ["if", "-(으)면 (if / when)"],
      ["irreg", "Irregular verbs: ㅂ, ㄷ, ㅅ"],
      ["compare", "Comparisons (더, 가장, 보다)"],
      ["honor", "Basic honorifics: -(으)세요"],
    ]),
    check: "Check: TOPIK Level 1 practice test around month 4; Level 2 practice test at month 6 as a baseline." },
  { id: "p3", title: "Months 7 to 12: solid beginner", from: 6, to: 12,
    goals: ["About 2,000 cards by month 12", "Journal paragraphs of 10 to 15 sentences", "Follow slow audio and simple shows; read short texts"],
    grammar: g("p3", [
      ["modifiers", "Verb forms that describe nouns (먹는, 먹은, 먹을)"],
      ["experience", "-(으)ㄴ 적이 있다 (have done)"],
      ["beforeafter", "-기 전에 / -(으)ㄴ 후에 (before / after)"],
      ["formal", "Formal style: -습니다 / -ㅂ니다"],
      ["reported", "Reported speech basics"],
    ]),
    check: "Check: sit TOPIK I Level 2 (140 of 200) around month 12." },
  { id: "p4", title: "Months 13 to 24: move to intermediate", from: 12, to: 24,
    goals: ["About 2,800 cards by month 18 and 3,500 by month 24", "Shift most study time to listening, reading and speaking", "Longer connected sentences and opinions"],
    grammar: g("p4", [
      ["connect", "Connecting several ideas in one sentence"],
      ["opinion", "Giving and asking for opinions"],
      ["news", "Reading short news and blog texts"],
    ]),
    check: "Check: TOPIK II Level 3 (120 of 300) around months 18 to 24. Level 4 (150 of 300) is more likely in year 3. TOPIK II adds a writing section." },
];

export const DAILY = [
  { phase: "Months 1 to 3", flash: 15, grammar: 20, listen: 10, write: 15 },
  { phase: "Months 4 to 8", flash: 10, grammar: 15, listen: 20, write: 15 },
  { phase: "Months 9 and on", flash: 10, grammar: 10, listen: 25, write: 15 },
];

export const DAILY_NOTES = [
  "Flashcards: do the due cards, with the typed-answer option for words.",
  "Grammar: learn one pattern and write five sentences with it.",
  "Writing: a Journal entry every day matters more than a long one now and then.",
  "Weekends: one longer day for review and a show or podcast, and one lighter day.",
];

export const TUTOR = [
  "First 10 minutes: go over corrections from your journal.",
  "About 30 minutes: conversation or role-play.",
  "Last 10 minutes: preview next week's grammar.",
  "Every month or so: ask for a short skills check.",
];

export const CHECKPOINTS = [
  "Every 4 weeks: count your cards and talk for one minute about your day, out loud.",
  "Review your recurring-mistakes list and add anything that keeps coming back.",
  "Before each phase change: take a full practice test.",
];
