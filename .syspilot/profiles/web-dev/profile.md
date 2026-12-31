# Web-Dev Flight Profile

Contract-Driven Development for websites built from Markdown pages, such as enthali.com.

- **Content graph:** pages, features, releases, projects, and assets reference each other through frontmatter. `ontology/web-ontology.toml` declares the types and the allowed references.
- **Impact analysis:** `syspilot.web-graph impact <id>` lists the files a change affects, including files that name them in their text (image sources, links).
- **Change contract:** the Impact list is the contract. `syspilot.web-graph check` compares the branch diff with it.

Roles are the default Syspilot roles: Admin (hosting, DNS, build), Project Manager (intent, release, closure), Technical Writer (pages and assets), and Quality (impact review and verification).

**Draft status:** the package is not complete. Missing: `setup-admin.md`, `actors/`, `seeds/`, `contracts/index.md`, and the shared Core files that Syspilot's package tests require.
