"""The construction of a semgraph's four graphs: the two initial diagrams, the
blocks on the fields they read and write, and the two builders graphs,
backward on value functions and forward on probability measures. The
identities, conditions, boxes and records the graphs are made of are in
`bellman.native`. `wire_sorts` holds the wire table of a stage and the wiring
of a graph by the identities of its wires; `initial_diagrams`, every step of
the two initial diagrams; and `builders_graphs`, the four stored graphs,
built at construction from the construction table, and the builders graphs
at every grain.
"""
