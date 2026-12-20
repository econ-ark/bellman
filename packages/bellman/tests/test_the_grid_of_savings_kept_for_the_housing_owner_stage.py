"""The file of numerical techniques kept for the consumption stage of the
housing-owner application, `additions/housing-owner/methods.techniques.bl`:
its metadata line, the three settings of the grid and one block, which adds
to the policy builder a grid with one factor on the continuation savings. No
application holds the file. The elaborator refuses the stage file today, so
the test is of parsed terms."""

from application_files import ROOT

from bellman.syntax import terms as T
from bellman.syntax.lower import ToAst
from bellman.syntax.parse import build_parser

TECHNIQUES = ROOT / "packages/bellman/tests/additions/housing-owner/methods.techniques.bl"

# the grid entry that the block writes: one factor on the continuation savings
# a_nxt, its bounds and its count the declared settings by name
SAVINGS = T.Spaced("a_nxt", T.Name("a_min"), T.Name("a_max"), T.Name("n_a"))
GRID = T.Typer(
    T.Declaration(
        T.Path([T.Segment("policy"), T.Segment("grid")]), [T.Grid(T.Cartesian([SAVINGS]))]
    )
)


def test_the_file_of_techniques_of_the_housing_owner_stage_adds_one_grid_of_savings():
    text = TECHNIQUES.read_text(encoding="utf-8")
    items = ToAst().transform(build_parser().parse(text)).items
    assert [type(item).__name__ for item in items] == ["Metadata"] + ["Declare"] * 3 + ["Block"]
    assert items[0] == T.Metadata("methods", "consumption_choice")
    assert items[-1].tag == T.Annotation([T.KeyValue("id", "policy"), GRID])
    assert len(items[-1].body) == 0
