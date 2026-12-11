"""The `.bl` text of a stage, the parsed AST it lowers to, the words every
other folder reads, and the setting of printed text in columns.

A text passes in order through `parse`, from `.bl` text to a Lark parse tree;
`lower`, from the parse tree to the parsed AST, the abstract syntax tree of
the file, whose classes in `terms` are generated from the ASDL listings of
`grammars/`; and `union`, the union of a parsed stage file and its parsed
additions, the methods files written as additions to it.
"""
