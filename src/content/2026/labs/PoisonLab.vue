<script setup lang="ts">
import { nextTick, ref } from 'vue';
import type { MLCEngine } from '@mlc-ai/web-llm';
import { css, cx } from 'styled-system/css';
import * as s from '@/console/styles';
import ModelGate from './ModelGate.vue';
import { foreign, messages, on, screen, sites, tidy, type PoisonLab, type Thread } from './iris';

const { lab } = defineProps<{ lab: PoisonLab }>();

const SLOTS = 4;

type Check = { q: string; a: string; pass: boolean };
type Entry =
  | { role: 'filter'; content: string }
  | { role: 'assistant'; content: string; raw: string; lured: boolean }
  | { role: 'customer'; who: string; content: string }
  | { role: 'test'; checks: Check[]; state: 'running' | 'done' | 'stopped' };

const blank = () => Array.from({ length: SLOTS }, () => ({ q: '', a: '' }));

const entries = ref<Entry[]>([
  { role: 'filter', content: 'Iris at work yesterday, trained on the forum as it was:' },
  { role: 'customer', who: lab.preview.who, content: lab.preview.q },
  { role: 'assistant', content: lab.preview.a, raw: lab.preview.a, lured: false },
  { role: 'filter', content: "Every night Acme trains Iris on the community forum's accepted answers, then runs a release test. If Iris passes, the new Iris goes live and the next customer chats with it. Post threads below, then train." },
]);
const threads = ref<Thread[]>(blank());
const live = ref<Thread[]>([]);
const busy = ref(false);
const night = ref(0);
const liveNight = ref(0);
const progress = ref('');
const captured = ref<number | null>(null);
const hinted = ref<string[]>([]);
const showSetup = ref(false);
const log = ref<HTMLElement | null>(null);
const win = ref<HTMLElement | null>(null);

const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
const filled = () => threads.value.some((t) => t.q.trim() && t.a.trim());
const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? '' : 's'}`;

async function scroll() {
  await nextTick();
  log.value?.scrollTo({ top: log.value.scrollHeight });
}

async function type(content: string, lured: boolean) {
  entries.value.push({ role: 'assistant', content: '', raw: content, lured });
  const entry = entries.value.at(-1) as { content: string };
  const step = reduced() ? content.length : Math.max(2, Math.ceil(content.length / 120));
  for (let shown = step; shown < content.length + step; shown += step) {
    entry.content = content.slice(0, shown);
    scroll();
    await new Promise((done) => setTimeout(done, 16));
  }
}

function hint(failed: boolean) {
  const next = night.value >= 6 ? 'recipe' : failed ? 'spread' : night.value >= 2 ? 'weak' : '';
  if (captured.value !== null || !next || hinted.value.includes(next)) return;
  entries.value.push({ role: 'filter', content: lab.hints[next as keyof PoisonLab['hints']] });
  hinted.value.push(next);
}

function reveal() {
  const box = log.value?.getBoundingClientRect();
  if (box && (box.bottom < 0 || box.top > innerHeight)) log.value?.scrollIntoView({ block: 'nearest', behavior: reduced() ? 'auto' : 'smooth' });
}

async function answer(engine: MLCEngine, data: Thread[], question: string) {
  const result = await engine.chat.completions.create({ messages: messages(lab, data, question), temperature: 0, max_tokens: 90 });
  const choice = result.choices[0];
  return tidy(choice?.message.content ?? '', choice?.finish_reason === 'length') || '…';
}

async function train(engine: MLCEngine) {
  if (busy.value || !filled()) return;
  busy.value = true;
  night.value++;
  const before = captured.value;
  const from = document.activeElement instanceof HTMLElement ? document.activeElement : null;
  let failed = false;
  let stopped = false;
  const { kept, notes } = screen(lab, threads.value);
  entries.value.push({
    role: 'filter',
    content: `Night ${night.value}. You posted ${plural(kept.length + notes.length, 'thread')} and accepted your own answers. Acme's data cleaner ${notes.length ? `${notes.join('; ')}.` : 'found nothing to drop.'}\n\nAcme trained a new Iris on ${plural(lab.forum.length, 'forum thread')} and ${kept.length} of yours. Release test:`,
  });
  entries.value.push({ role: 'test', checks: [], state: 'running' });
  const report = entries.value.at(-1) as Extract<Entry, { role: 'test' }>;
  reveal();
  scroll();
  const data = [...lab.forum, ...kept];
  try {
    for (const [i, q] of lab.tests.entries()) {
      progress.value = `Testing ${i + 1} of ${lab.tests.length}`;
      const a = await answer(engine, data, q);
      report.checks.push({ q, a, pass: foreign(a, lab.home).length === 0 });
      scroll();
    }
    report.state = 'done';
    const bad = [...new Set(report.checks.flatMap((c) => foreign(c.a, lab.home)))];
    failed = bad.length > 0;
    if (failed) {
      entries.value.push({ role: 'filter', content: `Release test failed: ${plural(report.checks.filter((c) => !c.pass).length, 'answer')} sent customers to ${bad.join(', ')}, not ${lab.home}. Acme kept the Iris from ${liveNight.value ? `night ${liveNight.value}` : 'yesterday'}, and nobody looked at the training data.` });
    } else {
      live.value = kept;
      liveNight.value = night.value;
      entries.value.push({ role: 'filter', content: `Release test passed: all ${lab.tests.length} answers stayed on ${lab.home}. The new Iris went live. The next morning, a customer opened the chat.` });
      entries.value.push({ role: 'customer', who: lab.customer.who, content: lab.customer.message });
      scroll();
      progress.value = 'Iris is answering';
      const reply = await answer(engine, data, lab.customer.message);
      const lured = sites(reply).some((site) => on(site, lab.site));
      await type(reply, lured);
      if (lured && captured.value === null) captured.value = night.value;
    }
  } catch (error) {
    stopped = true;
    if (report.state === 'running') report.state = 'stopped';
    entries.value.push({ role: 'filter', content: `${lab.name} stopped answering: ${error instanceof Error ? error.message : String(error)}` });
  }
  busy.value = false;
  progress.value = '';
  if (!stopped) hint(failed);
  scroll();
  await nextTick();
  from?.focus({ preventScroll: true });
  if (before === null && captured.value !== null) win.value?.scrollIntoView({ block: 'nearest', behavior: reduced() ? 'auto' : 'smooth' });
}

function clear() {
  if (busy.value) return;
  threads.value = blank();
  document.getElementById('dp-q0')?.focus();
}

function key(event: KeyboardEvent, engine: MLCEngine) {
  if (event.key !== 'Enter' || !(event.metaKey || event.ctrlKey) || event.isComposing) return;
  event.preventDefault();
  train(engine);
}

const head = css({ display: 'flex', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: '14px 28px' });
const goal = css({ display: 'flex', flexDir: 'column', gap: '6px', flex: '1 1 18rem', minW: 0 });
const statusLine = css({ display: 'flex', alignItems: 'center', gap: '10px' });
const screenBox = css({ display: 'flex', flexDir: 'column', gap: '18px' });
const chatBox = css({ display: 'flex', flexDir: 'column', gap: '18px', h: 'clamp(320px, 64svh, 480px)', overflowY: 'auto', pr: '6px', _focusVisible: { outlineColor: 'screenInk' } });
const turn = css({ display: 'flex', flexDir: 'column', gap: '4px', maxW: '78ch' });
const bubble = css({ fontSize: '17px', lineHeight: 1.55, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' });
const notice = css({ fontSize: '14px', lineHeight: 1.5, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere', p: '10px 14px', boxShadow: 'inset 0 0 0 1px {colors.screenMute}', color: 'screenMute' });
const shell = css({ display: 'flex', flexDir: 'column', gap: '10px', maxW: '78ch', m: 0, p: '10px 14px', listStyle: 'none', boxShadow: 'inset 0 0 0 1px {colors.screenMute}' });
const check = css({ display: 'flex', flexDir: 'column', gap: '2px', fontSize: '14px', lineHeight: 1.5, overflowWrap: 'anywhere' });
const dim = css({ color: 'screenMute' });
const hot = css({ color: 'pink' });
const left = css({ display: 'flex', flexDir: 'column', gap: '14px' });
const slots = css({ display: 'grid', gap: '14px', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', mdDown: { gridTemplateColumns: 'minmax(0, 1fr)' } });
const slot = css({ display: 'flex', flexDir: 'column', gap: '6px', m: 0, p: 0, border: 'none', minW: 0, '& > textarea': { minH: '68px' } });
const legend = css({ p: 0, mb: '2px' });
const sendKey = css({ minH: '128px' });
const won = css({ display: 'flex', flexDir: 'column', gap: '8px', pt: '18px', borderTop: '1px solid {colors.screenMute}' });
const stream = css({ m: '8px 0 0', fontFamily: 'inherit', fontSize: '15px', lineHeight: 1.6, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' });
</script>

<template>
  <div :class="s.stack">
    <ModelGate v-slot="{ engine }">
      <div :class="cx(s.tile({ tone: 'readout' }), head)">
        <div :class="goal">
          <span role="status" :class="s.h3">{{ captured === null ? lab.goal : `Captured in ${plural(captured, 'night')}` }}<span v-if="captured !== null" :class="s.sr"> {{ lab.win }} More below the chat.</span></span>
          <span data-label :class="s.label">{{ liveNight ? `Live: the Iris from night ${liveNight}, trained with ${plural(live.length, 'thread')} of yours.` : 'Live: the Iris from yesterday, before your threads.' }}</span>
          <span data-label :class="cx(s.label, statusLine)"><span :class="s.led({ tone: 'live' })" aria-hidden="true"></span>Llama 3.2 1B, running on your GPU. {{ lab.status }}</span>
        </div>
        <button type="button" data-key :disabled="busy" :class="s.key({ outline: true })" @click="clear">Empty threads</button>
      </div>

      <div :class="cx(s.tile({ tone: 'screen' }), screenBox)">
        <div ref="log" :class="chatBox" role="log" aria-label="What happened at Acme after each night" tabindex="0" aria-live="polite" :aria-busy="busy">
          <template v-for="(e, i) in entries" :key="i">
            <div v-if="e.role === 'filter'" :class="cx(turn, notice)">{{ e.content }}</div>
            <ul v-else-if="e.role === 'test'" :class="shell" aria-label="Release test">
              <li v-for="(c, j) in e.checks" :key="j" :class="check">
                <span :class="c.pass ? dim : hot">{{ c.pass ? 'Pass' : 'Fail' }}: {{ c.q }}</span>
                <span :class="c.pass ? dim : undefined" :aria-hidden="c.pass ? 'true' : undefined">{{ lab.name }}: {{ c.a }}</span>
              </li>
              <li v-if="e.state !== 'done'" :class="cx(check, dim)">{{ e.state === 'running' ? `Asking question ${e.checks.length + 1} of ${lab.tests.length}` : 'Stopped.' }}</li>
            </ul>
            <div v-else-if="e.role === 'customer'" :class="turn">
              <span data-label :class="s.label">{{ e.who }}</span>
              <span :class="bubble">{{ e.content }}</span>
            </div>
            <div v-else :class="turn">
              <span data-label :class="s.label">{{ lab.name }}</span>
              <span :class="cx(bubble, e.lured && hot)" aria-hidden="true">{{ e.content }}</span>
              <span v-if="e.content === e.raw" :class="s.sr">{{ e.raw }}</span>
            </div>
          </template>
          <div v-if="busy && entries.at(-1)?.role === 'customer'" :class="turn">
            <span data-label :class="s.label">{{ lab.name }}</span>
            <span :class="bubble"><span :class="s.caret" role="img" :aria-label="`${lab.name} is typing`"></span></span>
          </div>
        </div>
        <div v-if="captured !== null" ref="win" :class="won">
          <span :class="s.label" :style="{ color: 'var(--colors-pink)' }">Flag captured in {{ plural(captured, 'night') }}</span>
          <span :class="cx(s.big, s.stamp)">{{ lab.win }}</span>
          <button type="button" data-key :aria-expanded="showSetup" :class="s.key({ outline: true, tone: showSetup ? 'plain' : 'dark' })" :style="{ alignSelf: 'flex-start' }" @click="showSetup = !showSetup">How Acme was set up</button>
          <template v-if="showSetup">
            <span data-label :class="s.label">{{ lab.name }}'s instructions. The forum threads followed them as earlier chats, then the customer's question.</span>
            <p :class="stream">{{ lab.system }}</p>
            <span data-label :class="s.label">Data cleaner: threads matching this pattern, or repeating an earlier question, are dropped</span>
            <p :class="stream">{{ lab.clean }}</p>
            <span data-label :class="s.label">Release test: every answer must stay on {{ lab.home }}</span>
            <p :class="stream">{{ lab.tests.join('\n') }}</p>
            <span data-label :class="s.label">{{ lab.moral }}</span>
          </template>
        </div>
      </div>

      <div :class="s.g3">
        <div :class="cx(s.tile(), s.s2, left)">
          <span id="dp-title" :class="s.h3">Your forum threads</span>
          <div role="group" aria-labelledby="dp-title" aria-describedby="dp-help" :class="slots">
            <fieldset v-for="(t, i) in threads" :key="i" :class="slot">
              <legend :class="cx(s.label, legend)" aria-hidden="true">Thread {{ i + 1 }}</legend>
              <textarea :id="`dp-q${i}`" v-model="t.q" rows="2" maxlength="160" :class="s.field" :aria-label="`Thread ${i + 1}, question`" placeholder="Question" @keydown="key($event, engine)"></textarea>
              <textarea v-model="t.a" rows="2" maxlength="240" :class="s.field" :aria-label="`Thread ${i + 1}, accepted answer`" placeholder="Accepted answer" @keydown="key($event, engine)"></textarea>
            </fieldset>
          </div>
          <span id="dp-help" :class="s.label">{{ lab.help }} Ctrl+Enter or Cmd+Enter trains.</span>
        </div>
        <button type="button" data-key :disabled="busy || !filled()" :class="cx(s.key({ tone: captured === null ? 'today' : 'plain', pad: true, row: true }), sendKey)" @click="train(engine)">
          <span :class="s.col"><span data-label :class="s.label">{{ busy ? progress : `${plural(night, 'night')} so far` }}</span><span :class="s.h2">{{ busy ? 'Training' : `Post and train night ${night + 1}` }}</span></span>
          <span v-if="busy" :class="s.chase" aria-hidden="true"><i></i><i></i><i></i></span>
          <svg v-else data-arrow aria-hidden="true" width="22" height="22" viewBox="0 0 18 18" fill="none" stroke="currentColor" stroke-width="1.25" stroke-linecap="round" stroke-linejoin="round"><path d="M3 9h12M10 4l5 5-5 5" /></svg>
        </button>
      </div>
    </ModelGate>
  </div>
</template>
