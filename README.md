# Advent of AI Security

An Advent calendar of the OWASP Top 10 for LLM Applications 2026, live at [advent-of-ai-security.com](https://advent-of-ai-security.com). Ten doors open between 1 and 24 December, each with a lab against Llama 3.2 1B running in the browser via WebGPU. The 2025 edition stays online as a recap.

Built with Astro, Vue and Panda CSS, deployed to Cloudflare Workers.

## Repositories

- `website` (this one): pages, layouts, design system, door metadata and the 2025 doors.
- `content` (private): the 2026 door text and labs. Locked doors are never rendered, so their text stays server-side until they open.

## Setup

Clone `content` next to this repository. Without it, 2026 doors show "not published yet".

- `bun install`: install dependencies (runs `panda codegen`)
- `bun run dev`: start the dev server
- `bun run build`: `panda codegen`, `astro check` and `astro build`
- `bun run cf:dev` / `bun run cf:deploy`: run on or deploy to Cloudflare

Set `UNLOCK_ALL_DOORS=true` in `.env` to open every door locally.

Content changes need a redeploy (`workflow_dispatch`). See `AGENTS.md` for the design system and authoring rules.

## Feedback

[Start a discussion](https://github.com/orgs/advent-of-ai-security/discussions/new).
