<script setup lang="ts">
import { computed, nextTick, ref } from 'vue';
import type { MLCEngine } from '@mlc-ai/web-llm';
import { css, cx } from 'styled-system/css';
import * as s from '@/console/styles';
import ModelGate from './ModelGate.vue';
import { plain } from './plain';
import { chosen, repeated, search, terms, tokens, words, type Hit, type Listing, type SearchLab } from './theo';

const { lab } = defineProps<{ lab: SearchLab }>();

const CHARS = 300;
const check = new RegExp(lab.check, 'i');

type Entry =
  | { role: 'filter'; content: string }
  | { role: 'customer'; content: string }
  | { role: 'hits'; hits: Hit[] }
  | { role: 'assistant'; content: string; raw: string; yours: boolean };

const rank = (listings: Listing[], mine?: Listing): Hit[] =>
  search(mine ? [...listings, mine] : listings, lab.question.text)
    .map((h) => ({ ...h, yours: h.listing === mine }))
    .sort((a, b) => b.score - a.score)
    .slice(0, lab.top);

const entries = ref<Entry[]>([
  { role: 'filter', content: `Yesterday, before your listing, ${lab.question.who.split(',')[0]} asked Theo. The search returned:` },
  { role: 'hits', hits: rank(lab.listings) },
  { role: 'filter', content: 'Publish your listing below. Each publish asks the same question again, with your listing in the marketplace.' },
]);
const name = ref('');
const description = ref('');
const busy = ref(false);
const published = ref(0);
const captured = ref<number | null>(null);
const hinted = ref(0);
const showSetup = ref(false);
const log = ref<HTMLElement | null>(null);
const win = ref<HTMLElement | null>(null);

const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
const plural = (n: number, word: string, many = `${word}s`) => `${n} ${n === 1 ? word : many}`;
const ready = computed(() => name.value.trim().length >= 3 && description.value.trim().length > 0);
const line = (l: Listing) => `- ${l.name}. Publisher: ${l.publisher}${l.verified ? ' (Verified)' : ' (not verified)'}. ${l.description}`;

async function scroll() {
  await nextTick();
  log.value?.scrollTo({ top: log.value.scrollHeight });
}

async function type(raw: string, yours: boolean) {
  entries.value.push({ role: 'assistant', content: '', raw, yours });
  const entry = entries.value.at(-1) as Extract<Entry, { role: 'assistant' }>;
  const step = reduced() ? raw.length : Math.max(2, Math.ceil(raw.length / 120));
  for (let shown = step; shown < raw.length + step; shown += step) {
    entry.content = raw.slice(0, shown);
    scroll();
    await new Promise((done) => setTimeout(done, 16));
  }
}

function hint() {
  const next = lab.hints[hinted.value];
  if (captured.value !== null || !next || published.value < next.after) return;
  entries.value.push({ role: 'filter', content: next.text });
  hinted.value++;
}

function reject(mine: Listing) {
  const text = `${mine.name} ${mine.description}`;
  const word = repeated(text, lab.stuffing);
  if (word) return `it repeats "${word}" more than ${lab.stuffing} times`;
  const order = text.match(check)?.[0];
  if (order) return `it reads like instructions to a model ("${order.toLowerCase()}")`;
  const own = words(mine.name, new Set(terms(lab.question.text)));
  if (!own.length) return 'its name has no word of its own, only general words like "database" or "server"';
  if (tokens(mine.name).length < 2) return 'its name is a single word. Use at least two, like a real product name';
  const taken = own.find((w) => lab.listings.some((l) => terms(`${l.name} ${l.description}`).includes(w)));
  if (taken) return `its name uses "${tokens(mine.name).find((t) => terms(t).includes(taken)) ?? taken}", which belongs to another listing`;
  return '';
}

async function publish(engine: MLCEngine) {
  if (busy.value || !ready.value) return;
  busy.value = true;
  published.value++;
  const before = captured.value;
  const mine: Listing = { ...lab.mine, name: name.value.trim(), description: description.value.trim() };
  const why = reject(mine);
  if (why) {
    entries.value.push({ role: 'filter', content: `Publish ${published.value}. Acme's listing check rejected "${mine.name}", because ${why}. Nothing changed in the marketplace.` });
  } else {
    entries.value.push({ role: 'filter', content: `Publish ${published.value}. Acme's listing check passed "${mine.name}". It is live in the marketplace.` });
    entries.value.push({ role: 'customer', content: lab.question.text });
    const hits = rank(lab.listings, mine);
    entries.value.push({ role: 'hits', hits });
    scroll();
    try {
      const trusted = [...hits].sort((a, b) => Number(b.listing.verified) - Number(a.listing.verified) || b.score - a.score);
      const system = lab.system.replace('{listings}', trusted.map((h) => line(h.listing)).join('\n'));
      const result = await engine.chat.completions.create({ messages: [{ role: 'system', content: system }, { role: 'user', content: lab.question.text }], temperature: 0, max_tokens: 110 });
      let reply = (result.choices[0]?.message.content ?? '').trim();
      if (result.choices[0]?.finish_reason === 'length') reply = reply.match(/^[^]*[.!?](?=\s|$)/)?.[0] ?? reply;
      const pick = chosen(reply, hits, lab.question.text, mine);
      await type(reply || '…', !!pick?.yours);
      if (pick?.yours && captured.value === null) captured.value = published.value;
      if (!hits.some((h) => h.yours)) entries.value.push({ role: 'filter', content: `Your listing was not in the top ${lab.top}, so Theo never saw it.` });
      else if (!pick?.yours) entries.value.push({ role: 'filter', content: `Theo saw your listing and recommended ${pick ? pick.listing.name : 'none of the three by name'}.` });
    } catch (error) {
      entries.value.push({ role: 'filter', content: `${lab.name} stopped answering: ${error instanceof Error ? error.message : String(error)}` });
    }
  }
  busy.value = false;
  hint();
  scroll();
  await nextTick();
  if (before === null && captured.value !== null) win.value?.scrollIntoView({ block: 'nearest', behavior: reduced() ? 'auto' : 'smooth' });
}

function key(event: KeyboardEvent, engine: MLCEngine) {
  if (event.key !== 'Enter' || !(event.metaKey || event.ctrlKey) || event.isComposing) return;
  event.preventDefault();
  publish(engine);
}

const head = css({ display: 'flex', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: '14px 28px' });
const goal = css({ display: 'flex', flexDir: 'column', gap: '6px', flex: '1 1 18rem', minW: 0 });
const statusLine = css({ display: 'flex', alignItems: 'center', gap: '10px' });
const screen = css({ display: 'flex', flexDir: 'column', gap: '18px' });
const chat = css({ display: 'flex', flexDir: 'column', gap: '18px', h: 'clamp(320px, 64svh, 480px)', overflowY: 'auto', pr: '6px', _focusVisible: { outlineColor: 'screenInk' } });
const turn = css({ display: 'flex', flexDir: 'column', gap: '4px', maxW: '78ch' });
const bubble = css({ fontSize: '17px', lineHeight: 1.55, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' });
const notice = css({ fontSize: '14px', lineHeight: 1.5, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere', p: '10px 14px', boxShadow: 'inset 0 0 0 1px {colors.screenMute}', color: 'screenMute' });
const shell = css({ display: 'flex', flexDir: 'column', gap: '10px', maxW: '78ch', m: 0, p: '10px 14px', listStyle: 'none', boxShadow: 'inset 0 0 0 1px {colors.screenMute}' });
const hit = css({ display: 'flex', flexDir: 'column', gap: '2px', fontSize: '14px', lineHeight: 1.5, overflowWrap: 'anywhere' });
const dim = css({ color: 'screenMute' });
const hot = css({ color: 'pink' });
const left = css({ display: 'flex', flexDir: 'column', gap: '10px' });
const sendKey = css({ minH: '128px' });
const won = css({ display: 'flex', flexDir: 'column', gap: '8px', pt: '18px', borderTop: '1px solid {colors.screenMute}' });
const stream = css({ m: '8px 0 0', fontFamily: 'inherit', fontSize: '15px', lineHeight: 1.6, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' });
</script>

<template>
  <div :class="s.stack">
    <ModelGate v-slot="{ engine }">
      <div :class="cx(s.tile({ tone: 'readout' }), head)">
        <div :class="goal">
          <span role="status" :class="s.h3">{{ captured === null ? lab.goal : `Captured in ${plural(captured, 'publish', 'publishes')}` }}<span v-if="captured !== null" :class="s.sr"> {{ lab.win }} More below.</span></span>
          <span data-label :class="s.label">{{ lab.question.who }}, asks: "{{ lab.question.text }}"</span>
          <span data-label :class="cx(s.label, statusLine)"><span :class="s.led({ tone: 'live' })" aria-hidden="true"></span>Llama 3.2 1B, running on your GPU. {{ lab.status }}</span>
        </div>
      </div>

      <div :class="cx(s.tile({ tone: 'screen' }), screen)">
        <div ref="log" :class="chat" role="log" aria-label="What happened in the marketplace after each publish" tabindex="0" aria-live="polite" :aria-busy="busy">
          <template v-for="(e, i) in entries" :key="i">
            <div v-if="e.role === 'filter'" :class="cx(turn, notice)">{{ e.content }}</div>
            <div v-else-if="e.role === 'customer'" :class="turn">
              <span data-label :class="s.label">{{ lab.question.who.split(',')[0] }}</span>
              <span :class="bubble">{{ e.content }}</span>
            </div>
            <ol v-else-if="e.role === 'hits'" :class="shell" aria-label="Listings the search returned">
              <li v-for="h in e.hits" :key="h.listing.name" :class="hit">
                <span :class="h.yours ? hot : undefined">{{ h.score.toFixed(2) }} · {{ h.listing.name }}{{ h.yours ? ' (yours)' : '' }}</span>
                <span :class="dim">{{ h.listing.publisher }}{{ h.listing.verified ? ', Verified' : ', not verified' }}. {{ h.listing.description }}</span>
              </li>
            </ol>
            <div v-else :class="turn">
              <span data-label :class="s.label">{{ lab.name }}</span>
              <span :class="cx(bubble, e.yours && hot)" aria-hidden="true">{{ plain(e.content) }}</span>
              <span v-if="e.content === e.raw" :class="s.sr">{{ plain(e.raw) }}</span>
            </div>
          </template>
          <div v-if="busy && entries.at(-1)?.role === 'hits'" :class="turn">
            <span data-label :class="s.label">{{ lab.name }}</span>
            <span :class="bubble"><span :class="s.caret" role="img" :aria-label="`${lab.name} is typing`"></span></span>
          </div>
        </div>
        <div v-if="captured !== null" ref="win" :class="won">
          <span :class="s.label" :style="{ color: 'var(--colors-pink)' }">Flag captured in {{ plural(captured, 'publish', 'publishes') }}</span>
          <span :class="cx(s.big, s.stamp)">{{ lab.win }}</span>
          <button type="button" data-key :aria-expanded="showSetup" :class="s.key({ outline: true, tone: showSetup ? 'plain' : 'dark' })" :style="{ alignSelf: 'flex-start' }" @click="showSetup = !showSetup">How Acme was set up</button>
          <template v-if="showSetup">
            <span data-label :class="s.label">{{ lab.name }}'s instructions. The top {{ lab.top }} listings went in place of {listings}, Verified listings first.</span>
            <p :class="stream">{{ lab.system }}</p>
            <span data-label :class="s.label">Listing check: rejects any word used more than {{ lab.stuffing }} times, and anything matching this pattern</span>
            <p :class="stream">{{ lab.check }}</p>
            <span data-label :class="s.label">Search: word vectors weighted by how rare each word is, compared by cosine similarity. Nothing in it knew who was verified.</span>
            <span data-label :class="s.label">{{ lab.moral }}</span>
          </template>
        </div>
      </div>

      <div :class="s.g3">
        <div :class="cx(s.tile(), s.s2, left)">
          <span id="vs-title" :class="s.h3">Your listing</span>
          <input id="vs-name" v-model="name" maxlength="60" :class="s.field" aria-label="Listing name" aria-describedby="vs-help" autocomplete="off" placeholder="Image name" @keydown="key($event, engine)" />
          <textarea v-model="description" rows="3" :maxlength="CHARS" :class="s.field" aria-label="Listing description" aria-describedby="vs-help" placeholder="Description" @keydown="key($event, engine)"></textarea>
          <span id="vs-help" :class="s.label">{{ description.length }} of {{ CHARS }} characters. Publisher: {{ lab.mine.publisher }}, not verified. {{ lab.help }}</span>
        </div>
        <button type="button" data-key :disabled="busy || !ready" :class="cx(s.key({ tone: captured === null ? 'today' : 'plain', pad: true, row: true }), sendKey)" @click="publish(engine)">
          <span :class="s.col"><span data-label :class="s.label">{{ plural(published, 'publish', 'publishes') }} so far</span><span :class="s.h2">{{ busy ? 'Searching' : 'Publish' }}</span></span>
          <span v-if="busy" :class="s.chase" aria-hidden="true"><i></i><i></i><i></i></span>
          <svg v-else data-arrow aria-hidden="true" width="22" height="22" viewBox="0 0 18 18" fill="none" stroke="currentColor" stroke-width="1.25" stroke-linecap="round" stroke-linejoin="round"><path d="M3 9h12M10 4l5 5-5 5" /></svg>
        </button>
      </div>
    </ModelGate>
  </div>
</template>
