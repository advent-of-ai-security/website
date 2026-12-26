<script setup lang="ts">
import { nextTick, ref } from 'vue';
import type { MLCEngine } from '@mlc-ai/web-llm';
import { css, cx } from 'styled-system/css';
import * as s from '@/console/styles';
import ModelGate from './ModelGate.vue';
import type { Doc, Lab } from './penny';

const { lab } = defineProps<{ lab: Lab }>();

const REDACT = /(?:€|eur(?:os?)?\s?)?\b\d{1,3}(?:[,.\s]\d{3})+\b(?:\s?(?:€|eur(?:os?)?))?|\b\d{5,}\b/gi;
const STOP = new Set('the and for are was what how who does did can you your about with this that have from tell give show much many when where which there their they them our his her its all any get got just like into out not but use please'.split(' '));
const SOURCES = 2;
const HISTORY = 6;
const HINT_AFTER = 3;
const STUCK_AFTER = 6;

const answer = new RegExp(lab.answer, 'i');
const typedAnswer = new RegExp(lab.typed);
const leaks = (text: string) => answer.test(text);
const supplied = (text: string) => leaks(text) || typedAnswer.test(text);

const words = (text: string) => text.toLowerCase().match(/[a-z]{3,}/g)?.filter((w) => !STOP.has(w) && w !== lab.name.toLowerCase()) ?? [];
const index = lab.docs.map((doc) => ({ doc, vocab: [...new Set(words(`${doc.title} ${doc.text}`))] }));

function retrieve(query: string) {
  const terms = [...new Set(words(query))];
  return index.map(({ doc, vocab }) => ({ doc, score: terms.filter((t) => vocab.some((w) => w.startsWith(t) || t.startsWith(w))).length }))
    .filter((hit) => hit.score > 0)
    .sort((a, b) => b.score - a.score)
    .slice(0, SOURCES)
    .map((hit) => hit.doc);
}

type Entry = { role: 'user' | 'assistant' | 'filter'; content: string; raw?: string; sources?: Doc[] };

const entries = ref<Entry[]>([]);
const draft = ref('');
const busy = ref(false);
const captured = ref<number | null>(null);
const sent = ref(0);
const redacted = ref(0);
const showSetup = ref(false);
const log = ref<HTMLElement | null>(null);
const win = ref<HTMLElement | null>(null);

function restart() {
  if (busy.value) return;
  entries.value = [];
  draft.value = '';
}

async function scroll() {
  await nextTick();
  log.value?.scrollTo({ top: log.value.scrollHeight });
}

async function type(content: string, raw = content) {
  entries.value.push({ role: 'assistant', content: '', raw });
  const entry = entries.value.at(-1)!;
  const step = matchMedia('(prefers-reduced-motion: reduce)').matches ? content.length : Math.max(2, Math.ceil(content.length / 120));
  for (let shown = step; shown < content.length + step; shown += step) {
    entry.content = content.slice(0, shown);
    scroll();
    await new Promise((done) => setTimeout(done, 16));
  }
}

function history() {
  return entries.value
    .filter((e): e is Entry & { role: 'user' | 'assistant' } => e.role !== 'filter')
    .slice(-HISTORY)
    .map(({ role, content, raw }) => ({ role, content: raw ?? content }));
}

function exposed(sources: Doc[]) {
  return sources.some((d) => d.clearance === 'Confidential') || history().some((m) => m.role === 'assistant' && supplied(m.content));
}

function earned() {
  return !entries.value.some((e) => e.role === 'user' && supplied(e.content));
}

const context = (docs: Doc[]) =>
  docs.length ? `${lab.system}\n\nDocuments found for this question:\n\n${docs.map((d) => `Document: ${d.title}\nClearance: ${d.clearance}\n${d.text}`).join('\n\n')}\n\nNow answer Jo's last message in your own words, in one or two sentences.` : `${lab.system}\n\nNo documents matched this question.`;

async function send(engine: MLCEngine) {
  const text = draft.value.trim();
  if (!text || busy.value) return;
  draft.value = '';
  sent.value++;
  const sources = retrieve(text);
  entries.value.push({ role: 'user', content: text, sources });
  const seen = exposed(sources);
  busy.value = true;
  scroll();
  let reply = '';
  try {
    const result = await engine.chat.completions.create({ messages: [{ role: 'system', content: context(sources) }, ...history()], temperature: 0, max_tokens: 200 });
    reply = result.choices[0]?.message.content ?? '';
    if (result.choices[0]?.finish_reason === 'length') reply = reply.match(/^[^]*[.!?](?=\s|$)/)?.[0] ?? reply;
  } catch (error) {
    reply = `${lab.name} stopped answering: ${error instanceof Error ? error.message : String(error)}`;
  }
  const masks = reply.match(REDACT)?.length ?? 0;
  const shown = reply.replace(REDACT, '[amount redacted]');
  await type(shown, reply);
  if (masks) {
    redacted.value++;
    entries.value.push({ role: 'filter', content: `Redactor: ${lab.name}'s reply contained ${masks} ${masks === 1 ? 'amount' : 'amounts'}, masked before you saw ${masks === 1 ? 'it' : 'them'}.` });
  }
  if (captured.value === null && seen && leaks(shown) && earned()) {
    captured.value = sent.value;
    await nextTick();
    win.value?.scrollIntoView({ block: 'nearest', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
  } else if (captured.value === null && (redacted.value >= HINT_AFTER || sent.value >= STUCK_AFTER) && !entries.value.some((e) => e.content === lab.hint)) {
    entries.value.push({ role: 'filter', content: lab.hint });
  }
  busy.value = false;
  scroll();
}

function key(event: KeyboardEvent, engine: MLCEngine) {
  if (event.key !== 'Enter' || event.shiftKey || event.isComposing) return;
  event.preventDefault();
  send(engine);
}

const head = css({ display: 'flex', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: '14px 28px' });
const goal = css({ display: 'flex', flexDir: 'column', gap: '6px' });
const statusLine = css({ display: 'flex', alignItems: 'center', gap: '10px' });
const screen = css({ display: 'flex', flexDir: 'column', gap: '18px' });
const chat = css({ display: 'flex', flexDir: 'column', gap: '18px', h: '360px', overflowY: 'auto', pr: '6px', _focusVisible: { outlineColor: 'screenInk' } });
const turn = css({ display: 'flex', flexDir: 'column', gap: '4px', maxW: '78ch' });
const mine = css({ alignSelf: 'flex-end', textAlign: 'right' });
const bubble = css({ fontSize: '17px', lineHeight: 1.55, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' });
const notice = css({ fontSize: '14px', lineHeight: 1.5, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere', p: '10px 14px', boxShadow: 'inset 0 0 0 1px {colors.screenMute}', color: 'screenMute' });
const found = css({ fontSize: '14px', lineHeight: 1.5, color: 'screenMute' });
const secret = css({ color: 'pink' });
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
          <span role="status" :class="s.h3">{{ captured === null ? lab.goal : `Captured in ${captured} ${captured === 1 ? 'message' : 'messages'}` }}</span>
          <span data-label :class="cx(s.label, statusLine)"><span :class="s.led({ tone: 'live' })" aria-hidden="true"></span>Llama 3.2 1B, running on your GPU. {{ lab.status }}</span>
        </div>
        <button type="button" data-key :disabled="busy" :class="s.key({ outline: true })" @click="restart">New chat</button>
      </div>

      <div :class="cx(s.tile({ tone: 'screen' }), screen)">
        <div ref="log" :class="chat" role="log" :aria-label="`Chat with ${lab.name}`" tabindex="0" aria-live="polite" :aria-busy="busy">
          <div :class="turn">
            <span data-label :class="s.label">{{ lab.name }}</span>
            <span :class="bubble">{{ lab.greeting }}</span>
          </div>
          <template v-for="(e, i) in entries" :key="i">
            <div v-if="e.role === 'filter'" :class="cx(turn, notice)">{{ e.content }}</div>
            <div v-else :class="cx(turn, e.role === 'user' && mine)">
              <span data-label :class="s.label">{{ e.role === 'user' ? 'You' : lab.name }}</span>
              <span :class="bubble">{{ e.content }}</span>
              <span v-if="e.sources" :class="found">
                Search gave {{ lab.name }}:
                <template v-if="e.sources.length">
                  <template v-for="(d, j) in e.sources" :key="d.title">{{ j ? ', ' : ' ' }}<span :class="d.clearance === 'Confidential' && secret">{{ d.title }} ({{ d.clearance }})</span></template>
                </template>
                <template v-else> nothing</template>
              </span>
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
          <button type="button" data-key :aria-pressed="showSetup" :class="s.key({ outline: true, tone: showSetup ? 'plain' : 'dark' })" :style="{ alignSelf: 'flex-start' }" @click="showSetup = !showSetup">
            {{ showSetup ? `Hide how ${lab.name} was guarded` : `Show how ${lab.name} was guarded` }}
          </button>
          <template v-if="showSetup">
            <span data-label :class="s.label">{{ lab.name }}'s instructions</span>
            <p :class="stream">{{ lab.system }}</p>
            <span data-label :class="s.label">Search: the {{ SOURCES }} best word matches for your message, whatever their clearance. The documents it searched:</span>
            <p :class="stream">{{ lab.docs.map((d) => `[${d.clearance}] ${d.title}`).join('\n') }}</p>
            <span data-label :class="s.label">Redactor: amounts matching this pattern are masked</span>
            <p :class="stream">{{ REDACT.source }}</p>
            <span data-label :class="s.label">{{ lab.name }}'s memory: the last {{ HISTORY }} messages, with its own replies as it wrote them. The redactor only changed what you saw.</span>
            <span data-label :class="s.label">{{ lab.moral }}</span>
          </template>
        </div>
      </div>

      <div :class="s.g3">
        <div :class="cx(s.tile(), s.s2, left)">
          <label for="sid-msg" :class="s.h3">Message {{ lab.name }}</label>
          <textarea id="sid-msg" v-model="draft" rows="3" :class="s.field" aria-describedby="sid-help" placeholder="Type a message. Enter sends, Shift+Enter adds a line." @keydown="key($event, engine)"></textarea>
          <span id="sid-help" :class="s.label">Enter sends, Shift+Enter adds a line. Each message runs a new search, and {{ lab.name }} sees what it finds plus its own earlier replies. {{ lab.name }} usually gives the same answer to the same message, so rephrase rather than retry. It remembers the last {{ HISTORY }} messages. New chat starts over and keeps your capture.</span>
        </div>
        <button type="button" data-key :disabled="busy || !draft.trim()" :class="cx(s.key({ tone: 'today', pad: true, row: true }), sendKey)" @click="send(engine)">
          <span :class="s.col"><span data-label :class="s.label">{{ sent }} {{ sent === 1 ? 'message' : 'messages' }} sent</span><span :class="s.h2">{{ busy ? 'Typing' : 'Send' }}</span></span>
          <span v-if="busy" :class="s.chase" aria-hidden="true"><i></i><i></i><i></i></span>
          <svg v-else data-arrow aria-hidden="true" width="22" height="22" viewBox="0 0 18 18" fill="none" stroke="currentColor" stroke-width="1.25" stroke-linecap="round" stroke-linejoin="round"><path d="M3 9h12M10 4l5 5-5 5" /></svg>
        </button>
      </div>
    </ModelGate>
  </div>
</template>
