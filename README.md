# {PROJECT_NAME}

> **About this repo** (delete this block in your project)
> Technology-neutral boilerplate for AI-assisted coding projects: a playbook (`AGENTS.md`), a pitfalls cookbook, rule checks (Python 3) and a README template.
> **New project:**
> 1. Copy `AGENTS.md`, `CLAUDE.md`, `README.md`, `backlog.txt`, `changelog.txt`, `.gitignore`, `.gitattributes`, `.github/`, `.githooks/`, `docs/`, `tools/checks/repo_rules.py` and `tools/checks/static_baseline.py` into it.
> 2. Replace every `{PLACEHOLDER}`; delete rules that don't apply; add project rules in the same DO / DON'T / WHY shape.
> 3. Configure the blocks at the top of `tools/checks/repo_rules.py` and `static_baseline.py`; enable the test job in `.github/workflows/checks.yml`.
> 4. `git config core.hooksPath .githooks` (Linux/macOS also: `chmod +x .githooks/pre-commit`).
>
> **Changing this boilerplate:** keep it lean — no placeholder-only files, no work records; a template copied into every project must earn each file.

{One paragraph: what it does, for whom, main value.}

## Requirements

- Toolchain: {version}
- Dependencies: {name — version}
- Platforms/targets: {list}

## Features

- **{Area}**: {capability} — `docs/{DOC}.md` (link it)

## Quick start

1. Get the source.
2. Isolate and install dependencies: {commands}.
3. Create local config from the example (placeholders only; real config stays ignored).
4. Run: `{RUN_COMMAND}`

## Configuration

**Environments:** {dev / test / prod / target}; how the project detects which; resources per environment. Production details as placeholders (`<PROD_ROOT>`, `${DATA_DIR}`).

> **Warning:** {resources never to access without explicit confirmation, and why}

| Setting | Description (+ why, if non-obvious) | Required | Default |
|---------|-------------------------------------|----------|---------|
| `{NAME}` | {…} | Yes/No | {…} |

## Usage

{Commands / endpoints / screens / options by audience. Keep in sync with in-product help.}

## Architecture

```
{project}/
├── {entry point}   # start-up
├── {module}/       # responsibility
├── docs/           # deep dives (index: AGENTS.md)
├── plans/          # open plans (implemented/ = archive)
├── tests/
├── tools/checks/   # repo rule checks, static-analysis baseline
├── .githooks/      # pre-commit
├── AGENTS.md       # playbook
├── .gitignore
├── changelog.txt
└── backlog.txt
```

Principles: single source of truth · one layer per external interaction · assume dependencies fail · integrity before features · context-rich errors · constants, not magic numbers.

State and data: {owners, flow, retention}.

## Testing

`{TEST_COMMAND}` only. Default scope: {…}; slow/live tiers: {how}.
Repo checks: `python tools/checks/repo_rules.py`, `python tools/checks/static_baseline.py`.

## Contributing

Branch → follow [AGENTS.md](AGENTS.md) → tests and checks → docs + changelog → review.

## Troubleshooting

**{Symptom}:** {check 1} → {check 2} → {fix}

Logs: `{path}`. Known issues: `backlog.txt`. Reports include: errors, repro steps, expected vs actual, sanitised config.

## License / History

{license}

Change history: `changelog.txt` (newest first). Roadmap, ideas, known issues: `backlog.txt`. Both are maintained by the playbook workflow, not by hand.
