"""Forge Neo port of sorryhyun/ComfyUI-Anima-DAVE (MIT, Seunghyun Ji)."""

import logging
from contextlib import ExitStack
from functools import lru_cache
from pathlib import Path

import numpy as np
import torch

log = logging.getLogger("forge.dave")


@lru_cache(maxsize=2)
def mask(arch):
    name = "moss_dave_alpha.npz" if arch == "moss" else "dave_alpha.npz"
    with np.load(Path(__file__).with_name(name)) as data:
        return data["weight"], np.asarray(data.get("exclude_channels", ()), dtype=np.int64)


def _dc_hook(atten: float):
    """Post-``forward`` hook: ``out ← out − atten · μ`` (μ = per-channel DC mean).

    The reduction keeps batch (dim 0) and channel (last dim); for ComfyUI's
    predict2 block output ``(B,T,H,W,D)`` that is dims ``(1,2,3)``. Generalized to
    ``range(1, ndim-1)`` so any 3D-token layout still reduces correctly.
    """

    def hook(_module, _inputs, output: torch.Tensor) -> torch.Tensor:
        dims = tuple(range(1, output.ndim - 1)) or (1,)
        mu = output.float().mean(dim=dims, keepdim=True)
        return (output.float() - atten * mu).to(output.dtype)

    return hook


def _moss_keep(exclude: np.ndarray, dim: int, device) -> torch.Tensor | None:
    """``(dim,)`` 1/0 channel mask, 0 on the excluded channels; None when none are.

    Built eagerly in the wrapper: under a compiled block, dynamo traces the hook, and
    a ``torch.from_numpy`` inside it fails its own guard under ``inference_mode``."""
    if not exclude.size:
        return None
    keep = torch.ones(dim, device=device)
    keep[exclude.tolist()] = 0.0
    return keep


def _moss_dc_hook(atten: float, n_img: int, keep: torch.Tensor | None):
    """Edit only the image prefix of [batch, image + text + references, channels]."""

    def hook(_module, _inputs, output: torch.Tensor) -> torch.Tensor:
        # Forge preprocess_refs passes a seventh argument (KV output buffer).
        if len(_inputs) >= 7 and _inputs[6] is not None:
            return output
        img = output[:, :n_img]
        mu = img.float().mean(dim=1, keepdim=True)
        if keep is not None:
            mu = mu * keep
        img.copy_(img.float() - atten * mu)
        return output

    return hook


def active(schedule, sigma, tau, steps):
    if tau == 0:
        return True
    if schedule is None or len(schedule) < 2:
        return False
    # Forge stores the full schedule even when img2img runs only its tail.
    count = min(steps or len(schedule) - 1, len(schedule) - 1)
    k = max(1, min(count, round(tau * count)))
    return bool(sigma.flatten()[0] > schedule[-count - 1 + k])


def patch(unet, strength, tau, steps=None, block_range=None):
    dm = getattr(unet.model, "diffusion_model", None)
    model_type = type(getattr(dm, "_orig_mod", dm))
    identity = (model_type.__module__, model_type.__name__)
    if identity == ("backend.nn.anima", "Anima"):
        arch, blocks = "anima", dm.blocks
    elif identity == ("backend.nn.moss_image", "MOSSImage"):
        arch, blocks = "moss", dm.layers
    else:
        return None
    weights, exclude = mask(arch)
    if len(blocks) != len(weights) or (exclude.size and dm.video_embedder.out_features <= exclude.max()):
        log.warning("DAVE skipped: incompatible %s dimensions", arch)
        return None
    if block_range is not None:
        first, last = block_range
        if not 0 <= first <= last < len(blocks):
            log.warning("DAVE skipped: invalid block range %s for %s", block_range, arch)
            return None
        pool = [(i, strength) for i in range(first, last + 1)]
    else:
        pool = [(i, strength * float(w)) for i, w in enumerate(weights) if w > 0]

    def modifier(model, x, timestep, uncond, cond, scale, options, seed):
        schedule = options.get("transformer_options", {}).get("sampling_sigmas")
        if model.diffusion_model is dm and active(schedule, timestep, tau, steps):
            previous = options.get("model_function_wrapper")

            def wrapped(apply, params):
                latent = params["input"]
                if arch == "moss":
                    keep = _moss_keep(exclude, dm.video_embedder.out_features, latent.device)
                    n_img = latent.shape[-2] * latent.shape[-1]

                with ExitStack() as hooks:
                    for index, dose in pool:
                        if arch == "moss":
                            hook = _moss_dc_hook(dose, n_img, keep)
                        else:
                            hook = _dc_hook(dose)
                        hooks.enter_context(blocks[index].register_forward_hook(hook))
                    if previous is not None:
                        return previous(apply, params)
                    return apply(latent, params["timestep"], **params["c"])

            # Scope the wrapper to this CFG call and preserve other extensions.
            options = dict(options, model_function_wrapper=wrapped)
        return model, x, timestep, uncond, cond, scale, options, seed

    result = unet.clone()
    result.add_conditioning_modifier(modifier)
    return result, arch
