<script setup>
import { ref, computed, watch, onMounted } from "vue";
import { api } from "./api.js";

const props = defineProps({ decks: Array });

const PROMPTS = [
  "Describe what you ate today.", "What did you do this morning?", "Write about your best friend.",
  "What is the weather like today, and how does it make you feel?", "How do you get to work or school?",
  "What are your plans for the weekend?", "Write about a place you want to visit.", "Describe your room.",
  "What did you do last weekend?", "Write about your favorite food and why you like it.", "Describe your family.",
  "What are you studying, and why?", "Write a short message inviting a friend to dinner.", "What did you buy recently?",
  "Describe your day at work or school.", "What is one goal for this month?",
];
const WEEK = ["S", "M", "T", "W", "T", "F", "S"];

const pad = (n) => String(n).padStart(2, "0");
const iso = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const today = iso(new Date());

const entries = ref([]), date = ref(today), body = ref(""), note = ref(""), msg = ref(""), error = ref("");
const month = ref(new Date(new Date().getFullYear(), new Date().getMonth(), 1));
const byDate = computed(() => Object.fromEntries(entries.value.map((e) => [e.date, e])));

function select(d) {
  date.value = d; swaps.value = 0; body.value = byDate.value[d]?.body || ""; note.value = byDate.value[d]?.note || ""; msg.value = ""; error.value = "";
}
onMounted(async () => {
  try { entries.value = await api("/journal/"); select(today); } catch (e) { error.value = e.message; }
});

async function save() {
  msg.value = ""; error.value = "";
  try {
    const e = await api("/journal/", { method: "POST", body: { date: date.value, body: body.value, note: note.value } });
    entries.value = [...entries.value.filter((x) => x.date !== e.date), e];
    msg.value = "Saved.";
  } catch (err) { error.value = err.message; }
}

// Calendar and streak
const label = computed(() => month.value.toLocaleDateString(undefined, { month: "long", year: "numeric" }));
const cells = computed(() => {
  const y = month.value.getFullYear(), m = month.value.getMonth();
  const lead = new Date(y, m, 1).getDay(), n = new Date(y, m + 1, 0).getDate();
  return [...Array(lead).fill(null), ...Array.from({ length: n }, (_, k) => iso(new Date(y, m, k + 1)))];
});
const shift = (n) => { month.value = new Date(month.value.getFullYear(), month.value.getMonth() + n, 1); };
const streak = computed(() => {
  const d = new Date();
  if (!byDate.value[iso(d)]) d.setDate(d.getDate() - 1); // today not written yet: the streak is still alive
  let n = 0;
  while (byDate.value[iso(d)]) { n += 1; d.setDate(d.getDate() - 1); }
  return n;
});

// Prompt of the day (changes with the selected date; "Swap" steps through the rest) and word ideas from a deck
const swaps = ref(0);
const prompt = computed(() => PROMPTS[(Math.floor(Date.parse(date.value) / 86400000) + swaps.value) % PROMPTS.length]);
const wordDeck = ref(null), hints = ref([]);
watch(wordDeck, async (id) => { hints.value = id ? (await api(`/decks/${id}/study/`)).slice(0, 6) : []; });

// Turn a word or sentence from the entry into a card
const area = ref(null), target = ref(props.decks[0]?.id ?? null), ko = ref(""), en = ref(""), cardMsg = ref(""), cardErr = ref("");
function useSelection() {
  const t = area.value, s = t.value.slice(t.selectionStart, t.selectionEnd).trim();
  if (s) ko.value = s;
}
async function addCard() {
  cardMsg.value = ""; cardErr.value = "";
  try {
    await api("/cards/", { method: "POST", body: { deck: target.value, korean: ko.value, english: en.value } });
    cardMsg.value = `Added to ${props.decks.find((d) => d.id === target.value)?.name}.`;
    ko.value = ""; en.value = "";
  } catch (err) { cardErr.value = err.message; }
}
</script>

<template>
  <p class="muted">{{ streak ? `${streak}-day streak` : "No streak yet. Write today to start one." }}</p>

  <section class="panel">
    <div class="row" style="justify-content:space-between">
      <button class="ghost" aria-label="Previous month" @click="shift(-1)">&lsaquo;</button>
      <strong>{{ label }}</strong>
      <button class="ghost" aria-label="Next month" @click="shift(1)">&rsaquo;</button>
    </div>
    <div class="cal">
      <span v-for="(w, k) in WEEK" :key="'w' + k" class="muted">{{ w }}</span>
      <template v-for="(d, k) in cells" :key="k">
        <span v-if="!d"></span>
        <button v-else class="day" :class="{ has: byDate[d], sel: d === date, now: d === today }" :disabled="d > today" @click="select(d)">{{ Number(d.slice(8)) }}</button>
      </template>
    </div>
  </section>

  <section class="panel sheet">
    <h2>{{ date === today ? "Today" : date }}</h2>
    <div class="row prompt">
      <p style="margin:0; flex:1"><span class="muted">Prompt:</span> <span aria-live="polite">{{ prompt }}</span></p>
      <button class="ghost" aria-label="Swap prompt for a different subject" @click="swaps += 1">Swap</button>
    </div>
    <select v-model="wordDeck" aria-label="Deck for word ideas">
      <option :value="null">Word ideas: choose a deck</option>
      <option v-for="d in decks" :key="d.id" :value="d.id">{{ d.name }}</option>
    </select>
    <p v-if="wordDeck && !hints.length" class="muted">No due words in that deck.</p>
    <p v-if="hints.length" style="margin-bottom:0">
      Try to use:
      <span v-for="c in hints" :key="c.id" class="chip"><span class="ko">{{ c.korean }}</span> {{ c.english }}</span>
    </p>
    <textarea ref="area" v-model="body" class="journal" placeholder="Write in Korean" aria-label="Journal entry"></textarea>
    <input v-model="note" style="margin-top:8px" placeholder="What you meant to say, in English (optional)" aria-label="English note" />
    <div class="row" style="margin-top:12px">
      <button @click="save">Save entry</button>
      <span v-if="msg" class="muted" role="status">{{ msg }}</span>
      <span v-if="error" class="err" role="alert">{{ error }}</span>
    </div>
  </section>

  <section class="panel">
    <h2>Add to a deck</h2>
    <p class="muted" style="margin-top:0">Missing a word? Select a word or sentence in your entry, then use it here with its English meaning.</p>
    <div v-if="!decks.length" class="muted">Create a deck first.</div>
    <form v-else class="grid" @submit.prevent="addCard">
      <input v-model="ko" class="ko" placeholder="Korean" required />
      <input v-model="en" placeholder="English" required />
      <select v-model="target" class="full" aria-label="Deck"><option v-for="d in decks" :key="d.id" :value="d.id">{{ d.name }}</option></select>
      <button type="button" class="ghost" @click="useSelection">Use selected text</button>
      <button>Add card</button>
      <p v-if="cardMsg" class="muted full" role="status">{{ cardMsg }}</p>
      <p v-if="cardErr" class="err full" role="alert">{{ cardErr }}</p>
    </form>
  </section>
</template>
