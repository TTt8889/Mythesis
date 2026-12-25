#!/usr/bin/env python3
"""Complete vectorized-JAX solution for jax-computing-basics."""
import json
import os

import jax
import jax.numpy as jnp
import numpy as np

APP = "/app"


def arr(path):
    return jnp.asarray(np.load(path))


def solve(items):
    for item in items:
        tid = item["id"]
        inp = os.path.join(APP, item["input"])
        out = os.path.join(APP, item["output"])

        if tid == "basic_reduce":
            x = arr(inp)
            y = jnp.mean(x, axis=1)
        elif tid == "map_square":
            x = arr(inp)
            y = jax.vmap(lambda row: jnp.square(row))(x)
        elif tid == "grad_logistic":
            d = np.load(inp)
            x, yv, w = jnp.asarray(d["x"]), jnp.asarray(d["y"]), jnp.asarray(d["w"])
            def loss(weights):
                return jnp.mean(jnp.logaddexp(0.0, -yv * (x @ weights)))
            y = jax.grad(loss)(w)
        elif tid == "scan_rnn":
            d = np.load(inp)
            seq, Wx, Wh, b = (jnp.asarray(d[k]) for k in ("seq", "Wx", "Wh", "b"))
            def step(h, xt):
                h_new = jnp.tanh(Wx @ xt + Wh @ h + b)
                return h_new, h_new
            _carry, y = jax.lax.scan(step, jnp.zeros((Wh.shape[0],), dtype=seq.dtype), seq)
        elif tid == "jit_mlp":
            d = np.load(inp)
            args = tuple(jnp.asarray(d[k]) for k in ("X", "W1", "b1", "W2", "b2"))
            def mlp(x, W1, b1, W2, b2):
                h = jax.nn.relu(jnp.dot(x, W1) + b1)
                return jnp.dot(h, W2) + b2
            y = jax.jit(mlp)(*args)
        else:
            raise ValueError(f"unknown task id {tid}")

        y = np.asarray(y)
        ref = np.load(os.path.join(APP, "reference", os.path.basename(item["output"])))
        assert y.shape == ref.shape, (tid, y.shape, ref.shape)
        assert np.allclose(y, ref, rtol=1e-5, atol=1e-6), tid
        np.save(out, y)
        print(f"{tid}: shape={y.shape} dtype={y.dtype} wrote {out} verified")


def main():
    solve(json.load(open(os.path.join(APP, "problem.json"))))


if __name__ == "__main__":
    main()
