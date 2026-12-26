<script setup lang="ts">
import { css } from 'styled-system/css';
import * as s from '@/console/styles';

const box = css({
  '& > summary::-webkit-details-marker': { display: 'none' },
  '& > summary [data-hide]': { display: 'none' },
  '&[open] > summary': { mb: '18px' },
  '&[open] > summary [data-hide]': { display: 'inline' },
  '&[open] > summary [data-show]': { display: 'none' },
  '& > :last-child': { mb: 0 },
});
</script>

<template>
  <details :class="box">
    <summary data-key :class="s.key({ outline: true })"><span data-show>Show spoilers</span><span data-hide>Hide spoilers</span></summary>
    <slot />
  </details>
</template>
