<!-- Repository guide for AI coding assistants and contributors. -->

# Legumista — repository guide

**Legumista is an MCP server for legume genomics.** It serves a resident snapshot (downloaded at startup) of the
[LIS Data Store](https://data.legumeinfo.org) catalog, InterMine queries against the LIS
mines, scholarly literature search and full-text read, NCBI datasets/EDirect, and a
samtools/bcftools/tabix suite — to any MCP-speaking client. `legumista mcp` is the only
command. [`README.md`](README.md) covers connecting a client, [`docs/tools.md`](docs/tools.md)
the tools, and [`docs/self-hosting.md`](docs/self-hosting.md) running and configuring a server.

The repository used to also hold an agentic research pipeline (crawl → corpus → ideation)
that drove these same tools from an internal loop. That is gone; the tools now have
exactly one consumer, the MCP server. If you find a reference to `legumista research`, a
`legumista.yml` project file, or a phase prompt, it is stale — delete it.

## Layout

- `legumista_cli.py` — the `legumista` entry point. One command, `mcp`.
- `config.py` — what the server needs: `WORKSPACE` (the sandbox root for local file
  arguments), `contact_email()` (the scholarly-API polite-pool mailto), `user_agent()`
  (every outbound request's User-Agent, carrying the version `pyproject.toml` sets), and
  `tools_spec()` (the served MCP `instructions`). Environment-driven; no config file.
- `legumista_agent/` — the tools, one module per family:
  - `tool.py` — the `Tool` dataclass every tool is built from (name, description,
    JSON-schema parameters, `read_only`, async `run(args)` returning `str` or
    `results.ToolOutput`, optional per-call `writes(args)` classifier).
  - `mcp_server.py` — the FastMCP bridge. Assembles every family's tools and serves them,
    sending failures with `isError: true`.
  - `request_log.py` — HTTP only: the `[req]` line per request, replacing uvicorn's
    access log. `mcp_server.http_options` installs it, with `GET /health` and the
    session idle timeout (`LEGUMISTA_SESSION_IDLE_TIMEOUT`, default 7 days).
  - `results.py` — result conventions every tool uses: `fail`, `count_phrase`,
    `SourceSummary`.
  - `pubstatus.py` — DOI retraction and existence status (Crossref, then doi.org).
  - `tools_verify.py` — `verify_ids`.
  - `tools_catalog.py` — owns the catalog (`lis_survey`, `lis_lineage`, and the
    `CatalogController` the LIS tools read through).
  - `catalog_source.py` — where `catalog.json` comes from: the published URL, the
    on-disk cache, conditional GETs, and the background poller.
  - `webhook.py` — `POST /catalog/refresh`, authenticated with GitHub's HMAC scheme.
  - `tools_lis.py`, `tools_mine.py`, `tools_native.py`, `tools_local.py`, `tools_pysam.py`.
  - `_pysam_worker.py` — runs one htslib operation (a `samtools`/`bcftools` call, or a
    `fasta_fetch`/`tabix_query` read) in a child process for `tools_pysam` (standalone:
    stdlib + pysam only).
  - `egress_proxy.py` — the loopback proxy every worker's HTTP goes through; refuses
    non-public destinations on every connection, redirect hops included.
  - `genes.py` — gene selectors (`ids`, `region`, `family`, `translate_to`): a gene list
    by definition, resolved on every call; nothing is stored, so nothing needs a session.
  - `tools_extract.py` (`extract_features`), `tools_browser.py` (`jbrowse_link`, `gcv_link`),
    `tools_report.py` (`report_data_issue`, served only with `--allow-report` and a
    GitHub App; it authenticates only as that App).
- `legumista_assets/prompts/tools_native.md` — the tool-use doctrine served as the MCP
  server's `instructions`. Package data; editing it changes what every client is told.
- `compose.yaml` / `.env.example` — the deployment path: builds the image from the
  checkout and runs it as an HTTP server. `.env` is gitignored (it holds the webhook
  secret); the compose file is meant to be used unedited.
- **The catalog is not in this repository.** It is a build artifact of
  [LIS-autocontent](https://github.com/legumeinfo/LIS-autocontent)'s `populate-catalog`,
  published as a release asset and downloaded at startup (`LEGUMISTA_CATALOG_URL`), then
  cached. `LEGUMISTA_CATALOG_PATH` pins the server to a local file — useful offline. The
  pin is never discovered from the cwd or checkout root: by default those are the
  workspace the write tools can write into.

## Working in this repository

- **Every tool is a `Tool`.** Adding one means appending to the relevant `*_tools()`
  factory; the MCP server picks it up with no registration step. `read_only` becomes the
  MCP `readOnlyHint` annotation, so set it honestly.
- **Read vs write.** Read-only is the default everywhere. Write-capable tools declare a
  per-call `writes(args)` classifier, because a dispatcher like `samtools` reads on `view`
  and writes on `sort`. The MCP server has no permission gate, so `--allow-write` is the
  only control: without it, write subcommands fail closed — and those tools are then
  advertised as read-only, because they cannot write (`bio_tools` sets `read_only` from
  the flag). `LEGUMISTA_DEPLOYMENT=public` is the one deliberate exception: it advertises
  every tool as read-only so a public host's users are not prompted, and the server's own
  checks stand in (a confirmation dialog before any issue is filed; the sandbox and caps
  for files). The default is honest hints. For the dispatchers a read is
  an **allowlist** (`_SAM_SPEC`/`_BCF_SPEC` in `tools_pysam.py`: each read subcommand's
  side-effect-free options, from the bundled CLI source); anything not listed is a write.
  Never turn it back into a denylist of output flags — `view -U`, `fastq -1` and getopt
  abbreviations like `--out` all slipped past one.
- **Local paths are sandboxed.** Every local file argument passes `_sandbox_path`
  (`tools_native.py`), which confines it to `config.WORKSPACE`, refuses dotfiles,
  secret-like names and the server's own catalog/cache, and rewrites to absolute. Its
  consumer is `tools_pysam`. Do not bypass it when adding a tool that takes a path.
  htslib's `##idx##` syntax hides a second path inside one token, so it is refused.
  Every htslib operation runs in a `_pysam_worker.py` child process, with a timeout, a
  file-size rlimit, and htslib's scratch directory as cwd, so a bare name the guard
  could not recognise as a path never resolves against the workspace or the launch
  directory. That cwd is keyed by the call's remote URLs (`_worker_cwd`), because htslib
  reuses a cached index by filename alone. **Never open a remote file with pysam in the server process:** libcurl
  follows redirects and resolves hosts itself, so only the egress proxy, which the
  workers' environment names, can keep it off private addresses.
- **No metadata HTTP to data.legumeinfo.org.** The `lis_*` tools answer metadata
  questions from `catalog.json`, never by crawling the store. What the server still reads
  there is *data*, each at a URL the catalog supplies:
  - whole files: an annotation's gene-models BED and synonym file (`lis_gene`, selectors),
    its gene family assignment files (`family` selectors, cross-species `translate_to`),
    synteny block files (`lis_synteny`), and a genome's `.fai` (the `ncbi` selector's
    sequence-length check);
  - indexed regions, through the htslib workers: GFF3 gene rows (gene span and
    description), protein FASTA indexes (protein length), and whatever `fasta_fetch`,
    `tabix_query`, `samtools`, `bcftools` and `extract_features` are asked to read.

  Keep it that way: a metadata question the catalog cannot answer is a catalog bug, to be
  fixed in LIS-autocontent.
- **A failure is not a finding.** Return `results.fail(...)` when a tool could not
  answer. Never catch an exception and fall through to an empty or "none found" answer.
  `grep -rn -A1 --include='*.py' -E '^\s*except\b.*:' legumista_agent/ | grep -E
  '^[^:]+-[0-9]+-\s*pass\s*$'` lists every swallowed exception; the only one left is the
  CA-bundle fallback in `tools_pysam.py`, a configuration default rather than an answer.
- **Never present a cap as a total.** Any list that can be truncated is described with
  `results.count_phrase`.
- **Names go through `resolve_taxon`.** No tool splits a taxon string by hand.
- **Model-facing text follows one standard**: see [Model-facing text](#model-facing-text).
- **Producers derive, consumers are dumb.** Anything that can be computed once at
  catalog-build time belongs in LIS-autocontent, not here — LIS-autocontent's output feeds
  other projects too, so deriving it here would duplicate the logic in the wrong place.
- **A refresh must never be able to take the tools down.** `tools_catalog.refresh()`
  downloads, validates, and builds a new controller *before* rebinding the live one; every
  failure path leaves the previous catalog serving. If you touch that ordering, the tests
  that guard it are `test_a_bad_publish_does_not_clobber_a_good_cache` and
  `test_a_failed_refresh_keeps_serving_the_previous_catalog`.
- **The refresh webhook fails closed.** No `LEGUMISTA_WEBHOOK_SECRET`, no route. Keep it
  that way: it is the only endpoint that acts on an unauthenticated request's say-so, and
  the signature check must stay constant-time.
- **One command, one package.** Everything is a subcommand of `legumista` (the only
  `[project.scripts]` entry) — there is deliberately no separate server binary. A client
  launches it via `uvx legumista mcp`, described in [`server.json`](server.json) for the
  official MCP Registry (name `io.github.legumeinfo/legumista`, verified by the
  `mcp-name:` marker in the README); the `Dockerfile` covers the container channel and
  additionally bakes in the NCBI CLIs and DSCensor, and `compose.yaml` runs it.
  `tests/test_distribution.py` keeps these in sync — notably `server.json`'s version must track `pyproject.toml`, so bump
  both on a release.

## Model-facing text

A design decision, applying to everything a model reads: the served instructions, tool and
parameter descriptions, and tool output.

- **Purpose.** Legumista is an efficient means for AI models to help themselves, not a
  tutor. Assume a capable consumer that makes its own decisions. Supply what it cannot
  know (LIS's data, conventions and traps) and leave the reasoning to it.
- **Style.** Clear and terse. No explanations of general biology or bioinformatics, which
  a capable model already has.
- **Identifiers are written as patterns, never as real values**:
  `<abbrev>.<strain>.gnmN.annN.<name>`, `<contig>:<start>-<end>`, `LOC<number>`. A model
  copies what it is shown: real example IDs turned up in calls (a marker ID in 11 runs of
  questions about other things) and in answers (a made-up soybean ID built from a peanut
  example). A copied pattern fails visibly instead of returning a real but unrelated
  record, and no answer can leak into the tools through an example. Where a pattern cannot
  show a convention, show a fragment that is not a whole identifier (`glyma`, `Gm12`,
  `…annN.<rest>`). Other examples are legume ones (`Glycine max`, a soybean trait), never
  generic ones (Homo sapiens, E. coli, `chr1`), which distract.
- **Each kind of text has one place.**
  - `prompts/tools_native.md`, served as `instructions`: where to start (a table naming
    every tool), the LIS conventions a model cannot know, how to read a result, and the
    per-family detail (argument forms, what a reply means), most consequential first,
    under a size budget. It is sent once and held all session. Clients differ in how much
    they pass on (Claude Code cuts it at 2,048 characters), which is why the order
    matters and why nothing essential lives only here.
  - Tool descriptions, which reach the model in every client: what the tool returns,
    and the traps a capable model could not infer. No `Args:` lists the schema already
    carries, no internals, no promotion.
  - Tool output: what the result means, its scope and its caveats, where they apply.
- **Next-step hints.** The model decides what to do next. A tool's output gets a hint
  only when the hint carries something the model could not otherwise know, and has
  little potential to mislead; a hint that is only marginally useful is left out. State
  a fact (which tool reads this file) rather than direct a step. Never repeat the
  routing table, and never guess a cause: a miss reports what was checked, not a theory
  of why. Every `lis_gene` miss once suggested the name might be from another assembly,
  and that guess sent an agent asking for "CHS" through collection after collection.
- **No case studies.** Examples illustrate a convention, never an answer: don't put
  findings from a real investigation (a gene's identity, a count, which paralog is which)
  in model-facing text, where they bias the next model asked the same question.
- **Enforced by `tests/test_assets.py`**: the instructions name every served tool, name
  no tool that isn't served, and stay within their budget. A new tool needs a row in the
  instructions' table and its detail in the instructions' section for its family.

## Contributing

- **Dev install:** `pip install -e . pytest` (Python ≥3.11).
- **DSCensor** is not on PyPI yet. Point `LEGUMISTA_DSCENSOR_PATH` at a checkout of the
  `legumista-interop` branch of `legumeinfo/microservices` (the `dscensor/` subdirectory);
  without it the `lis_*` tools report the catalog as unavailable rather than failing.
- **Tests:** `python -m pytest -q` (suite in `tests/`). Every test is offline, and
  `tests/conftest.py` enforces it: a test that opens a TCP connection or resolves a
  hostname fails.
- **CI:** `.github/workflows/ci.yml` runs the tests on Python 3.11 and 3.12, with FastMCP
  4.2.7 or later (4.x), with a DSCensor checkout, for every push and pull request. Keep
  them green.
- **Evaluations:** `evals/` measures answer quality with a real model (see
  `evals/README.md`). It is not part of the test suite.
- Licensed MIT (see [`LICENSE`](LICENSE)).
