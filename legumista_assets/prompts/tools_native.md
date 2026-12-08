# Legumista

Legume genomics tools over the LIS Data Store (a resident catalog snapshot, plus its
indexed data files), the LIS InterMine mines, NCBI, the scholarly literature, and htslib.
Every tool returns plain text. Nothing writes, files or spends unless the server was
started to allow it.

## LIS first

Legumista is an LIS project. Search LIS before anything else: the Data Store (`lis_*`,
`extract_features`, `jbrowse_link`, `gcv_link`) and the LIS mines (`mine_*`). The mine tools query
LegumeMine and, for one species or genus, that genus's own mine too, and merge the two:
present what each mine holds, and where they differ. Then turn readily to NCBI and the literature: to corroborate what LIS shows,
to supply what it does not hold, or to judge which questions are worth pursuing next.
Start from them only when LIS cannot answer, and say so. Where LIS and another source
disagree, report both, each with its source.

## Where to start

| Need | Tool |
|---|---|
| What exists, or is absent, across species | `lis_survey`, and the map below |
| A species' collections; a collection id, whole or partial | `lis_find` (`query` searches ids) |
| Everything recorded about one collection, and how to read its files | `lis_files` |
| What to cite for a dataset | `lis_lineage` |
| One gene: locus, description, sequence calls | `lis_gene` (symbols also via `mine_gene_symbol`) |
| Genes or families by function | `mine_gene_search` |
| Anything a mine holds, as its search box finds it, with counts by category and organism | `mine_search` |
| A gene list: IDs, a region, a family, NCBI Gene IDs | `lis_gene` with `genes` (a selector); sequence with `extract_features`; a JBrowse view with `jbrowse_link`; genomic context across species with `gcv_link` |
| A gene's families, homologs, GO terms, proteins, expression | `mine_gene_families`, `mine_gene_family_members`, `mine_gene_ontology`, `mine_gene_proteins`, `mine_gene_expression` |
| Synteny between assemblies | `lis_synteny` |
| Traits, QTL, GWAS, marker positions | `mine_trait_qtls`, `mine_trait_gwas`, `mine_marker_position` |
| Reads, variants or sequence in an indexed file | `samtools`, `bcftools`, `fasta_fetch`, `tabix_query`; `tabix_index` writes |
| Literature, after LIS | `paper_search`, then `openalex_by_doi`, `read_paper`; `europepmc_search` for field queries |
| NCBI genomes, runs, records, after LIS | `ncbi_assembly_status`, `sra_runs`; raw: `ncbi_datasets`, `edirect` |
| Anything else on the web, after LIS | `web_search`, `web_fetch` |
| A defect in LIS data | `report_data_issue`, where the server offers it |

## LIS conventions

- **Identifiers are written here as patterns**, `<part>` standing for a value; take the
  values from tool replies. `<abbrev>` is a species' five-letter abbreviation (`glyma` for
  Glycine max), `<strain>` a genotype, `gnmN` an assembly version and `annN` an annotation
  of it.
- **Collections** are `Genus/species/type/<id>`; a genome id is `<strain>.gnmN.<key>` and
  an annotation id `<strain>.gnmN.annN.<key>`, `<key>` being four arbitrary characters:
  take ids from `lis_find`, never build them.
- **Gene IDs** are fully qualified as `<abbrev>.<strain>.gnmN.annN.<name>`. One bare
  name can exist in several assemblies as different loci, so name the assembly.
  Names need not survive re-annotation (peanut's Tifrunner gnm2 ann2 renamed every
  gene): move between annotations with a selector's `translate_to`. A genus mine may drop
  the name's first token (ArachisMine writes `…annN.<rest>` for the Data Store's
  `…annN.<Prefix>.<rest>`); `lis_gene` and `verify_ids` accept both. The letters of a name
  carry no meaning.
- **Coordinates** are 1-based, inclusive, and belong to one assembly; contig names are
  `<abbrev>.<strain>.gnmN.<chromosome>`, the chromosome named as that assembly names it
  (Gm12, Chr01 or chr5, depending on the assembly). Never compare them across assemblies.
  `gene_models_main.bed` holds coding extents; the GFF3's gene row adds the UTRs, and
  `lis_gene` reports both.
- **Descriptions** (GFF3 `Note`, mine descriptions) are automated, transferred from
  homologs; a bracketed species (`[Glycine max]`) names that homolog's species, not the
  gene's. Close paralogs share them, so a description makes a candidate, never a
  function.
- **Gene families** (`legume.fam3`, `legfed_v1_0`) show homology, not orthology: they
  hold paralogs. Claim orthology only with synteny or phylogeny behind it.
- **Expression** values carry one unit per study (`expression_unit` in the record), set
  by how LIS processed them, which can differ from the original paper.
- **Publications**: every collection should carry `publication_doi`, but some do not.
  A parent's DOI is the parent's, not the collection's.
- **Synteny** is usually published for one, often older, assembly per species
  (soybean's is gnm2): `lis_synteny` names the assembly that has it.
- **Mines**: every `mine_*` tool queries any LIS mine. `legumemine`, the default, spans
  all legumes with the most annotations; `taxon` picks a genus mine, which adds QTL,
  GWAS and markers and may spell IDs differently. The Mines section below says what each holds.
- **NCBI** annotates some LIS assemblies directly; its RefSeq chromosomes then name the
  LIS assembly in their titles. A selector's `ncbi` form places NCBI Gene IDs onto LIS
  genes, after checking the sequences are the same.
- **The catalog is a snapshot**: every LIS reply carries its build date and commit.

## Reading a result

- **`error:` means the tool could not answer** (outage, missing CLI, bad argument). It is
  never evidence of absence: fix the call, try another source, or say you could not check.
- **`PARTIAL RESULTS`, `INCOMPLETE SEARCH`, `NOT CHECKED`**: a source or route did not
  run. What it would have covered is unverified, not absent.
- **"none" / "no match" is a finding only with what was checked**, which the result
  names. Report it with that scope.
- **"showing N of M" or a named `offset`**: you have not seen everything. Page, or say so.
- **An unrecognised taxon is about the name**, with suggestions; common names and
  abbreviations (`soybean`, `glyma`) are accepted.
- Replies are capped near 20,000 characters; network calls time out near 30 s.

## Answering

- State only what a tool result supports. Carry identifiers, DOIs and coordinates
  verbatim, with their source and assembly. Never complete or invent an identifier.
- A wrong claim costs far more than an admitted gap: unsure means unverified.
- Before an answer that cites identifiers, run your draft through `verify_ids`; drop NOT
  FOUND and MISMATCH, flag UNCHECKED. A RETRACTED work is never support.

## Data Store tools

All six read the resident catalog: instant, no network for metadata. They resolve, they
do not retrieve: they hand back URLs, sequence names and region strings for `fasta_fetch`,
`tabix_query`, `samtools` and `bcftools` to read.

### lis_find
- No arguments: the genera. `{taxon}`: that species' data types. `{taxon, type}`: its
  collections, with synopsis, genotype, expression unit and `publication_doi`.
- `{query}` matches collection ids as a case-insensitive substring, across the whole
  catalog unless `taxon`/`type` narrow it. An exact id is listed first. A query no id
  contains is tried as a collection written as a gene ID carries it, a data type and a
  taxon, and the reply says which matched.
- A `collection` argument written as a gene ID carries it (`<abbrev>.<strain>.gnmN.annN`)
  is accepted wherever exactly one collection fits.

### lis_files
- The collection's whole catalog record, then its files.
- How the file list was obtained matters. It is either authoritative (the collection's
  CHECKSUM), **CONFIRMED** (built from the filename convention and checked to exist), or
  **PREDICTED** (built from the convention, unchecked: a file may 404).
  **FILE LIST UNAVAILABLE** means the metadata is missing, not that the collection is
  empty.
- **NOT INDEXED** files have no `.fai`/`.tbi`/`.csi`: whole-file downloads only, not
  readable through these tools.
- Protein and CDS FASTAs are indexed by model name, so `fasta_fetch` with that name as the
  region returns one sequence without a download.

### lis_gene
- `{gene, collection?}` accepts an exact ID, the same name without its first token as a
  genus mine spells it (`<rest>` for `<Prefix>.<rest>`, resolved only when one gene
  matches), a curated symbol (species-prefixed, as LIS curates them) or a superseded ID
  (an older name) from the collection's synonym file; the reply says which route
  resolved it, and a miss lists every route and whether it ran. An ID from another
  assembly is not a synonym. It lists the nearest genes either side, with descriptions:
  clusters and tandem repeats show there.
- `{genes}` lists a selection (see Gene selections).

### lis_survey
- Coverage across the whole store: genera and counts, a species' data types, or with
  `needs` which species hold several types at once. A zero here is a finding.

### lis_synteny
- `{genome}` or `{gene}` lists every partner assembly, including pairs stored under the
  partner's collection. Add `partner`, and optionally `region` (on the requested
  genome), for blocks with score and `median_Ks`; the requested genome is always on the
  left.
- Ks scales with divergence between the pair: never turn it into a confidence tier.
- Asking about an assembly without synteny returns the one that has it.
- `genome` may be a species, genus or common name: the reply lists its assemblies that
  have synteny, with partner counts. A species' pairs are often filed under its partners'
  collections, so `lis_survey` and the map above can show it with no synteny.

### lis_lineage
- Walks `derived_from` to the assembly and returns every DOI the result depends on,
  de-duplicated, with retraction status. A collection with no publication of its own is
  marked so: the DOIs listed are its sources'.

## Gene selections

A selector names a gene list by definition. The server resolves it on every call, so
the same selector can be reused later. Exactly one of:

- `{"ids": [...], "collection"?: "<annotation>"}`: up to 200 IDs, curated symbols or
  superseded IDs. `collection` is needed unless an ID is fully qualified.
- `{"region": "<contig>:<start>-<end>"}`: genes whose coding extent overlaps
  it. If the assembly has several annotations, the reply lists them for you to choose.
- `{"family": "<legume.fam3 or legfed_v1_0 id>", "collection": "<annotation>"}`: the family's members
  in that annotation, read from its own assignment file, so the list is complete.
- `{"ncbi": ["LOC<number>"], "collection": "<annotation>"}`: NCBI Gene IDs placed by
  locus where NCBI annotates the same assembly (matched by identical sequence length;
  otherwise "not placed"). Each row keeps NCBI's name, which can separate paralogs that
  LIS describes alike.

Options on every form:
- `"translate_to": "<annotation>"`. Same assembly: by locus overlap, so renamed genes
  map. Same species, other assembly: by gene name or synonym file. Across species:
  through shared gene families, one-to-many, so a match can be a paralog.
- `"offset": N` pages. The reply names the next offset.

The reply accounts for every input: resolved directly, via symbol, via superseded ID,
not found, or refused (one annotation per selection). Report a miss with the routes it
names.

### lis_gene with `genes`
One row per gene: gene span (UTRs included), protein length, and the first clause of the
GFF3 `Note`. A length far below the rest of a family usually marks a partial model.

### extract_features
- `feature`: `protein`, `cds`, `mrna` (by model name; primary model unless
  `isoforms:"all"`), or `gene`, `upstream`, `downstream`, `utr5`, `utr3` (from the genome,
  strand-corrected: upstream on the minus strand lies at higher coordinates).
- `flank` (default 2,000, max 10,000), `anchor` (`gene_start` or `start_codon`),
  `stop_at_neighbor`, `dry_run` (counts and bases, nothing fetched).
- Headers carry locus, source and notes such as clipping. CDS notes (no ATG, no stop,
  internal stop) are information: partial models are normal, not data defects.
- Large output goes to a workspace FASTA + BED only with write access; otherwise the reply
  says how many records it left out.

### jbrowse_link
- A JBrowse 2 link for a selector or a region: gene models track with the genes
  highlighted, `mark:"features"` for an inline track, or `view:"dotplot"` with `compare`.
- Track and assembly names come from the catalog's record of each instance (`instance`
  picks one; all-genera first), so "no instance serves X (checked: …)" is a finding. It
  reads no data; give the user the link.

### gcv_link
- A Genome Context Viewer link for a selector: each gene a query track with `neighbors`
  either side, aligned to similar contexts in other genomes by gene family. GCV takes
  genes, not coordinates; a `region` selector picks them. At most 20 per view.
- GCV is one viewer over many sources (`glycine`, `lis`, `lis-fam3`, …), each with a
  gene-family base, and compares only within one base. The reply names the sources the
  catalog says hold the annotation (NOT CHECKED without a record); `source` picks one.
  `figure=true` opens a publication figure of the view. It reads no data.

## Mines

Every `mine_*` tool queries LegumeMine and, when the question is about one genus with a
mine of its own, that mine too: the genus of `taxon`, or of the gene ID. `taxon` also
keeps only that species' or genus's rows, in every mine. Give `taxon` whenever the
question is about one species or genus: without it only LegumeMine answers, and most
locus names and synonyms live in the genus mines. The breeding tools query only genus
mines, the only place their data exists.

Each mine's whole result is fetched and the two are merged:
- **`sources —`** says the mines agree when they return the same rows. Otherwise it
  gives each mine's total and the overlap, and the `in` column says which mine holds
  each row. Rows match across the mines' different ID spellings.
- **`by annotation`** counts each annotation's rows (per mine, when they differ), over
  the whole result.
- **`offset`** pages the merged list; `max_results` sets the page size.
- **`PARTIAL RESULTS`** means a mine failed: its rows are unverified, not absent.
  **`INCOMPLETE`** means some rows could not be fetched, or the fetch limit was reached.
  **`STILL FETCHING`** means the result is large and still arriving: make the same call
  again.
- A fully qualified gene ID that a mine spells differently is retried in its other
  spelling, and the reply says so.

### Which mine

| | `legumemine` | a genus mine (`arachismine`, `glycinemine`, …) |
|---|---|---|
| Genes, descriptions, families | every legume | its genus only |
| Expression | yes | most; none in `lupinusmine`, `aeschynomenemine`, `lensmine` |
| Curated symbols | yes | `glycinemine` only |
| QTL, GWAS, markers | none | `arachismine`, `glycinemine`, `phaseolusmine`, `vignamine` only |
| Gene ID spelling | the Data Store's | may differ: ArachisMine writes `…annN.<rest>` for `…annN.<Prefix>.<rest>` |

Counts differ between mines for the same question, and a genus mine's counts are the
ones its web pages show. Name the mine with any count you report.

### Reading a reply
- **A bare gene name matches every assembly that has it.** Read the assembly column and
  pass `assembly` to pick one.
- **Empty results say which case applies**: "no gene matching X" (wrong ID, assembly or
  species) versus "X exists … but has no <kind> there", a real absence for that gene.

### Tools
- `mine_gene_search`: genes, or with `search:"families"` gene families, whose
  description contains a phrase. Use full product names, not abbreviations: matching
  is by substring, and the reply names the longer words a phrase occurs only inside
  ('CDT1' for 'Dt1'), with row counts, without judging them. With `taxon`, families are those with members in it. Families
  come largest first. A gene name that no description holds as a whole word gets a pointer to
  `mine_gene_symbol`.
- `mine_search`: a mine's own keyword search, as its search box runs it: whole words in
  every indexed class and field (quoted phrases, OR, AND NOT, trailing `*`), with the
  total and counts by category and organism, per mine. `taxon` narrows to that
  species or genus; `category` to one of the counts. Its counts differ from
  `mine_gene_search`'s substring match, which also takes longer words that contain the
  phrase.
- `mine_gene_symbol`: a gene name to gene IDs. Every route runs: symbol records (the
  catalog's curated symbols and the mines', with synopsis and DOIs), the mines' identifier
  lookup (IDs, names, synonyms, as a list upload matches them), and with a species
  `taxon` the name with its symbol prefix. The reply opens with each gene and the routes
  behind it, and places each on its strain's other annotations (same name or synonym
  file), since a synonym may sit on one assembly only. A synonym is not a curated
  assignment; a gene reached by a synonym alone is shown with any symbol it carries
  under another name, so the two can be weighed. Longer symbols holding the name as a
  part (`GmPHT1-4` for `GmPHT1`) are listed apart.
  Other tools that miss on a gene name say this tool resolves names.
- `mine_gene_proteins`, `mine_gene_families`, `mine_gene_ontology`:
  per-gene records.
- `mine_gene_expression`: values per sample with each study's unit. Compare only
  within one study.
- `mine_gene_family_members`: a gene's family, or a named family, listed across
  species. `taxon` keeps one species' or genus's members; `member_assembly`/
  `member_annotation` one genome's (`assembly`/`annotation` pick the gene's own copy).
  For one annotation's members with loci, a `family` selector in `lis_gene` is faster.
- `mine_trait_qtls`, `mine_trait_gwas`, `mine_marker_position`: need `taxon`, because this
  data exists only in genus mines. A species with no mine is reported as such; its data,
  if any, is in the Data Store (`lis_find`). A trait that matches nothing lists the
  mine's trait names that share a word with it, and the most common ones. QTL replies
  place each linkage group on chromosomes by its markers.

## Indexed files

- A file argument is a workspace path or an http(s) URL whose sibling index exists
  (`.fai`, `.bai`, `.csi`, `.tbi`). "Missing index" means the file is not queryable;
  `lis_files` says which LIS files are.
- Regions are 1-based, inclusive: `<seqid>`, `<seqid>:<start>` or
  `<seqid>:<start>-<end>`, the seqid as the file names it.
- If a tool reports pysam absent, the tools are unavailable on this server; do not retry.

### Tools
- `samtools` and `bcftools` take an argv list, `{args: [subcommand, ...]}`, and return
  stdout. Header first to learn contig and sample names: `["view","-H",<bam>]`,
  `["view","-h",<vcf>]`. Then, for example, `["view","-c",<bam>,<region>]`,
  `["coverage","-r",<region>,<bam>]`, or
  `["query","-f","%CHROM\t%POS\t%REF\t%ALT\n","-r",<region>,<vcf>]`.
- `fasta_fetch`: `{path, region}`; a region may be a whole sequence name, such as a
  protein's model name.
- `tabix_query`: `{path, region?, max_records?}`; without a region it lists contigs.
- `tabix_index` writes an index.

### Reads and writes
Read subcommands and options work by default. Anything that writes a file is refused
unless the server allows writes: `sort`, `index`, `markdup`, `call`, `norm`,
`tabix_index`, or an output option (`-o`, `view -U`, `fastq -1`, …), or any option outside
a read subcommand's allowlist. On "writes are disabled", report that the step needs write
access rather than retrying with other flags. Paths are confined to the workspace, and
`##idx##` paths are refused: pass the data file alone and its index is found beside it.

## Literature and the web

- `paper_search`: OpenAlex, Crossref and Europe PMC in parallel, merged by rank and
  de-duplicated by DOI/PMID. Hits are flagged RETRACTED, EXPRESSION OF CONCERN or
  PREPRINT; the footer gives each source's outcome. `include_preprints` adds bioRxiv and
  medRxiv, which are unreviewed. Hits found only by Europe PMC have unchecked retraction
  status: `verify_ids` them before citing.
- `europepmc_search`: Europe PMC's own syntax, for field queries `paper_search` cannot
  express (`ORGANISM:`, `SRC:AGR`). Includes preprints, flagged.
- `openalex_by_doi`: one work by DOI, with its full abstract, IDs, open-access status and
  retraction status from OpenAlex and Crossref. Every LIS collection's `publication_doi`
  goes here.
- `read_paper`: open-access full text by DOI or URL, page-labelled; cite passages as
  "p. N". `pattern` (a regex) returns only matching lines with `context`, for pulling one
  figure from a paper. A capped read ends with the `start_page` to continue from.
- `web_search` finds things the scholarly indexes do not: lab pages, portals, software.
  Never cite a paper from it: confirm through `paper_search` or `openalex_by_doi` first.
- `web_fetch` returns a URL's readable text. For papers, `read_paper` is better.
- There is no file reading or grep here: use the client's own tools for local files.

## NCBI

These run the NCBI `datasets` CLI and EDirect. A missing CLI is reported with an install
link: the tool is unavailable, not failing.

- `ncbi_assembly_status {taxon}`: public assemblies for a taxon, most complete first
  (accession, level, contig N50, date, BioProject, organism), at most 50 rows with the
  total. An empty result is a finding: no public genome as of today.
- `sra_runs {query, retmax?}`: SRA runs (accession, platform, spots, bases, layout,
  organism). A taxon query also returns runs of associated organisms (symbionts,
  pathogens); check the organism column.
- `ncbi_datasets {args}`: the raw `datasets` CLI, read-only subcommands only, e.g.
  `["summary","genome","taxon","Glycine max","--as-json-lines"]`.
- `edirect {db, query, action?, format?, retmax?}`: `esearch` piped to `esummary`
  (default) or `efetch`, e.g. `{db:"gene", query:"Phaseolus vulgaris[Organism] AND
  receptor kinase[Title]"}`.
- NCBI Gene IDs (`LOC…`) onto LIS genes: a selector's `ncbi` form (see Gene selections).
  RefSeq names can separate paralogs that LIS descriptions do not.

## Checking identifiers and reporting defects

### verify_ids
Pass a draft answer as `text`, or lists of DOIs, gene IDs, collection IDs and GCA_/GCF_
accessions. `citations` as `[{doi, title}]` also catches a real DOI attached to the wrong
paper. One verdict per ID: FOUND, NOT FOUND, MISMATCH, RETRACTED or UNCHECKED. FOUND means
the identifier exists, not that it supports your claim. A gene ID is checked in
legumemine, then in its species' genus mine, which can spell the same gene differently
(ArachisMine's `…annN.<rest>` is legumemine's `…annN.<Prefix>.<rest>`); NOT FOUND names
the mines checked.

### report_data_issue
Served only where enabled. For defects a curator would fix in the Data Store or a mine: a
README that does not parse or names the wrong collection, a field that contradicts its
siblings, a typo'd identifier, a mine record that contradicts the store. Not for missing
files, CDS notes, site or browser configuration, or suspicions.

- One `subject` (a collection, or `<mine>/<Class>/<primaryIdentifier>`), one `field`
  (`readme`, `readme.<key>`, `catalog.<key>`, or a mine attribute) and the value you
  `observed`. The server re-reads the field and refuses if it differs, so quote exactly.
- `summary` is the issue title. `expected` and `reason` are shown as unverified.
- The user confirms before anything is filed: the server asks them, or you get a PREVIEW
  to show them, and call again with `confirm` only after they agree. Never confirm on
  their behalf. A duplicate returns the existing issue.
