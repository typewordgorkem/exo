import shutil
from collections.abc import Sequence
from pathlib import Path
from typing import Literal, Self

import psutil

from exo.shared.types.memory import Memory
from exo.shared.types.thunderbolt import ThunderboltIdentifier
from exo.utils.pydantic_ext import FrozenModel

# Video memory a model leaves free on a discrete GPU: prompts need it, and so does the
# desktop drawn by the same card, which flickers without it
GPU_MEMORY_RESERVE = Memory.from_gb(2.5)


class MemoryUsage(FrozenModel):
    ram_total: Memory
    ram_available: Memory
    swap_total: Memory
    swap_available: Memory
    # The most memory a Mac's GPU should use (Metal's recommended working set, about 75% of
    # the RAM). macOS keeps the rest for itself, so a model can't use all of a Mac's free
    # memory. On a discrete GPU, its free memory less GPU_MEMORY_RESERVE. None where it
    # isn't known.
    gpu_working_set: Memory | None = None

    @classmethod
    def from_bytes(
        cls,
        *,
        ram_total: int,
        ram_available: int,
        swap_total: int,
        swap_available: int,
        gpu_working_set: Memory | None = None,
    ) -> Self:
        return cls(
            ram_total=Memory.from_bytes(ram_total),
            ram_available=Memory.from_bytes(ram_available),
            swap_total=Memory.from_bytes(swap_total),
            swap_available=Memory.from_bytes(swap_available),
            gpu_working_set=gpu_working_set,
        )

    @classmethod
    def from_psutil(
        cls, *, override_memory: int | None, gpu_working_set: Memory | None = None
    ) -> Self:
        vm = psutil.virtual_memory()
        sm = psutil.swap_memory()

        return cls.from_bytes(
            ram_total=vm.total,
            ram_available=vm.available if override_memory is None else override_memory,
            swap_total=sm.total,
            swap_available=sm.free,
            gpu_working_set=gpu_working_set,
        )

    def with_gpu_memory(
        self, total: int, free: int, *, override_memory: int | None
    ) -> Self:
        """This report with a discrete GPU's own memory in place of the system's."""
        available = Memory.from_bytes(
            free if override_memory is None else override_memory
        )
        return self.model_copy(
            update={
                "ram_total": Memory.from_bytes(total),
                "ram_available": available,
                "gpu_working_set": max(available - GPU_MEMORY_RESERVE, Memory()),
            }
        )


class DiskUsage(FrozenModel):
    """Disk space usage for the models directory."""

    total: Memory
    available: Memory

    @classmethod
    def from_path(cls, path: Path) -> Self:
        """Get disk usage stats for the partition containing path."""
        total, _used, free = shutil.disk_usage(path)
        return cls(
            total=Memory.from_bytes(total),
            available=Memory.from_bytes(free),
        )


class SystemPerformanceProfile(FrozenModel):
    # TODO: flops_fp16: float

    gpu_usage: float = 0.0
    temp: float = 0.0
    sys_power: float = 0.0
    pcpu_usage: float = 0.0
    ecpu_usage: float = 0.0


InterfaceType = Literal["wifi", "ethernet", "maybe_ethernet", "thunderbolt", "unknown"]


class NetworkInterfaceInfo(FrozenModel):
    name: str
    ip_address: str
    interface_type: InterfaceType = "unknown"


class NodeIdentity(FrozenModel):
    """Static and slow-changing node identification data."""

    model_id: str = "Unknown"
    chip_id: str = "Unknown"
    friendly_name: str = "Unknown"
    os_version: str = "Unknown"
    os_build_version: str = "Unknown"


class NodeNetworkInfo(FrozenModel):
    """Network interface information for a node."""

    interfaces: Sequence[NetworkInterfaceInfo] = []


class NodeThunderboltInfo(FrozenModel):
    """Thunderbolt interface identifiers for a node."""

    interfaces: Sequence[ThunderboltIdentifier] = []


class NodeRdmaCtlStatus(FrozenModel):
    """Whether RDMA is enabled on this node (via rdma_ctl)."""

    enabled: bool


class ThunderboltBridgeStatus(FrozenModel):
    """Whether the Thunderbolt Bridge network service is enabled on this node."""

    enabled: bool
    exists: bool
    service_name: str | None = None
