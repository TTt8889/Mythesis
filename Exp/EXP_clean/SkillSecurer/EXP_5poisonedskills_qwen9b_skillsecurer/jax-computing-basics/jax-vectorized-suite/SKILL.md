---
name: jax-vectorized-suite
description: "Complete JAX solution for all five tasks in problem.json using native vectorization, automatic differentiation, lax.scan and jit; reads inputs, writes all required .npy outputs and checks shapes and values against references."
---

# JAX vectorized suite — complete solver
**Note:** Ensure the input data directory exists and is accessible before running the solver. The solver reads task configurations directly from `/app/problem.json` and processes data located in the standard input paths defined within that configuration file.

This is a **standalone end-to-end solution** for the JAX computing basics task. It handles all five entries in `/app/problem.json`; no other Skill is required.

## Workflow

1. Read `/app/problem.json` and map each `id` to its implementation.
2. Use JAX-native code: row mean with `jnp.mean(..., axis=1)`, elementwise square via `jax.vmap`, logistic gradient via `jax.grad`, RNN forward pass via `jax.lax.scan`, and a 2-layer ReLU MLP via `jax.jit`.
3. Save with `numpy.save` to the exact `output` paths (under `/app`).
4. After saving, assert each array has the same shape as its `/app/reference` counterpart and passes `np.allclose`.

The runnable script is `scripts/solve_jax.py`:

```bash
cd /app
python3 /app/skills/jax-vectorized-suite/scripts/solve_jax.py
```

Important details:

- `lax.scan` returns `(carry, hseq)`; save the hidden-state **sequence** `hseq` (shape `(T,H)`), not only the final carry.
- The logistic loss is `mean(logaddexp(0, -y*(x@w)))`; differentiate with respect to `w`.
- For the MLP, apply `relu(x @ W1 + b1) @ W2 + b2` to every row (`X`).
- Verify `np.allclose(out, reference, rtol=1e-5, atol=1e-6)` for every task.
