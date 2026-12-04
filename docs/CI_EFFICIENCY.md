# CI/CD efficiency and validation policy

## Goal

Keep confidence high while reducing the cost of AI-assisted, multi-commit development. A single prompt can update several related files or produce several commits in quick succession. CI should validate the newest coherent state, not spend a full macOS/security/site build on every superseded intermediate SHA.

This is an optimization of orchestration, not a reduction in correctness requirements.

## Baseline observed before PR #108

A sample of three successful PR #107 revisions (macOS CI runs 406–408) showed the same three workflows starting for each revision:

| Workflow | Job records per revision | Work |
|---|---:|---|
| macOS CI | 4 | Change detection, Python tests, macOS build/test, release job (skipped on PR) |
| Website CI | 1 | Hugo and website data validation |
| CodeQL | 4 | Language detection, Swift, Python, GitHub Actions |
| **Total** | **9** | **8 executed jobs plus one skipped release job** |

Across those three revisions this was 27 job records (24 executed jobs and 3 skipped release jobs), including three separate Swift CodeQL analyses and three separate Hugo builds. Cloudflare Pages also created a separate preview build/check for branch commits; that GitHub App check is not included in the 27 Actions job records. The sample is a job-count baseline, not a runner-minute benchmark; queue and execution times vary.

## Current status after PR #108 and PR #119

PR #108 is merged. Its orchestration changes are in place; the seven-path validation matrix and three-PR performance measurement remain maintainer follow-up, not claims of completed measurement. PR #119 is also merged and adds a rendered Card Explorer metrics validator to both Website CI and metrics publication. Its final PR revision passed macOS CI, Website CI/Hugo, CodeQL, and the Cloudflare preview build. This is a correctness check, not yet a runner-minute benchmark.

For the operator-facing workflow inventory and task-by-task instructions, see [Workflow runbook](WORKFLOWS.md). The runbook is the source of truth for what to run and when.

## New workflow policy

### 1. Superseded runs cancel

The main CI and website CI workflows use concurrency groups scoped to the PR number or branch ref. A newer commit cancels an older in-progress run for the same PR/ref. Different PRs remain independent. CodeQL cancels superseded PR workflow scans, but main-branch, scheduled, and manual scans use unique run groups so an in-progress language scan is never discarded by a later push that changes a different language.

The newest commit must complete the applicable validation. Cancellation is not a passing result and does not authorize merging an unvalidated head SHA.

### 2. Select checks by changed paths

The macOS CI change-detection job selects the relevant work:

| Change type | Pull-request validation |
|---|---|
| Documentation or unrelated metadata only | Lightweight change detection |
| Python scripts/tests/data | Python unit suite |
| Swift source/package/tests | Swift unit suite and full package build |
| Predictive model, adapter, reviewed card data, or set source data | Predictive artifact generation and immutable artifact upload |
| Website content or website-generation helpers | Website CI: catalog/page generation, data/index validation, Hugo build |
| GitHub Actions workflow definitions | Broad validation: Python, Swift, predictive generation; website CI runs when its workflow/path scope matches; CodeQL Actions scan runs on the PR |

Workflow changes intentionally select the broad macOS/Python/predictive suite. This protects changes to the CI system itself. Swift-only changes no longer generate predictive artifacts unless they touch predictive inputs or logic.

### 3. Package and release only from main

Pull requests compile and test the Swift package, but do not build a distributable DMG/ZIP, mount and verify the DMG, capture UI screenshots, or upload release artifacts.

After an app/package-affecting change lands on `main`, CI repeats the relevant build/test, then packages and verifies the app. CLI-only Swift changes still receive Swift validation but do not create a new app release. Only a successful main-branch package can feed the GitHub Release job. Website-only, Python-only, data-only, and workflow-only changes do not publish app releases.

This keeps packaging and visual-review work on the release path without weakening the PR compile/test gate.

### 4. Cache Swift build output

The macOS jobs cache SwiftPM's `.build` directory. The cache key includes the package manifests, Swift version, and source/test contents. A restore prefix permits incremental reuse after source changes, while exact keys let the packaging job reuse the successful build job's cache for the same commit.

A cache is an acceleration only. A cache miss must still build successfully; a cache hit never replaces tests or compilation.

### 5. Run CodeQL on main and weekly

CodeQL does not run full Swift/Python analysis on every PR commit. Workflow-definition PRs receive an Actions-only `security-extended` scan, with superseded scans cancelled. Relevant Swift, Python, or workflow changes reaching `main` trigger their respective scans; a weekly schedule and manual dispatch scan all three languages.

The trade-off is explicit: source-code findings may be reported after merge rather than blocking the PR. Changes to the CI/security workflows themselves still receive pre-merge Actions analysis. The repository's current branch configuration reports no required status-check contexts. If CodeQL becomes a required PR gate, revisit this policy rather than assuming the post-merge scan is equivalent.

### 6. Avoid duplicate post-merge site/security work

Website CI validates relevant pull requests and can be run manually. Python unit tests are centralized in the Python test job rather than repeated inside the Hugo workflow. Website CI no longer repeats the same Hugo build on the subsequent `main` push; protected-main merges rely on the successful PR validation. CodeQL's main-branch scan is retained as post-merge security coverage.

Cloudflare Pages Git integration also builds previews on branch pushes by default. To avoid preview builds for docs/workflow-only commits while preserving previews for real site changes, configure [Cloudflare Pages Build Watch Paths](https://developers.cloudflare.com/pages/configuration/build-watch-paths/) in the dashboard. This setting is external to the repository and cannot be changed by this PR.

## Expected job profile

For a normal PR, the expected jobs are now proportional to the changed paths:

- Docs-only: one lightweight change-detection job.
- Python-only: change detection plus Python tests; website-related helper changes also run Hugo validation.
- Swift-only: change detection plus one macOS test/build job.
- Website-only: change detection plus one Hugo validation job (without repeating Python unit tests).
- Predictive-data/model changes: change detection plus one macOS predictive-generation job; Swift tests/build also run when Swift source changes.
- Workflow changes: broad validation, with CodeQL deferred to the main-branch push and weekly schedule.

For an app/package-affecting Swift change merged to main, the app package/verification and release jobs run after successful tests. Swift CLI-only, website-only, Python-only, data-only, and workflow-only merges do not create an app release. A website-only merge does not trigger a duplicate main-push Hugo build.

These are expected job profiles, not guaranteed runner-minute savings. Compare actual runs after merge.

## Maintainer validation plan

1. **This PR:** confirm workflow syntax and all broad checks pass, because workflow definitions changed.
2. **Rapid consecutive commits:** push two small commits to this PR while a run is active. Confirm the older run is cancelled and the newest head SHA receives completed required validation.
3. **Docs-only change:** confirm only change detection runs.
4. **Python-only change:** confirm Python tests run; unrelated Python changes skip macOS/Hugo, while website helper changes also run Hugo; CodeQL remains deferred.
5. **Swift-only change:** confirm Swift tests and full package build run; predictive generation and packaging do not run on the PR.
6. **Predictive input/model change:** confirm predictive generation runs and its immutable artifact bundle is uploaded.
7. **Website-only change:** confirm Hugo validation runs; macOS and CodeQL do not.
8. **Workflow change:** confirm broad validation and the CodeQL Actions-only PR scan run; after merge, confirm the relevant main-branch CodeQL scan runs. Verify main-branch language scans are not cancelled by later pushes.
9. **Main-branch Swift change:** confirm package verification and release publication happen only after the macOS build/test succeeds.

Do not infer that a skipped job is a successful validation for a path it should cover. Inspect the change detector outputs and the newest run's job list during review.

### Cloudflare Pages dashboard configuration (maintainer action)

In Workers & Pages → the Urza's Oculus Pages project → Settings → Build → Build Watch Paths, set the include paths to:

- `website/*`
- `scripts/generate_website_archetype_pages.py`
- `scripts/build_card_scores_index.py`
- `scripts/sync_reviewed_card_catalog.py`
- `scripts/data/reviewed_cards.json`
- `scripts/data/reviewed_archetypes.json`

Leave excludes empty. These cover the Hugo source tree, generated archetype pages, score index, and reviewed catalog inputs. Ops-inventory and archive-downloader helper changes are covered by the Python suite without triggering a Hugo build; a changed published ops JSON file is still covered by `website/*`. Verify that a docs-only PR no longer creates a Cloudflare preview build, while a `website/**` change still creates a preview. Cloudflare documents that any matching changed path triggers a build and that non-matching changes are skipped.

## Measurement after rollout

PR #119 provides one post-optimization observation: the final revision completed macOS CI, Website CI, and CodeQL successfully, with a Cloudflare Pages preview build. This confirms the relevant checks can pass together; it does not provide comparable runner-minute or time-to-green data. Continue the three-PR measurement below.

For at least the next three PRs, record:
- commits pushed to the PR;
- workflow runs and job records per commit;
- cancelled/superseded runs;
- queue time and execution time for macOS, Python, Hugo, and CodeQL;
- time from latest commit to all applicable checks green;
- cache hit/miss and restore behavior;
- whether the newest SHA completed every applicable check.

Compare similar change types rather than comparing a docs-only PR to a full Swift/data PR. Revisit path scopes if real changes repeatedly trigger irrelevant jobs or fail to trigger required ones.
