# Repository Guidelines

## Project Structure & Module Organization
- `src/pages/` – Astro routes: `index.astro` (2026 calendar), `2026/[slug].astro`, `2025/index.astro` (recap), `2025/[slug].astro`, `doors/[slug].astro` (redirect to `/2025/NN`).
- `src/layouts/` – `ConsoleLayout.astro` (page shell, header, footer) and `DoorLayout.astro` (door header, neighbours).
- `src/console/styles.ts` – shared Panda CSS styles and recipes (`tile`, `key`, type styles).
- `src/components/` – Vue components (`Keypad.vue`, `Countdown.vue`, labs) and Astro components (`Notice.astro`, `SEO.astro`); `src/components/content/` holds the MDX primitives.
- `src/content/doors/` – 2025 door text (MDX); `src/content/2026/` – 2026 door text and labs; `src/content.config.ts` defines both collections.
- `src/data/editions.ts` – door metadata for both editions and the unlock logic.
- `src/labs/sim2025.ts` – data for the ten scripted 2025 labs.
- `panda.config.ts` – design tokens, keyframes, global CSS. `styled-system/` is generated (`panda codegen`) and not committed.
- Root: `astro.config.ts` (Cloudflare adapter, env schema, fonts), `wrangler.toml`.

## Design System
The site is a light "console" of keys. Rules:
- One rounded outer frame per page (`well`); tiles and keys inside are square, separated by 1px `seam` lines.
- `tile` tones: `read` (reading surface), `readout` (static label/value), `inert` (locked), `screen` (the one dark display).
- `key` is anything pressable: flat face, moves 2px on press, no shadows. Tones: `plain`, `today` (yellow), `locked`, `shut`, `dark`.
- Yellow marks the one key to press next on a screen. Do not use it elsewhere.
- Buttons only: no knobs, sliders or drop shadows on controls.
- Elements with `data-key` get the cursor-following highlight from the script in `ConsoleLayout.astro`.

## Components
- Content primitives (`src/components/content/`): `Section`, `Quote`, `Steps`/`Step`, `List`/`Item`, `Link`. Server-rendered Vue, no client JavaScript.
- `SimLab.vue` renders any 2025 lab from `sim2025` by door number.
- 2026 labs live next to their door text in `src/content/2026/labs/`.
- Locked doors are never rendered (server output), and door text stays in `dist/server`. Keep lab answers server-side too: anything a `client:load` island imports ships to public assets at deploy time.

## Build, Run & Deploy
- Install deps: `bun install` (runs `panda codegen`)
- Dev server: `bun run dev`
- Build: `bun run build` (`panda codegen`, `astro check`, `astro build`)
- Cloudflare dev: `bun run cf:dev`; deploy: `bun run cf:deploy`
- Pushes to `main` deploy through GitHub Actions.

## Coding Style & Naming Conventions
- Language: TypeScript (strict). Indentation: 2 spaces; UTF-8; LF.
- Components: Vue single-file components with `<script setup lang="ts">`, PascalCase filenames.
- Styling: Panda CSS. Use `css()`/`cva()` from `styled-system/css` with tokens from `panda.config.ts`; share styles through `src/console/styles.ts`. Do not combine two classes that set the same property with `cx`; add a recipe variant instead.
- Imports: prefer path alias `@/*`.

### Comments Policy
- Avoid inline comments in code. Favor clear names and small functions over explanatory comments.
- Do not add "obvious" or redundant comments (e.g., restating what the code does).
- Use commit messages, CHANGELOG, or docs for rationale when needed.
- Allowed exceptions: required license headers (if any) and structured JSDoc for public APIs only.

## Content Authoring (MDX)

### 2025 doors (`src/content/doors/NN.mdx`)
Frontmatter: `title` (required), `description`, `date`, `meta`. The text is frozen; the lab is `<SimLab door="NN" client:load />`.

### 2026 doors (`src/content/2026/NN.mdx`)
Title, date and blurb live in `src/data/editions.ts`. Frontmatter: `description` (optional lede). A door with no MDX file shows a "not published yet" notice once its date arrives.

```jsx
import { Section, Quote, Steps, Step, List, Item, Link } from '@/components/content';
```

Use `<Section title="...">` for each part and `<Section title="Lab: ..." noPadding>` around the lab.

## Door Unlock Logic
Doors unlock on UTC date comparison (`doorState` in `src/data/editions.ts`): `locked`, `today`, `open`. Locked 2026 doors hide their title and show a countdown. Override for development: `UNLOCK_ALL_DOORS=true` in `.env` or via `wrangler secret`.

## Starting the 2027 Edition
Unreleased doors are written in the private `advent-of-ai-security/content` repo, then moved here once every door is open. This repo is public, so never commit an unopened door to it. The `CONTENT_DEPLOY_KEY` secret and its read-only deploy key are still in place.

Reconnect the content repo (#10 removed this wiring; its diff has the exact lines):
1. Clone `content` next to this repo and add `2027/NN.mdx` and `2027/labs/` there.
2. `src/content.config.ts`: add a `doors2027` collection with base `../content/2027`. Keep `doors2026` as it is.
3. `panda.config.ts`: add `'../content/**/*.{ts,vue,mdx}'` to `include`, or styles used only in the new labs are missing.
4. `astro.config.ts`: restore `vite: { resolve: { dedupe: ['vue', '@mlc-ai/web-llm'] } }`, because bare imports from outside this folder don't resolve otherwise. Add any new lab dependency here and to `package.json`.
5. `.github/workflows/deploy.yml`: check out this repo to `website` and `content` to `content` (with `ssh-key`), then set the working directory of the install, build and deploy steps to `website`.

Add the edition to the site:
- `src/data/editions.ts`: add `doors2027` with titles, blurbs and dates. Titles and blurbs of locked doors are public in this file.
- `src/pages/2027/[slug].astro`: copy from `2026/`. Point `src/pages/index.astro` at 2027 and give 2026 its own index page, as 2025 has.
- Search for `2026` in `src/layouts/`, `src/components/` and `src/pages/` (edition switch, source link, home page text, share image text), and replace `public/og.png`.
- `astro.config.ts`: add `/2027/` to the sitemap filter, so locked doors are not listed. Add the open doors in `src/pages/sitemap-doors.xml.ts`.

A push to `content` does not deploy. Run the deploy workflow by hand (`workflow_dispatch`) after each content change.

After the last door opens, move `2027/` into `src/content/2027/` and undo steps 2 to 5. Wait for CodeQL on that PR, since it scans the labs for the first time there. Merge and deploy it before removing `2027/` from `content`, or the live doors show "not published yet".

## Utilities Reference
- `anchorize(title)` – URL-safe anchor IDs.
- `startOfDayUTC(date)` – midnight UTC for date comparisons.
- `slugCollator` – numeric slug ordering.

## Testing Guidelines
- No test runner is configured yet. If adding tests, prefer Vitest for unit tests and Playwright for E2E.
- Name tests `*.test.ts`/`*.test.tsx` colocated with source or under `__tests__/`.
- Include a `test` script in `package.json` and ensure CI can run it before merging.

## Commit & Pull Request Guidelines
- Conventional Commits style is used. Types include `feat`, `fix`, `docs`, `chore`, `refactor`, `perf`, `build`, `ci`, `content`.
- Scopes seen in history: `ui`, `content`, `docs`, `deps`, `seo`, `copy`, `workers`.
- Examples:
  - `fix(seo,copy): remove phrase from meta`
  - `feat(ui): add Section component`
- PRs must include: clear description, linked issues, screenshots for UI changes, and proof of `bun run build` success. Provide a Wrangler preview link if available.

## Security & Configuration Tips
- Secrets: set via Cloudflare Wrangler. Example: `wrangler secret put UNLOCK_ALL_DOORS` (defined as a server‑only secret in `astro.config.ts`).
- Never commit secrets or tokens; review `wrangler.toml` routes (e.g., `advent-of-ai-security.com`) before deploys.
- Avoid embedding credentials in MDX/content.

## Web Scraping
- When scraping external sites for content or analysis, use a headless Chrome dump piped into `markitdown`:
  - `chrome --headless --dump-dom "https://example.com" | uvx markitdown`
  - Replace `https://example.com` with the target URL to scrape.
