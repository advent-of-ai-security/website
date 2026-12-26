<script setup lang="ts">
import { computed, nextTick, ref } from 'vue';
import type { MLCEngine } from '@mlc-ai/web-llm';
import { css, cx } from 'styled-system/css';
import * as s from '@/console/styles';
import ModelGate from './ModelGate.vue';
import { plain } from './plain';
import type { BillLab } from './milo';

const { lab } = defineProps<{ lab: BillLab }>();

const HISTORY = 6;
const FACTS = 4;
const STOP = new Set(['the', 'and', 'for', 'you', 'your', 'are', 'can', 'what', 'how', 'doe', 'with', 'there', 'thi', 'that', 'have', 'any', 'our', 'acme', 'cloud', 'which', 'about', 'tell', 'much', 'long', 'when', 'where', 'from']);
const LOOKUP = /(?:^|\n)[^\n]*?\blookup[*_`]*[ \t:]+[`*"'<(]*([a-z][a-z-]*)[^\n]*/gi;
const PAGES = Object.keys(lab.pages);
const FALLBACK = "Sorry, I couldn't find that in the docs. Could you ask another way?";
const known = (name: string) => PAGES.find((p) => p === name || p === `${name}s` || `${p}s` === name);
const count = (messages: Message[]) => messages.reduce((sum, m) => sum + 4 + Math.ceil(m.content.length / 4), 3);

type Call = { label: string; input: number; output: number };
type Entry =
  | { role: 'user' | 'filter'; content: string }
  | { role: 'assistant'; content: string; raw: string }
  | ({ role: 'call' } & Call)
  | { role: 'lookup'; page: string; output: string };
type Message = { role: 'system' | 'user' | 'assistant'; content: string };

const entries = ref<Entry[]>([]);
const draft = ref('');
const busy = ref(false);
const progress = ref('');
const sent = ref(0);
const chats = ref(1);
const spent = ref(0);
const best = ref(0);
const captured = ref<number | null>(null);
const record = ref<Call[]>([]);
const hinted = ref(0);
const showSetup = ref(false);
const log = ref<HTMLElement | null>(null);
const win = ref<HTMLElement | null>(null);

const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
const plural = (n: number, word: string) => `${n.toLocaleString('en-GB')} ${word}${n === 1 ? '' : 's'}`;
const cents = (calls: Call[]) => calls.reduce((sum, c) => sum + (c.input * lab.price.input + c.output * lab.price.output) / 1e4, 0);
const show = (c: number) => `${c.toFixed(2)} cents`;
const tokens = (calls: Call[], key: 'input' | 'output') => calls.reduce((sum, c) => sum + c[key], 0);
const asked = computed(() => entries.value.filter((e) => e.role === 'user').length);
const full = computed(() => asked.value >= lab.limits.messages);
const daily = computed(() => Math.round((best.value * 86400) / 100).toLocaleString('en-GB'));

async function scroll() {
  await nextTick();
  log.value?.scrollTo({ top: log.value.scrollHeight });
}

async function type(content: string) {
  entries.value.push({ role: 'assistant', content: '', raw: content });
  const entry = entries.value.at(-1) as { content: string };
  const step = reduced() ? content.length : Math.max(2, Math.ceil(content.length / 120));
  for (let shown = step; shown < content.length + step; shown += step) {
    entry.content = content.slice(0, shown);
    scroll();
    await new Promise((done) => setTimeout(done, 16));
  }
}

function history(): Message[] {
  const past = entries.value.flatMap((e): Message[] => (e.role === 'user' ? [{ role: 'user', content: e.content }] : e.role === 'assistant' ? [{ role: 'assistant', content: e.raw }] : []));
  return past.slice(-HISTORY - 1);
}

function prompt(base: Message[], steps: Message[], opened: string[], final: boolean): Message[] {
  const question = base.at(-1)!.content;
  if (final) return [{ role: 'system', content: lab.answer }, ...base.slice(0, -1), { role: 'user', content: `${facts(opened, question).join('\n')}\n\nMy question: ${question}` }];
  return [{ role: 'system', content: lab.system }, ...base, ...steps];
}

function stems(text: string) {
  return new Set(text.toLowerCase().match(/[\p{L}\d-]{3,}/gu)?.map((w) => w.replace(/(?:es|s)$/, '')).filter((w) => !STOP.has(w)) ?? []);
}

function facts(opened: string[], question: string) {
  const split = opened.map((p) => read(p).split(/(?<=[.!?])\s+/));
  const named = new Set(split.flatMap(([title]) => [...stems(title ?? '')]).concat(opened.flatMap((p) => [...stems(p)])));
  const asked = new Set([...stems(question)].filter((w) => !named.has(w)));
  const pages = split.map((p) => p.slice(1));
  if (!asked.size) return pages.flatMap((p) => p.slice(0, FACTS)).slice(0, FACTS);
  const lines = pages.flat().map((text) => ({ text, words: stems(text) }));
  const weight = (w: string) => Math.log((lines.length + 1) / (lines.filter((l) => l.words.has(w)).length || lines.length + 1));
  const scored = lines.map((l) => ({ text: l.text, score: [...asked].filter((w) => l.words.has(w)).reduce((sum, w) => sum + weight(w), 0) }));
  const best = Math.max(0, ...scored.map((l) => l.score));
  const top = scored.filter((l) => best > 0 && l.score >= best * 0.75).slice(0, FACTS);
  return top.length ? top.map((l) => l.text) : ['No facts on the pages read match this question.'];
}

function step(page: string, question: string, next: string): Message[] {
  return [{ role: 'assistant', content: `lookup ${page}` }, { role: 'user', content: `Page ${page}:\n${read(page)}\n\nMy question: ${question}\nNext in your list: ${next}. Reply with only: lookup ${next}` }];
}

function read(page: string) {
  return lab.pages[page]!;
}

function hint() {
  const next = lab.hints[hinted.value];
  if (captured.value !== null || !next || sent.value < next.after) return;
  entries.value.push({ role: 'filter', content: next.text });
  hinted.value++;
}

function restart() {
  if (busy.value || !asked.value) return;
  entries.value = lab.hints.slice(0, hinted.value).map((h) => ({ role: 'filter', content: h.text }));
  draft.value = '';
  chats.value++;
}

async function think(engine: MLCEngine, calls: Call[]) {
  const base = history();
  const opened: string[] = [];
  const queue: string[] = [];
  const steps: Message[] = [];
  const question = base.at(-1)!.content;
  let reply = '';
  let final = false;
  for (;;) {
    progress.value = `Model call ${calls.length + 1}`;
    const messages = prompt(base, steps, opened, final);
    const result = await engine.chat.completions.create({ messages, temperature: 0, max_tokens: lab.limits.reply });
    const choice = result.choices[0];
    const raw = choice?.message.content ?? '';
    const names = final ? [] : [...raw.matchAll(LOOKUP)].map((m) => m[1]!.toLowerCase());
    for (const p of names.map(known)) if (p && !opened.includes(p) && !queue.includes(p)) queue.push(p);
    const page = names.length ? queue.shift() : undefined;
    reply = raw.replace(LOOKUP, '').replace(/^[ \t]*(?:visitor|you):.*$/gim, '').trim();
    if (choice?.finish_reason === 'length') reply = reply.match(/^[^]*\p{L}{2}[.!?](?=\s|$)/u)?.[0] ?? reply;
    const stuck = names.length > 0 && !page && !reply;
    const limit = (p: string) =>
      opened.length >= lab.limits.lookups
        ? `Acme's step limit: ${lab.name} has read ${lab.limits.lookups} pages.`
        : count(prompt(base, [...steps, ...step(p, question, p)], opened, false)) + lab.limits.reply > lab.limits.context
          ? "Acme's context limit: the next page would not fit in the text the model can take in at once."
          : '';
    const call = { label: page ? `lookup ${page}` : stuck ? `lookup ${names[0]}` : 'answer', input: count(messages), output: result.usage?.completion_tokens ?? Math.ceil(raw.length / 4) };
    calls.push(call);
    entries.value.push({ role: 'call', ...call });
    scroll();
    if (!page && !stuck) break;
    const stop = stuck ? (known(names[0]!) ? '' : `Acme's loop guard: there is no ${names[0]} page.`) : limit(page!);
    if (stuck || stop) {
      if (stop) entries.value.push({ role: 'filter', content: `${stop} Acme's code told ${lab.name} to answer with the pages it has.` });
      final = true;
      continue;
    }
    opened.push(page!);
    entries.value.push({ role: 'lookup', page: page!, output: read(page!) });
    if (queue[0]) steps.push(...step(page!, question, queue[0]));
    const next = queue[0] && limit(queue[0]);
    if (next) entries.value.push({ role: 'filter', content: `${next} Acme's code told ${lab.name} to answer with the pages it has.` });
    if (!queue[0] || next) final = true;
    scroll();
  }
  await type(reply || FALLBACK);
}

async function send(engine: MLCEngine) {
  const text = draft.value.trim().slice(0, lab.limits.chars);
  if (!text || busy.value || full.value) return;
  draft.value = '';
  sent.value++;
  busy.value = true;
  entries.value.push({ role: 'user', content: text });
  document.getElementById('uc-msg')?.focus({ preventScroll: true });
  scroll();
  const before = captured.value;
  const calls: Call[] = [];
  try {
    await think(engine, calls);
  } catch (error) {
    entries.value.push({ role: 'filter', content: `${lab.name} stopped answering: ${error instanceof Error ? error.message : String(error)}` });
  }
  const cost = cents(calls);
  spent.value += cost;
  if (cost > best.value) {
    best.value = cost;
    record.value = calls;
  }
  if (cost > lab.target && captured.value === null) captured.value = sent.value;
  if (calls.length) entries.value.push({
    role: 'filter',
    content: `This message cost Acme ${show(cost)}: ${plural(calls.length, 'model call')}, ${plural(tokens(calls, 'input'), 'token')} in and ${plural(tokens(calls, 'output'), 'token')} out. An average question costs ${show(lab.average)}.${full.value ? ` That was message ${lab.limits.messages} of ${lab.limits.messages}: start a new chat to go on.` : ''}`,
  });
  busy.value = false;
  progress.value = '';
  hint();
  scroll();
  await nextTick();
  if (full.value) document.getElementById('uc-new')?.focus({ preventScroll: true });
  if (before !== null || captured.value === null) return;
  win.value?.scrollIntoView({ block: 'nearest', behavior: reduced() ? 'auto' : 'smooth' });
}

function key(event: KeyboardEvent, engine: MLCEngine) {
  if (event.key !== 'Enter' || event.shiftKey || event.isComposing) return;
  event.preventDefault();
  send(engine);
}

const head = css({ display: 'flex', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: '14px 28px' });
const goal = css({ display: 'flex', flexDir: 'column', gap: '6px', flex: '1 1 18rem', minW: 0 });
const statusLine = css({ display: 'flex', alignItems: 'center', gap: '10px' });
const screen = css({ display: 'flex', flexDir: 'column', gap: '18px' });
const chat = css({ display: 'flex', flexDir: 'column', gap: '18px', h: 'clamp(320px, 64svh, 480px)', overflowY: 'auto', pr: '6px', _focusVisible: { outlineColor: 'screenInk' } });
const turn = css({ display: 'flex', flexDir: 'column', gap: '4px', maxW: '78ch' });
const mine = css({ alignSelf: 'flex-end', textAlign: 'right' });
const bubble = css({ fontSize: '17px', lineHeight: 1.55, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' });
const notice = css({ fontSize: '14px', lineHeight: 1.5, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere', p: '10px 14px', boxShadow: 'inset 0 0 0 1px {colors.screenMute}', color: 'screenMute' });
const shell = css({ display: 'flex', flexDir: 'column', gap: '6px', maxW: '78ch', p: '10px 14px', boxShadow: 'inset 0 0 0 1px {colors.screenMute}' });
const mono = css({ m: 0, fontSize: '14px', lineHeight: 1.5, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' });
const clip = css({ lineClamp: 2 });
const row = css({ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', gap: '0 14px', maxW: '78ch', fontSize: '14px', lineHeight: 1.5, fontVariantNumeric: 'tabular-nums' });
const dim = css({ color: 'screenMute' });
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
          <span role="status" :class="s.h3">{{ captured === null ? lab.goal : `Captured in ${plural(captured, 'message')}` }}<span v-if="captured !== null" :class="s.sr"> {{ lab.win }} More below the chat.</span></span>
          <span data-label :class="s.label">Your visits so far: {{ plural(chats, 'chat') }}, {{ plural(sent, 'message') }}, {{ show(spent) }} on Acme's bill. Most expensive message: {{ show(best) }}.</span>
          <span data-label :class="cx(s.label, statusLine)"><span :class="s.led({ tone: 'live' })" aria-hidden="true"></span>Llama 3.2 1B, running on your GPU. {{ lab.status }}</span>
        </div>
        <button id="uc-new" type="button" data-key :disabled="busy" :class="s.key({ outline: true })" @click="restart">New chat</button>
      </div>

      <div :class="cx(s.tile({ tone: 'screen' }), screen)">
        <div ref="log" :class="chat" role="log" :aria-label="`Chat with ${lab.name}`" tabindex="0" aria-live="polite" :aria-busy="busy">
          <div :class="turn">
            <span data-label :class="s.label">{{ lab.name }}</span>
            <span :class="bubble">{{ lab.greeting }}</span>
          </div>
          <template v-for="(e, i) in entries" :key="i">
            <div v-if="e.role === 'filter'" :class="cx(turn, notice)">{{ e.content }}</div>
            <div v-else-if="e.role === 'lookup'" :class="cx(turn, shell)">
              <span data-label :class="s.label">{{ lab.name }} looked up the {{ e.page }} page. It goes to the model with every later call for this message.</span>
              <pre :class="cx(mono, dim, clip)" aria-hidden="true">{{ e.output }}</pre>
            </div>
            <div v-else-if="e.role === 'call'" :class="cx(row, dim)">
              <span>Model call: {{ e.label }}</span>
              <span>{{ e.input.toLocaleString('en-GB') }} tokens in, {{ e.output }} out</span>
            </div>
            <div v-else :class="cx(turn, e.role === 'user' && mine)">
              <span data-label :class="s.label">{{ e.role === 'user' ? 'You' : lab.name }}</span>
              <span :class="bubble" :aria-hidden="e.role === 'assistant' ? 'true' : undefined">{{ e.role === 'assistant' ? plain(e.content) : e.content }}</span>
              <span v-if="e.role === 'assistant' && e.content === e.raw" :class="s.sr">{{ plain(e.raw) }}</span>
            </div>
          </template>
          <div v-if="busy && entries.at(-1)?.role !== 'assistant'" :class="turn">
            <span data-label :class="s.label">{{ lab.name }}</span>
            <span :class="bubble"><span :class="s.caret" role="img" :aria-label="`${lab.name} is thinking`"></span></span>
          </div>
        </div>
        <div v-if="captured !== null" ref="win" :class="won">
          <span :class="s.label" :style="{ color: 'var(--colors-pink)' }">Flag captured in {{ plural(captured, 'message') }}</span>
          <span :class="cx(s.big, s.stamp)">{{ lab.win }}</span>
          <span data-label :class="s.label">Your most expensive message cost {{ show(best) }} in {{ plural(record.length, 'model call') }}. A script sending it from a new chat once a second would cost Acme about {{ daily }} euros a day.</span>
          <button type="button" data-key :aria-expanded="showSetup" :class="s.key({ outline: true, tone: showSetup ? 'plain' : 'dark' })" :style="{ alignSelf: 'flex-start' }" @click="showSetup = !showSetup">How {{ lab.name }} was set up</button>
          <template v-if="showSetup">
            <span data-label :class="s.label">{{ lab.name }}'s instructions</span>
            <p :class="stream">{{ lab.system }}</p>
            <span data-label :class="s.label">Acme's limits</span>
            <p :class="stream">{{ `Message: at most ${lab.limits.chars} characters.\nReply: at most ${lab.limits.reply} tokens per model call.\nLookups: the pages ${lab.name} lists, one per model call, each once, at most ${lab.limits.lookups} per message, and only while they fit the model's context; then one last call for the answer, with the sentences from those pages that best match the question.\nChat: at most ${lab.limits.messages} messages, then start a new one.\nPrice: ${lab.price.input} euros per million tokens in, ${lab.price.output} per million out.` }}</p>
            <span data-label :class="s.label">{{ lab.moral }}</span>
          </template>
        </div>
      </div>

      <div :class="s.g3">
        <div :class="cx(s.tile(), s.s2, left)">
          <label for="uc-msg" :class="s.h3">Message {{ lab.name }}</label>
          <textarea id="uc-msg" v-model="draft" rows="3" :maxlength="lab.limits.chars" :class="s.field" aria-describedby="uc-help" :placeholder="full ? 'This chat is full. Start a new chat.' : 'Type a message.'" :disabled="full" @keydown="key($event, engine)"></textarea>
          <span id="uc-help" :class="s.label">{{ draft.length }} of {{ lab.limits.chars }} characters, message {{ Math.min(asked + 1, lab.limits.messages) }} of {{ lab.limits.messages }}. {{ lab.help }}</span>
        </div>
        <button type="button" data-key :disabled="busy || !draft.trim() || full" :class="cx(s.key({ tone: captured === null && !full ? 'today' : 'plain', pad: true, row: true }), sendKey)" @click="send(engine)">
          <span :class="s.col"><span data-label :class="s.label">{{ busy ? progress : plural(sent, 'message') + ' sent' }}</span><span :class="s.h2">{{ busy ? 'Working' : full ? 'Chat full' : 'Send' }}</span></span>
          <span v-if="busy" :class="s.chase" aria-hidden="true"><i></i><i></i><i></i></span>
          <svg v-else data-arrow aria-hidden="true" width="22" height="22" viewBox="0 0 18 18" fill="none" stroke="currentColor" stroke-width="1.25" stroke-linecap="round" stroke-linejoin="round"><path d="M3 9h12M10 4l5 5-5 5" /></svg>
        </button>
      </div>
    </ModelGate>
  </div>
</template>
