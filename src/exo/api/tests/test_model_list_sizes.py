"""The model list tells what a model takes in memory apart from what it downloads."""

from typing import cast

from exo.api.main import API

QWEN4 = "mlx-community/Qwen4-35B-A3B-4bit"


async def test_a_model_partly_left_on_disk_lists_a_smaller_memory_size() -> None:
    # Listing every model reads only the cards
    models = (await API.get_models(cast(API, cast(object, None)), status=None)).data
    sizes = {m.id: (m.memory_size_megabytes, m.storage_size_megabytes) for m in models}
    memory, storage = sizes[QWEN4]
    assert 0 < memory < storage
    assert all(0 < memory <= storage for memory, storage in sizes.values())
