"""How an answer is set: as text, as a drawing or as JSON.

A printed form is written each time it is asked for, from the objects the
construction made, and is stored nowhere; the stage's queries say what a line
says, and this folder sets it. `sheets` sets the stage sheet and `Sheet`,
`drawing` one graph in Graphviz's DOT language, `printed_records` and `cards`
the records that print their own lines, and `answer_encoding` the answer
records of a stage encoding as JSON data.
"""
