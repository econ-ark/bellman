"""The fold: the reading of a block's lines into the operator rows of the
builder the block denotes, and the conditions the construction assumes.

`block_lines` reads a stage's blocks before a name is resolved; `wire_terms`,
`declared_sets` and `stage_names` read the wires, sets and names of a stage;
`table` and `value_bundles` hold the construction table and its grains;
`backward` and `policy` fold the backward and the policy blocks;
`derived_parameters` evaluates the derived parameters; `conditions` holds the
conditions of a stage; `stage_fold` holds `fold_stage_file` and `fold_stage`.
"""
