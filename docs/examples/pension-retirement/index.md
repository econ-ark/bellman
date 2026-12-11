---
audience: user
type: example
topic: [applications]
---
# Pensions and retirement

A worker holds financial and pension assets and receives uncertain earnings. The worker chooses consumption and pension contributions before deciding whether to work or retire next period. Retirement is irreversible. On retirement, the pension balance is paid out once, while a benefit continues each period.

## 1 The decision sequence

The declaration separates three [stages](../../wiki/stage.md), each stating one decision problem. `worker_saving` writes consumption and contributions; `retire_choice` writes the choice of next period's employment status; `retiree_saving` writes consumption and saving after retirement. A terminal stage stands last in the final period and passes on the terminal value, boundary data equal to zero, whose derivatives its methods file writes as zero. The user still supplies each continuation input required by its backward builders when realizing the model; the trellis file supplies none.

The retirement-choice stage passes financial and pension balances to the work or retire branch. The connections between periods determine which saving stage follows. This makes the order of saving and retirement decisions available for inspection separately from any numerical method.

<a id="2-inspect-the-declaration"></a>

## 2 Declaration files

Read [the retirement-choice stage](https://github.com/econ-ark/bellman/blob/main/applications/pension-retirement/declaration/stages/retire_choice/retire_choice.bl) and the [model's source notes](https://github.com/econ-ark/bellman/blob/main/applications/pension-retirement/economics.md). The files are in `applications/pension-retirement/`; [Bellman Workbench](../../overview/07-workbench.md) displays their equations, variables and diagrams.

No calibration is supplied, and the numerical settings are placeholder values written so that the settings of each stage can be bound. The contribution incentive and terminal value still require confirmation against the model's source. Inspect the declaration as an illustrative model; this page reports no numerical solution.
