# CI runners

`.github/workflows/ci.yml` runs every test group on three platforms. Which machine runs each platform
is chosen by a repository variable (Settings > Secrets and variables > Actions > Variables); when the
variable is unset, the job uses the GitHub-hosted runner it always has:

| platform (`matrix.os`, in job names) | variable | default label |
|---|---|---|
| `ubuntu-24.04` | `CI_RUNNER_LINUX_X64` | `ubuntu-24.04` |
| `ubuntu-24.04-arm` | `CI_RUNNER_LINUX_ARM` | `ubuntu-24.04-arm` |
| `macos-15` | `CI_RUNNER_MACOS` | `macos-15` |

The variable's value is one runner label. Job names and `matrix.os` stay the same whatever runs them,
so required status checks don't change. Deleting the variable goes back to the default.

## Today's limits

The repository belongs to a personal account on the Free plan: at most 20 jobs run at once (one CI
run of `ci.yml` is 26 jobs today, so some always queue), and larger runners are not available (they need an
organization on the Team or Enterprise Cloud plan). Self-hosted runners are allowed.

## Options

Prices and the minutes included change: check them on GitHub's pricing page
(https://github.com/pricing) and its Actions billing docs before choosing. The concurrency numbers
below are GitHub's documented standard-runner limits at the time of writing; check them too.

- **GitHub Pro (personal account).** Takes: upgrading the account. Gains: 40 concurrent jobs
  instead of 20, so a whole CI run starts at once. Same machines (no larger runners). No variable
  to set.
- **GitHub Team, with the repository moved into an organization.** Takes: creating an organization,
  transferring the repository (links and clones redirect, but check secrets, variables and branch
  protection after the move), and the Team plan. Gains: 60 concurrent jobs and larger runners
  (more cores and memory; billed per minute separately). To use one: in the organization's
  Settings > Actions > Runner groups, create a group that the repository can use; in Actions >
  Runners, create a new GitHub-hosted runner (image, size) in that group, with a label such as
  `vu-linux-x64-16core`; then set `CI_RUNNER_LINUX_X64` to that label (likewise for ARM and macOS
  larger runners, where offered).
- **A self-hosted machine (any plan, including today's).** Takes: a machine you keep up, with what
  the GitHub images have preinstalled that CI uses (a C compiler, clang, Python and its test
  packages, PostgreSQL for the services group, `sudo` for the apt steps). In the repository's
  Settings > Actions > Runners > New self-hosted runner, follow the steps, and give it a label when
  configuring: `./config.sh --url https://github.com/vu0tran/vu --token TOKEN --labels vu-linux-x64`
  (then `./svc.sh install && ./svc.sh start` to run it as a service). Set `CI_RUNNER_LINUX_X64` to
  `vu-linux-x64`. Gains: as many cores as the machine has and a warm cache between runs (whether
  GitHub bills self-hosted minutes is on the pricing page too: check it). A self-hosted runner runs one job at a time: register several runners (each with
  the same label) for parallel jobs.

  **Security:** this repository is public, and a self-hosted runner runs the code of whatever job it
  picks up, including pull requests from forks. Either require approval before fork pull requests run workflows (Settings > Actions >
  General, the fork pull request approval setting: choose approval for all outside collaborators,
  and read the diff before approving), or don't route `pull_request` runs from forks to self-hosted
  runners. Use a machine with nothing else of value on it, ideally an ephemeral one
  (`./config.sh --ephemeral`) that is wiped after each job.

## Not changed by the variables

The cache keys and the `runner.os == 'Linux'` checks still use `matrix.os` and the runner's OS, so
a replacement runner must be the same OS and architecture as the platform it stands in for.
