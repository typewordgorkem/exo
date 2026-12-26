import mlx.core as mx
from mlx_lm.models import gated_delta

# Tokens computed at a time. Each token's copies of the state (2 MB in Qwen4 35B) stay
# allocated until the evaluation they are in is over.
SEGMENT = 32

_original_gated_delta_ops = gated_delta.gated_delta_ops


def _segmented_gated_delta_ops(
    q: mx.array,
    k: mx.array,
    v: mx.array,
    g: mx.array,
    beta: mx.array,
    state: mx.array | None = None,
    mask: mx.array | None = None,
) -> tuple[mx.array, mx.array]:
    """mlx_lm's loop over a prompt's tokens, evaluated a segment at a time. As one graph,
    1700 tokens took 4.5 GB in each of Qwen4 35B's Gated DeltaNet layers."""
    outputs: list[mx.array] = []
    for start in range(0, q.shape[1], SEGMENT):
        part = slice(start, start + SEGMENT)
        y, state = _original_gated_delta_ops(
            q[:, part],
            k[:, part],
            v[:, part],
            g[:, part],
            beta[:, part],
            state,
            None if mask is None else mask[:, part],
        )
        if q.shape[1] > SEGMENT:
            mx.eval(y, state)
        outputs.append(y)
    assert state is not None
    return mx.concatenate(outputs, axis=1), state


def patch_gated_delta_memory() -> None:
    # On Metal a kernel does this loop in place
    if not mx.metal.is_available():
        gated_delta.gated_delta_ops = _segmented_gated_delta_ops
