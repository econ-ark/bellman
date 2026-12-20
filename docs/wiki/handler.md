---
title: Handler
slug: handler
description: An executable implementation of a selected numerical operation.
wiki_status: canonical
last_reviewed: '2026-12-09'
reviewed_by: Codex; aligned with the central Handlers page
sources:
- docs/Bellman-Sym/04a-handlers.md
- docs/bellman-calculus/06-Methods.md
- docs/wiki/addition.md
tags: []
audience: user
type: concept
---

# Handler

A **handler** is a program that computes an [[operator]] of a [[stage]], including the computations inside that operator. One handler can perform several [[task|tasks]]. For example, an expectation handler may evaluate the function at the shock values and sum the weighted results.

A methods file, the [[addition]] to the stage file, names the handler at the operator's task, with or without a [[methods|method]] word: `policy.handler : "cons-port:egm"`. The method and the [[grid]] are components of the operator's [[signature|signature]]; the handler is a named program beside them. [Handlers](../Bellman-Sym/04a-handlers.md) states the entry's rules, the parts it covers, its [[settings]], its inputs and results, and the requirements on an adapter, the code converting inputs and results for another toolkit.
