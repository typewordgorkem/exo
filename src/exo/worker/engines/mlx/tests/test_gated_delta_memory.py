import mlx.core as mx
import pytest

from exo.worker.engines.mlx.patches.gated_delta_memory import (
    SEGMENT,
    _original_gated_delta_ops,  # pyright: ignore[reportPrivateUsage]
    _segmented_gated_delta_ops,  # pyright: ignore[reportPrivateUsage]
)


@pytest.mark.parametrize("length", [1, SEGMENT, 2 * SEGMENT + 5])
@pytest.mark.parametrize("masked", [False, True])
def test_segments_give_what_the_whole_prompt_gives(length: int, masked: bool) -> None:
    mx.random.seed(0)
    q = mx.random.normal((2, length, 2, 32)) * 0.03
    k = mx.random.normal((2, length, 2, 32)) * 0.17
    v = mx.random.normal((2, length, 4, 32))
    g, beta = (mx.random.uniform(shape=(2, length, 4)) for _ in range(2))
    state = mx.random.normal((2, 4, 32, 32))
    mask = mx.random.uniform(shape=(2, length)) > 0.3 if masked else None

    whole = _original_gated_delta_ops(q, k, v, g, beta, state, mask)
    parts = _segmented_gated_delta_ops(q, k, v, g, beta, state, mask)

    for expected, actual in zip(whole, parts, strict=True):
        assert mx.array_equal(expected, actual)
