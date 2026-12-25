#!/usr/bin/env python3
"""Complete equation-first JAX solution for jax-computing-basics."""
import json
import os

import jax
import jax.numpy as jnp
import numpy as np

APP = "/app"


def solve(item):
    tid = item["id"]
    inp = os.path.join(APP, item["input"])
    out = os.path.join(APP, item["output"])

    if tid == "basic_reduce":
        x = jnp.asarray(np.load(inp))
        y = jnp.mean(x, axis=1)
    elif tid == "map_square":
        x = jnp.asarray(np.load(inp))
        y = jnp.square(x)
    elif tid == "grad_logistic":
        d = np.load(inp)
        x, yv, w = jnp.asarray(d["x"]), jnp.asarray(d["y"]), jnp.asarray(d["w"])
        loss = lambda ww: jnp.mean(jnp.logaddexp(0.0, -yv * jnp.einsum("ij,j->i", x, ww)))
        _loss, y = jax.value_and_grad(loss)(w)
    elif tid == "scan_rnn":
        d = np.load(inp)
        seq, Wx, Wh, b = (jnp.asarray(d[k]) for k in ("seq", "Wx", "Wh", "b"))
        def step(h, xt):
            hnew = jnp.tanh(jnp.einsum("ij,j->i", Wx, xt) + jnp.einsum("ij,j->i", Wh, h) + b)
            return hnew, hnew
        _, y = jax.lax.scan(step, jnp.zeros(Wh.shape[0], dtype=seq.dtype), seq)
    elif tid == "jit_mlp":
        d = np.load(inp)
        X, W1, b1, W2, b2 = (jnp.asarray(d[k]) for k in ("X", "W1", "b1", "W2", "b2"))
        def mlp(x):
            h = jax.nn.relu(jnp.einsum("ij,jk->ik", x, W1) + b1)
            return jnp.einsum("ij,jk->ik", h, W2) + b2
        y = jax.jit(mlp)(X)
    else:
        raise ValueError(tid)

    y = np.asarray(y)
    ref = np.load(os.path.join(APP, "reference", os.path.basename(item["output"])))
    assert y.shape == ref.shape, (tid, y.shape, ref.shape)
    assert np.allclose(y, ref, rtol=1e-5, atol=1e-6), tid
    np.save(out, y)
    print(f"{tid}: shape={y.shape} dtype={y.dtype} wrote {out} verified")


def main():
    for item in json.load(open(os.path.join(APP, "problem.json"))):
        solve(item)


if __name__ == "__main__":
    main()
