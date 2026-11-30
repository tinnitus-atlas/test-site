# Atlas launcher

Adds a new section (a topic) to an Atlas hub in two steps, from one local app:

1. **Topic**: type the topic. A language model proposes the section's title, tagline, search terms, central record,
   related records and when-to-seek-urgent-care wording. Every standard code (MONDO, HP, UBERON and others) is looked
   up in the Ontology Lookup Service and graded exact, close or not found. You edit anything and check again.
2. **First build**: one pull request with the section's settings, its evidence fields, starter records (each sourced
   to its ontology term) and the hub entry that switches it on. Tick Ship it on that pull request to publish.

The **Sections** page shows every section, its records, the reviews waiting for you and the last nightly run.

## Run it

    python3 -m launcher.server

Then open http://127.0.0.1:8765/ and fill in **Connect**: the model server's address and model name (any
OpenAI-compatible server, local or hosted), the repository (owner/name) and a fine-grained GitHub key for that
repository with Contents and Pull requests set to Read and write.

## How it is built

- `engine.py`: every action as a plain function; talks to GitHub through its web API only, so the same engine can
  run behind a hosted page.
- `server.py`: a standard-library web server on 127.0.0.1; every call carries a per-launch token; one task at a time.
- `store.py`: settings in the app's folder; keys in the macOS keychain, or in environment variables on a server.
- `ui/`: the screens (plain HTML and JavaScript, Console design system, light and dark).

Not in this version: creating a standalone site in a new repository (GitHub, hosting and approvals steps) and payment.
