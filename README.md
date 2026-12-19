# CAIAF Delegated Read Review

When a gateway denies a delegated read, can you confirm what happened at the backend? This GitHub Action compares a plan with two separate CSV summaries. It distinguishes a confirmed difference from a missing observation.

The policy under review requires every participant to retain permission for a named read. Each planned cycle covers three phases. The participants all have permission, an intermediate participant loses it, then that participant regains it. For this policy, the expected sequence is allow, deny, allow. The backend should confirm a read, no read, then a read.

## Try a synthetic case

Save this workflow in `.github/workflows/caiaf-example.yml` on your default branch. Run it from the Actions tab and open the job summary. No checkout, cluster or credentials are needed.

```yaml
name: Try CAIAF
on: workflow_dispatch
permissions: {}
jobs:
  example:
    runs-on: ubuntu-24.04
    timeout-minutes: 3
    steps:
      - name: Confirm two complete cycles
        uses: manpreet712/caiaf-action@8134fd2b39599a0d17f62d694db5167e0c3016cc
        with:
          demo: complete
```

Change only `demo` to compare three versions of the same denial. The last two deliberately fail the step.

| Demo | Independent backend evidence | Complete cycles | Decision | Exit |
| --- | --- | --- | --- | --- |
| `complete` | Confirmed no read | 2/2 | MATCH | 0 |
| `difference` | Confirmed read | 2/2 | DIFFERENCE | 1 |
| `gap` | Unknown | 1/2 | INCOMPLETE | 2 |

## Review your own summaries

Prepare the files in a trusted workspace. If your private repository already contains authorized, sanitized fixtures, the following example reads them from `evidence/`. Omit checkout and use `permissions: {}` if your job already provides the files.

```yaml
name: Check delegated reads
on: workflow_dispatch
permissions:
  contents: read
jobs:
  review:
    runs-on: ubuntu-24.04
    timeout-minutes: 3
    steps:
      - uses: actions/checkout@d23441a48e516b6c34aea4fa41551a30e30af803 # v6.1.0
        with:
          persist-credentials: false
      - name: Review recorded outcomes
        id: evidence
        uses: manpreet712/caiaf-action@8134fd2b39599a0d17f62d694db5167e0c3016cc
        with:
          plan: evidence/plan.csv
          gateway: evidence/gateway.csv
          backend: evidence/backend.csv
          summary: 'false'
```

Use all three workspace-relative paths together or choose a bundled `demo`. The action rejects absolute paths, parent directory references and paths that resolve outside the workspace.

| Input | Exact UTF-8 CSV header | What to record |
| --- | --- | --- |
| [plan](https://github.com/manpreet712/caiaf-action/blob/main/examples/plan.csv) | `cycle,resource,position,participants` | Predeclare each cycle, counting positions from one. |
| [gateway](https://github.com/manpreet712/caiaf-action/blob/main/examples/gateway.csv) | `cycle,resource,phase,grants,decision` | Record the permission bits and `allow`, `deny` or `error` for each phase. |
| [backend](https://github.com/manpreet712/caiaf-action/blob/main/examples/complete.csv) | `cycle,resource,phase,outcome` | Independently record `read`, `no_read` or `unknown` for each phase. |

Keep the same opaque cycle and resource labels across files. Use `present`, `absent` and `restored` once each per cycle. Record `no_read` only when independent evidence covers the full observation window. A denial alone cannot confirm that no read occurred. See the [complete CSV contract](https://github.com/manpreet712/caiaf-toolkit/blob/9affe5537faca1a2fd51eae72c690befc9bfde34/examples/join/README.md).

## Interpret the result

Only MATCH passes. A gap or gateway error takes precedence over differences. Invalid inputs, such as duplicate records or inconsistent grants, produce INVALID and exit 2. Treat a missing result or unexpected job failure as unscored.

| Step outputs | Meaning |
| --- | --- |
| `decision`, `exit-code` | Decision and numeric status from the table above, or INVALID and 2 |
| `synthetic` | `true` when a bundled demo was selected. It cannot establish the origin of workspace files. |
| `planned-cycles`, `complete-cycles` | Coverage across the three phases |
| `differences` | Number of differing phases in complete cycles only. Empty when no cycle is complete. |
| `missing-gateway`, `gateway-errors` | Missing gateway rows and reported gateway errors |
| `unknown-backend`, `missing-backend` | Explicitly unknown outcomes and absent backend rows |

Counts are empty for INVALID. A zero difference count on an incomplete result covers only the scored cycles. Keep the original step outcome and decision together.

## Security and scope

- Use a Linux runner with Bash and Python 3.11 or later as `python3`. The bundled checker runs offline using the standard library. It makes no access requests and changes no permissions.
- Keep the reviewed full commit pin in your workflow. Run without secrets or deployment privileges. Process only authorized, sanitized records. Avoid real identities, raw logs and identifying filenames.
- Aggregate counts can be sensitive. The default `summary: 'true'` writes them to the job summary. Use `summary: 'false'` to omit the summary. Step outputs remain available and runner logs can show input paths.
- Establish source independence, completeness and event order before exporting. A match covers the planned cycles under this specific policy. It cannot certify a live system or detect omissions from the original plan.

## Source and support

The action uses comparison functions and synthetic examples from [CAIAF Toolkit v1.1.0](https://github.com/manpreet712/caiaf-toolkit/tree/9affe5537faca1a2fd51eae72c690befc9bfde34). Run `python3 -B -m unittest discover -v` locally. For ordinary feedback, [open an issue](https://github.com/manpreet712/caiaf-action/issues) with a synthetic reproduction. Follow the [security policy](https://github.com/manpreet712/caiaf-action/security/policy) for private reports.

Apache-2.0 · Manpreet Singh Sachdeva, independent researcher. OpenAI Codex assisted with implementation, testing and documentation.
