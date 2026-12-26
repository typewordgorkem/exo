"""An NVIDIA node reports its GPU's memory, which is what bounds the models it can hold."""

from exo.shared.types.memory import Memory
from exo.shared.types.profiling import MemoryUsage

SYSTEM = MemoryUsage.from_bytes(
    ram_total=16_000, ram_available=6_000, swap_total=500, swap_available=400
)


def test_gpu_memory_replaces_system_memory() -> None:
    usage = SYSTEM.with_gpu_memory(17_000, 15_000, override_memory=None)
    assert usage.ram_total == Memory.from_bytes(17_000)
    assert usage.ram_available == Memory.from_bytes(15_000)
    assert usage.swap_total == SYSTEM.swap_total


def test_override_still_wins_over_gpu_memory() -> None:
    usage = SYSTEM.with_gpu_memory(17_000, 15_000, override_memory=2_000)
    assert usage.ram_available == Memory.from_bytes(2_000)
