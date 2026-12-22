<script setup>
import { ref, computed, nextTick, onMounted } from "vue";
import { api } from "./api.js";
import { PAIRS, PAIR_IDS, FRAMES, correctForm, reasonText } from "./korean.js";

const SESSION_LENGTH = 10, MIN_NOUNS = 10, NONE = "(none)";
const BUILT_IN = [
  ["책", "book"], ["집", "house"], ["학교", "school"], ["친구", "friend"], ["가족", "family"], ["커피", "coffee"],
  ["야구", "baseball"], ["물", "water"], ["사람", "person"], ["음식", "food"], ["선생님", "teacher"], ["한국어", "Korean language"],
  ["라면", "ramen"], ["시간", "time"], ["가게", "shop"], ["공항", "airport"], ["버스", "bus"], ["개", "dog"], ["팬", "fan"],
  ["경기", "game"], ["내일", "tomorrow"], ["팀", "team"], ["주스", "juice"], ["피자", "pizza"], ["영화", "movie"],
  ["사과", "apple"], ["의사", "doctor"], ["회사", "company"], ["길", "road"], ["말", "word"],
].map(([korean, english]) => ({ korean, english, builtIn: true }));

// Pairs for authored questions, where the right particle depends on meaning. Ids match GRAMMAR_PAIRS on the server.
const MEANING_PAIRS = {
  "e-eseo": { label: "에 vs 에서", explanation: "에 for where something is or goes; 에서 for where an action happens." },
  "eun-i": { label: "은/는 vs 이/가", explanation: "은/는 for the topic or a contrast; 이/가 for new information or the subject." },
  do: { label: "도", explanation: "도 means \"also\" and takes the place of 은/는, 이/가 or 을/를." },
  "eul-i": { label: "을/를 vs 이/가", explanation: "Object or subject: some verbs (좋다, 필요하다, 있다) take 이/가." },
  "ege-e": { label: "에게 vs 에", explanation: "에게 for people and animals; 에 for places and things." },
  "buteo-kkaji": { label: "부터 vs 까지", explanation: "부터 marks where something starts; 까지 where it ends." },
  ro: { label: "(으)로", explanation: "Direction, means, or what something changes into." },
  "time-e": { label: "Time + 에", explanation: "Most time words take 에; 오늘, 내일, 어제 and 지금 don't." },
};
const choiceLabel = (c) => (c === NONE ? "no particle" : c);
const fill = (c) => (c === NONE ? "" : c);

const shuffle = (a) => {
  const b = [...a];
  for (let i = b.length - 1; i > 0; i -= 1) { const j = Math.floor(Math.random() * (i + 1)); [b[i], b[j]] = [b[j], b[i]]; }
  return b;
};
const pick = (a) => a[Math.floor(Math.random() * a.length)];

// A card can be drilled if it is one Hangul word (no spaces or punctuation), not a verb or adjective, and short.
const usableNoun = (c) => /^[가-힣]+$/.test(c.korean) && !c.korean.endsWith("다") && c.korean.length <= 6;

// Every question, whatever its source, has this shape:
// { option, before, after, choices, answer, reason, hint?, cue?, context?, retry? }

// Sound drills: topics are data. Each lists its options and builds a question for a noun.
const TOPICS = [{
  id: "particles",
  title: "Particles",
  intro: "Each particle has two forms. Which one is right depends only on whether the noun's last syllable ends in a consonant (batchim).",
  options: PAIR_IDS.map((id) => ({ id, label: PAIRS[id].label, explanation: PAIRS[id].explanation })),
  make(noun, id, avoidFrame) {
    const p = PAIRS[id], others = FRAMES[id].filter((f) => f !== avoidFrame);
    const frame = pick(others.length ? others : FRAMES[id]);
    const [before, after] = frame.replace("{N}", noun.korean).split("__");
    return {
      option: id, noun, frame, before, after, hint: noun.english,
      choices: shuffle([p.consonantForm, p.vowelForm]),
      answer: correctForm(noun.korean, id), reason: reasonText(noun.korean, id),
    };
  },
  retry: (q) => TOPICS[0].make(q.noun, q.option, q.frame),
  mistake: (id) => ({
    pattern: `Particle ${PAIRS[id].consonantForm}/${PAIRS[id].vowelForm}`,
    note: `${PAIRS[id].consonantForm} after a consonant, ${PAIRS[id].vowelForm} after a vowel${id === "by-means" ? " or ㄹ" : ""}. ${PAIRS[id].explanation}`,
  }),
}];

// Meaning mode: questions come from the user's imported CSV.
function meaningQuestion(g) {
  const [before, after] = g.sentence.split("___");
  return {
    option: g.pair, source: g, before, after, cue: g.english, context: g.context,
    choices: shuffle(g.choices.split("|")), answer: g.answer, reason: g.explanation,
  };
}
const meaningLabel = (id) => MEANING_PAIRS[id]?.label ?? id;

const mode = ref("sound"); // sound | meaning
const topic = ref(TOPICS[0]);
const chosen = ref(topic.value.options.map((o) => o.id));
const chosenMeaning = ref([]);
const labelOf = (id) => (mode.value === "sound" ? topic.value.options.find((o) => o.id === id)?.label : meaningLabel(id)) ?? id;
const pickTopic = (t) => { topic.value = t; chosen.value = t.options.map((o) => o.id); };

const error = ref(""), loading = ref(true), stats = ref(null), nouns = ref([]), fromCards = ref(0), questions = ref([]);
const run = async (fn) => { error.value = ""; try { await fn(); } catch (e) { error.value = e.message; } };

const loadStats = () => run(async () => { stats.value = await api("/grammar/stats/"); });
const loadNouns = () => run(async () => {
  const seen = new Set(), list = [];
  for (const c of await api("/cards/")) {
    const korean = c.korean.trim();
    if (usableNoun({ korean }) && !seen.has(korean)) { seen.add(korean); list.push({ korean, english: c.english }); }
  }
  fromCards.value = list.length;
  for (const b of shuffle(BUILT_IN)) {
    if (list.length >= MIN_NOUNS) break;
    if (!seen.has(b.korean)) { seen.add(b.korean); list.push(b); }
  }
  nouns.value = list;
});
const loadQuestions = () => run(async () => {
  questions.value = await api("/grammar/questions/");
  chosenMeaning.value = meaningOptions.value.filter((o) => o.count).map((o) => o.id);
});
onMounted(async () => { await Promise.all([loadStats(), loadNouns(), loadQuestions()]); loading.value = false; });

// Meaning options: the known pairs, plus any other pair that appears in the imported questions.
const meaningOptions = computed(() => {
  const counts = {};
  for (const g of questions.value) counts[g.pair] = (counts[g.pair] ?? 0) + 1;
  const ids = [...new Set([...Object.keys(MEANING_PAIRS), ...Object.keys(counts)])];
  return ids.map((id) => ({ id, label: meaningLabel(id), explanation: MEANING_PAIRS[id]?.explanation ?? "", count: counts[id] ?? 0 }));
});
const meaningPool = computed(() => questions.value.filter((g) => chosenMeaning.value.includes(g.pair)));

const statRows = computed(() => (mode.value === "sound" ? topic.value.options : meaningOptions.value).map((o) => {
  const s = stats.value?.[o.id] ?? { total: 0, correct: 0 };
  return { ...o, ...s, pct: s.total ? Math.round((100 * s.correct) / s.total) : null };
}));

// CSV import (meaning mode)
const csvInput = ref(null), importMsg = ref("");
const importCsv = (e) => run(async () => {
  const input = e.target, file = input.files[0];
  if (!file) return;
  importMsg.value = "";
  const fd = new FormData(); fd.append("file", file);
  try {
    const r = await api("/grammar/questions/import/", { method: "POST", form: fd });
    const plural = (n, w) => `${n} ${w}${n === 1 ? "" : "s"}`;
    importMsg.value = [
      `Imported ${plural(r.created, "question")}.`,
      r.skipped && `Skipped ${plural(r.skipped, "duplicate")}.`,
      r.invalid && `${plural(r.invalid, "row")} couldn't be used: check that the answer is one of the two choices, the sentence has exactly one ___, and the pair is one of the known ids.`,
    ].filter(Boolean).join(" ");
    await loadQuestions();
  } finally { input.value = ""; }
});

// Session (shared by both modes)
const phase = ref("setup"); // setup | quiz | done
const queue = ref([]), baseLen = ref(0), pos = ref(0), picked = ref(null), log = ref([]);
const saved = ref(false), saveErr = ref(""), added = ref({}), mistakeMsg = ref("");
const choiceBox = ref(null), nextBtn = ref(null), endHeading = ref(null);
const q = computed(() => queue.value[pos.value]);
const isRight = computed(() => picked.value !== null && picked.value === q.value.answer);
const canStart = computed(() => !loading.value && (mode.value === "sound" ? chosen.value.length && nouns.value.length : meaningPool.value.length));

const focus = async (el) => { await nextTick(); (typeof el === "function" ? el() : el.value)?.focus(); };
const focusFirstChoice = () => focus(() => choiceBox.value?.querySelector("button"));

function buildSound() {
  const opts = [];
  while (opts.length < SESSION_LENGTH) opts.push(...shuffle(chosen.value)); // spread the session across the chosen pairs
  let pool = [];
  return opts.slice(0, SESSION_LENGTH).map((id) => {
    if (!pool.length) pool = shuffle(nouns.value); // no noun repeats until every noun has been used
    return topic.value.make(pool.pop(), id);
  });
}
const buildMeaning = () => shuffle(meaningPool.value).slice(0, SESSION_LENGTH).map(meaningQuestion);

function start() {
  if (!canStart.value) return;
  queue.value = mode.value === "sound" ? buildSound() : buildMeaning();
  baseLen.value = queue.value.length;
  pos.value = 0; picked.value = null; log.value = [];
  saved.value = false; saveErr.value = ""; added.value = {}; mistakeMsg.value = "";
  phase.value = "quiz";
  focusFirstChoice();
}

function answer(choice) {
  if (picked.value !== null) return;
  picked.value = choice;
  const cur = q.value, correct = choice === cur.answer;
  log.value.push({ option: cur.option, correct, retry: !!cur.retry });
  // A missed question comes back once, at the end (a sound drill uses a different sentence when there is one).
  if (!correct && !cur.retry) {
    const again = cur.source ? meaningQuestion(cur.source) : topic.value.retry(cur);
    queue.value.push({ ...again, retry: true });
  }
  focus(nextBtn);
}

function next() {
  if (pos.value + 1 >= queue.value.length) return finish();
  pos.value += 1; picked.value = null;
  focusFirstChoice();
}

async function finish() {
  phase.value = "done";
  focus(endHeading);
  await save();
}

// Answers are sent once, at the end of the session.
async function save() {
  saveErr.value = "";
  try {
    await api("/grammar/attempts/", { method: "POST", body: log.value.map((a) => ({ pair: a.option, correct: a.correct })) });
    saved.value = true;
    await loadStats();
  } catch (e) { saveErr.value = e.message; }
}

const firstTry = computed(() => log.value.filter((a) => !a.retry && a.correct).length);
const retries = computed(() => log.value.filter((a) => a.retry));
const perPair = computed(() => {
  const by = {};
  for (const a of log.value) {
    const r = (by[a.option] ??= { id: a.option, label: labelOf(a.option), total: 0, correct: 0 });
    r.total += 1; if (a.correct) r.correct += 1;
  }
  return Object.values(by);
});

const mistakeFor = (id) => (mode.value === "sound"
  ? topic.value.mistake(id)
  : { pattern: `Particle ${meaningLabel(id)}`, note: MEANING_PAIRS[id]?.explanation ?? "" });
async function addMistake(id) {
  mistakeMsg.value = "";
  await run(async () => {
    const { pattern, note } = mistakeFor(id);
    const existing = (await api("/mistakes/")).find((m) => m.pattern === pattern);
    if (existing) await api(`/mistakes/${existing.id}/bump/`, { method: "POST" });
    else await api("/mistakes/", { method: "POST", body: { pattern, note } });
    added.value = { ...added.value, [id]: true };
    mistakeMsg.value = existing ? `"${pattern}" was already on your list: added one to its count.` : `Added "${pattern}" to your mistakes list.`;
  });
}

const pct = (r) => `${Math.round((100 * r.correct) / r.total)}%`;
</script>

<template>
  <p v-if="error" class="err" role="alert">{{ error }}</p>

  <div v-if="phase !== 'quiz'" class="row" role="group" aria-label="Kind of practice">
    <button :class="{ ghost: mode !== 'sound' }" :aria-pressed="mode === 'sound'" @click="mode = 'sound'; phase = 'setup'">Sound drills</button>
    <button :class="{ ghost: mode !== 'meaning' }" :aria-pressed="mode === 'meaning'" @click="mode = 'meaning'; phase = 'setup'">Meaning</button>
  </div>

  <section class="panel">
    <h2>Your accuracy</h2>
    <p v-if="!stats" class="muted">{{ loading ? "Loading..." : "Not available." }}</p>
    <table v-else class="plan">
      <thead><tr><th>{{ mode === "sound" ? topic.title : "Meaning" }}</th><th>Answered</th><th>Correct</th><th>Accuracy</th></tr></thead>
      <tbody>
        <tr v-for="r in statRows" :key="r.id"><td class="ko">{{ r.label }}</td><td>{{ r.total }}</td><td>{{ r.correct }}</td><td>{{ r.pct === null ? "–" : `${r.pct}%` }}</td></tr>
      </tbody>
    </table>
  </section>

  <section v-if="phase === 'setup' && mode === 'sound'" class="panel">
    <div v-if="TOPICS.length > 1" class="row" role="group" aria-label="Topic">
      <button v-for="t in TOPICS" :key="t.id" :class="{ ghost: t !== topic }" :aria-pressed="t === topic" @click="pickTopic(t)">{{ t.title }}</button>
    </div>
    <h2>{{ topic.title }}</h2>
    <p class="muted" style="margin-top:0">{{ topic.intro }}</p>
    <fieldset class="options">
      <legend>Practice these</legend>
      <ul class="checks">
        <li v-for="o in topic.options" :key="o.id">
          <label><input v-model="chosen" type="checkbox" :value="o.id" /> <span><strong class="ko">{{ o.label }}</strong> <span class="muted">{{ o.explanation }}</span></span></label>
        </li>
      </ul>
    </fieldset>
    <p v-if="!loading" class="muted">
      {{ fromCards ? `Using ${fromCards} ${fromCards === 1 ? "noun" : "nouns"} from your cards` : "No nouns from your cards yet" }}{{ nouns.length > fromCards ? `, plus ${nouns.length - fromCards} built-in` : "" }}.
    </p>
    <div class="row">
      <button :disabled="!canStart" @click="start">Start {{ SESSION_LENGTH }} questions</button>
      <span v-if="!chosen.length" class="muted">Choose at least one.</span>
    </div>
  </section>

  <section v-else-if="phase === 'setup'" class="panel">
    <div class="row" style="justify-content:space-between">
      <h2 style="margin:0">Meaning</h2>
      <button class="ghost" @click="csvInput.click()">Import CSV</button>
      <input ref="csvInput" type="file" accept=".csv,text/csv" hidden @change="importCsv" />
    </div>
    <p class="muted">Here the right particle depends on what the sentence means, so these questions are written by hand. Import them as a UTF-8 CSV with the columns
      <code>topic,pair,level,context,sentence,choices,answer,english,explanation</code>. Put <code>___</code> where the particle goes and the two choices as <code>에|에서</code>; use <code>(none)</code> for "no particle".</p>
    <p v-if="importMsg" class="muted" role="status">{{ importMsg }}</p>
    <p v-if="!loading && !questions.length" class="muted">No questions yet. Import a CSV to start.</p>
    <template v-else-if="questions.length">
      <fieldset class="options">
        <legend>Practice these</legend>
        <ul class="checks">
          <li v-for="o in meaningOptions" :key="o.id">
            <label><input v-model="chosenMeaning" type="checkbox" :value="o.id" :disabled="!o.count" />
              <span><strong class="ko">{{ o.label }}</strong> <span class="muted">{{ o.count }} {{ o.count === 1 ? "question" : "questions" }}. {{ o.explanation }}</span></span></label>
          </li>
        </ul>
      </fieldset>
      <div class="row">
        <button :disabled="!canStart" @click="start">Start {{ Math.min(SESSION_LENGTH, meaningPool.length) }} questions</button>
        <span v-if="!chosenMeaning.length" class="muted">Choose at least one.</span>
      </div>
    </template>
  </section>

  <section v-else-if="phase === 'quiz'" class="panel" aria-labelledby="qhead">
    <h2 id="qhead">{{ q.retry ? "Second try" : `Question ${pos + 1} of ${baseLen}` }} <span class="muted">· {{ labelOf(q.option) }}</span></h2>
    <p v-if="q.cue" class="cue">{{ q.cue }}</p>
    <p v-if="q.context" class="ko context">{{ q.context }}</p>
    <p class="drill">
      <span class="ko">{{ q.before }}<template v-if="picked === null"><span class="blank"><span class="sr-only">blank</span></span></template><span
        v-else-if="fill(q.answer)" class="blank filled">{{ q.answer }}</span>{{ q.after }}</span>
      <span v-if="q.hint" class="muted hint">({{ q.hint }})</span>
    </p>
    <div ref="choiceBox" class="choices" role="group" aria-label="Choose the right form">
      <button
        v-for="c in q.choices" :key="c" :class="[c === NONE ? 'none' : 'ko', picked === null ? 'ghost' : c === q.answer ? 'hit' : c === picked ? 'miss' : 'ghost']"
        :disabled="picked !== null" @click="answer(c)"
      >{{ choiceLabel(c) }}</button>
    </div>
    <div role="status">
      <div v-if="picked !== null" class="feedback">
        <p :class="isRight ? 'ok' : 'err'" style="margin-bottom:4px"><strong>{{ isRight ? "Correct." : `Not quite: it's ${choiceLabel(q.answer)}.` }}</strong></p>
        <p v-if="q.reason" class="ko" style="margin-top:0">{{ q.reason }}</p>
      </div>
    </div>
    <button v-if="picked !== null" ref="nextBtn" @click="next">{{ pos + 1 >= queue.length ? "See results" : "Next" }}</button>
  </section>

  <section v-else class="panel">
    <h2 ref="endHeading" tabindex="-1">Session done</h2>
    <p><strong>{{ firstTry }} of {{ baseLen }}</strong> right the first time.<template v-if="retries.length"> Second tries: {{ retries.filter((a) => a.correct).length }} of {{ retries.length }} right.</template></p>
    <table class="plan">
      <thead><tr><th>This session</th><th>Right</th><th>Accuracy</th><th><span class="sr-only">Action</span></th></tr></thead>
      <tbody>
        <tr v-for="r in perPair" :key="r.id">
          <td class="ko">{{ r.label }}</td><td>{{ r.correct }} of {{ r.total }}</td><td>{{ pct(r) }}</td>
          <td>
            <button v-if="r.correct < r.total" class="ghost" :disabled="added[r.id]" @click="addMistake(r.id)">{{ added[r.id] ? "Added" : "Add to mistakes list" }}</button>
          </td>
        </tr>
      </tbody>
    </table>
    <p role="status" class="muted">{{ mistakeMsg }}{{ saved ? " Results saved." : "" }}</p>
    <p v-if="saveErr" class="err" role="alert">Couldn't save your results: {{ saveErr }} <button class="ghost" @click="save">Try again</button></p>
    <div class="row">
      <button @click="start">Practice again</button>
      <button class="ghost" @click="phase = 'setup'">Change what to practice</button>
    </div>
  </section>
</template>
