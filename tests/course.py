"""A made-up course for the tests of the graph and the plans."""

import json
from pathlib import Path

from azvedi.contract import study, units
from azvedi.graph import declarations
from azvedi.plan import study as study_plan


class Course:
    """A made-up course for the graph and the plans: units under `units/`, named by short names in the tests."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.contract("")

    def write(self, path: str, text: str) -> Path:
        """Write a file of the course."""
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        return target

    def contract(self, extra: str, language: str = "en") -> None:
        """Write the contract: the required keys, then `extra`."""
        head = f'schema = 1\ngoal = {{ kind = "learn" }}\nlanguage = {{ texts = "{language}" }}\n'
        self.write("study.toml", head + extra)

    def unit(self, name: str, needs: list[str] | None = None, *, entries: str = "", part: str | None = None) -> None:
        """A unit; `needs` or `entries` give it a `[plan]`, `part` is its prerequisites line."""
        line = "" if part is None else f"\n**Prerequisites:** {part}\n"
        self.write(f"units/{name}/README.md", f"# Title of {name}\n\n**Status:** draft\n{line}")
        if needs is None and not entries:
            return
        listed = json.dumps([f"units/{need}" for need in needs or ()])
        plan = f'[plan]\nschema = 1\noutcome = "o"\nexample = "e"\nself_check = "s"\nprerequisites = {listed}\n'
        self.write(f"units/{name}/README.toml", plan + entries)

    def found(self) -> list[units.Unit]:
        """The discovered units of the course."""
        return units.discover(self.root, study.load(self.root / "study.toml"))

    def material(self) -> declarations.Material:
        """Read the graph as the commands do."""
        contract = study.load(self.root / "study.toml")
        return declarations.read(self.root, contract, units.discover(self.root, contract))

    def plan(
        self,
        *targets: str,
        track: study.Track | None = None,
        verified: tuple[str, ...] = (),
        verified_only: bool = False,
    ) -> study_plan.Plan:
        """The study plan for the named units, for `track`, or for the contract's default; `verified` names them."""
        contract = study.load(self.root / "study.toml")
        graph = self.material().graph
        chosen = track or study_plan.select_track(contract, "", [f"units/{name}" for name in targets])
        statuses = {unit: "verified" if unit.removeprefix("units/") in verified else "draft" for unit in graph.units}
        return study_plan.plan(graph, chosen, statuses, contract.aliases, verified_only=verified_only)


def entry(unit: str, need: str = "required", **extra: str) -> str:
    """One `[[plan.prerequisite]]` table; `goal`, `role`, `branch` go into `when`, `asserted_by` beside it."""
    when = ", ".join(f'{key} = "{value}"' for key, value in extra.items() if key != "asserted_by")
    text = f'\n[[plan.prerequisite]]\nunit = "units/{unit}"\nneed = "{need}"\n'
    text += f"when = {{ {when} }}\n" if when else ""
    return text + (f'asserted_by = "{extra["asserted_by"]}"\n' if "asserted_by" in extra else "")


def names(plan: study_plan.Plan) -> list[str]:
    """The short names of the steps."""
    return [step.unit.removeprefix("units/") for step in plan.steps]
