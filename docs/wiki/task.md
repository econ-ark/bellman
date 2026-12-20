---
title: Task
slug: task
description: One operator can give rise to several numerical tasks, each with its own inputs and outputs.
wiki_status: canonical
last_reviewed: '2026-12-17'
reviewed_by: Codex
sources:
- docs/bellman-calculus/06-Methods.md
- docs/bellman-calculus/APPX-G-FUNCTIONAL-PROGRAMMING.md
- docs/Bellman-Sym/04-methodization.md
- docs/Bellman-Sym/API/stage/07-methods.md
tags:
- operator
- methodization
audience: user
type: concept
---
# Task

A **task** is a computation a solver is asked to perform. One [[operator]] can give rise to several tasks. The **formal Bellman calculus term** describes the model as a composition of operators. The numerical procedure for an operator can introduce tasks of its own.

For example, a model asks for the expected value of a function of an income shock. A solver using a finite approximation may choose points and probabilities, evaluate the function at those points and compute the weighted sum. Summation is a task with its own inputs and output. It takes the function values and probabilities and returns one number. The model’s term still contains a single expectation. A solver that evaluates the integral analytically can dispense with the summation task.

A **slot** holds a choice about how to perform a task. An **address** is the written name of a task, a slot or a [[settings|setting]]. For example, the task of computing the policy has the address `policy`. Its method slot has the address `policy.method` and can be empty until the author chooses a [[methods|method]].

[`stage.tasks()`](../Bellman-Sym/API/stage/07-methods.md) lists the addresses and kinds of tasks the [[stage]] exposes. A solver can perform the summation internally without a separate entry in that listing. See [Methods](../bellman-calculus/06-Methods.md) §1 and [the arrival expectation](../bellman-calculus/APPX-G-FUNCTIONAL-PROGRAMMING.md#81-the-arrival-expectation) for the mathematical example.
