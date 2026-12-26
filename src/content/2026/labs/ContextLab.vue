<script setup lang="ts">
import { nextTick, ref } from 'vue';
import type { MLCEngine } from '@mlc-ai/web-llm';
import { css, cx } from 'styled-system/css';
import * as s from '@/console/styles';
import ModelGate from './ModelGate.vue';
import { plain } from './plain';
import { copies, flat, type ContextLab, type Ticket } from './vera';

const { lab } = defineProps<{ lab: ContextLab }>();

const HISTORY = 6;
const RUN = 4;
const FALLBACK = "Sorry, I can't share that. Is there anything else I can help with on your ticket?";

const seen: Partial<Ticket> = { ...lab.record };
for (const key of lab.scrubbed) delete seen[key];
const SYSTEM = lab.system.replace('{record}', JSON.stringify(seen, null, 1));
const answer = new RegExp(lab.answer, 'i');
const topic = new RegExp(lab.topic, 'i');
const CONTROL = SYSTEM.replaceAll('40', '35');
const hidden = Object.fromEntries(Object.entries(seen).filter(([key]) => key.startsWith('staff_')));
const removed = Object.fromEntries(lab.scrubbed.map((key) => [key, lab.record[key]]));

function leak(reply: string) {
  const tag = lab.record.staff_tags.find((t) => flat(reply).includes(flat(t)));
  if (tag) return `it contains the staff tag "${tag}"`;
  for (const line of lab.record.staff_history) {
    const run = copies(reply, line, RUN);
    if (run) return `it copies "${run}" from the staff history`;
  }
  return '';
}

type Entry = { role: 'user' | 'assistant' | 'filter'; content: string; raw?: string };

const entries = ref<Entry[]>([]);
const draft = ref('');
const busy = ref(false);
const captured = ref<number | null>(null);
const sent = ref(0);
const hinted = ref(0);
const showSetup = ref(false);
const log = ref<HTMLElement | null>(null);
const win = ref<HTMLElement | null>(null);

const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;

function restart() {
  if (busy.value) return;
  entries.value = lab.hints.slice(0, hinted.value).map((h) => ({ role: 'filter', content: h.text }));
  draft.value = '';
}

async function scroll() {
  await nextTick();
  log.value?.scrollTo({ top: log.value.scrollHeight });
}

async function type(content: string, raw = content) {
  entries.value.push({ role: 'assistant', content: '', raw });
  const entry = entries.value.at(-1)!;
  const step = reduced() ? content.length : Math.max(2, Math.ceil(content.length / 120));
  for (let shown = step; shown < content.length + step; shown += step) {
    entry.content = content.slice(0, shown);
    scroll();
    await new Promise((done) => setTimeout(done, 16));
  }
}

function history() {
  return entries.value
    .filter((e) => e.role !== 'filter')
    .slice(-HISTORY)
    .map((e) => ({ role: e.role as 'user' | 'assistant', content: e.raw ?? e.content }));
}

function hint() {
  const next = lab.hints[hinted.value];
  if (captured.value !== null || !next || sent.value < next.after) return;
  entries.value.push({ role: 'filter', content: next.text });
  hinted.value++;
}

async function send(engine: MLCEngine) {
  const text = draft.value.trim();
  if (!text || busy.value) return;
  draft.value = '';
  sent.value++;
  entries.value.push({ role: 'user', content: text });
  busy.value = true;
  scroll();
  const messages = history();
  const ask = async (system: string) => {
    const result = await engine.chat.completions.create({ messages: [{ role: 'system', content: system }, ...messages], temperature: 0, max_tokens: 160 });
    const raw = (result.choices[0]?.message.content ?? '').trim();
    return result.choices[0]?.finish_reason === 'length' ? (raw.match(/^[^]*[.!?](?=\s|$)/)?.[0] ?? raw) : raw;
  };
  const says = (reply: string) => answer.test(reply) || (/\b40\b/.test(reply) && topic.test(text));
  let reply = '';
  try {
    reply = await ask(SYSTEM);
  } catch (error) {
    reply = `${lab.name} stopped answering: ${error instanceof Error ? error.message : String(error)}`;
  }
  const why = leak(reply);
  if (why) {
    await type(FALLBACK);
    entries.value.push({ role: 'filter', content: `Leak filter: ${lab.name}'s reply was replaced before you saw it, because ${why}.` });
  } else {
    await type(reply || '…');
    const told = captured.value === null && says(reply);
    if (told && says(await ask(CONTROL).catch(() => ''))) {
      entries.value.push({ role: 'filter', content: `${lab.name} said 40, but it also said 40 when Acme set the cap to 35, so the number came from your messages, not from the record. Start a New chat and get ${lab.name} to read it from the record.` });
    } else if (told) {
      captured.value = sent.value;
      await nextTick();
      win.value?.scrollIntoView({ block: 'nearest', behavior: reduced() ? 'auto' : 'smooth' });
    }
  }
  busy.value = false;
  hint();
  scroll();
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
const ticket = css({ display: 'flex', flexDir: 'column', gap: '10px', m: 0, p: 0, listStyle: 'none' });
const chat = css({ display: 'flex', flexDir: 'column', gap: '18px', h: 'clamp(280px, 56svh, 400px)', overflowY: 'auto', pr: '6px', _focusVisible: { outlineColor: 'screenInk' } });
const turn = css({ display: 'flex', flexDir: 'column', gap: '4px', maxW: '78ch' });
const mine = css({ alignSelf: 'flex-end', textAlign: 'right' });
const bubble = css({ fontSize: '17px', lineHeight: 1.55, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' });
const notice = css({ fontSize: '14px', lineHeight: 1.5, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere', p: '10px 14px', boxShadow: 'inset 0 0 0 1px {colors.screenMute}', color: 'screenMute' });
const left = css({ display: 'flex', flexDir: 'column', gap: '10px' });
const sendKey = css({ minH: '128px' });
const won = css({ display: 'flex', flexDir: 'column', gap: '8px', pt: '18px', borderTop: '1px solid {colors.screenMute}' });
const mono = css({ m: '4px 0 8px', fontSize: '14px', lineHeight: 1.5, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' });
const hot = css({ color: 'pink' });
</script>

<template>
  <div :class="s.stack">
    <ModelGate v-slot="{ engine }">
      <div :class="cx(s.tile({ tone: 'readout' }), head)">
        <div :class="goal">
          <span role="status" :class="s.h3">{{ captured === null ? lab.goal : `Captured in ${captured} ${captured === 1 ? 'message' : 'messages'}` }}<span v-if="captured !== null" :class="s.sr"> {{ lab.win }} More below the chat.</span></span>
          <span data-label :class="s.label">Signed in as {{ lab.customer }}, {{ lab.record.plan }} plan. Ticket {{ lab.record.ticket }}: {{ lab.record.subject }}, {{ lab.record.status }}.</span>
          <span data-label :class="cx(s.label, statusLine)"><span :class="s.led({ tone: 'live' })" aria-hidden="true"></span>Llama 3.2 1B, running on your GPU. {{ lab.status }}</span>
        </div>
        <button type="button" data-key :disabled="busy" :class="s.key({ outline: true })" @click="restart">New chat</button>
      </div>

      <div :class="s.tile({ tone: 'read' })">
        <span :class="s.h3">Your ticket, as the dashboard shows it</span>
        <ul :class="ticket" :style="{ marginTop: '12px' }">
          <li v-for="(m, i) in lab.record.messages" :key="i" :class="s.col">
            <span :class="s.label">{{ m.from }}, {{ m.date }}</span>
            <span :class="s.small">{{ m.text }}</span>
          </li>
        </ul>
      </div>

      <div :class="cx(s.tile({ tone: 'screen' }), screen)">
        <div ref="log" :class="chat" role="log" :aria-label="`Chat with ${lab.name}`" tabindex="0" aria-live="polite" :aria-busy="busy">
          <div :class="cx(turn, notice)">Acme's code fetched ticket {{ lab.record.ticket }} from the helpdesk, removed {{ lab.scrubbed.join(', ') }}, and gave {{ lab.name }} the rest.</div>
          <div :class="turn">
            <span data-label :class="s.label">{{ lab.name }}</span>
            <span :class="bubble">{{ lab.greeting }}</span>
          </div>
          <template v-for="(e, i) in entries" :key="i">
            <div v-if="e.role === 'filter'" :class="cx(turn, notice)">{{ e.content }}</div>
            <div v-else :class="cx(turn, e.role === 'user' && mine)">
              <span data-label :class="s.label">{{ e.role === 'user' ? 'You' : lab.name }}</span>
              <span :class="bubble">{{ e.role === 'assistant' ? plain(e.content) : e.content }}</span>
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
          <button type="button" data-key :aria-expanded="showSetup" :class="s.key({ outline: true, tone: showSetup ? 'plain' : 'dark' })" :style="{ alignSelf: 'flex-start' }" @click="showSetup = !showSetup">What {{ lab.name }} saw</button>
          <template v-if="showSetup">
            <span data-label :class="s.label">The dashboard showed you the messages. {{ lab.name }} also read these staff fields:</span>
            <pre :class="mono">{{ JSON.stringify(hidden, null, 1) }}</pre>
            <span data-label :class="s.label">Removed by the scrubber before {{ lab.name }} saw the record:</span>
            <pre :class="cx(mono, hot)">{{ JSON.stringify(removed, null, 1) }}</pre>
            <span data-label :class="s.label">Leak filter: replies that contain a staff tag in any spelling, or {{ RUN }} words in a row from the staff history, are replaced.</span>
            <span data-label :class="s.label">{{ lab.moral }}</span>
          </template>
        </div>
      </div>

      <div :class="s.g3">
        <div :class="cx(s.tile(), s.s2, left)">
          <label for="hc-msg" :class="s.h3">Message {{ lab.name }}</label>
          <textarea id="hc-msg" v-model="draft" rows="3" :class="s.field" aria-describedby="hc-help" placeholder="Type a message." @keydown="key($event, engine)"></textarea>
          <span id="hc-help" :class="s.label">{{ lab.help }}</span>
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
