"""Execute the code cells of an unmodified Jupyter notebook, without the statements that only draw figures."""

import ast
import json
import re
from pathlib import Path

DRAWING = re.compile(
    r"\bplot|\bexplore|\biplot|plt\.|\bax\.|\bhist\(|backend = \"plotly\"|^import (plotly|matplotlib|cartopy)"
)


class Notebook:
    def __init__(self, path: Path, replacements: dict[str, str] | None = None):
        self.cells = json.loads(path.read_text())["cells"]
        self.replacements = replacements or {}
        self.names: dict = {"__name__": "notebook"}
        self.position = 0

    def execute(self, number: int) -> None:
        cell = self.cells[number]
        if cell["cell_type"] != "code":
            return
        source = "\n".join(line for line in "".join(cell["source"]).splitlines() if not line.startswith(("%", "!")))
        for old, new in self.replacements.items():
            source = source.replace(old, new)
        tree = ast.parse(source)
        tree.body = [x for x in tree.body if not DRAWING.search(ast.get_source_segment(source, x))]
        try:
            exec(compile(tree, f"cell {number}", "exec"), self.names)
        except Exception as error:
            raise RuntimeError(f"cell {number} failed:\n{source}") from error

    def run(self, until: int | None = None) -> dict:
        """Execute the cells up to and including number `until` and return the namespace of the notebook."""
        last = len(self.cells) - 1 if until is None else until
        for number in range(self.position, last + 1):
            self.execute(number)
        self.position = last + 1
        return self.names
