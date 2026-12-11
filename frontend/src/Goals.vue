<script setup>
import { ref, computed, onMounted } from "vue";
import { api } from "./api.js";
import { MILESTONES, PHASES, DAILY, DAILY_NOTES, TUTOR, CHECKPOINTS } from "./plan.js";

const g = ref(null), entries = ref([]), mistakes = ref([]), error = ref("");
const mPattern = ref(""), mNote = ref("");

const run = async (fn) => { error.value = ""; try { await fn(); } catch (e) { error.value = e.message; } };
const load = () => run(async () => {
  [g.value, entries.value, mistakes.value] = await Promise.all([api("/goals/"), api("/journal/"), api("/mistakes/")]);
});
onMounted(load);

// Where you are in the plan
const month = computed(() => (g.value ? Math.max(0, (Date.now() - Date.parse(`${g.value.start_date}T00:00:00`)) / 2629800000) : 0));
const phaseIdx = computed(() => Math.max(0, PHASES.findIndex((p) => month.value < p.to)));
const expected = computed(() => {
  const pts = [[0, g.value.start_words], ...MILESTONES.map((m) => [m.month, m.words])];
  for (let i = 1; i < pts.length; i += 1) {
    if (month.value <= pts[i][0]) {
      const [x0, y0] = pts[i - 1], [x1, y1] = pts[i];
      return Math.max(y0, Math.round(y0 + ((y1 - y0) * (month.value - x0)) / (x1 - x0)));
    }
  }
  return pts[pts.length - 1][1];
});
const status = computed(() => {
  const diff = g.value.total - expected.value;
  return diff >= 0 ? "You're on track." : `You're ${-diff} cards behind. Adding a few extra cards a day would close the gap.`;
});

// Journal streak (same rule as the Journal page)
const pad = (n) => String(n).padStart(2, "0");
const iso = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const dates = computed(() => new Set(entries.value.map((e) => e.date)));
const streak = computed(() => {
  const d = new Date();
  if (!dates.value.has(iso(d))) d.setDate(d.getDate() - 1);
  let n = 0;
  while (dates.value.has(iso(d))) { n += 1; d.setDate(d.getDate() - 1); }
  return n;
});
const thisMonth = computed(() => entries.value.filter((e) => e.date.startsWith(iso(new Date()).slice(0, 7))).length);

// Checklist and mistakes
async function tick(id) {
  const done = new Set(g.value.done);
  if (!done.delete(id)) done.add(id);
  g.value = await api("/goals/", { method: "PATCH", body: { done: [...done] } });
}
async function addMistake() {
  await api("/mistakes/", { method: "POST", body: { pattern: mPattern.value, note: mNote.value } });
  mPattern.value = ""; mNote.value = "";
  mistakes.value = await api("/mistakes/");
}
async function bump(m) { await api(`/mistakes/${m.id}/bump/`, { method: "POST" }); mistakes.value = await api("/mistakes/"); }
async function remove(m) { await api(`/mistakes/${m.id}/`, { method: "DELETE" }); mistakes.value = await api("/mistakes/"); }
</script>

<template>
  <p v-if="error" class="err" role="alert">{{ error }}</p>
  <p v-if="!g && !error" class="muted">Loading...</p>
  <template v-if="g">
    <p class="muted">Month {{ Math.floor(month) + 1 }} of your plan (started {{ g.start_date }})</p>

    <div class="stats">
      <section class="panel stat"><span class="muted">Cards</span><strong>{{ g.total }}</strong><span class="muted">{{ g.learned }} learned, {{ g.due }} due now</span></section>
      <section class="panel stat"><span class="muted">Journal streak</span><strong>{{ streak }}</strong><span class="muted">{{ thisMonth }} entries this month</span></section>
      <section class="panel stat"><span class="muted">Recurring mistakes</span><strong>{{ mistakes.length }}</strong><span class="muted">on your list</span></section>
    </div>

    <section class="panel">
      <h2>Word count</h2>
      <p>Target for today: about {{ expected }} cards. You have {{ g.total }}. <strong>{{ status }}</strong></p>
      <p class="muted">Learned means answered correctly at least twice in a row. A steady 5 new cards a day matches this plan; 8 a day is a stretch.</p>
      <table class="plan">
        <thead><tr><th>Month</th><th>Cards</th><th>Milestone</th></tr></thead>
        <tbody><tr v-for="m in MILESTONES" :key="m.month"><td>{{ m.month }}</td><td>{{ m.words }}</td><td>{{ m.label }}</td></tr></tbody>
      </table>
    </section>

    <section class="panel">
      <h2>The plan</h2>
      <details v-for="(p, i) in PHASES" :key="p.id" :open="i === phaseIdx">
        <summary>{{ p.title }}</summary>
        <ul><li v-for="x in p.goals" :key="x">{{ x }}</li></ul>
        <ul class="checks">
          <li v-for="it in p.grammar" :key="it.id">
            <label><input type="checkbox" :checked="g.done.includes(it.id)" @change="run(() => tick(it.id))" /> {{ it.text }}</label>
          </li>
        </ul>
        <p class="muted">{{ p.check }}</p>
      </details>
    </section>

    <section class="panel">
      <h2>Your daily hour</h2>
      <table class="plan">
        <thead><tr><th>Phase</th><th>Flashcards</th><th>Grammar</th><th>Listening / reading</th><th>Writing / speaking</th></tr></thead>
        <tbody><tr v-for="d in DAILY" :key="d.phase"><td>{{ d.phase }}</td><td>{{ d.flash }} min</td><td>{{ d.grammar }} min</td><td>{{ d.listen }} min</td><td>{{ d.write }} min</td></tr></tbody>
      </table>
      <ul><li v-for="n in DAILY_NOTES" :key="n">{{ n }}</li></ul>
      <details><summary>Using your tutor session (50 minutes)</summary><ul><li v-for="t in TUTOR" :key="t">{{ t }}</li></ul></details>
      <details><summary>Checkpoints</summary><ul><li v-for="c in CHECKPOINTS" :key="c">{{ c }}</li></ul></details>
    </section>

    <section class="panel">
      <h2>Recurring mistakes</h2>
      <form class="grid" @submit.prevent="run(addMistake)">
        <input v-model="mPattern" placeholder="Mistake, e.g. 에서 with ㅓ" required />
        <input v-model="mNote" placeholder="What to remember (optional)" />
        <button class="full">Add to list</button>
      </form>
      <p v-if="!mistakes.length" class="muted">Nothing here yet. Add a mistake when it comes up a second time.</p>
      <ul v-else class="list">
        <li v-for="m in mistakes" :key="m.id">
          <span><strong>{{ m.pattern }}</strong> <span class="muted">{{ m.note }}</span></span>
          <span class="row"><span class="muted">{{ m.count }} times</span>
            <button class="ghost" @click="run(() => bump(m))">+1</button>
            <button class="ghost" @click="run(() => remove(m))">Remove</button></span>
        </li>
      </ul>
    </section>
  </template>
</template>
