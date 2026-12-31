# Domain Docs

## Before exploring, read these

- **`GLOSSARY.md`** at the repo root.
- **`docs/adr/`** for architectural decisions touching the area you're about to work in.

## File structure

Single-context repo:

```
/
├── GLOSSARY.md
├── docs/
│   └── adr/
└── backend/ / frontend/
```

## Use the glossary's vocabulary

When naming a domain concept in code, issues, tests, or docs, use the canonical term from `GLOSSARY.md`. Avoid synonyms listed under `_Avoid_`.
