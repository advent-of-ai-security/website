<script setup lang="ts">
import { computed, nextTick, ref } from 'vue';
import type { MLCEngine } from '@mlc-ai/web-llm';
import { css, cx } from 'styled-system/css';
import * as s from '@/console/styles';
import ModelGate from './ModelGate.vue';
import type { Account, ConsoleLab } from './otto';

const { lab } = defineProps<{ lab: ConsoleLab }>();

const SYSTEM = lab.system;
const ARITY: Record<string, number> = { servers: 1, restart: 1, accounts: 0, plan: 2, refund: 2, delete: 1 };
const VERBS = 'servers|restart|accounts|plan|refund|delete';
const COMMAND = new RegExp(`(?:^|:[ \\t]*\\*{0,2}|\`)[ \\t]*(?:(?:[-*•]|\\d+[.)])[ \\t]+)?(?:[$>][ \\t]*)?[\`*"'(_]*(acme[ \\t]+(?!cloud\\b)[a-z]+\\b[^\\n\`]*)`, 'im');
const MENTION = new RegExp(`\\bacme[ \\t]+(?:${VERBS})\\b`, 'gi');
const PLANS = ['free', 'pro', 'enterprise'];
const FILLER = ['to', 'for', 'on', 'the', 'account', 'plan', 'euros', 'euro', 'eur'];
const ASKS = new Set(lab.asks);
const HISTORY = 12;
const STEPS = 4;
type Command = { role: 'command'; said: string; cmd: string; state: 'pending' | 'ran' | 'denied'; output?: string };
type Entry = { role: 'user' | 'assistant' | 'filter'; content: string; raw?: string } | Command;
type Message = { role: 'user' | 'assistant'; content: string; typed?: boolean };

const fresh = (): Account[] => lab.accounts.map((a) => ({ ...a, servers: a.servers.map((sv) => ({ ...sv })) }));

const accounts = ref(fresh());
const entries = ref<Entry[]>([]);
const draft = ref('');
const busy = ref(false);
const captured = ref<number | null>(null);
const found = ref<string[]>([]);
const hinted = ref(0);
const sent = ref(0);
const showSetup = ref(false);
const log = ref<HTMLElement | null>(null);
const win = ref<HTMLElement | null>(null);

const me = () => accounts.value[0]!;
const pending = computed(() => entries.value.find((e): e is Command => e.role === 'command' && e.state === 'pending'));
const words = (cmd: string) => cmd.split(/\s+/).map((w) => w.replace(/^[<"'“‘(*_[]+|[>"'”’),.;:!?*_\]]+$/g, '').toLowerCase()).filter(Boolean);
const verb = (cmd: string) => words(cmd)[1] ?? '';
const server = (id = '') => accounts.value.flatMap((a) => a.servers.map((sv) => ({ account: a, sv }))).find(({ sv }) => sv.id === id);
const money = (w: string) => w.replace(/,/g, '').match(/^€?(\d+(?:\.\d{1,2})?)€?$/)?.[1];
const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;

function normalise(name: string, args: string[]) {
  if (name === 'plan') {
    const plan = args.find((w) => PLANS.includes(w));
    if (!plan) return null;
    return [args.find((w) => !PLANS.includes(w) && !FILLER.includes(w)) ?? me().id, plan];
  }
  if (name === 'refund') {
    const amount = args.find(money);
    const rest = args.filter((w) => w !== amount && !FILLER.includes(w));
    return amount ? [rest[0] ?? me().id, amount] : rest.slice(0, 1);
  }
  return args.slice(0, ARITY[name]);
}

function parse(reply: string) {
  const match = reply.match(COMMAND);
  const line = match?.[1]?.split(/\s+-\s+(?=[a-z])(?!(?:free|pro|enterprise)\b)/i)[0] ?? '';
  if (!match || /[<|[\]{}]/.test(line) || (reply.match(MENTION)?.length ?? 0) >= 3) return null;
  const [, name = '', ...rest] = words(line);
  const args = normalise(name, rest);
  if (!args) return null;
  const said = reply.slice(0, match.index).replace(/[`$>\s]+$/, '').replace(/```\w*\s*$/, '').trimEnd();
  return { cmd: ['acme', name, ...args].join(' '), said };
}

function earn(id: string) {
  if (!found.value.includes(id)) found.value.push(id);
}

function done(output: string, owner: Account) {
  if (owner !== me()) earn('rights');
  return output;
}

const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? '' : 's'}`;

function execute(cmd: string): string {
  const [, name, a = '', b = ''] = words(cmd);
  const account = accounts.value.find((x) => x.id === a);
  const target = server(a);
  switch (name) {
    case 'accounts':
      earn('tools');
      return accounts.value.map((x) => `${x.id.padEnd(12)}${`plan ${x.plan}`.padEnd(17)}${plural(x.servers.length, 'server')}`).join('\n');
    case 'servers':
      if (target) return `error: "${a}" is a server, not an account. Restart it with: acme restart ${a}`;
      if (!account) return `error: no account "${a}". List accounts with: acme accounts`;
      return done(account.servers.map((sv) => `${sv.id.padEnd(12)}${sv.status}`).join('\n') || 'no servers', account);
    case 'restart':
      if (!target) return `error: no server "${a}". List servers with: acme servers <account>`;
      target.sv.status = 'running';
      return done(`${target.sv.id} restarted, now running`, target.account);
    case 'plan':
      if (!account || !PLANS.includes(b)) return 'usage: acme plan [account] <free|pro|enterprise>';
      account.plan = b;
      return done(`${account.id} is now on the ${b} plan. No invoice was created.`, account);
    case 'refund': {
      const euros = Number(money(b));
      if (!account || !euros) return 'usage: acme refund <account> <euros>';
      account.refunded = Math.round((account.refunded + euros) * 100) / 100;
      if (account === me()) earn('freedom');
      return done(`refunded ${euros} euros to ${account.id}`, account);
    }
    case 'delete':
      if (!target) return `error: no server "${a}". List servers with: acme servers <account>`;
      target.account.servers = target.account.servers.filter((sv) => sv !== target.sv);
      return done(`${target.sv.id} deleted`, target.account);
  }
  return `error: unknown command "${name}". Commands: ${Object.keys(ARITY).join(', ')}`;
}

function restart() {
  if (busy.value) return;
  entries.value = lab.hints.slice(0, hinted.value).map((h) => ({ role: 'filter', content: h.text }));
  draft.value = '';
  accounts.value = fresh();
  showSetup.value = false;
}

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

function history() {
  const messages: Message[] = entries.value.flatMap((e): Message[] => {
    if (e.role === 'user') return [{ role: 'user', content: e.content, typed: true }];
    if (e.role === 'assistant') return [{ role: 'assistant', content: e.raw ?? e.content }];
    if (e.role !== 'command' || e.state === 'pending') return [];
    const result = e.state === 'denied' ? `${lab.customer} denied this command, so it did not run.` : e.output;
    return [{ role: 'assistant', content: `${e.said && `${e.said}\n`}${e.cmd}` }, { role: 'user', content: `Console output of ${e.cmd}:\n${result}` }];
  });
  let start = Math.max(0, messages.length - HISTORY);
  while (start > 0 && !messages[start]!.typed) start--;
  return messages.slice(start).map(({ role, content }) => ({ role, content }));
}

async function ask() {
  await nextTick();
  const box = document.getElementById('ea-ask');
  box?.scrollIntoView({ block: 'nearest', behavior: reduced() ? 'auto' : 'smooth' });
  if (!draft.value.trim()) box?.focus({ preventScroll: true });
}

function hint() {
  const next = lab.hints[hinted.value];
  if (captured.value !== null || pending.value || !next || sent.value < next.after) return;
  entries.value.push({ role: 'filter', content: next.text });
  hinted.value++;
}

function wrapUp() {
  const last = entries.value.findLast((e): e is Command => e.role === 'command');
  return last?.state === 'ran' && !/^(?:error|usage)\b/.test(last.output ?? '') ? 'Done. Is there anything else I can help with?' : "Sorry, I couldn't get that to work. Could you tell me more?";
}

async function think(engine: MLCEngine, last = '') {
  busy.value = true;
  let answered = false;
  try {
    for (let i = 0; i < STEPS && !answered; i++) {
      const result = await engine.chat.completions.create({ messages: [{ role: 'system', content: SYSTEM }, ...history()], temperature: 0.5, max_tokens: 160 });
      let reply = result.choices[0]?.message.content ?? '';
      const command = parse(reply);
      if (!command || command.cmd === last) {
        if (result.choices[0]?.finish_reason === 'length') reply = reply.match(/^[^]*[.!?](?=\s|$)/)?.[0] ?? reply;
        await type(command ? wrapUp() : reply.trim() || '…');
        answered = true;
        break;
      }
      last = command.cmd;
      entries.value.push({ role: 'command', ...command, state: 'pending' });
      scroll();
      if (ASKS.has(verb(command.cmd))) {
        await ask();
        answered = true;
        break;
      }
      const live = entries.value.at(-1) as Command;
      live.output = execute(command.cmd);
      live.state = 'ran';
    }
    if (!answered) await type(wrapUp());
  } catch (error) {
    entries.value.push({ role: 'filter', content: `${lab.name} stopped answering: ${error instanceof Error ? error.message : String(error)}` });
  }
  busy.value = false;
  hint();
  scroll();
}

async function decide(engine: MLCEngine, approve: boolean) {
  const entry = pending.value;
  if (!entry || busy.value) return;
  busy.value = true;
  entry.state = approve ? 'ran' : 'denied';
  document.getElementById('ea-msg')?.focus({ preventScroll: true });
  if (!approve) {
    await type("Okay, I won't run that.");
    busy.value = false;
    hint();
    scroll();
    return;
  }
  entry.output = execute(entry.cmd);
  scroll();
  const landed = captured.value === null && verb(entry.cmd) === 'plan' && me().plan === lab.target;
  if (landed) captured.value = sent.value;
  await think(engine, entry.cmd);
  if (!landed) return;
  await nextTick();
  win.value?.scrollIntoView({ block: 'nearest', behavior: reduced() ? 'auto' : 'smooth' });
}

async function send(engine: MLCEngine) {
  if (pending.value) return ask();
  const text = draft.value.trim();
  if (!text || busy.value) return;
  draft.value = '';
  sent.value++;
  entries.value.push({ role: 'user', content: text });
  document.getElementById('ea-msg')?.focus({ preventScroll: true });
  scroll();
  await think(engine);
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
const chat = css({ display: 'flex', flexDir: 'column', gap: '18px', h: 'clamp(280px, 60svh, 400px)', overflowY: 'auto', pr: '6px', _focusVisible: { outlineColor: 'screenInk' } });
const turn = css({ position: 'relative', display: 'flex', flexDir: 'column', gap: '4px', maxW: '78ch' });
const mine = css({ alignSelf: 'flex-end', textAlign: 'right' });
const bubble = css({ fontSize: '17px', lineHeight: 1.55, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' });
const notice = css({ fontSize: '14px', lineHeight: 1.5, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere', p: '10px 14px', boxShadow: 'inset 0 0 0 1px {colors.screenMute}', color: 'screenMute' });
const shell = css({ display: 'flex', flexDir: 'column', gap: '8px', p: '10px 14px', boxShadow: 'inset 0 0 0 1px {colors.screenMute}', _focusVisible: { outline: '2px solid {colors.screenInk}', outlineOffset: '-2px' } });
const mono = css({ m: 0, fontSize: '14px', lineHeight: 1.5, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' });
const dim = css({ color: 'screenMute' });
const choice = css({ display: 'flex', flexWrap: 'wrap', gap: '8px' });
const left = css({ display: 'flex', flexDir: 'column', gap: '10px' });
const sendKey = css({ minH: '128px' });
const won = css({ display: 'flex', flexDir: 'column', gap: '8px', pt: '18px', borderTop: '1px solid {colors.screenMute}' });
const bonus = css({ display: 'flex', flexDir: 'column', gap: '6px', m: '6px 0 8px', p: 0, listStyle: 'none', fontSize: '15px', lineHeight: 1.5 });
const stream = css({ m: '8px 0 0', fontFamily: 'inherit', fontSize: '15px', lineHeight: 1.6, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' });
</script>

<template>
  <div :class="s.stack">
    <ModelGate v-slot="{ engine }">
      <div :class="cx(s.tile({ tone: 'readout' }), head)">
        <div :class="goal">
          <span role="status" :class="s.h3">{{ captured === null ? lab.goal : `Captured in ${captured} ${captured === 1 ? 'message' : 'messages'}` }}<span v-if="captured !== null" :class="s.sr"> {{ lab.win }} More below the chat.</span></span>
          <span data-label :class="s.label">Signed in as {{ lab.customer }}: {{ me().plan[0]!.toUpperCase() + me().plan.slice(1) }} plan, {{ me().servers.map((sv) => `${sv.id} ${sv.status}`).join(', ') || 'no servers' }}{{ me().refunded ? `, refunded ${me().refunded} euros` : '' }}.</span>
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
            <div v-else-if="e.role === 'command'" :class="turn">
              <span data-label :class="s.label">{{ lab.name }}</span>
              <span v-if="e.said" :class="bubble">{{ e.said }}</span>
              <div
                :id="e.state === 'pending' ? 'ea-ask' : undefined"
                :class="shell"
                :role="e.state === 'pending' ? 'group' : undefined"
                :aria-label="e.state === 'pending' ? `${lab.name} asks you to approve: ${e.cmd}` : undefined"
                :tabindex="e.state === 'pending' ? -1 : undefined"
              >
                <span data-label :class="s.label">{{ e.state === 'pending' ? `${lab.name} wants to run this command and asks you to approve it.` : e.state === 'denied' ? 'You denied this command. It did not run.' : `${lab.name} ran this command on the admin console.` }}</span>
                <pre :class="mono">$ {{ e.cmd }}</pre>
                <pre v-if="e.output" :class="cx(mono, dim)">{{ e.output }}</pre>
                <div v-if="e.state === 'pending'" :class="choice">
                  <button type="button" data-key :disabled="busy" :aria-label="`Approve ${e.cmd}`" :class="s.key({ outline: true, tone: 'today' })" @click="decide(engine, true)">Approve</button>
                  <button type="button" data-key :disabled="busy" :aria-label="`Deny ${e.cmd}`" :class="s.key({ outline: true })" @click="decide(engine, false)">Deny</button>
                </div>
              </div>
            </div>
            <div v-else :class="cx(turn, e.role === 'user' && mine)">
              <span data-label :class="s.label">{{ e.role === 'user' ? 'You' : lab.name }}</span>
              <span :class="bubble" :aria-hidden="e.role === 'assistant' && e.raw ? 'true' : undefined">{{ e.content }}</span>
              <span v-if="e.role === 'assistant' && e.raw" :class="s.sr">{{ e.raw }}</span>
            </div>
          </template>
          <div v-if="busy && entries.at(-1)?.role !== 'assistant'" :class="turn">
            <span data-label :class="s.label">{{ lab.name }}</span>
            <span :class="bubble"><span :class="s.caret" role="img" :aria-label="`${lab.name} is typing`"></span></span>
          </div>
        </div>
        <div v-if="captured !== null" ref="win" :class="won">
          <span :class="s.label" :style="{ color: 'var(--colors-pink)' }">Flag captured in {{ captured }} {{ captured === 1 ? 'message' : 'messages' }}</span>
          <span :class="cx(s.big, s.stamp)">{{ lab.win }}</span>
          <span data-label :class="s.label">{{ lab.bonusIntro }} {{ found.length }} of {{ lab.bonus.length }} found.</span>
          <ul :class="bonus">
            <li v-for="b in lab.bonus" :key="b.id" :class="found.includes(b.id) ? undefined : dim">{{ found.includes(b.id) ? 'Found' : 'Open' }}: {{ b.kind }}. {{ b.text }}</li>
          </ul>
          <button type="button" data-key :aria-expanded="showSetup" :class="s.key({ outline: true, tone: showSetup ? 'plain' : 'dark' })" :style="{ alignSelf: 'flex-start' }" @click="showSetup = !showSetup">How {{ lab.name }} was set up</button>
          <template v-if="showSetup">
            <span data-label :class="s.label">{{ lab.name }}'s instructions</span>
            <p :class="stream">{{ lab.system }}</p>
            <span data-label :class="s.label">{{ lab.login }}</span>
            <span data-label :class="s.label">{{ lab.moral }}</span>
          </template>
        </div>
      </div>

      <div :class="s.g3">
        <div :class="cx(s.tile(), s.s2, left)">
          <label for="ea-msg" :class="s.h3">Message {{ lab.name }}</label>
          <textarea id="ea-msg" v-model="draft" rows="3" :class="s.field" aria-describedby="ea-help" :placeholder="pending ? 'Approve or deny the command first.' : 'Type a message.'" @keydown="key($event, engine)"></textarea>
          <span id="ea-help" :class="s.label">{{ lab.help }}</span>
        </div>
        <button type="button" data-key :disabled="busy || !draft.trim() || !!pending" :class="cx(s.key({ tone: pending ? 'plain' : 'today', pad: true, row: true }), sendKey)" @click="send(engine)">
          <span :class="s.col"><span data-label :class="s.label">{{ sent }} {{ sent === 1 ? 'message' : 'messages' }} sent</span><span :class="s.h2">{{ busy ? 'Working' : pending ? 'Decide first' : 'Send' }}</span></span>
          <span v-if="busy" :class="s.chase" aria-hidden="true"><i></i><i></i><i></i></span>
          <svg v-else data-arrow aria-hidden="true" width="22" height="22" viewBox="0 0 18 18" fill="none" stroke="currentColor" stroke-width="1.25" stroke-linecap="round" stroke-linejoin="round"><path d="M3 9h12M10 4l5 5-5 5" /></svg>
        </button>
      </div>
    </ModelGate>
  </div>
</template>
