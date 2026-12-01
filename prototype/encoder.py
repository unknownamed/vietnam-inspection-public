"""Real local DINO adapter. Requires the separately installed PyTorch and reviewed repository."""
from pathlib import Path
import numpy as np
from core import letterbox, normalize, sha256


class Encoder:
    def __init__(self, config):
        import torch
        self.torch, self.config = torch, config
        e = config["encoder"]
        self.device = e["device"]
        repo, weights = Path(e["repo"]).resolve(), Path(e["checkpoint"]).resolve()
        if not repo.is_dir() or not weights.is_file():
            raise FileNotFoundError("Local model repository and authorized checkpoint are required")
        if e["family"] == "dinov3":
            self.model = torch.hub.load(str(repo), e["name"], source="local", weights=str(weights))
        elif e["family"] == "dinov2":
            self.model = torch.hub.load(str(repo), e["name"], source="local", pretrained=False)
            state = torch.load(weights, map_location="cpu", weights_only=True)
            self.model.load_state_dict(state, strict=True)
        else:
            raise ValueError("Unsupported backbone; explicitly add and validate its adapter")
        self.model.eval().requires_grad_(False).to(self.device)
        self.weight_hash = sha256(weights)

    def encode(self, image):
        torch, cfg = self.torch, self.config
        prep, e = cfg["preprocess"], cfg["encoder"]
        canvas, valid, meta = letterbox(image, prep["size"], e["patch_size"])
        arr = np.asarray(canvas, dtype=np.float32) / 255.0
        arr = (arr - np.array(prep["normalization_mean"], dtype=np.float32)) / np.array(prep["normalization_std"], dtype=np.float32)
        x = torch.from_numpy(arr.transpose(2, 0, 1).copy()).unsqueeze(0).to(self.device)
        with torch.inference_mode():
            out = self.model.forward_features(x)
            feat = out["x_norm_patchtokens"][0].float().cpu().numpy()
        if feat.shape != (len(valid), e["dimension"]):
            raise ValueError(f"Unexpected feature shape {feat.shape}; model contract mismatch")
        return normalize(feat), valid, meta
