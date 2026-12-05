# Tinnitus Atlas and the condition-site package: roadmap and feature list

Updated 30 Nov 2026 (tools/board.py flags rows whose pull request merged but are not marked done). Status words: done, in review (pull request open), next, planned, decision (waits on the owner).
The package has two parts that grow together: content (records, checked nightly) and the platform
(site, editor, API, launcher) that any new topic reuses.

## M1 Content engine running
| Feature | Status | Done when |
| --- | --- | --- |
| Nightly checks and Monday review pull request | done | runs every night (02:17 UTC) |
| Local drafting on the Studio (Qwen), daily schedule | done (26 Nov) | drafts appear in the Monday review |
| Summary check with a second local model (Gemma 4 26B A4B) | next | model downloaded, CHECKER_MODEL set, first check in a run log |
| Review of #30 (45 proposals) | decision | owner ticks items and Ship it |
| Backfill fix: review text within GitHub limits (#46) | done (merged 27 Nov) | merged, backfill re-run opens its review |
| Backfill chain 6, 12, 24 months back | next | three backfill reviews merged |
| Readiness check publishes from the Studio | next | studio-status branch shows today's report |
| Records gate G1: about 150 verified records | planned | launch check counts 150 |

## M2 Public launch
| Feature | Status | Done when |
| --- | --- | --- |
| Studio name, domain, corrections@ address | decision | contact_email set, launch check blocker cleared |
| Test mode off | decision | owner flips test_site |
| Security check before the public pilot | planned | findings fixed or accepted |
| Visit statistics (optional) | planned | analytics token set |
| Public site redesign to at least the launcher's standard (modern look; the owner finds the current look poor) | planned, after the launch-critical items; owner sets whether before or right after launch | owner approves the new look on a preview link |

## M3 Site and editing
| Feature | Status | Done when |
| --- | --- | --- |
| Logo, refreshed look, phone layout (#43) | done (merged 27 Nov); full redesign planned in M2 | merged |
| Editor (Sveltia CMS, option B): edits collect on an edits branch, one pull request, Ship it to publish | done (#50, live at /admin/); owner's first sign-in and test edit still to do; evidence fields screen in #63 | owner edits a record and a section in the browser and publishes with one tick |
| Full control from the editor (owner, 30 Nov): every page text (home, About, disclaimer, privacy), menu, section titles and labels, record types, settings and the look, all saved through a pull request | planned | owner changes any visible text or setting in the browser without code |
| Edit sections, labels and record types from the editor | next | adding a new section needs no code |
| Summary editing in the editor | next | a summary edit reaches the site through Ship it |
| Data dictionary page (/schema/) | done (#56, live) | every field explained |
| Data sources page (/data-sources/) | done (#56, live); licences not yet listed | every feed listed with its licence and schedule |
| Recent changes and changelog pages | done (#57, live) | human pages built from the changes feed |
| Re-check dates page (/freshness/) | done (#56, live) | every record's last and next check |
| Suggest-an-edit form | done (#57, live): pre-filled public issue, nothing stored | a visitor's suggestion arrives as an issue or review item |
| What's missing page (/gaps/) | done (#56, live) | lists empty sections and thin evidence |
| Email digest (newsletter) | partly (#57): page and email text live; sending needs an email service (vetting card first) | weekly email built from the changes feed |
| Compare, query builder, timeline views | moved to M4d (2 Dec) | |
| New content sections like onco.cc (technologies, people, institutions, glossary, roadmaps, bottlenecks, ideas, key papers) | later | added as kinds in the settings file once records exist |

## M4 Data and API
| Feature | Status | Done when |
| --- | --- | --- |
| Open files: records, index, graph, Biolink KGX, llms.txt, per-record text pages | done | |
| Changes feed, trials, relations, sources, RIS/BibTeX, CSV, OpenAPI, /api/ guide (#45) | done (merged 28 Nov), live | merged |
| Keyed API: self-serve key page, usage limits, commercial licence terms, payment (Cloudflare Worker + Stripe) | next (moved up by the owner, 27 Nov) | a buyer gets a key, calls the API, usage is counted, payment works in test mode |
| Hosted AI connector (MCP over the web, no install) | planned | any AI tool connects with a URL |
| Notifications to other systems (webhooks) | planned | a subscriber receives a call on each change |
| Dated, citable data releases (DOI via Zenodo) | planned | first release has a DOI |
| Search across all topic sites | later | |

## M4a Evidence model (owner, 28 Nov: settle before the keyed API)
| Feature | Status | Done when |
| --- | --- | --- |
| Mondo code on every condition record (tinnitus is HP:0000360, a phenotype code, today) and a shared-code check across hub sections | done (#54) | every condition record has a Mondo exact or close match; check fails the build on a missing code |
| Evidence block on trial and paper records (field registry and extraction: #55; daily test on 10 records): population, intervention, comparison, outcomes, subgroup results, direction of effect, adverse events, what did not work, surprising findings, authors' limitations, recommended future research, study design, sample size, funding and conflicts; each with a supporting quote | partly: built (#55), all 13 fields draft; waits on the first Studio extraction report | 10 papers extracted, second-model check passes, fields shown on record pages and in the API |
| Field registry: add a new evidence field from the editor (name, plain description, type); the nightly extractor reads the registry | done (#63, live) | owner adds one field in /admin/ and the next nightly fills it |
| Collections: saved filters across hub sections (by mechanism, body system, audience, any field including facts keys) | planned | one collection page built from a saved filter |
| Cross-condition page: same treatment or same mechanism across sections | planned | page lists shared links once a second section exists |
| Hosted MCP connector plus a natural-language query tool (read-only, rate-limited, behind the keyed API); local mcp/server.py exists today | done (#81, 5 Dec); connection tools find_paths, shared_links, neighbourhood in #82; "Ask" screen in the launcher with the owner's own model proposed | an AI tool connects with a URL and a key and answers with record links |

## M4b Reader tools and AI access (envisaged 28 Nov; order after M4a and the keyed API)
| Feature | Status | Done when |
| --- | --- | --- |
| Spec for evidence fields and field registry (#53) | done | |
| Filter-by-any-field tool in the AI connector (MCP) and in the API: kind, codes, any evidence field, any facts key, section | next with the hosted connector | an AI tool answers "which treatments helped subgroup X" with record links |
| Reader's own question as a filter (instant: question turned into filters plus text search) | planned | a typed question returns matching records with quotes |
| Reader's own question as a temporary column (per-record answer with quote; limited per key; cached; frequent questions offered as registry fields) | planned | one question answered across 20 records under the usage limit |
| Serendipity runs by design (night runs on the Studio): start from one section and look outward into the wider literature for terms linked to its mechanisms but never co-cited with the condition; loose criteria per run (a field, a mechanism, a "far" discipline); output ranked candidate links with quoted chains, labelled hypotheses | planned (works with one section) | first run lists 10 candidates with chains |
| Connection finder ("A links to B, B links to C, so A may relate to C"): ranked, never-published links across sections and topics, each with its chain of quoted records; weekly digest of the most surprising ones; works for any topic | planned (needs 2+ sections) | first digest lists 10 candidate links, each with its evidence chain |
| Map view of any filter or collection (records and their links as a graph, like a citation map; save and share) | planned | a saved filter opens as a map |
| Support / contradict labels between studies (does a later study back or dispute an earlier finding) | later | label shown on paper records with the quote |
| Evidence balance view for a yes/no question, weighted by study design, not a plain vote count | later | view shows counts by design tier |
| Subscriptions: email or feed alert for any saved filter | planned (with the digest) | a subscriber gets a new matching record |
| Grounded answer endpoint: answers only from records, every sentence linked to a record | later | answers carry record links; unanswerable questions say so |
| Agent suggestions: AI tools can propose an edit through the API; it joins the normal review | later | a proposed edit appears in the review pull request |
| Safety for AI access: read-only by default, rate limits per key, ingested text treated as data (no instructions followed from sources) | with the hosted connector | security check passes |

## Extension points (define during the engine split; no plugin store before revenue)
| Extension point | Today | Target |
| --- | --- | --- |
| Sources (feeds) | three built-in functions in kgkit/feeds.py (trials, papers, devices); queries set in the settings file | one adapter per source, registered by name in the settings file |
| Evidence fields | none | field registry (M4a) |
| Checks | fixed set in kgkit (freshness, DOI, regulatory, summary check) | checks registered in the settings file, each a small module |
| Exports | Biolink KGX, JSON, CSV, RIS/BibTeX | exporter modules registered by name |
| Views and pages | fixed in site/build_site.py | page kinds registered in the settings file |
| Themes | one stylesheet | theme folders (styles plus page templates), like skins in wiki software |
| Add-ons | none | an add-on folder with a small manifest (name, version, which extension points it uses), loaded from the settings file; the core never edits add-ons and add-ons never edit the core |
| On top, already open | API, OpenAPI, local MCP server (mcp/server.py), llms.txt, open files | others build apps and add-ons on these without touching the engine |

## M4c Topic-neutral engine (owner, 28 Nov: nothing hardcoded; fields, kinds and add-ons replaceable per topic)
| Feature | Today | Done when |
| --- | --- | --- |
| Record kinds and relationships per topic | already in the settings file (kinds, predicates) | a non-medical test topic (for example carbon removal) builds with its own kinds |
| Evidence fields per topic (presets: medical, longevity, climate, AI; or empty) | medical preset specified (#53); registry planned (M4a) | a topic replaces the whole field list from the editor |
| Standard codes per topic | settings-driven check (#54): Mondo/HP for medicine, any vocabulary (for example Wikidata) elsewhere | the test topic passes with its own vocabulary |
| Graph export per topic | Biolink only (biomedical) | Biolink optional; general export (schema.org JSON-LD and RDF) for any topic |
| Medical wording moved out of code (proposal texts, screener terms, regulatory rule) | written in kgkit | read from the topic preset |
| Source adapters (registries, papers, patents, company filings, project registries) | three medical sources built in | adapter per source, chosen in the settings file (see Extension points) |
| Themes: look and page layout | one stylesheet (site/assets/style.css), pages written in site/build_site.py | a theme folder (styles plus page templates) chosen in the settings file |

## Doors to keep open (cheap rules now; nothing built until validated)
| Door | Rule kept from now on | What it later allows |
| --- | --- | --- |
| Everything named in settings, not code | kinds, fields, codes, sources, checks, wording, theme | any topic, any field, a redesign without a rewrite |
| Stable, versioned record format and API (v1) | new fields are added, never renamed silently; breaking changes get v2 | others build on the data safely |
| Add-on description file (name, version, which engine version it needs, what it may touch) | every add-on, theme or source adapter ships one | a catalogue or marketplace later, with install and review |
| Events at key moments (record approved, nightly finished, field added) | the engine announces them; add-ons listen | webhooks, alerts, integrations without touching the core |
| All page text in one place | no wording inside code | translations and per-audience wording |
| One install, many sites | settings and records per site, shared engine | hosted service for paying customers |
| Storage behind one interface | records read and written in one module | move from files to a database when volume needs it |
| Accounts and roles kept separate from content | review rights decided in one place | contributor community (suggest, review, approve) |
| Model provider set by environment | already true (DRAFTER_*, EXTRACTOR_*) | swap local or hosted models freely |

## M4d Reader features: parity with onco.cc and beyond (owner, 2 Dec: nothing missing once content grows)
Already live on every Atlas site: in-browser search of everything, filter per list, graph view, open API (static JSON with OpenAPI, /api/ guide), full corpus downloads (records, index, graph, Biolink KGX, CSV, RIS/BibTeX), changes feed, plain-language TL;DR per record, sources on every statement, as-of dates. None of the rows below depend on content size; each is built once in the engine and works for every topic.

| Feature | Status | Done when |
|---|---|---|
| Keyboard search anywhere (Cmd+K) with results grouped by kind | planned | search opens from any page |
| Tags on records, tag pages | planned | every tag has a page listing its records |
| Browse by kind with sort and switchable views (list, cards, table) | planned | any kind lists sortable by date, evidence, name |
| Counts by kind and by section on the home page | planned | the home page shows live counts |
| Query builder (combine fields, kinds, codes, dates; shareable link) | planned (was "later") | a built query has a URL anyone can open |
| Connection paths between any two records (A to B through shared links), shown with each link's source | planned (shares the connection finder in M4b) | pick two records, see the paths |
| Graph explorer across the whole hub (zoom, filter by kind, open a record) | planned (extends today's graph view and the M4b map view) | the whole hub opens as an explorable map |
| Compare two to four records side by side (any kind: treatments, trials, devices) | planned (was "later") | a compare link shows aligned fields |
| Timeline per record, per section and hub-wide (trials, approvals, papers by date) | planned (was "later") | a timeline page per section |
| Year-by-year pages (what happened in year N) | planned | one page per year with its records |
| Rankings with disclosed formulas (shown with the formula and its inputs) | planned | every ranking links its formula |
| Collections: curated or saved filters, shareable | planned (M4b collections) | a collection has its own page |
| Saved items for readers (kept in the browser, no account) | planned | a reader's list survives a reload |
| Glossary: plain-language terms linked from summaries | planned (also a content kind) | terms in summaries link to the glossary |
| More object kinds: technologies, targets, companies, institutions, people, pathways, roadmaps, ideas, bottlenecks, key papers, journals, care protocols, biomarkers | planned (topic-neutral kinds, M4c) | the editor can add a new kind without code |
| Regulatory view: approvals by country, regulatory timeline | planned | approvals list per country |
| Patient guides: plain-language guide pages per condition, built from approved records | planned | a guide page per section |
| Decision aids and calculators (topic-specific add-ons) | later (add-on mechanism, M4c) | an add-on adds a calculator page |
| Body map and biomarker matrix (medical add-ons) | later (add-on) | the add-on renders for medical topics only |
| Visitor contributions: suggest an edit or a source from any page into the review queue; contributors and corrections pages; reviewer roster | planned (review queue exists as pull requests; public form missing) | a visitor's suggestion arrives in the review queue |
| Re-check dates shown per record and a "recently changed" page | planned (as-of dates exist; page missing) | each record shows when it was last checked |
| Hub-wide search across all topic sites | later | one search over every Atlas site |
| Beyond onco.cc: watch a record or a filter and get an email or RSS update when it changes | planned | a reader subscribes to a filter |
| Beyond onco.cc: summaries in more languages (reviewed machine translation) | planned | a record page switches language |
| Beyond onco.cc: reading level switch (plain, standard, technical) for every summary | planned | the switch changes every summary on the page |
| Beyond onco.cc: "ask the atlas" (answers only from approved records, every sentence cited) on the site, using the keyed API | planned (M4b connector) | a reader's question gets a cited answer |
| Beyond onco.cc: open trials near me (recruiting trials filtered by country and city) | planned | a reader finds recruiting trials by place |
| Beyond onco.cc: embeddable cards (a record or a collection on another website, always up to date) | planned | a card embeds on any site |
| Beyond onco.cc: cross-condition connections (links between sections and between atlases, Mondo codes) | planned (connection finder, M4b) | a record shows related records from other conditions |

## M5 Launcher (paid convenience feature)
| Feature | Status | Done when |
| --- | --- | --- |
| AI team screen (one place for all AI): connect model services once: any provider with the owner's own key (OpenRouter, OpenAI, Anthropic, Google or any OpenAI-compatible service) or a model on this computer, then give each a role: Drafter, Checker, Project manager (oversight: sees health, runs, pending changes, roadmap; proposes actions the owner approves; never merges or spends), later Serendipity scout. Any provider; the project-manager role also reachable as a connector (MCP) from an assistant | planned (owner 2 Dec: from the outset) | the owner assigns a project-manager model and it queues a proposed fix |
| Threads, how they work: themes defined for the hub (name, standard codes, synonyms), like categories. Tagging is automatic: while drafting, the model checks every record's source text (full text where open access, otherwise the abstract) against each thread and tags it with the exact quote and where it appears (for example a paper's discussion section); the checker verifies the quote; the owner approves tags in the same review screen as drafts (one tick for a batch). A thread shows publicly once it has a set minimum of records. Threads are nodes in the graph and the exports, linked to their records. The thread page lists only records already in our sections, grouped by section | planned (owner 2 Dec) | the inflammation thread shows records from two sections, each tag quoted |
| Thread suggestions: the nightly run spots concepts (standard codes) recurring in at least 3 records across at least 2 sections that are not threads yet, and proposes "new thread: X (N records)" for one-tick approval. Threads chosen by the owner (2 Dec): inflammation, fatigue, stress response, anxiety and depression, oxidative stress, gut microbiome; maybe: sleep (with circadian rhythm), autonomic nervous system. The nightly run both watches the chosen threads and proposes new ones it finds on its own | planned (owner 2 Dec) | the first suggested thread is approved and live |
| Serendipity: a hub setting (on/off). On: a nightly run looks for links nobody has published between records in different sections and threads, each with its chain of quotes, and sends them to the review queue as "connection" proposals; a "Surprising connections" page shows the approved ones. Separate occasional scan outside the hub proposes candidate new threads or sections | planned (extends the M4b connection finder; needs two sections with content) | the first approved surprising connection is live |
| Pending changes in the launcher: every pull request waiting for the owner (including ones Ship it may not merge, such as engine updates that change automation files) listed in plain words with a Merge button, using the owner's own key; no GitHub pages | planned (owner 2 Dec: users without an AI assistant must never need GitHub's merge page) | an engine update merges from the launcher |
| Run a site without an AI assistant: launcher (set up, keys, merges), editor (content, approvals), nightly jobs, a health page with plain next steps for anything failing | planned (goal stated 1 and 2 Dec) | a non-technical owner runs a site for a month with no AI help |
| Cross-condition threads: hub-level themes (for example chronic inflammation, fatigue) that link records across sections, with their own page | planned (owner 2 Dec) | a thread page lists linked records from at least two sections |
| Specification (#44, docs/launcher.md) and clickable mockup | done (#44 merged); launcher itself not built | owner approves the flow |
| Template: engine separated from tinnitus content | done (#60 part 1, #62 part 2, merged 29-30 Nov) | a new topic is one settings file plus empty records |
| Topic fit score (optional step): scale, neglectedness, tractability (adapted from the effective-altruism framework) plus money, synergy and owner fit, each scored 0 to 2 with a source; advises, never blocks | planned | a scorecard with links for any typed topic |
| Topic step: settings proposed from the topic name | done (#65) | sections, sources and search terms proposed for review |
| GitHub, hosting, approvals steps (Connect buttons, checks) | built (#66 merged): new standalone site in five steps; first real run with a test account still to do | a test account stands up a site without the command line |
| First build and a health page per site | done (#65 hub section; #66 new site: first run started and tracked) | nightly, backfill and review status visible per site |
| Double-click Mac app for the launcher (Atlas Launcher.app) | built (#67 merged 1 Dec): release launcher-v0.2.0, .dmg, unsigned (owner: no Apple developer program until the paid launch); owner has not opened it yet | installs from a download on a real Mac and opens the launcher |
| Launcher app carries its own Python (nothing to install) | built (#68 merged 1 Dec): fingerprint-checked Python for Apple silicon and Intel plus PyYAML inside the app; release 0.3.0; 0.3.1 (#69) fixes "Address already in use" on start | the app opens on a Mac with no Python installed and uses only its own Python (real-Mac check enforces it) |
| Split of control (owner, 1 Dec, direction to approve): the launcher handles accounts and keys only (set up and launch); everything else from the editor: content, settings without secrets (model name, schedules, sections), and approvals | decided (owner, 1 Dec: option A) | owner runs a site for a week without GitHub or Claude |
| Approve proposals in the editor (owner, 2 Dec): one screen per section; each nightly run listed with its date; expanding it shows every proposal with its summary, source link and an Approve tick; saving publishes the approved ones (no GitHub pages); default for every new site | built, in review (#79, 4 Dec): /admin/review/; sections, runs by date, each draft with screener note, evidence and source links, Approve / Maybe later / Decline; Save and publish ticks Ship it; signs in with the editor key (needs Pull requests: Read and write) | owner decides a nightly batch entirely in the editor |
| Suggestions archive (owner, 5 Dec): every suggestion kept from the day it is found (text, sources, section, date, status: waiting, approved, declined, later); "All suggestions" on the Approve drafts screen with search and filters; Approve any suggestion at any time, even a year later (it joins the next run, ticked) | built, in review (#83, 5 Dec; owner yes): suggestions branch seeded with 231 past suggestions | nothing found is ever lost; gap found 5 Dec: papers waiting behind an open review drop out of the 30-day search window |
| Public "Ask" on the site: visitors connect their own model (their key or a local model) and query the atlas; no cost to the owner; leads to the paid API (owner, 5 Dec: design yes) | planned (after the keyed API) | a visitor asks a question with their own model and gets answers with record links |
| Run drafting on this computer (optional, for owners with an always-on Mac and a local model): a launcher switch that installs and checks the background job, replacing today's hand setup | proposed | the Studio job is installed and verified from the launcher |
| Payment for the launcher | planned | checkout before the first build |
| Editor step in the launcher: a Connect button for the editor's own key (Contents: read and write on the new repository only) and a link to sign in at /admin/ | built, in review (#74, 1 Dec): pre-filled key page, key check (not kept), /admin/ link, edits branch made with the repository | a new site's owner edits a record from the browser on day one |
| Engine updates for sites made earlier: the engine moves to its own public template repository; each site gets a pull request when the engine changes (its owner ticks it) | decision (owner) | a fix made once reaches every site through one pull request each |
| Drafting model for new sites: launcher step with two options, a hosted model (any OpenAI-compatible service, e.g. OpenRouter) or a model on the owner's computer (LM Studio, Ollama) | hosted built, in review (#74, 1 Dec): tested from the launcher, DRAFTER_BASE_URL/DRAFTER_MODEL variables, key saved by the owner as secret DRAFTER_API_KEY on GitHub's page (checked), nightly drafting on GitHub's servers where DRAFTING_ON_GITHUB=true, Draft now. Local: tested and recorded only | a new site drafts summaries with no Claude and no own computer |
| Local drafting for new sites: the launcher installs the nightly drafting job on the owner's computer (model server on that computer) | built, in review (#75, 2 Dec): once a day through the app in job mode: 03:37 if the computer is on, otherwise as soon as it is on; drafts uploaded to drafts-upload/ and published by the site's Drafting workflow as GitHub's automation account; Draft now; last run shown | a new site with a local model drafts overnight with no setup outside the app |
| Save secrets from the app (model key, Ship it setup) with PyNaCl bundled in the launcher app | waiting on the owner's approval of the PyNaCl vetting card (Registry, 24 Nov); until then step 5 sends the owner to GitHub's secret page and step 6 does not work inside the packaged app | the owner pastes every key into the launcher only |
| Summary-check model for new sites (CHECKER_* settings) in the Model step | built, in review (#75, 2 Dec): recommended for both options, another model family required (refused otherwise). Hosted: same service and key, check on GitHub's servers. On the owner's computer: both models on the same model server, check run by the nightly job there and published by the site | new sites get the nightly summary check |
| Launcher flow and layout, agreed with the owner (owner, 1 Dec: after the functional test). Points raised: open on "Create a new site" for first-time users; the model is used only to draft a section's settings, so make it optional (type the settings or bring them from elsewhere); one model connection shared by section drafting and the site's summaries, and say so on screen | to discuss (after the soft-launch test) | owner approves the flow on a mockup |
| Editor display broken (owner, 1 Dec): icons show as words ("arrow_back"), labels spill out of their boxes, menus disordered. Likely cause, unverified: the editor page's security rules block the editor's icon font. Fix together with self-hosting the pinned editor file (closes the integrity finding) | fixed (#71 merged 1 Dec; owner: usable); editor upgrade and self-hosting still to do | editor opens with icons and readable menus on the owner's Mac |

## M6 Products on top of the data
| Feature | Status | Done when |
| --- | --- | --- |
| Industry tracker (trials, devices, papers for companies) | planned | one-page offer and sample sent to two or three companies |
| White-label atlas for charities and clinics | planned | one pilot client |
| Clinician edition (briefs and patient handouts) | later | |

## Operations (owner's build pipeline, parallel)
| Feature | Status | Done when |
| --- | --- | --- |
| Find and stop what floods the bot's GitHub allowance | decision | flood stopped; Accept fix merged (approval route to Claude Code is broken) |

## App layers (decided 28 Nov: hub first; launcher built as layer 1 of a wider app)
| Layer | What it does | Status |
| --- | --- | --- |
| 1 Launcher | Stand up a new Atlas: a section in the hub (owner) or a complete standalone site (paying customer), Deploy-style: the person only creates accounts and pastes keys | next: separate the engine from the tinnitus content, then run it on the owner's next topic |
| 2 Atlas console | Run Atlas sites day to day: review and Ship it, the Sveltia editor, nightly and backfill status, API keys and billing, health | parts exist (Ship it, editor in #50, status pages planned) |
| 3 Console for AI-built projects on GitHub | Any repository: connect accounts, store keys, deploy, approve and publish in plain words, job health and alerts, undo, content editing (Sveltia works on any repo), one dashboard | research done 28 Nov; validate against Sly, VibeNest, Vibe Starter, CreateOS, VibeRaven before building |
