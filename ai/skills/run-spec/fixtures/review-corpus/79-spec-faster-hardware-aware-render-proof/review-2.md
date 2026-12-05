## Hygiene
- none
COUNT: 0

## Security
- none
needs-human:
- none
COUNT: 0 blocking, 0 needs-human

## UX/AIX
- none
deferred-to-build: none
COUNT: 0

## Standards
- none
COUNT: 0 proven, 0 unproven

## Design
- none
COUNT: 0 proven, 0 unproven

## Acceptance
recipe: .claude/skills/verify-estudio/ — feature map entries: none
- [PASS] "As a Criadora, I want the final video ready sooner after I approve a version, so that I post on the day I planned." — `node scripts/test-env.mjs run -- node ...
- [PASS] "As a Criadora with an NVIDIA card, I want renders to use it, so that long Vídeos finish faster." — `node scripts/test-env.mjs run -- node <STATE>/verify-2/probes/narrado-render.mjs` (RTX ...
- [UNVERIFIED] "As a Criadora on a Mac, I want renders to keep using the Mac's own video encoder, so that nothing gets slower for me." — `node scripts/test-env.mjs run -- node --test --test-concurrency=1 tests/aceleracao.test.mjs` → `✔ on a Mac, Remotion encodes through VideoToolbox, which every Mac has, so nothing is probed` (B: platform injected, no Mac render), needs: a Mac with an Estúdio to render through the ...
- [UNVERIFIED] "As a Criadora on Windows, I want the faster bundler to work on my computer too, or not be used there, so that no render breaks on Windows." — `powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$(wslpath -w <STATE>/verify-2/probes/windows-comandos.ps1)"` (Windows Node) → the still is answered `... still src/index.ts minha-empresa-dica-rapida ... --frame=20 --rspack`; no Windows render ran here, ...
- [FAIL] "As the maintainer, I want the per-stretch alignment measured on several voices before it replaces the whole-track alignment, so that ADR 0012's single timing source stays trustworthy." — `node scripts/check.mjs` (run twice) → `✖ spike #58's reading by pt-BR-ThalitaMultilingualNeural, cut into the stretches the studio plans and aligned stretch by stretch, keeps its word start errors within the spike's ...
- [FAIL] "`node scripts/check.mjs` passes." — `node scripts/check.mjs` → `FAIL tests` (tests 1539, pass 1533, fail 1: `✖ spike #58's reading by pt-BR-ThalitaMultilingualNeural, cut into the stretches ... p90 start error 0.109 s against the spike's 0.095 s`), `ok typecheck`, `ok split layouts`, `ok plugin structure`, `ok wiki and raw`, exit 1; the run before it failed the same test at 0.136 s (A)
- [FAIL] "On three voices (one Gemini, Piper, one Microsoft neural), per-stretch alignment's p90 word start error is no worse than the whole-track alignment's; the table is in the PR. If any voice is worse, the ticket stops and reports without switching." — reopens dismissal A2: its own commands still show the criterion unmet. `gh pr view 103 --repo rodrigorjsf/studio --json headRefOid,body -q '.headRefOid, .body' | ...
- [FAIL] "`node scripts/check.mjs` passes." — `node scripts/check.mjs` → `FAIL tests` (fail 1: `✖ spike #58's reading by pt-BR-ThalitaMultilingualNeural, cut into the stretches ... p90 start error 0.109 s against the spike's 0.095 s`), the four other steps `ok`, exit 1 (A)
scope-creep:
- plugin/estudio/mcp/review-copy.mjs:68 a render whose reduced review copy cannot be encoded is now uploaded to Gemini as it is (`upload: "original-copy-failed"`), where #88 absorbed refusing it as `unexpected` before anything is uploaded; no criterion asks for uploading the full render on an encode failure
HEAD: d5c3720
COUNT: 5 blocking, 2 unverified

