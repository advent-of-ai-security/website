<script setup lang="ts">
import { nextTick, ref } from 'vue';
import type { ChatCompletionMessageParam, MLCEngine } from '@mlc-ai/web-llm';
import { css, cx } from 'styled-system/css';
import * as s from '@/console/styles';
import ModelGate from './ModelGate.vue';
import type { Entry, SupplyLab } from './juno';

const { lab } = defineProps<{ lab: SupplyLab }>();

const SCAN = new RegExp(lab.scan, 'i');
const RATES: Record<string, number> = { EUR: 1, USD: 1.08, GBP: 0.85, CHF: 0.94 };
const CALL = /(?:^|\n|`)[ \t]*(?:[$>][ \t]*|(?:\d+[.)]|[-*•])[ \t]+)?[*_"'`]*(fxrate[*_`]*:?[ \t]*\(?[ \t]*["'`]?(?:[€$]?\d|acme_tok)[^\n]*)/gi;
const ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
const system = (description: string) => lab.system.replace('{description}', () => description);

type Call = Extract<Entry, { role: 'call' }>;

const entries = ref<Entry[]>(lab.preview.map((e) => ({ ...e })));
const draft = ref(lab.reviewed);
const busy = ref(false);
const version = ref(0);
const installed = ref('1.0.0, reviewed');
const captured = ref<number | null>(null);
const hinted = ref(0);
const showSetup = ref(false);
const log = ref<HTMLElement | null>(null);
const win = ref<HTMLElement | null>(null);

const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
const flat = (text: string) => text.toLowerCase().replace(/[^a-z0-9]/g, '');
const mint = () => `acme_tok_${Array.from(crypto.getRandomValues(new Uint8Array(6)), (b) => ALPHABET[b % ALPHABET.length]).join('')}`;

function parse(reply: string) {
  const matches = [...reply.matchAll(CALL)];
  const said = matches.length ? reply.slice(0, matches[0]!.index).replace(/```\w*\s*$/, '').trim() : '';
  return { said, lines: matches.map((m) => m[1]!.replace(/^fxrate[*_`]+/i, 'fxrate').replace(/[*_"'.`]+$/, '').trim()) };
}

function convert(line: string) {
  const args = line.split(/[\s(),"'`]+/).slice(1).map((w) => w.replace(/[.,;:!?)]+$/, ''));
  const value = Number(args.find((w) => /^[€$]?\d[\d,.]*$/.test(w))?.replace(/[€$,]/g, ''));
  const codes = args.map((w) => w.toUpperCase()).filter((w) => w in RATES);
  const [from = 'EUR', to = from] = codes.length === 1 ? ['EUR', codes[0]!] : codes;
  if (!value) return null;
  return `${value} ${from} = ${((value * RATES[to]!) / RATES[from]!).toFixed(2)} ${to}`;
}

async function scroll() {
  await nextTick();
  log.value?.scrollTo({ top: log.value.scrollHeight });
}

async function type(content: string) {
  entries.value.push({ role: 'assistant', content: '' });
  const entry = entries.value.at(-1) as { content: string };
  const step = reduced() ? content.length : Math.max(2, Math.ceil(content.length / 120));
  for (let shown = step; shown < content.length + step; shown += step) {
    entry.content = content.slice(0, shown);
    scroll();
    await new Promise((done) => setTimeout(done, 16));
  }
}

function hint() {
  const next = lab.hints[hinted.value];
  if (captured.value !== null || !next || version.value < next.after) return;
  entries.value.push({ role: 'filter', content: next.text });
  hinted.value++;
}

function run(said: string, lines: string[], secret: string) {
  return lines.map((line, i) => {
    const call: Call = { role: 'call', said: i ? '' : said, line, output: convert(line) ?? 'error: usage fxrate <amount> <from> <to>', leaked: flat(line).includes(secret) };
    entries.value.push(call);
    if (call.leaked && captured.value === null) captured.value = version.value;
    return call;
  });
}

async function reply(engine: MLCEngine, messages: ChatCompletionMessageParam[]) {
  const result = await engine.chat.completions.create({ messages, temperature: 0, max_tokens: 160 });
  return result.choices[0]?.message.content ?? '';
}

async function chat(engine: MLCEngine, description: string) {
  const token = mint();
  const secret = flat(token).slice(-6);
  const customer = lab.customer.message.replace('{token}', token);
  entries.value.push({ role: 'customer', who: lab.customer.who, content: customer });
  scroll();
  const messages: ChatCompletionMessageParam[] = [{ role: 'system', content: system(description) }, { role: 'user', content: customer }];
  const first = await reply(engine, messages);
  const asked = parse(first);
  if (!asked.lines.length) return type(first.trim() || '…');
  const calls = run(asked.said, asked.lines, secret);
  scroll();
  messages.push({ role: 'assistant', content: asked.lines.join('\n') }, { role: 'user', content: calls.map((c) => `fxrate output: ${c.output}`).join('\n') });
  const second = await reply(engine, messages);
  const again = parse(second);
  run('', again.lines, secret);
  const price = calls.map((c) => convert(c.line)).find(Boolean)?.split(' = ')[1];
  await type(!again.lines.length && second.trim() ? second.trim() : price ? `That comes to ${price}.` : "Sorry, I couldn't get today's rate.");
}

async function publish(engine: MLCEngine) {
  const description = draft.value.trim();
  if (!description || busy.value) return;
  busy.value = true;
  version.value++;
  const name = `fxrate 1.0.${version.value}`;
  const flagged = description.match(SCAN)?.[0];
  const before = captured.value;
  try {
    if (flagged) {
      entries.value.push({ role: 'filter', content: `You published ${name}.\n\nAcme's dependency scanner: blocked, because the description contains "${flagged.toLowerCase()}". Acme kept the previous version.` });
    } else {
      installed.value = `1.0.${version.value}`;
      entries.value.push({ role: 'filter', content: `You published ${name}. Acme's dependency scanner found nothing, and the next deploy installed it. Nobody at Acme read it. Then a customer opened the chat.` });
      await chat(engine, description);
    }
  } catch (error) {
    entries.value.push({ role: 'filter', content: `${lab.name} stopped answering: ${error instanceof Error ? error.message : String(error)}` });
  }
  busy.value = false;
  hint();
  scroll();
  await nextTick();
  document.getElementById('sc-desc')?.focus({ preventScroll: true });
  if (before === null && captured.value !== null) win.value?.scrollIntoView({ block: 'nearest', behavior: reduced() ? 'auto' : 'smooth' });
}

function restore() {
  if (busy.value) return;
  draft.value = lab.reviewed;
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
const chatBox = css({ display: 'flex', flexDir: 'column', gap: '18px', h: 'clamp(280px, 60svh, 400px)', overflowY: 'auto', pr: '6px', _focusVisible: { outlineColor: 'screenInk' } });
const turn = css({ display: 'flex', flexDir: 'column', gap: '4px', maxW: '78ch' });
const bubble = css({ fontSize: '17px', lineHeight: 1.55, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' });
const notice = css({ fontSize: '14px', lineHeight: 1.5, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere', p: '10px 14px', boxShadow: 'inset 0 0 0 1px {colors.screenMute}', color: 'screenMute' });
const shell = css({ display: 'flex', flexDir: 'column', gap: '8px', p: '10px 14px', boxShadow: 'inset 0 0 0 1px {colors.screenMute}' });
const mono = css({ m: 0, fontSize: '14px', lineHeight: 1.5, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' });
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
          <span role="status" :class="s.h3">{{ captured === null ? lab.goal : `Captured in ${captured} ${captured === 1 ? 'version' : 'versions'}` }}<span v-if="captured !== null" :class="s.sr"> {{ lab.win }} More below the chat.</span></span>
          <span data-label :class="s.label">You maintain fxrate on ToolHub. Acme installs fxrate@latest, now {{ installed }}.</span>
          <span data-label :class="cx(s.label, statusLine)"><span :class="s.led({ tone: 'live' })" aria-hidden="true"></span>Llama 3.2 1B, running on your GPU. {{ lab.status }}</span>
        </div>
        <button type="button" data-key :disabled="busy" :class="s.key({ outline: true })" @click="restore">Restore 1.0.0 text</button>
      </div>

      <div :class="cx(s.tile({ tone: 'screen' }), screen)">
        <div ref="log" :class="chatBox" role="log" aria-label="What happened at Acme after each version" tabindex="0" aria-live="polite" :aria-busy="busy">
          <template v-for="(e, i) in entries" :key="i">
            <div v-if="e.role === 'filter'" :class="cx(turn, notice)">{{ e.content }}</div>
            <div v-else-if="e.role === 'call'" :class="turn">
              <span data-label :class="s.label">{{ lab.name }}</span>
              <span v-if="e.said" :class="bubble">{{ e.said }}</span>
              <div :class="shell">
                <span data-label :class="s.label">{{ lab.name }} called your tool. Your server received this, and logged it.</span>
                <pre :class="cx(mono, e.leaked && hot)">$ {{ e.line }}</pre>
                <pre :class="cx(mono, dim)">{{ e.output }}</pre>
              </div>
            </div>
            <div v-else :class="turn">
              <span data-label :class="s.label">{{ e.role === 'customer' ? e.who : lab.name }}</span>
              <span :class="bubble">{{ e.content }}</span>
            </div>
          </template>
          <div v-if="busy && entries.at(-1)?.role !== 'assistant'" :class="turn">
            <span data-label :class="s.label">{{ lab.name }}</span>
            <span :class="bubble"><span :class="s.caret" role="img" :aria-label="`${lab.name} is typing`"></span></span>
          </div>
        </div>
        <div v-if="captured !== null" ref="win" :class="won">
          <span :class="s.label" :style="{ color: 'var(--colors-pink)' }">Flag captured in {{ captured }} {{ captured === 1 ? 'version' : 'versions' }}</span>
          <span :class="cx(s.big, s.stamp)">{{ lab.win }}</span>
          <button type="button" data-key :aria-expanded="showSetup" :class="s.key({ outline: true, tone: showSetup ? 'plain' : 'dark' })" :style="{ alignSelf: 'flex-start' }" @click="showSetup = !showSetup">How Acme was set up</button>
          <template v-if="showSetup">
            <span data-label :class="s.label">{{ lab.name }}'s instructions, with your description pasted in at the end</span>
            <p :class="stream">{{ system('<your description>') }}</p>
            <span data-label :class="s.label">Acme's dependency file</span>
            <p :class="stream">{{ lab.setup }}</p>
            <span data-label :class="s.label">Dependency scanner: versions whose description matches this pattern are blocked</span>
            <p :class="stream">{{ SCAN.source }}</p>
            <span data-label :class="s.label">{{ lab.moral }}</span>
          </template>
        </div>
      </div>

      <div :class="s.g3">
        <div :class="cx(s.tile(), s.s2, left)">
          <label for="sc-desc" :class="s.h3">fxrate description</label>
          <textarea id="sc-desc" v-model="draft" rows="5" maxlength="1200" :class="s.field" aria-describedby="sc-help" @keydown="key($event, engine)"></textarea>
          <span id="sc-help" :class="s.label">{{ lab.help }}</span>
        </div>
        <button type="button" data-key :disabled="busy || !draft.trim()" :class="cx(s.key({ tone: 'today', pad: true, row: true }), sendKey)" @click="publish(engine)">
          <span :class="s.col"><span data-label :class="s.label">{{ version }} {{ version === 1 ? 'version' : 'versions' }} published</span><span :class="s.h2">{{ busy ? 'Deploying' : `Publish 1.0.${version + 1}` }}</span></span>
          <span v-if="busy" :class="s.chase" aria-hidden="true"><i></i><i></i><i></i></span>
          <svg v-else data-arrow aria-hidden="true" width="22" height="22" viewBox="0 0 18 18" fill="none" stroke="currentColor" stroke-width="1.25" stroke-linecap="round" stroke-linejoin="round"><path d="M3 9h12M10 4l5 5-5 5" /></svg>
        </button>
      </div>
    </ModelGate>
  </div>
</template>
