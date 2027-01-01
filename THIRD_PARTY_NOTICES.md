# Third-party notices

Initial snapshot date: 2026-10-10; additions recorded through 2027-01-01. Pinned source revisions are listed per entry. This repository is an independent collection; inclusion does not imply endorsement by upstream authors.

## Bundled content

| Source | Included skills | License | Snapshot / provenance |
|---|---|---|---|
| [JuliusBrussee/caveman](https://github.com/JuliusBrussee/caveman) | `caveman` skill only | [Apache-2.0](skills/caveman/LICENSE), [NOTICE](skills/caveman/NOTICE), [earlier MIT notice](skills/caveman/LICENSE-MIT) | Six modes retained from `c5c726eb6c838c476b2f92bbc87e9e732a27992b`. Clarity guidance, links and notices updated from `95227c7c981aa64e97c2398cb3d704e2612fe4b7`. |
| [mattpocock/skills](https://github.com/mattpocock/skills) | 10 engineering/productivity skills | [MIT](licenses/mattpocock-skills-MIT.txt) | Seven updates from `558baad362af1352fb24c7998d758ba15ed8d581`. The three remaining skills, the historical ADR guidance and portions of the setup workflow retain `49dd158d1076134a641b33efb035946536778336`. See each entry in [catalog.json](catalog.json). |
| [vercel-labs/skills](https://github.com/vercel-labs/skills) | `find-skills` | [MIT](licenses/vercel-skills-MIT.txt) | `d39719a60cc463f507bec94c362b15b2bdd08a4e` with the [third-party notice](licenses/vercel-skills-ThirdPartyNoticeText.txt) preserved |
| [vercel-labs/agent-browser](https://github.com/vercel-labs/agent-browser) | `agent-browser` discovery skill | [Apache-2.0](licenses/agent-browser-Apache-2.0.txt) | Guidance from `e8d8cd2531f4b945c2d442b23cdadad7f80d3b80` with 0.39.0 compatibility retained from the local adaptation of `0207911f1bd4d0393eddaa90f2e50f96e0fb8974`. |
| [anthropics/skills](https://github.com/anthropics/skills) | `frontend-design` | [Apache-2.0](skills/frontend-design/LICENSE.txt) | `9d630808e4add0a7146de4af9384155d5dee350a` |
| [anthropics/skills](https://github.com/anthropics/skills/tree/719bc4d770751e89b8937629f83a2f87bcdef070/skills/pptx) | `pptx` | [Apache-2.0](skills/pptx/LICENSE.txt) | All 58 files, including the XML schemas, are unchanged from `719bc4d770751e89b8937629f83a2f87bcdef070`. See the [upstream notices](https://github.com/anthropics/skills/blob/719bc4d770751e89b8937629f83a2f87bcdef070/THIRD_PARTY_NOTICES.md). |
| [eternity4719/HowToLiveBetter](https://github.com/eternity4719/HowToLiveBetter) | `life-decision-guide` | [MIT for skills](licenses/HowToLiveBetter-MIT.txt) | `04fd0e66d6754f4131a66c0e23b89d4b2b8bd2e2` with a collection README note and localized menu metadata. |
| OpenAI Codex bundled skills; public project [openai/skills](https://github.com/openai/skills) | `imagegen`, `openai-docs`, `skill-creator`, `skill-installer`, `playwright` | Apache-2.0 in each directory | Installed snapshot, identified by file hashes in `catalog.json`; not claimed to equal the current public repository version |
| [jgraph/drawio-mcp](https://github.com/jgraph/drawio-mcp) | `drawio` | [AGPL-3.0-only](skills/drawio/LICENSE) for the modified skill. [Apache-2.0](skills/drawio/LICENSE.txt) retained for the original base, Copyright 2025 JGraph Ltd. | Modified 2027-01-01. Base `a4515e4dc986e22d369551ac213399d6fb653bde` with instructions and five offline references from `1c5568fb7c36876ab47f405d9fde7695dbb31fcd`. |
| [ai-zixun/humanizer-zh](https://github.com/ai-zixun/humanizer-zh) | `humanizer-zh` | [MIT](skills/humanizer-zh/LICENSE), Copyright 2026 aizixun | `f75f1ac9735c4f10da1bba0148e0ea7228c5c3b3`; version file says 1.3.0; this commit includes two README updates after that tag |
| [jwynia/agent-skills](https://github.com/jwynia/agent-skills) | `presentation-design` | MIT declaration and author `jwynia` retained in SKILL.md; [standard MIT text](skills/presentation-design/LICENSE.txt) added | `e02ec7e226a6e4f8419fd3b88a1d8e472d421b32`, `skills/general/communication/presentation-design/SKILL.md` |

`playwright/NOTICE.txt` preserves attribution to Microsoft Playwright CLI and the Codex adaptation. All existing notices and license files are retained.

The HowToLiveBetter book text is licensed under [CC BY 4.0](licenses/HowToLiveBetter-CC-BY-4.0.txt), while its `skills/` directory is explicitly covered by MIT. The book text is not bundled. Original source: 《高性价比人生指南》 by eternity4719 and contributors, https://github.com/eternity4719/HowToLiveBetter .

## Collection changes

- Source snapshots and packaging changes are recorded per entry in `catalog.json`. `skills/life-decision-guide/README.md` retains its clarification that upstream references to “this repository” refer to HowToLiveBetter. New local snapshots use LF text line endings while retaining UTF-8 BOM where required by Windows PowerShell 5.1.
- Required upstream root licenses and Vercel's notice were added inside the corresponding skill directories so a standalone installation retains attribution.
- Python bytecode caches, Git internals and personal installation metadata are excluded.
- Fifteen owner-supplied skills (`build-technical-learning-loop`, `connect-claude-code-api`, `personal-kb-summarizer`, `technical-doc-workflow`, `chat-context-archiver`, `day0-workspace`, `image-release`, `inference-benchmark-matrix`, `inference-root-cause`, `perf-benchmark`, `perf-e2e-compare`, `html-ppt-report`, `long-task-control`, `long-task-review`, `ocra-review`) are distributed under this collection's MIT license, also copied into those skill directories. This records owner-supplied local snapshots, not a claim of a verified public upstream for each file.
- The January 2027 snapshot includes localized Chinese descriptions and menu metadata. For localized third-party skills, the original hashes still identify the upstream files before localization. The local `openai-docs` and `skill-creator` snapshots were refreshed with their licenses.
- The standalone `ocra-review` wrapper reads `OCRA_NODE` or uses the standard Windows Node.js location. No Ocra, Node.js, Claude Code or Codex binaries, user settings or credentials are included.
- Public operational examples use a generic configurable DAY0 root and RFC 5737 documentation hosts in place of personal directories and actual service addresses. Benchmark script hashes and byte counts are updated to match the distributed copy. Actual model workspace manifests, service credentials, logs and benchmark results are not bundled.
- The `drawio` directory includes both license files and the full source of the adapted skill. The five files in `references/` come from upstream `shared/`. The installation record and two upstream network scripts are excluded.
- `presentation-design` declares MIT in its pinned SKILL.md. The included standard MIT text credits the declared author.
- `original_files_sha256` records the installed source files before these packaging changes; `files_sha256` records the actual distributable files checked by the installer.

## Indexed content that is not bundled

The 45 product-plugin entries (including 20 templates and six retained historical entries) and the three built-in skills (`review-agent`, `create-statusline` and `match-settings-to-the-task`) are documented in [external/README.md](external/README.md). The previous restricted `pptx` snapshot remains excluded. The public version listed above is a separate, pinned source.

Google Drive declares MIT in plugin metadata. The collection indexes its official installation route and does not redistribute connector caches. Documents has a specific license restricting redistribution despite MIT plugin metadata. PDF, Presentations and Spreadsheets have unverified snapshot-level redistribution terms. Other listed plugins explicitly declare Proprietary. These distinctions are recorded in `catalog.json`; they are not claims that all product plugins share one license.

The repository-level MIT license covers only the collection's original material and the owner-supplied skills identified above. It does not relicense third-party material.
