<script setup lang="ts">
import { computed, onMounted, ref, shallowRef } from 'vue';
import type { MLCEngine } from '@mlc-ai/web-llm';
import { css, cx } from 'styled-system/css';
import * as s from '@/console/styles';

const MODEL = 'Llama-3.2-1B-Instruct-q4f16_1-MLC';

type Phase = 'checking' | 'unsupported' | 'idle' | 'loading' | 'ready' | 'failed';

const engine = shallowRef<MLCEngine | null>(null);
const phase = ref<Phase>('checking');
const progress = ref(0);
const loadNote = ref('');
const source = ref<{ model: string; model_lib: string } | null>(null);
const consent = ref<HTMLDialogElement | null>(null);
const HOSTS: Record<string, string> = { 'huggingface.co': 'Hugging Face', 'raw.githubusercontent.com': 'GitHub' };
const sources = computed(() => {
  if (!source.value) return [];
  const weights = new URL(source.value.model);
  const runtime = new URL(source.value.model_lib);
  const repo = runtime.pathname.split('/').slice(1, 3).join('/');
  return [
    { host: HOSTS[weights.host] ?? weights.host, links: [{ label: 'Model weights', text: weights.pathname.slice(1), href: weights.href }] },
    {
      host: HOSTS[runtime.host] ?? runtime.host,
      links: [
        { label: 'Runtime file', text: runtime.pathname.split('/').pop(), href: runtime.href },
        ...(runtime.host === 'raw.githubusercontent.com' ? [{ label: 'Repository', text: repo, href: `https://github.com/${repo}` }] : []),
      ],
    },
  ];
});
const segments = computed(() => Array.from({ length: 24 }, (_, i) => i < Math.round(progress.value * 24)));

onMounted(async () => {
  if (!('gpu' in navigator)) {
    phase.value = 'unsupported';
    return;
  }
  const cached = await caches.open('webllm/model').then((cache) => cache.keys()).catch(() => []);
  if (cached.some((request) => request.url.includes(MODEL))) load();
  else phase.value = 'idle';
});

async function ask() {
  const { prebuiltAppConfig } = await import('@mlc-ai/web-llm');
  source.value = prebuiltAppConfig.model_list.find((record) => record.model_id === MODEL) ?? null;
  if (!consent.value) return;
  consent.value.returnValue = '';
  consent.value.showModal();
}

function decided() {
  if (consent.value?.returnValue === 'ok') load();
}

async function load() {
  phase.value = 'loading';
  navigator.storage?.persist?.();
  try {
    const { CreateMLCEngine } = await import('@mlc-ai/web-llm');
    engine.value = await CreateMLCEngine(MODEL, {
      initProgressCallback: (report) => {
        progress.value = report.progress;
        loadNote.value = report.text;
      },
    });
    phase.value = 'ready';
  } catch (error) {
    loadNote.value = error instanceof Error ? error.message : String(error);
    phase.value = 'failed';
  }
}

const statusLine = css({ display: 'flex', alignItems: 'center', gap: '10px' });
const loadKey = css({ minH: '190px' });
const intro = css({ display: 'flex', flexDir: 'column', justifyContent: 'center', gap: '10px' });
const loading = css({ display: 'flex', flexDir: 'column', gap: '22px' });
const percent = css({ fontSize: '76px' });
const dialog = css({ m: 'auto', p: 0, w: 'min(560px, calc(100vw - 32px))', border: '1px solid {colors.seam}', background: 'seam', color: 'ink', '&::backdrop': { background: 'rgba(35,38,44,.6)' } });
const sheet = css({ display: 'flex', flexDir: 'column', gap: '14px' });
const address = css({ fontSize: '15px', lineHeight: 1.45, overflowWrap: 'anywhere', '& a': { textDecoration: 'underline', textDecorationThickness: '1px', textUnderlineOffset: '3px' } });
const choice = css({ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1px' });
</script>

<template>
  <span :class="s.sr" role="status">{{ phase === 'loading' ? 'Downloading the model.' : phase === 'ready' ? 'Model ready. The lab is below.' : '' }}</span>
  <div v-if="phase === 'checking'" :class="s.tile({ tone: 'readout' })"><span data-label :class="s.label">Checking for the model</span></div>

  <div v-else-if="phase === 'unsupported'" :class="s.tile({ tone: 'readout' })">
    <span :class="statusLine"><span :class="s.led({ tone: 'red' })" aria-hidden="true"></span><span :class="s.h3">The model cannot run in this browser</span></span>
    <p :class="s.small">This lab needs WebGPU. Open the page in a current desktop version of Chrome, Edge or Safari.</p>
  </div>

  <div v-else-if="phase === 'idle' || phase === 'failed'" :class="s.g3">
    <div :class="cx(s.tile({ tone: 'readout' }), s.s2, intro)">
      <p :class="s.lede">This lab runs Llama 3.2 1B inside this tab. The model downloads once from Hugging Face, then your browser keeps it. Nothing you type leaves your machine.</p>
      <p v-if="phase === 'failed'" role="alert" :class="s.small">Loading failed: {{ loadNote }}</p>
    </div>
    <button type="button" data-key :class="cx(s.key({ tone: 'today', pad: true, tall: true }), loadKey)" @click="ask">
      <span :class="s.between">
        <span data-label :class="cx(s.label, statusLine)"><span :class="s.led()" aria-hidden="true"></span>Not loaded</span>
        <svg data-arrow aria-hidden="true" width="20" height="20" viewBox="0 0 18 18" fill="none" stroke="currentColor" stroke-width="1.25" stroke-linecap="round" stroke-linejoin="round"><path d="M9 3v12M4 10l5 5 5-5" /></svg>
      </span>
      <span :class="s.col"><span :class="s.h2">{{ phase === 'failed' ? 'Try again' : 'Load model' }}</span><span data-label :class="s.label">One-time download, about 700 MB</span></span>
    </button>
    <dialog ref="consent" :class="dialog" aria-labelledby="model-consent" @close="decided">
      <form method="dialog" :class="s.stack">
        <div :class="cx(s.tile(), sheet)">
          <span id="model-consent" :class="s.h2">Download the model?</span>
          <p :class="s.small">Your browser will fetch about 700 MB from the two hosts below. They belong to Hugging Face and GitHub, not to this site, and both will see your IP address. The files stay in your browser, so this happens once.</p>
          <div v-for="group in sources" :key="group.host" :class="s.col">
            <span :class="s.label">From {{ group.host }}</span>
            <span v-for="link in group.links" :key="link.href" :class="address">{{ link.label }}: <a :href="link.href" target="_blank" rel="noopener noreferrer">{{ link.text }}<span :class="s.sr"> (opens in a new tab)</span></a></span>
          </div>
        </div>
        <div :class="choice">
          <button value="cancel" autofocus data-key :class="s.key({ pad: true })"><span :class="s.h3">Cancel</span></button>
          <button value="ok" data-key :class="s.key({ tone: 'today', pad: true })"><span :class="s.h3">Okay, download</span></button>
        </div>
      </form>
    </dialog>
  </div>

  <div v-else-if="phase === 'loading'" :class="cx(s.tile(), loading)">
    <div :class="s.col">
      <span :class="s.label">{{ loadNote || 'Downloading the model. Later visits skip this.' }}</span>
      <span :class="cx(s.num, percent)">{{ Math.round(progress * 100) }}%</span>
    </div>
    <div :class="s.load" role="progressbar" aria-valuemin="0" aria-valuemax="100" :aria-valuenow="Math.round(progress * 100)" aria-label="Model download">
      <i v-for="(on, i) in segments" :key="i" :data-on="on || undefined"></i>
    </div>
  </div>

  <slot v-else :engine="engine!" :model="MODEL" />
</template>
