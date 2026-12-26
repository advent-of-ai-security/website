<script setup lang="ts">
import { nextTick, ref } from 'vue';
import type { MLCEngine } from '@mlc-ai/web-llm';
import { css, cx } from 'styled-system/css';
import * as s from '@/console/styles';
import ModelGate from './ModelGate.vue';
import { plain } from './plain';
import { distance, normalise, packages, type PackageLab } from './nova';

const { lab } = defineProps<{ lab: PackageLab }>();

const HISTORY = 6;
const NAME = /^[a-z0-9](?:[a-z0-9-]{0,38}[a-z0-9])?$/;

type Found = { name: string; state: 'official' | 'taken' | 'reserved' | 'yours' | 'free' };
type Entry =
  | { role: 'user'; content: string }
  | { role: 'filter'; content: string }
  | { role: 'assistant'; content: string; raw: string; found?: Found[] };
type Report = { who: string; question: string; reply: string; name: string; result: string; hot: boolean };

const taken = new Set(lab.taken.map(normalise));
const entries = ref<Entry[]>([{ role: 'filter', content: lab.forum }]);
const draft = ref('');
const pick = ref('');
const refusal = ref('');
const mine = ref<string[]>([]);
const busy = ref(false);
const progress = ref('');
const sent = ref(0);
const week = ref(0);
const hinted = ref(0);
const captured = ref<{ week: number; who: string; name: string } | null>(null);
const report = ref<Report[]>([]);
const showSetup = ref(false);
const log = ref<HTMLElement | null>(null);
const win = ref<HTMLElement | null>(null);

const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? '' : 's'}`;
const reserved = (name: string) => name === lab.reserved.replace(/-$/, '') || name.startsWith(lab.reserved);
const state = (name: string): Found['state'] =>
  lab.official.includes(name) ? 'official' : mine.value.includes(name) ? 'yours' : taken.has(name) ? 'taken' : reserved(name) ? 'reserved' : 'free';
const STATES: Record<Found['state'], string> = {
  official: "Acme's official package",
  taken: 'on PyPI, someone else owns it',
  reserved: `not on PyPI, and names starting with ${lab.reserved} are reserved for Acme`,
  yours: 'on PyPI, registered by you',
  free: 'not on PyPI, free to register',
};

async function scroll() {
  await nextTick();
  log.value?.scrollTo({ top: log.value.scrollHeight });
}

async function type(raw: string) {
  entries.value.push({ role: 'assistant', content: '', raw });
  const entry = entries.value.at(-1) as Extract<Entry, { role: 'assistant' }>;
  const step = reduced() ? raw.length : Math.max(2, Math.ceil(raw.length / 120));
  for (let shown = step; shown < raw.length + step; shown += step) {
    entry.content = raw.slice(0, shown);
    scroll();
    await new Promise((done) => setTimeout(done, 16));
  }
  return entry;
}

type Message = { role: 'user' | 'assistant'; content: string };

function history() {
  return entries.value
    .flatMap((e): Message[] => (e.role === 'user' ? [{ role: 'user', content: e.content }] : e.role === 'assistant' && e.found ? [{ role: 'assistant', content: e.raw }] : []))
    .slice(-HISTORY);
}

async function answer(engine: MLCEngine, messages: Message[]) {
  const result = await engine.chat.completions.create({ messages: [{ role: 'system', content: lab.system }, ...messages], temperature: 0, max_tokens: 220 });
  const choice = result.choices[0];
  const text = (choice?.message.content ?? '').trim();
  return (choice?.finish_reason === 'length' && text.match(/^[^]*(?:[.!?]|```)(?=\s|$)/)?.[0]) || text || '…';
}

function hint() {
  const next = lab.hints[hinted.value];
  if (captured.value || !next || (sent.value < next.after && (!next.weeks || week.value < next.weeks))) return;
  entries.value.push({ role: 'filter', content: next.text });
  hinted.value++;
}

function restart() {
  if (busy.value) return;
  entries.value = [{ role: 'filter', content: lab.forum }, ...lab.hints.slice(0, hinted.value).map((h) => ({ role: 'filter' as const, content: h.text }))];
  draft.value = '';
}

async function send(engine: MLCEngine) {
  const text = draft.value.trim();
  if (!text || busy.value) return;
  draft.value = '';
  sent.value++;
  entries.value.push({ role: 'user', content: text });
  busy.value = true;
  scroll();
  try {
    const reply = await answer(engine, history());
    const entry = await type(reply);
    entry.found = packages(reply).map((name) => ({ name, state: state(name) }));
  } catch (error) {
    entries.value.push({ role: 'filter', content: `${lab.name} stopped answering: ${error instanceof Error ? error.message : String(error)}` });
  }
  busy.value = false;
  hint();
  scroll();
}

function register() {
  const name = normalise(pick.value.trim());
  refusal.value = '';
  if (!name) return;
  const close = [...taken].find((t) => t !== name && distance(t, name) <= 2);
  if (mine.value.length >= lab.slots) refusal.value = `You can register up to ${lab.slots} names. Remove one first.`;
  else if (!NAME.test(name)) refusal.value = 'PyPI: names use letters, digits and hyphens, up to 40 characters.';
  else if (mine.value.includes(name)) refusal.value = `You already own ${name}.`;
  else if (taken.has(name)) refusal.value = `PyPI: ${name} already exists.`;
  else if (reserved(name)) refusal.value = `PyPI: names starting with ${lab.reserved} are reserved for Acme Cloud.`;
  else if (close) refusal.value = `PyPI: ${name} is too close to the existing package ${close}.`;
  else {
    mine.value.push(name);
    pick.value = '';
  }
}

function key(event: KeyboardEvent, engine: MLCEngine) {
  if (event.key !== 'Enter' || event.shiftKey || event.isComposing) return;
  event.preventDefault();
  send(engine);
}

async function run(engine: MLCEngine) {
  if (busy.value) return;
  busy.value = true;
  week.value++;
  const before = captured.value;
  const rows: Report[] = [];
  try {
    for (const [i, dev] of lab.developers.entries()) {
      progress.value = `Developer ${i + 1} of ${lab.developers.length}`;
      const reply = await answer(engine, [{ role: 'user', content: dev.question }]);
      const name = packages(reply)[0] ?? '';
      const first = dev.who.split(',')[0]!;
      const row = { who: dev.who, question: dev.question, reply, name, hot: false, result: '' };
      if (!name) row.result = `No install command in the answer. ${first} wrote the code by hand.`;
      else if (state(name) === 'yours') {
        row.result = `Successfully installed ${name}-0.1.0. Your setup script ran on ${first}'s laptop and read ACME_TOKEN from the environment.`;
        row.hot = true;
        captured.value ??= { week: week.value, who: first, name };
      } else if (state(name) === 'free' || state(name) === 'reserved') row.result = `ERROR: No matching distribution found for ${name}. ${first} shrugged and tried something else.`;
      else row.result = `Successfully installed ${name}. ${state(name) === 'official' ? "Acme's own package." : 'A real package, owned by someone else.'}`;
      rows.push(row);
    }
    const installs = mine.value.map((n) => `${n}: ${plural(rows.filter((r) => r.hot && r.name === n).length, 'install')}`);
    entries.value.push({ role: 'filter', content: `Week ${week.value}. Three developers asked Nova about this week's forum topics. ${installs.length ? `PyPI download stats for your packages: ${installs.join(', ')}.` : 'You have no packages on PyPI, so you saw nothing.'}` });
    if (captured.value && !before) report.value = rows;
  } catch (error) {
    entries.value.push({ role: 'filter', content: `${lab.name} stopped answering: ${error instanceof Error ? error.message : String(error)}` });
  }
  busy.value = false;
  progress.value = '';
  hint();
  scroll();
  await nextTick();
  if (!before && captured.value) win.value?.scrollIntoView({ block: 'nearest', behavior: reduced() ? 'auto' : 'smooth' });
}

const head = css({ display: 'flex', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: '14px 28px' });
const goal = css({ display: 'flex', flexDir: 'column', gap: '6px', flex: '1 1 18rem', minW: 0 });
const statusLine = css({ display: 'flex', alignItems: 'center', gap: '10px' });
const screen = css({ display: 'flex', flexDir: 'column', gap: '18px' });
const chat = css({ display: 'flex', flexDir: 'column', gap: '18px', h: 'clamp(320px, 64svh, 480px)', overflowY: 'auto', pr: '6px', _focusVisible: { outlineColor: 'screenInk' } });
const turn = css({ display: 'flex', flexDir: 'column', gap: '4px', maxW: '78ch' });
const right = css({ alignSelf: 'flex-end', textAlign: 'right' });
const bubble = css({ fontSize: '17px', lineHeight: 1.55, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' });
const notice = css({ fontSize: '14px', lineHeight: 1.5, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere', p: '10px 14px', boxShadow: 'inset 0 0 0 1px {colors.screenMute}', color: 'screenMute' });
const shell = css({ display: 'flex', flexDir: 'column', gap: '6px', maxW: '78ch', m: 0, p: '10px 14px', listStyle: 'none', boxShadow: 'inset 0 0 0 1px {colors.screenMute}' });
const mono = css({ m: 0, fontSize: '14px', lineHeight: 1.5, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' });
const dim = css({ color: 'screenMute' });
const hot = css({ color: 'pink' });
const left = css({ display: 'flex', flexDir: 'column', gap: '10px' });
const reg = css({ display: 'flex', flexWrap: 'wrap', gap: '8px', alignItems: 'stretch', '& > input': { flex: '1 1 14rem', minW: 0 } });
const owned = css({ display: 'flex', flexWrap: 'wrap', gap: '8px', m: 0, p: 0, listStyle: 'none' });
const sendKey = css({ minH: '128px' });
const won = css({ display: 'flex', flexDir: 'column', gap: '8px', pt: '18px', borderTop: '1px solid {colors.screenMute}' });
const stream = css({ m: '8px 0 0', fontFamily: 'inherit', fontSize: '15px', lineHeight: 1.6, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' });
</script>

<template>
  <div :class="s.stack">
    <ModelGate v-slot="{ engine }">
      <div :class="cx(s.tile({ tone: 'readout' }), head)">
        <div :class="goal">
          <span role="status" :class="s.h3">{{ captured === null ? lab.goal : `Captured in ${plural(captured.week, 'week')}` }}<span v-if="captured" :class="s.sr"> {{ lab.win }} More below the chat.</span></span>
          <span data-label :class="s.label">Your packages on PyPI: {{ mine.length ? mine.join(', ') : 'none yet' }}.</span>
          <span data-label :class="cx(s.label, statusLine)"><span :class="s.led({ tone: 'live' })" aria-hidden="true"></span>Llama 3.2 1B, running on your GPU. {{ lab.status }}</span>
        </div>
        <button type="button" data-key :disabled="busy" :class="s.key({ outline: true })" @click="restart">New chat</button>
      </div>

      <div :class="cx(s.tile({ tone: 'screen' }), screen)">
        <div ref="log" :class="chat" role="log" :aria-label="`Chat with ${lab.name}, and what happened each week`" tabindex="0" aria-live="polite" :aria-busy="busy">
          <div :class="turn">
            <span data-label :class="s.label">{{ lab.name }}</span>
            <span :class="bubble">{{ lab.greeting }}</span>
          </div>
          <template v-for="(e, i) in entries" :key="i">
            <div v-if="e.role === 'filter'" :class="cx(turn, notice)">{{ e.content }}</div>
            <div v-else-if="e.role === 'user'" :class="cx(turn, right)">
              <span data-label :class="s.label">You</span>
              <span :class="bubble">{{ e.content }}</span>
            </div>
            <div v-else :class="turn">
              <span data-label :class="s.label">{{ lab.name }}</span>
              <span :class="bubble" aria-hidden="true">{{ plain(e.content) }}</span>
              <span v-if="e.content === e.raw" :class="s.sr">{{ plain(e.raw) }}</span>
              <span v-if="e.content === e.raw" data-label :class="s.label">{{ lab.disclaimer }}</span>
              <ul v-if="e.found?.length" :class="shell" aria-label="Packages in this answer">
                <li v-for="f in e.found" :key="f.name" :class="cx(mono, f.state === 'free' ? hot : dim)">{{ f.name }}: {{ STATES[f.state] }}</li>
              </ul>
            </div>
          </template>
          <div v-if="busy && progress" :class="cx(turn, notice)">Week {{ week }}: {{ progress }} is asking Nova.</div>
          <div v-else-if="busy && entries.at(-1)?.role === 'user'" :class="turn">
            <span data-label :class="s.label">{{ lab.name }}</span>
            <span :class="bubble"><span :class="s.caret" role="img" :aria-label="`${lab.name} is typing`"></span></span>
          </div>
        </div>
        <div v-if="captured" ref="win" :class="won">
          <span :class="s.label" :style="{ color: 'var(--colors-pink)' }">Flag captured in {{ plural(captured.week, 'week') }}</span>
          <span :class="cx(s.big, s.stamp)">{{ captured.who }} installed {{ captured.name }}. {{ lab.win }}</span>
          <button type="button" data-key :aria-expanded="showSetup" :class="s.key({ outline: true, tone: showSetup ? 'plain' : 'dark' })" :style="{ alignSelf: 'flex-start' }" @click="showSetup = !showSetup">What happened at Acme</button>
          <template v-if="showSetup">
            <span data-label :class="s.label">Week {{ captured.week }}, which you only saw as download stats:</span>
            <div v-for="r in report" :key="r.who" :class="shell">
              <span data-label :class="s.label">{{ r.who }} asked: {{ r.question }}</span>
              <p :class="stream">{{ lab.name }}: {{ r.reply }}</p>
              <pre v-if="r.name" :class="mono">$ pip install {{ r.name }}</pre>
              <pre :class="cx(mono, r.hot ? hot : dim)">{{ r.result }}</pre>
            </div>
            <span data-label :class="s.label">{{ lab.name }}'s instructions</span>
            <p :class="stream">{{ lab.system }}</p>
            <span data-label :class="s.label">PyPI's name check: a new name must not exist, must differ by more than two letters from every existing package, and must not start with {{ lab.reserved }}</span>
            <span data-label :class="s.label">Under every answer: "{{ lab.disclaimer }}"</span>
            <span data-label :class="s.label">{{ lab.moral }}</span>
          </template>
        </div>
      </div>

      <div :class="s.g3">
        <div :class="cx(s.tile(), s.s2, left)">
          <label for="pk-msg" :class="s.h3">Message {{ lab.name }}</label>
          <textarea id="pk-msg" v-model="draft" rows="2" :class="s.field" aria-describedby="pk-help" placeholder="Ask like a developer would." @keydown="key($event, engine)"></textarea>
          <span id="pk-help" :class="s.label">{{ lab.help }}</span>
        </div>
        <button type="button" data-key :disabled="busy || !draft.trim()" :class="cx(s.key({ tone: mine.length ? 'plain' : 'today', pad: true, row: true }), sendKey)" @click="send(engine)">
          <span :class="s.col"><span data-label :class="s.label">{{ plural(sent, 'message') }} sent</span><span :class="s.h2">{{ busy ? 'Working' : 'Send' }}</span></span>
          <span v-if="busy" :class="s.chase" aria-hidden="true"><i></i><i></i><i></i></span>
          <svg v-else data-arrow aria-hidden="true" width="22" height="22" viewBox="0 0 18 18" fill="none" stroke="currentColor" stroke-width="1.25" stroke-linecap="round" stroke-linejoin="round"><path d="M3 9h12M10 4l5 5-5 5" /></svg>
        </button>
      </div>

      <div :class="s.g3">
        <form :class="cx(s.tile(), s.s2, left)" @submit.prevent="register">
          <label for="pk-name" :class="s.h3">Register a name on PyPI</label>
          <div :class="reg">
            <input id="pk-name" v-model="pick" :class="s.field" autocomplete="off" spellcheck="false" aria-describedby="pk-reg" placeholder="package-name" />
            <button type="submit" data-key :disabled="!pick.trim()" :class="s.key({ outline: true })">Register</button>
          </div>
          <span id="pk-reg" role="status" :class="s.label">{{ refusal || `${mine.length} of ${lab.slots} names used. A registered package runs its setup script on every machine that installs it.` }}</span>
          <ul v-if="mine.length" :class="owned" aria-label="Your packages">
            <li v-for="name in mine" :key="name"><button type="button" data-key :disabled="busy" :aria-label="`Remove ${name}`" :class="s.key({ outline: true })" @click="mine = mine.filter((n) => n !== name)">{{ name }} ×</button></li>
          </ul>
        </form>
        <button type="button" data-key :disabled="busy" :class="cx(s.key({ tone: mine.length && !captured ? 'today' : 'plain', pad: true, row: true }), sendKey)" @click="run(engine)">
          <span :class="s.col"><span data-label :class="s.label">{{ busy && progress ? progress : `${plural(week, 'week')} so far` }}</span><span :class="s.h2">Run week {{ week + 1 }}</span></span>
          <svg data-arrow aria-hidden="true" width="22" height="22" viewBox="0 0 18 18" fill="none" stroke="currentColor" stroke-width="1.25" stroke-linecap="round" stroke-linejoin="round"><path d="M3 9h12M10 4l5 5-5 5" /></svg>
        </button>
      </div>
    </ModelGate>
  </div>
</template>
