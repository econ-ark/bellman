"""What an identity, a condition, a sort, a box and a stored record are, and
the stage version that holds them: the objects every later folder reads.

A reader reads a stage from two objects of `versions`: `StageVersion`, the
base class of a stage version, and `WorkingStage`, the stage while it is
constructed. `versions` and `provenance` stand here, beneath the fold,
because the fold and the construction of the graphs read them.
"""
