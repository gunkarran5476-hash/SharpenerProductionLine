from __future__ import annotations

import random
from abc import ABC, abstractmethod
from collections import deque
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Deque, List, Optional


class Quality(Enum):
    """Quality grade assigned by inspection stations."""
    OK = auto()
    DEFECTIVE = auto()


@dataclass
class Component:
    """A generic part that goes into a sharpener (bolt, blade, body, lid)."""
    name: str
    serial: int
    quality: Quality = Quality.OK


@dataclass
class Sharpener:
    """Finished or in-progress sharpener: a composition of components."""
    serial: int
    bolt: Optional[Component] = None
    blade: Optional[Component] = None
    body: Optional[Component] = None
    lid: Optional[Component] = None
    quality: Quality = Quality.OK
    packaged: bool = False

    def is_complete(self) -> bool:
        """Has every component been installed?"""
        return all([self.bolt, self.blade, self.body, self.lid])


class Station(ABC):
    """Abstract base for any station on the line.

    Every concrete station must implement `process`, which takes one item
    from its input and returns the (possibly transformed) item, or None
    if the item should be discarded (e.g., failed QC).
    """

    def __init__(self, name: str, defect_rate: float = 0.0):
        self.name = name
        self.defect_rate = defect_rate
        self.processed = 0
        self.rejected = 0

    @abstractmethod
    def process(self, item):
        ...

    def _maybe_defect(self) -> Quality:
        """Helper: simulate manufacturing variance."""
        return (
            Quality.DEFECTIVE
            if random.random() < self.defect_rate
            else Quality.OK
        )

    def log(self, message: str) -> None:
        print(f"[{self.name:<18}] {message}")


class ComponentMaker(Station):
    """Manufactures one type of component (bolts, blades, ...)."""

    def __init__(self, component_name: str, defect_rate: float = 0.05):
        super().__init__(name=f"Make {component_name}", defect_rate=defect_rate)
        self.component_name = component_name
        self._counter = 0

    def process(self, _ignored=None) -> Component:
        self._counter += 1
        self.processed += 1
        part = Component(
            name=self.component_name,
            serial=self._counter,
            quality=self._maybe_defect(),
        )
        self.log(f"produced {part.name}#{part.serial} -> {part.quality.name}")
        return part


class QualityControl(Station):
    """Discards defective components before they reach assembly."""

    def process(self, item: Component) -> Optional[Component]:
        self.processed += 1
        if item.quality is Quality.DEFECTIVE:
            self.rejected += 1
            self.log(f"REJECT {item.name}#{item.serial}")
            return None
        self.log(f"pass   {item.name}#{item.serial}")
        return item


class AssemblyStation(Station):
    """Combines four good components into a single sharpener."""

    def __init__(self, defect_rate: float = 0.02):
        super().__init__(name="Assembly", defect_rate=defect_rate)
        self._counter = 0

    def process(self, parts: dict) -> Sharpener:
        self._counter += 1
        self.processed += 1
        sharpener = Sharpener(
            serial=self._counter,
            bolt=parts["bolt"],
            blade=parts["blade"],
            body=parts["body"],
            lid=parts["lid"],
            quality=self._maybe_defect(),  # assembly itself can fail
        )
        self.log(f"assembled Sharpener#{sharpener.serial} -> {sharpener.quality.name}")
        return sharpener


class FinalInspection(Station):
    """Final QC: a sharpener must be complete *and* non-defective."""

    def __init__(self):
        super().__init__(name="Final QC")

    def process(self, sharpener: Sharpener) -> Optional[Sharpener]:
        self.processed += 1
        if not sharpener.is_complete() or sharpener.quality is Quality.DEFECTIVE:
            self.rejected += 1
            self.log(f"REJECT Sharpener#{sharpener.serial}")
            return None
        self.log(f"pass   Sharpener#{sharpener.serial}")
        return sharpener


class Packaging(Station):
    """Wraps the sharpener — the last step before shipping."""

    def __init__(self):
        super().__init__(name="Packaging")

    def process(self, sharpener: Sharpener) -> Sharpener:
        self.processed += 1
        sharpener.packaged = True
        self.log(f"packaged Sharpener#{sharpener.serial}")
        return sharpener


class ProductionLine:
    """Runs the whole line for a target number of sharpeners."""

    COMPONENT_NAMES = ("bolt", "blade", "body", "lid")

    def __init__(self):
        self.makers = {n: ComponentMaker(n) for n in self.COMPONENT_NAMES}
        self.qcs = {n: QualityControl(name=f"QC {n}") for n in self.COMPONENT_NAMES}
        self.bins: dict[str, Deque[Component]] = {
            n: deque() for n in self.COMPONENT_NAMES
        }
        self.assembly = AssemblyStation()
        self.final_qc = FinalInspection()
        self.packaging = Packaging()
        self.shipped: List[Sharpener] = []

    def _refill_bins(self) -> None:
        """Make + inspect components until each bin has at least one."""
        for name in self.COMPONENT_NAMES:
            while not self.bins[name]:
                raw = self.makers[name].process()
                inspected = self.qcs[name].process(raw)
                if inspected is not None:
                    self.bins[name].append(inspected)

    def _assemble_one(self) -> Optional[Sharpener]:
        parts = {n: self.bins[n].popleft() for n in self.COMPONENT_NAMES}
        sharpener = self.assembly.process(parts)
        sharpener = self.final_qc.process(sharpener)
        if sharpener is None:
            return None
        return self.packaging.process(sharpener)

    def run(self, target: int) -> None:
        """Produce `target` shippable sharpeners."""
        print(f"\n=== Starting production: target = {target} sharpeners ===\n")
        while len(self.shipped) < target:
            self._refill_bins()
            sharpener = self._assemble_one()
            if sharpener is not None:
                self.shipped.append(sharpener)
        self._report()

    def _report(self) -> None:
        print("\n=== Production report ===")
        all_stations: list[Station] = [
            *self.makers.values(),
            *self.qcs.values(),
            self.assembly,
            self.final_qc,
            self.packaging,
        ]
        for s in all_stations:
            print(
                f"{s.name:<18} processed={s.processed:<4} rejected={s.rejected}"
            )
        print(f"\nShipped sharpeners: {len(self.shipped)}")


if __name__ == "__main__":
    random.seed(42)  # reproducible classroom output
    ProductionLine().run(target=5)
