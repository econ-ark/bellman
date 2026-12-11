"""The Bellman factory: files into records, records into stages, the binding
of a trellis, the joins and drawings of its periods, and the interactive view
of a stage or a trellis.

A trellis is the author's diagram of periods and their connections.
Positions identify occurrences and select recipe bindings; they are not
implicit inputs to the stage operators. Recipes retain their calibration
lists and method assignments by ranges of positions. A stage is bound by
`bind`, one layer in each call, or by `elaborate_stage` from the sources its
record supplies.
"""
