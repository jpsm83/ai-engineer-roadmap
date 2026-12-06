# GitHub Actions — CI/CD Workflows — Q&A

Fast-reference notes for TechWorld with Nana's *GitHub Actions Tutorial* (YouTube).
**Workflow model → triggers → jobs and runners → expressions → artifacts and cache → continuous integration → delivery → security → reuse.**

---

## Part 1 — Model

### Workflow, job, step, action

**Question: What is GitHub Actions?**
GitHub's system for running automation when something happens in a repository. A **workflow** is one YAML file under `.github/workflows`, a **job** is steps on one fresh machine, and a **step** is `run` or an **action** (`uses: owner/repo@ref`) configured with `with`.

**Question: How do continuous integration, delivery, and deployment differ?**
**Continuous integration** builds and tests every pull request and reports a status check. **Continuous delivery** keeps a releasable artifact that a person or a protection rule promotes. **Continuous deployment** promotes every green commit on the default branch, and a red check does not merge or deploy.

**Question: What are the stages of a pipeline, and what is a gate?**
(1) Checkout. (2) Restore the cache and install the toolchain. (3) Lint and test. (4) Build. (5) Scan. (6) Publish from a trusted ref. (7) Deploy. (8) Record the URL and the commit. Stages 1–5 run on pull requests, and 6–8 run only after those checks pass on the default branch, a tag, or a release. A **gate** stops the next stage: a required status check, `needs`, an environment's reviewers, or a job `if`.

**Question: In what order does a run happen?**
The event matches `on` and its filters, then concurrency queues or cancels. The job `if` is evaluated before a matrix expands, and environment rules pass before a runner is assigned. Steps run in order, and each action's post step still runs when the main step failed.

**Question: What from the 2020 tutorial should you stop copying?**
Trigger on `main`, not `master`, and give `actions/setup-java` `distribution: temurin` plus the project's Java version (versions through v4 are deprecated). Publish with `docker/login-action` and `docker/build-push-action`, set `permissions`, pass files with artifacts because `needs` does not copy the workspace, and tag the image with `github.sha`.

---

## Part 2 — Triggers

### Events and filters

**Question: Which events does a CI/CD workflow use?**
`push` and `pull_request` for integration, `workflow_dispatch` for a manual run, `workflow_call` when another workflow calls this file, and a tag push or `release` for a versioned delivery. `schedule` uses POSIX cron, at least 5 minutes apart, in UTC unless you set an IANA `timezone`, always on the latest commit of the default branch.

**Question: How do you limit a trigger to a branch, a tag, or a path?**
Under the event, `branches` and `tags` select refs, and `paths` or `paths-ignore` select changed files. A release workflow listens to `tags: ['v*']` instead of every commit on `main`. Leave `paths` off until a docs-only commit is wasting runner time.

**Question: What do `github.ref`, `github.ref_name`, and `github.sha` contain?**
For a branch, `github.ref` is `refs/heads/main` and `github.ref_name` is `main`. For a tag, `github.ref` is `refs/tags/v1.2.3`. `github.sha` is the full commit SHA and is the immutable value you tag an image with.

**Question: Which pull-request activity types run CI, and when does the manual button appear?**
The default `pull_request` types are `opened`, `synchronize` (a new push to the branch), and `reopened`. The `workflow_dispatch` button exists only after the file is on the default branch. Inputs are `string`, `choice`, `boolean`, `number`, or `environment`, at most 25, and `inputs` keeps booleans as booleans while `github.event.inputs` stringifies them.

**Question: Why would a merge queue stay red after CI passed on the pull request?**
A merge queue tests the combined result with the `merge_group` event. A required check that listens only to `pull_request` does not run there. List `merge_group` next to `pull_request` when the repository uses a merge queue.

---

## Part 3 — Jobs and runners

### Order, machines, and matrices

**Question: When do jobs run, and what does `needs` guarantee?**
Jobs in one workflow run in parallel. `needs` waits until the named jobs succeed, and a failure or skip skips every job that needs it unless that job's `if` uses `always()`. It does not copy files, tools, or a local image onto the next machine.

**Question: Where does a job execute, and how long may the token live?**
`runs-on` picks `ubuntu-latest`, `windows-latest`, or `macos-latest`, and each job gets a new machine. The default `timeout-minutes` is 360, which is also the GitHub-hosted maximum, and `GITHUB_TOKEN` expires when the job finishes. On a self-hosted runner a job can run longer, but the token only refreshes for 24 hours.

**Question: When do you use a self-hosted runner?**
When the job needs a private network, a device, or a machine GitHub does not offer. Target it with labels such as `runs-on: [self-hosted, linux]`. Do not attach one to a public repository: a pull request runs code on that machine, and the machine is kept between jobs.

**Question: What is a matrix, and how do you run a step after a failure?**
`strategy.matrix` turns one job into one run per combination, at most 256 per workflow. `include` adds a combination, `exclude` removes one, and `fail-fast` defaults to `true`. A step `if` defaults to success: `failure()` runs after a failed step and not after cancellation, `always()` runs in every case, and `continue-on-error: true` records the failure and lets the job continue.

---

## Part 4 — Expressions and variables

### Contexts, env, vars, and secrets

**Question: What is a context, and which functions show up in a workflow?**
A context is an object GitHub fills in before the step runs (`github`, `env`, `vars`, `secrets`, `steps`, `needs`, `matrix`, `inputs`, `runner`, `job`), read as `${{ github.sha }}`. An `if` is already an expression, so omit `${{ }}` there unless it starts with `!`. `success()`, `failure()`, `always()`, and `cancelled()` choose the status, `hashFiles()` builds a cache key, and untrusted event data must not sit inside `run` because expressions are substituted while the script is built.

**Question: How do `env`, `vars`, and `secrets` differ, and which secret wins?**
`env` is a runner variable set on the workflow, job, or step, and the more specific level wins. `vars` are configuration from the Actions settings (`${{ vars.NAME }}`) and `secrets` are masked credentials from that screen (`${{ secrets.NAME }}`). An environment value overrides a repository value, which overrides an organization value, so production credentials belong on the `production` environment.

**Question: How do you set an environment variable from a step?**
Append `NAME=value` to `$GITHUB_ENV`. Later steps in the same job see `NAME`. That does not cross jobs. A value the next job must read goes through job outputs or an artifact.

---

## Part 5 — Artifacts and cache

### Passing products, speeding up installs

**Question: How does a later job read a string from an earlier step?**
Give the step an `id` and append `name=value` to `$GITHUB_OUTPUT`. Map it in `jobs.<id>.outputs`, and the next job reads `needs.<id>.outputs.name`. Outputs are at most 1 MB per job and 50 MB for the whole run. An empty string is not set. A secret is redacted and that output is skipped.

```yaml
jobs:
  test:
    outputs:
      sha: ${{ steps.meta.outputs.sha }}
    steps:
      - id: meta
        run: echo "sha=${GITHUB_SHA}" >> "$GITHUB_OUTPUT"
```

A later job reads `${{ needs.test.outputs.sha }}`.

**Question: How do you pass a jar or a report, and how is a cache different?**
An **artifact** is a build product: upload with `actions/upload-artifact@v7` (`name`, `path`) and download with `actions/download-artifact@v8`. Those majors differ, and both are current. Set `retention-days` when the default is wrong. A **cache** (`actions/cache@v6`, with `path`, `key`, and optional `restore-keys`) restores dependencies, saves a new key only when the job succeeds, never updates an existing key, and must not hold secrets.

**Question: How should a cache key be built, and who can poison it?**
Include the OS and a hash of the lockfile, for example `${{ runner.os }}-gradle-${{ hashFiles('**/gradle/wrapper/gradle-wrapper.properties') }}`. A pull request can restore caches from its branch, the base branch, and the default branch, but a cache it saves lives on the merge ref and other branches cannot restore it. Events that run as the default branch and can be started by an outsider, such as `pull_request_target`, `issue_comment`, and `workflow_run`, get read-only cache access unless the file sets `cache-mode: write`.

**Question: Why does a Docker build miss a jar that Gradle just compiled?**
`docker/build-push-action` uses the Git checkout as its context unless you set `context: .`. Files created on the runner are invisible to that Git context. Check out, compile, then build with `context: .`, and point `COPY` at `build/libs/`. A Dockerfile that compiles inside the image can keep the default Git context.

---

## Part 6 — Continuous integration

### The pipeline that runs on every change

**Question: What should CI do on a pull request, and which actions install the toolchain?**
Check out, install the JDK, restore the cache, and run the build and tests. It does not deploy or push an image, and `permissions: contents: read` is enough. Use `actions/checkout@v7`, `actions/setup-java@v6` with `distribution: temurin` and the project's `java-version`, then `gradle/actions/setup-gradle@v6` and `./gradlew build`. The Gradle action caches the user home and writes that cache on a push to the default branch, and `gradlew` plus `gradle/wrapper/` must be in the repository.

**Question: How do you stop an old test run, and how does CI block a merge?**
Put `concurrency` on the test job, with `group: ci-${{ github.ref }}` and `cancel-in-progress: true`. Keep this off the publish job, because a workflow-level group would cancel a publish that has already started. Each job is a status check. A ruleset requires that check by the job's `name`, or by the job id when `name` is absent.

**Question: How do integration tests reach a database?**
`services` starts a container beside the job on a Linux runner. Steps on the runner connect to `localhost` and the published port. Steps inside a job container use the service label as the hostname. The service dies with the runner. The official Postgres image requires `POSTGRES_PASSWORD`.

```yaml
services:
  db:
    image: postgres:18
    env:
      POSTGRES_PASSWORD: postgres
    ports:
      - 5432:5432
```

**Question: Why did CI not start on a pull request from a fork?**
Public repositories can require approval before workflows run for a first-time contributor or a fork. That approval is a setting. Dependabot pull requests get a read-only `GITHUB_TOKEN` and cannot read ordinary repository secrets.

---

## Part 7 — Continuous delivery

### Publish, deploy, and roll back

**Question: When is it safe to push an image, and how do you roll back?**
After `needs: test` succeeds, and only for a trusted event such as `github.event_name == 'push' && github.ref == 'refs/heads/main'`, a version tag, or a release. Push `ghcr.io/<owner>/<repo>:${{ github.sha }}`. Deploy that SHA, and roll back by deploying the previous SHA, not by hoping `:latest` still points at the good image.

**Question: What are the usual deploy strategies, and what does an environment add?**
Recreate, rolling, blue-green, and canary are platform strategies, and Actions does not implement them. The deploy job calls the platform. `environment: production` holds the job until reviewers, a wait timer, and a branch limit pass, and `url` records the address. `deployment: false` reads the secrets without creating a deployment, and it cannot be combined with custom protection rules.

**Question: How do you publish to GitHub Container Registry or to Docker Hub?**
Set `contents: read` and `packages: write` on that job. A job-level `permissions` block replaces the workflow block, so repeat `contents: read`. Log in with `docker/login-action@v4` to `ghcr.io` as `${{ github.actor }}` with `${{ secrets.GITHUB_TOKEN }}`, then `docker/setup-buildx-action@v4` and `docker/build-push-action@v7` with `context: .` and `push: true`. For Docker Hub, store an access token as `DOCKERHUB_TOKEN` and the account as the variable `DOCKERHUB_USERNAME`, and do not put the account password in the workflow.

**Question: How should concurrency work for a production deploy?**
One group for that environment, on the deploy job, with `cancel-in-progress: false`. A deploy that has started is left to finish. The default `queue` is `single`, so a newer waiting run replaces the older pending one. `queue: max` is incompatible with `cancel-in-progress: true`.

**Question: How do you give a workflow access to a cloud account without a stored key?**
Use **OpenID Connect**: the job needs `id-token: write`, the issuer is `https://token.actions.githubusercontent.com`, and the role must require at least one `sub` condition. A branch is `repo:ORG/REPO:ref:refs/heads/BRANCH`, a pull request with no environment is `repo:ORG/REPO:pull_request`, and an environment job is `repo:ORG/REPO:environment:NAME`. Repositories created after 15 July 2026, or that opted in, put owner and repository ids in that claim (`repo:ORG@OWNER_ID/REPO@REPO_ID:...`), so match the format the repository issues.

---

## Part 8 — Security

### Token, secrets, and untrusted code

**Question: What should `permissions` be?**
As small as the job allows. Set `contents: read` on the workflow and add scopes only on the job that needs them; any permission you omit becomes `none`. `packages: write` publishes packages, `id-token: write` mints an OIDC token, and a write scope on a job that runs untrusted code is how a pull request takes the repository.

**Question: Who can see a secret, and what is a script injection?**
Anyone with write access can change a workflow so that it uses the repository secrets. A `pull_request` from a fork receives a read-only `GITHUB_TOKEN` and does not receive those secrets. Environment secrets stay unavailable until the environment's reviewers approve. Masking looks for the exact secret string, so register a derived value with `::add-mask::` and rotate any secret that reached a log. `${{ }}` is substituted while the shell script is being built, so put untrusted text such as a pull-request title in `env` and read the variable inside `run`.

```yaml
- env:
    TITLE: ${{ github.event.pull_request.title }}
  run: echo "$TITLE"
```

**Question: How do `pull_request` and `pull_request_target` differ?**
`pull_request` runs the workflow from the merge commit, checks that commit out, and withholds secrets. `pull_request_target` runs the workflow from the default branch, checks that branch out by default, and receives secrets and a token that can write. Checking out the fork and running its code is a **pwn request**. `actions/checkout@v7` refuses that fork checkout on `pull_request_target` unless the step sets `allow-unsafe-pr-checkout`. Prefer `pull_request` unless the job only does trusted work such as labeling.

**Question: How do you pin an action, and what can a compromised action do?**
Pin a full commit SHA from the action's own repository. A moving tag such as `@v7` can be moved, so it is only a convenience while you trust the publisher. Dependabot can open pull requests that bump those pins. Every step in the job shares the machine, the job's secrets, and the job's `GITHUB_TOKEN`. Keep `id-token: write` and delivery credentials on the deploy job, not on the job that builds untrusted pull-request code.

---

## Part 9 — Reuse and debugging

### Actions, reusable workflows, and logs

**Question: When is the reusable unit an action, and when is it a workflow?**
An action is one step: JavaScript, a Docker container, or a composite action (`runs.using: composite` in its `action.yml`). A **reusable workflow** is an entire workflow. The callee has `on: workflow_call`. The caller invokes it as a job: `uses: ./.github/workflows/ci.yml` in the same repository, or `uses: org/repo/.github/workflows/ci.yml@ref` in another. Secrets are not visible in the callee unless the caller passes them or sets `secrets: inherit`.

**Question: How do you debug a failed run?**
Open the job log. The command is printed apart from its output. Re-run the failed jobs after a fix. For a deeper trace, set the repository secrets `ACTIONS_STEP_DEBUG` and `ACTIONS_RUNNER_DEBUG` to `true` and re-run, then remove them. Debug logs are a place a step can print a secret.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Workflow | A YAML file in `.github/workflows` that runs on its `on` events |
| Job | Steps on one fresh runner; jobs run in parallel unless `needs` orders them |
| Action | A reusable step, `uses: owner/repo@ref`, configured with `with` |
| Gate | A status check, `needs`, an environment reviewer, or a job `if` |
| `pull_request` | Runs the merge commit with a read-only token and no repository secrets |
| `pull_request_target` | Runs the default-branch workflow with secrets; do not execute the fork's code |
| `GITHUB_TOKEN` | A token minted for the job; omitted permissions become `none` |
| Artifact | A build product uploaded in one job and downloaded in another |
| Cache | A dependency snapshot keyed for speed, not a secret store |
| `environment` | Reviewers, branch limits, and deploy secrets applied before the job is scheduled |
| OIDC | A short-lived cloud login from `id-token: write`, trusted by the `sub` claim |
| Concurrency | One running job per group; cancel in-progress tests, and let a started deploy finish |
| Reusable workflow | A workflow with `on: workflow_call`, invoked as a job via `uses` |

---

## Formulas

`test` cancels when the branch moves. `image` runs only after `test` succeeds on a push to `main`, and a publish that has started is not cancelled. `java-version` must match the project. Add `merge_group` beside `pull_request` when the repository uses a merge queue.

```yaml
name: CI
on:
  push:
    branches: [main]
  pull_request:
  workflow_dispatch:
permissions:
  contents: read
jobs:
  test:
    runs-on: ubuntu-latest
    concurrency:
      group: ci-${{ github.ref }}
      cancel-in-progress: true
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: "17"
      - uses: gradle/actions/setup-gradle@v6
      - run: ./gradlew build
  image:
    needs: test
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    environment: production
    concurrency:
      group: production
      cancel-in-progress: false
    permissions:
      contents: read
      packages: write
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: "17"
      - uses: gradle/actions/setup-gradle@v6
      - run: ./gradlew build
      - uses: docker/login-action@v4
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}
      - uses: docker/setup-buildx-action@v4
      - uses: docker/build-push-action@v7
        with:
          context: .
          push: true
          tags: ghcr.io/${{ github.repository }}:${{ github.sha }}
```

The image job checks out again because its machine is empty. Add `id-token: write` only on a job that assumes a cloud role. Pass a file when the next job must not rebuild:

```yaml
- uses: actions/upload-artifact@v7
  with:
    name: app-jar
    path: build/libs/*.jar
- uses: actions/download-artifact@v8
  with:
    name: app-jar
    path: build/libs
```

The image the workflow copies is a JRE plus the jar, with an exec-form `ENTRYPOINT ["java", "-jar", "app.jar"]`. A cache key for anything except Gradle is `${{ runner.os }}-<tool>-${{ hashFiles('<lockfile>') }}` on `actions/cache@v6`. A callee workflow is `uses: ./.github/workflows/ci.yml` with `secrets: inherit`.

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
