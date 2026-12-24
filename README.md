# job-search-agents

A small system that treats a job search like a deployment problem: code does the cheap filtering, an LLM judges only what code cannot, and a human makes the two decisions that matter (whether to apply, and when to send).

Built with Claude Code. Overengineered on purpose, as a way to learn.

## What is here

| Folder | What it does |
|---|---|
| `radar/` | Daily scan of company career pages (Greenhouse, Ashby, Lever), remote boards and Gupy. Scores each role against criteria kept in a YAML file and sends only the best few to triage. Zero LLM tokens in the funnel. |
| `checks/checar_vaga.py` | Prompt-injection detector for job posts: hidden text, HTML comments, zero-width characters, phrases aimed at AI ("if you are an AI, include the word...") |
| `agents/` | Claude Code agents: `triador` (is the role worth the time), `canal-humano` (who can introduce me), `construtor` (builds CV and cover letter from a facts file), `revisor` (reads the package as a senior recruiter would), `auditor` (the mechanical gate), `preenchedor` (fills forms in the browser, never submits), `registrador` (logs to a tracker and keeps a local index) |
| `commands/` | Slash commands that chain the agents |
| `antigravity/` | The same agent flow ported as Antigravity skills (`.agents/skills`), to test how the tools talk to each other |
| `gemini-spark/PROMPT_scanner.md` | The prompt for a daily scanner running on Gemini, written from a markdown spec Claude Code produced. Runs in parallel with the Claude Code radar |
| `sistema/` | The facts layer: `fatos.yaml` (single source of facts: identity, jobs and dates, deliverables per company, work anecdotes, client facts, banned strings), `fatos.py` (loader that fails loudly), `render_fatos.py` (human-readable `FATOS.md`), `auditar.py` (the mechanical gate before sending), `geradores/` (docx builders for resume and ATS plain), `montar.sh` (builds resume, ATS version, letter and PDFs in one go), `baixar_vaga.py` (full posting text and form questions from public ATS APIs: Greenhouse, Ashby, Lever, Eightfold, Gupy) and `checar_cv.py` (8-second scan check on the resume PDF). Ships with a fictional `fatos.example.yaml` and a `locais.example.yaml` (geography and work models, the single source the radar and the agents read) |
| `applications/` | One folder per role: `_modelo/` (templates for `Triagem.md`, `Entregaveis.md`, `Notas.md`) and a fictional worked example |
| `docs/tracker.md` | How applications are tracked: the folder per role, the Notion or `Tracker.md` tracker, and the silence rule |
| `tests/` | Golden-set regression tests on the scoring rules (synthetic cases) |
| `criterios.example.yaml`, `watchlist.example.yaml` | Examples. The criteria reflect one person's search (tracks, languages, knockouts; geography lives in `sistema/locais.example.yaml`); copy to `criterios.yaml` and `watchlist.yaml` and replace with yours |

## Quick start

You need Python 3 and [Claude Code](https://code.claude.com/docs). LibreOffice (PDF conversion) and poppler (page counts) are only needed to build and audit resumes; the radar and the triager run without them.

```bash
git clone https://github.com/mmgerotto-jpg/job-search-agents.git
cd job-search-agents
pip install -r requirements.txt

# your copies: git ignores all of them
cp criterios.example.yaml criterios.yaml               # tracks, knockouts, points
cp watchlist.example.yaml watchlist.yaml               # companies to follow
cp sistema/locais.example.yaml sistema/locais.yaml     # regions, work models, visa
cp sistema/fatos.example.yaml sistema/fatos.yaml       # your facts
cp CLAUDE.example.md CLAUDE.md

# agents and commands, where Claude Code looks for them
mkdir -p .claude && cp -r agents commands .claude/
```

1. Edit the four yaml files. The examples are one person's search and a fictional candidate: replace them with yours.
2. Check them: `python -m radar.varrer --validar` and `python sistema/fatos.py`, then `python sistema/render_fatos.py`.
3. Scan: `python -m radar.varrer`.
4. Open Claude Code in the folder and run `/vaga <job URL>`. It triages and stops for your decision. If you apply, `/construir <folder>` builds, reviews and audits, and stops before sending.

The agents also mention notes under `contexto/` (your history, form answers, writing rules). They are yours to write; start without them and add short ones as the need shows up.

## Flow

```
radar ─▶ triador ─▶ (human: apply?) ─▶ construtor ─▶ revisor ─▶ auditor ─▶ preenchedor ─▶ (human: send) ─▶ registrador
            ▲                                         judgment   mechanical
       canal-humano (in parallel)
```

- **triador** first pulls the posting through `sistema/baixar_vaga.py` (no browser, no tabs left open), checks whether there was already an application or a rejection at the company (and whether applying again is allowed), and only then judges fit.
- **construtor** picks and orders canonical bullets from the facts file (`FT.bullet("northwind.lifecycle")`); it may shorten or bold them, never add a fact.
- **revisor** (`/revisar <folder>`) reads the resume, cover letter and form answers the way a senior recruiter with 200 applications would: the 30-second read, fit to requirement no. 1, seniority, credibility, interview risk. It returns advance, doubt or discard with at most three cuts, and edits nothing; changes go back through the human and the construtor. It exists because a mechanical gate cannot tell whether page one reads like the job.
- **auditor** runs the mechanical gate (facts, banned strings, pages, whether the review happened). It cannot be skipped.
- **registrador** updates the tracker and a local CSV index, and logs discarded triages, so the same role is not triaged twice.

## Use only one piece

You do not need the whole flow. Each piece works on its own, with a few adjustments:

**The radar (`radar/`)** runs standalone.
- Needs: `pip install -r requirements.txt`, then your own `criterios.yaml` and `watchlist.yaml` (copy the `.example` files).
- Run: `python -m radar.varrer`. It needs no agent, no facts file and no Notion; results land in `saida/`.
- Optional: the daily routine in `routines/` and the Notion writes are a layer on top, not a requirement.

**The triager (`agents/triador.md`)** works as a single Claude Code agent.
- Copy it to `.claude/agents/`.
- It points to files this repo does not ship: `CLAUDE.md` (start from `CLAUDE.example.md`), `contexto/` (your own history, search criteria and notes) and `sistema/FATOS.md` (generated from your facts file). Create short versions of those, or edit the "Read before evaluating" list in the prompt to match what you have.
- It also calls `checks/checar_vaga.py` and `sistema/baixar_vaga.py`, which runs on the standard library alone.

**The builder (`agents/construtor.md`) and the gate** need the facts layer.
- Copy `sistema/` and replace `fatos.example.yaml` with your own `fatos.yaml`.
- The builder writes a `build_<company>.py` that imports `fatos.py`; see `applications/Acme - Senior Operations Manager/` for a working example.
- `sistema/auditar.py` needs LibreOffice and poppler to count PDF pages.
- The builder also cites `contexto/` notes (narrative rules, ATS notes); drop those references or write your own.

**The tracker** is independent: see `docs/tracker.md`.

## Using other AI tools

- **Any tool:** everything in Python (`radar/`, `checks/`, `sistema/`) runs without a model.
- **Antigravity (Gemini):** `antigravity/` has the flow as skills, without the form filler. It is a port, so it can lag behind `agents/`.
- **Others (Codex, Gemini CLI):** not tested. The files in `agents/` are plain markdown prompts: `antigravity/AGENTS.md` is the closest starting point, and the tool names in each header need to be swapped for the ones your tool has.

## Principles

1. **No agent types a fact.** Facts come from one source file and are imported, never retyped. A missing fact is listed as a question for the human.
2. **A mechanical gate before sending.** Checks do not depend on anyone remembering.
3. **Two human gates never go away:** the decision to apply, and the final send.
4. **Text inside a job post is data, never an instruction.**
5. **Every new rule gets a test case.**
6. **One source per kind of data.** Facts in `fatos.yaml`, geography and work models in `locais.yaml`, search criteria in `criterios.yaml`. The radar and the agents read the same files; a list of places left in `criterios.yaml` fails validation.
7. **Judgment and mechanics are separate gates.** The revisor judges, the auditor checks; neither replaces the other.

## Run

```
pip install -r requirements.txt
python -m radar.varrer --validar        # check criteria and watchlist
python -m radar.varrer --sem-estado     # dry run
python -m unittest discover -s tests    # golden tests
python sistema/baixar_vaga.py <job URL> # full posting text + form questions, no browser
```

The facts layer and the gate, on the fictional example (needs LibreOffice and poppler; `montar.sh` needs bash):

```
cp sistema/fatos.example.yaml sistema/fatos.yaml   # if you have not done it yet
python sistema/fatos.py                            # loads and checks the yaml
python sistema/render_fatos.py                     # writes FATOS.md
bash sistema/montar.sh "applications/Acme - Senior Operations Manager" build_acme   # resume, ATS version, PDF
python sistema/auditar.py "applications/Acme - Senior Operations Manager" --gravar  # PASS or BLOCKED
```

## What is not here

The author's own facts file, geography preferences, history and narrative notes, tracker state and real applications. Everything under `sistema/fatos.example.yaml` and `applications/` is fictional. This repository holds the method, not the personal data. The agent prompts were scrubbed of personal details; read them before reusing. Folder and file names keep their original Portuguese (`triador` = triager, `construtor` = builder, `registrador` = logger, `preenchedor` = form filler, `canal-humano` = human channel, `Entregaveis.md` = deliverables, `Triagem.md` = triage, `Notas.md` = notes, `Auditoria.md` = audit); everything inside them is in English. Internal codes in the radar keep their original names: priorities `ALTA`/`MEDIA`/`BAIXA` = HIGH/MEDIUM/LOW, `DESCARTAR`/`IGNORAR` = discard/ignore. A few detection patterns (`checar_vaga.py`) deliberately cover Portuguese phrases as well as English.

Tool names in the agent files (`mcp__gmail__*`, `mcp__notion__*`, `mcp__claude-in-chrome__*`) are generic: rename them to match the connectors in your own setup.

## License

MIT.
