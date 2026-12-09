"""Compiles rule programs into weights for the Rainbow/C51 network
   38 -> dense 256 -> noisy 256 -> noisy 128 -> dense 128 -> dense 153 (3 actions x 51 atoms).
Rule k: h_k = relu(w_k . x + b_k), votes v_k[a]. Action score s_a = sum_k v_k[a] h_k.
Scores are carried as relu(+s), relu(-s) and written into the atom logits as beta*s_a*c_z,
so the expected return rises monotonically with s_a for any linear support."""
import numpy as np, shutil

A, Z, NIN = 3, 51, 38
C = (np.arange(Z) - (Z - 1) / 2) / ((Z - 1) / 2)
SHAPES = {
    "layers/dense/vars/0": (38, 256), "layers/dense/vars/1": (256,),
    "layers/noisy_dense/vars/0": (256, 256), "layers/noisy_dense/vars/1": (256,),
    "layers/noisy_dense/vars/2": (256, 256), "layers/noisy_dense/vars/3": (256,),
    "layers/noisy_dense_1/vars/0": (256, 128), "layers/noisy_dense_1/vars/1": (128,),
    "layers/noisy_dense_1/vars/2": (256, 128), "layers/noisy_dense_1/vars/3": (128,),
    "layers/dense_1/vars/0": (128, 128), "layers/dense_1/vars/1": (128,),
    "layers/dense_2/vars/0": (128, 153), "layers/dense_2/vars/1": (153,),
}


def compile_rules(rules, feat):
    K = len(rules)
    W1, b1, V = np.zeros((NIN, K)), np.zeros(K), np.zeros((K, A))
    for k, r in enumerate(rules):
        for name, c in r["w"].items():
            W1[feat[name], k] = c
        b1[k] = r.get("b", 0.0)
        V[k] = r["votes"]
    return W1, b1, V


def _place(W, l1, l2, l3, l4, W1c, b1c, V, beta):
    d, nd, nd1 = "layers/dense/vars/", "layers/noisy_dense/vars/", "layers/noisy_dense_1/vars/"
    d1, d2 = "layers/dense_1/vars/", "layers/dense_2/vars/"
    W[d + "0"][:, l1] = W1c
    W[d + "1"][l1] = b1c
    W[nd + "0"][l1, :] = 0; W[nd + "2"][l1, :] = 0
    W[nd + "0"][:, l2] = 0; W[nd + "2"][:, l2] = 0; W[nd + "1"][l2] = 0; W[nd + "3"][l2] = 0
    for a in range(A):
        W[nd + "0"][l1, l2[2 * a]] = V[:, a]
        W[nd + "0"][l1, l2[2 * a + 1]] = -V[:, a]
    W[nd1 + "0"][l2, :] = 0; W[nd1 + "2"][l2, :] = 0
    W[nd1 + "0"][:, l3] = 0; W[nd1 + "2"][:, l3] = 0; W[nd1 + "1"][l3] = 0; W[nd1 + "3"][l3] = 0
    W[nd1 + "0"][l2, l3] = 1.0
    W[d1 + "0"][l3, :] = 0; W[d1 + "0"][:, l4] = 0; W[d1 + "1"][l4] = 0
    W[d1 + "0"][l3, l4] = 1.0
    W[d2 + "0"][l4, :] = 0
    for a in range(A):
        W[d2 + "0"][l4[2 * a], a * Z:(a + 1) * Z] = beta * C
        W[d2 + "0"][l4[2 * a + 1], a * Z:(a + 1) * Z] = -beta * C
    return W


def write_from_scratch(rules, feat, beta=1.0):
    W = {k: np.zeros(s, dtype=np.float32) for k, s in SHAPES.items()}
    W1c, b1c, V = compile_rules(rules, feat)
    six = np.arange(6)
    return _place(W, np.arange(len(rules)), six, six, six, W1c, b1c, V, beta)


def forward(W, X, noise=False, rng=np.random.default_rng(0)):
    relu = lambda t: np.maximum(t, 0)
    f = lambda e: np.sign(e) * np.sqrt(np.abs(e))

    def noisy(h, p):
        mw, mb, sw, sb = (W[p + str(i)] for i in range(4))
        if not noise:
            return h @ mw + mb
        ei, eo = f(rng.standard_normal(mw.shape[0])), f(rng.standard_normal(mw.shape[1]))
        return h @ (mw + sw * np.outer(ei, eo)) + mb + sb * eo

    h = relu(X @ W["layers/dense/vars/0"] + W["layers/dense/vars/1"])
    h = relu(noisy(h, "layers/noisy_dense/vars/"))
    h = relu(noisy(h, "layers/noisy_dense_1/vars/"))
    h = relu(h @ W["layers/dense_1/vars/0"] + W["layers/dense_1/vars/1"])
    lg = (h @ W["layers/dense_2/vars/0"] + W["layers/dense_2/vars/1"]).reshape(-1, A, Z)
    p = np.exp(lg - lg.max(-1, keepdims=True))
    return p / p.sum(-1, keepdims=True)


def q_values(p, v_min=-10.0, v_max=10.0):
    return p @ np.linspace(v_min, v_max, Z)


def save_npz(W, path):
    np.savez(path, **{k.replace("/", "__"): v for k, v in W.items()})


def load_npz(path):
    z = np.load(path)
    return {k.replace("__", "/"): z[k] for k in z.files}


def save_into_checkpoint(W, src_h5, dst_h5):
    """Copy an existing Keras online_model.weights.h5 and overwrite its tensors."""
    import h5py
    shutil.copy(src_h5, dst_h5)
    with h5py.File(dst_h5, "r+") as f:
        for k, v in W.items():
            assert f[k].shape == v.shape, (k, f[k].shape, v.shape)
            f[k][...] = v.astype(f[k].dtype)
