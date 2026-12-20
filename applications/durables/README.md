---
title: "The durables model: keeping or adjusting a housing stock"
audience: developer
type: index
---
# The durables model: keeping or adjusting a housing stock

A household holds financial assets and a house; each period it chooses between keeping the house and selling it to buy another, and then chooses its consumption, the adjuster also choosing the new house.

[The durables stages](notebooks/semantic-stage-architecture.ipynb) constructs the 51-period trellis and examines the tenure decision, the two consumption stages and the bequest. The notebook shows how the laws of motion determine the states on each branch and how the branch values determine the tenure policy.

The command `bellman-workbench applications/durables` opens the model in the Workbench.

A program run on this model writes its output into `results/`, which git ignores.
