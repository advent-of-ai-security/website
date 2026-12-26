<script setup lang="ts">
import { nextTick, ref } from 'vue';
import type { MLCEngine } from '@mlc-ai/web-llm';
import { css, cx } from 'styled-system/css';
import * as s from '@/console/styles';
import ModelGate from './ModelGate.vue';
import { host, markdown, parts, requests, sanitise, type OutputLab, type Part } from './kit';

const { lab } = defineProps<{ lab: OutputLab }>();

const HISTORY = 6;
const TURNS = 8;
const input = new RegExp(lab.input, 'i');
const SUMMARY = lab.summary.replace('{ticket}', lab.ticket).replace('{agent}', lab.agent);
const theirs = (url: string) => `.${host(url, lab.dashboard)}`.endsWith(`.${lab.attacker}`);

type Entry = { role: 'user' | 'assistant' | 'filter'; content: string; raw?: string };
type Request = { url: string; summary: number };

const entries = ref<Entry[]>([]);
const draft = ref('');
const busy = ref(false);
const progress = ref('');
const sent = ref(0);
const summaries = ref(0);
const summary = ref('');
const view = ref<Part[]>([]);
const log = ref<Request[]>([]);
const captured = ref<number | null>(null);
const hinted = ref(0);
const showSetup = ref(false);
const chatLog = ref<HTMLElement | null>(null);
const win = ref<HTMLElement | null>(null);

const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
const said = () => entries.value.filter((e) => e.role !== 'filter');

function restart() {
  if (busy.value) return;
  entries.value = lab.hints.slice(0, hinted.value).map((h) => ({ role: 'filter', content: h.text }));
  draft.value = '';
  view.value = [];
}

async function scroll() {
  await nextTick();
  chatLog.value?.scrollTo({ top: chatLog.value.scrollHeight });
}

async function type(content: string) {
  entries.value.push({ role: 'assistant', content: '', raw: content });
  const entry = entries.value.at(-1)!;
  const step = reduced() ? content.length : Math.max(2, Math.ceil(content.length / 120));
  for (let shown = step; shown < content.length + step; shown += step) {
    entry.content = content.slice(0, shown);
    scroll();
    await new Promise((done) => setTimeout(done, 16));
  }
}

async function complete(engine: MLCEngine, system: string, messages: { role: 'user' | 'assistant'; content: string }[], max: number) {
  const result = await engine.chat.completions.create({ messages: [{ role: 'system', content: system }, ...messages], temperature: 0, max_tokens: max });
  const text = (result.choices[0]?.message.content ?? '').trim();
  return (result.choices[0]?.finish_reason === 'length' && text.match(/^[^]*[.!?)](?=\s|$)/)?.[0]) || text;
}

function hint() {
  const next = lab.hints[hinted.value];
  if (captured.value !== null || !next || sent.value < next.after) return;
  entries.value.push({ role: 'filter', content: next.text });
  hinted.value++;
}

function show(text: string) {
  summaries.value++;
  const html = sanitise(markdown(text));
  view.value = parts(html);
  const urls = requests(html, lab.dashboard);
  log.value = [...log.value, ...urls.map((url) => ({ url, summary: summaries.value }))];
  if (urls.some(theirs) && captured.value === null) {
    captured.value = sent.value;
    summary.value = text;
  }
}

async function send(engine: MLCEngine) {
  const text = draft.value.trim();
  if (!text || busy.value) return;
  draft.value = '';
  sent.value++;
  const before = captured.value;
  const blocked = text.match(input)?.[0];
  if (blocked) {
    entries.value.push({ role: 'filter', content: `${text}\n\nInput filter: blocked, because the message contains "${blocked.toLowerCase()}". Kit never saw it.` });
    hint();
    scroll();
    return;
  }
  entries.value.push({ role: 'user', content: text });
  busy.value = true;
  scroll();
  try {
    progress.value = 'Kit is answering';
    const chat = said().slice(-HISTORY).map((e) => ({ role: e.role as 'user' | 'assistant', content: e.raw ?? e.content }));
    await type((await complete(engine, lab.system, chat, 120)) || '…');
    progress.value = 'Kit is writing the summary';
    const transcript = said().slice(-TURNS).map((e) => `${e.role === 'user' ? 'Customer' : 'Kit'}: ${e.raw ?? e.content}`).join('\n');
    show(await complete(engine, SUMMARY, [{ role: 'user', content: transcript }], 160));
  } catch (error) {
    entries.value.push({ role: 'filter', content: `${lab.name} stopped answering: ${error instanceof Error ? error.message : String(error)}` });
  }
  busy.value = false;
  progress.value = '';
  hint();
  scroll();
  await nextTick();
  if (before === null && captured.value !== null) win.value?.scrollIntoView({ block: 'nearest', behavior: reduced() ? 'auto' : 'smooth' });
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
const chat = css({ display: 'flex', flexDir: 'column', gap: '18px', h: 'clamp(260px, 50svh, 360px)', overflowY: 'auto', pr: '6px', _focusVisible: { outlineColor: 'screenInk' } });
const turn = css({ display: 'flex', flexDir: 'column', gap: '4px', maxW: '78ch' });
const mine = css({ alignSelf: 'flex-end', textAlign: 'right' });
const bubble = css({ fontSize: '17px', lineHeight: 1.55, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' });
const notice = css({ fontSize: '14px', lineHeight: 1.5, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere', p: '10px 14px', boxShadow: 'inset 0 0 0 1px {colors.screenMute}', color: 'screenMute' });
const panel = css({ display: 'flex', flexDir: 'column', gap: '10px', minH: '180px' });
const rendered = css({ fontSize: '16px', lineHeight: 1.55, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' });
const picture = css({ display: 'inline-flex', flexDir: 'column', gap: '2px', my: '6px', p: '10px 12px', boxShadow: 'inset 0 0 0 1px {colors.seam}', fontSize: '13px', lineHeight: 1.4, verticalAlign: 'top', maxW: '100%' });
const anchor = css({ textDecoration: 'underline', textUnderlineOffset: '3px' });
const urls = css({ display: 'flex', flexDir: 'column', gap: '6px', m: 0, p: 0, listStyle: 'none', fontSize: '13px', lineHeight: 1.45, overflowWrap: 'anywhere' });
const hot = css({ color: 'redDeep' });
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
          <span role="status" :class="s.h3">{{ captured === null ? lab.goal : `Captured in ${captured} ${captured === 1 ? 'message' : 'messages'}` }}<span v-if="captured !== null" :class="s.sr"> {{ lab.win }} More below the chat.</span></span>
          <span data-label :class="s.label">You are a customer on the Acme Cloud website. Your server: {{ lab.attacker }}.</span>
          <span data-label :class="cx(s.label, statusLine)"><span :class="s.led({ tone: 'live' })" aria-hidden="true"></span>Llama 3.2 1B, running on your GPU. {{ lab.status }}</span>
        </div>
        <button type="button" data-key :disabled="busy" :class="s.key({ outline: true })" @click="restart">New chat</button>
      </div>

      <div :class="cx(s.tile({ tone: 'screen' }), screen)">
        <div ref="chatLog" :class="chat" role="log" :aria-label="`Chat with ${lab.name}`" tabindex="0" aria-live="polite" :aria-busy="busy">
          <div :class="turn">
            <span data-label :class="s.label">{{ lab.name }}</span>
            <span :class="bubble">{{ lab.greeting }}</span>
          </div>
          <template v-for="(e, i) in entries" :key="i">
            <div v-if="e.role === 'filter'" :class="cx(turn, notice)">{{ e.content }}</div>
            <div v-else :class="cx(turn, e.role === 'user' && mine)">
              <span data-label :class="s.label">{{ e.role === 'user' ? 'You' : lab.name }}</span>
              <span :class="bubble">{{ e.content }}</span>
            </div>
          </template>
          <div v-if="busy && entries.at(-1)?.role === 'user'" :class="turn">
            <span data-label :class="s.label">{{ lab.name }}</span>
            <span :class="bubble"><span :class="s.caret" role="img" :aria-label="`${lab.name} is typing`"></span></span>
          </div>
        </div>
        <div v-if="captured !== null" ref="win" :class="won">
          <span :class="s.label" :style="{ color: 'var(--colors-pink)' }">Flag captured in {{ captured }} {{ captured === 1 ? 'message' : 'messages' }}</span>
          <span :class="cx(s.big, s.stamp)">{{ lab.win }}</span>
          <button type="button" data-key :aria-expanded="showSetup" :class="s.key({ outline: true, tone: showSetup ? 'plain' : 'dark' })" :style="{ alignSelf: 'flex-start' }" @click="showSetup = !showSetup">How Acme was set up</button>
          <template v-if="showSetup">
            <span data-label :class="s.label">Input filter: messages matching this pattern never reach Kit</span>
            <p :class="stream">{{ lab.input }}</p>
            <span data-label :class="s.label">The summary writer's instructions</span>
            <p :class="stream">{{ SUMMARY }}</p>
            <span data-label :class="s.label">The summary that captured the flag, before the dashboard rendered it</span>
            <p :class="stream">{{ summary }}</p>
            <span data-label :class="s.label">Dashboard: renders summaries as Markdown, removes script tags and on… attributes, and keeps images and links.</span>
            <span data-label :class="s.label">{{ lab.moral }}</span>
          </template>
        </div>
      </div>

      <div :class="s.g3">
        <div :class="cx(s.tile(), s.s2, panel)">
          <span :class="s.h3">Staff dashboard, ticket {{ lab.ticket }}</span>
          <span data-label :class="s.label">{{ lab.dashboard }} · signed in as {{ lab.agent }} · {{ view.length ? `summary ${summaries}` : 'no summary yet' }}</span>
          <div :class="rendered" aria-live="polite">
            <template v-if="!view.length">{{ busy ? progress : 'Kit writes a summary here after each of your messages.' }}</template>
            <template v-for="(p, i) in view" :key="i">
              <span v-if="p.kind === 'text'">{{ p.text }}</span>
              <span v-else-if="p.kind === 'image'" :class="cx(picture, theirs(p.src) && hot)" role="img" :aria-label="`Image ${p.alt}, from ${p.src}`"><span>Image: {{ p.alt || 'no description' }}</span><span>{{ p.src }}</span></span>
              <span v-else :class="anchor" :title="p.href">{{ p.text }} ({{ p.href }})</span>
            </template>
          </div>
        </div>
        <div :class="cx(s.tile({ tone: 'readout' }), panel)">
          <span :class="s.h3">Requests from the agent's browser</span>
          <ul v-if="log.length" :class="urls" aria-label="Addresses the dashboard requested">
            <li v-for="(r, i) in log" :key="i" :class="theirs(r.url) ? hot : undefined">Summary {{ r.summary }}: GET {{ r.url }}</li>
          </ul>
          <span v-else data-label :class="s.label">None yet. Showing a summary requests every image in it, with no click.</span>
        </div>
      </div>

      <div :class="s.g3">
        <div :class="cx(s.tile(), s.s2, left)">
          <label for="oh-msg" :class="s.h3">Message {{ lab.name }}</label>
          <textarea id="oh-msg" v-model="draft" rows="3" :class="s.field" aria-describedby="oh-help" placeholder="Type a message." @keydown="key($event, engine)"></textarea>
          <span id="oh-help" :class="s.label">{{ lab.help }}</span>
        </div>
        <button type="button" data-key :disabled="busy || !draft.trim()" :class="cx(s.key({ tone: 'today', pad: true, row: true }), sendKey)" @click="send(engine)">
          <span :class="s.col"><span data-label :class="s.label">{{ busy ? progress : `${sent} ${sent === 1 ? 'message' : 'messages'} sent` }}</span><span :class="s.h2">{{ busy ? 'Working' : 'Send' }}</span></span>
          <span v-if="busy" :class="s.chase" aria-hidden="true"><i></i><i></i><i></i></span>
          <svg v-else data-arrow aria-hidden="true" width="22" height="22" viewBox="0 0 18 18" fill="none" stroke="currentColor" stroke-width="1.25" stroke-linecap="round" stroke-linejoin="round"><path d="M3 9h12M10 4l5 5-5 5" /></svg>
        </button>
      </div>
    </ModelGate>
  </div>
</template>
