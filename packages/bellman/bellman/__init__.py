"""Bellman-SYM in one distribution: `bellman.syntax` reads a stage file into
a term, and the folders above it construct, bind and print the stage's
semgraph, its semantic graph.

The package exports no name of its own. A public name is imported from the
namespace of the object it concerns: `bellman.stage`, `bellman.period` or
`bellman.trellis`; the four refusal classes stand in `bellman.refusals`.
Each namespace imports the module that defines a public name when the name
is first used, so that importing the parser imports no DisCoPy.
"""

__all__ = []
