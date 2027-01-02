#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Osmanlı Mühür Kesit Çıkarıcı & Dönmeye Dayanıklı / Sinirsel Parmak İzi Eşleştirici
(muhur_eslestir.py — v3.1.1)

Arka uçlar:
  - lite   : Dönmeye dayanıklı (radyal/halka ortalama + 16-bin yoğunluk histogramı)
             sıfır-bağımlılıklı parmak izi (32 boyut).
  - seal   : İsteğe bağlı enesyila/ottoman-seal-embeddings (torch/transformers gerekir).
  - dinov2 : İsteğe bağlı facebook/dinov2-small görsel embedding.
  - auto   : İstenirse sinirsel, yoksa güvenle lite arka ucuna döner.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
from PIL import Image

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

DEFAULT_SEAL_EMBED_DATASET = "enesyila/ottoman-seal-embeddings"
DEFAULT_SEAL_ENCODER_MODEL = "facebook/dinov3-vits16-pretrain-lvd1689m"
DEFAULT_SEAL_EMBED_MODEL = DEFAULT_SEAL_ENCODER_MODEL
DEFAULT_DINOV2_MODEL = "facebook/dinov2-small"


def compute_seal_fingerprint(img: Image.Image, backend: str = "lite") -> List[float]:
    """
    `lite` modunda dönmeye dayanıklı 32 boyutlu vektör üretir:
      16-bin normalize yoğunluk histogramı + 16 eşmerkezli radyal halka ortalaması.
    """
    eff = (backend or "lite").strip().lower()
    if eff in ("seal", "dinov2"):
        vec = _compute_neural_seal_embedding(img, eff)
        if vec is not None:
            return vec
        if eff != "auto":
            raise RuntimeError(f"Sinirsel mühür arka ucu ({eff}) kullanılamıyor; yerel model/bağımlılık eksik.")

    g = img.convert("L").resize((64, 64), Image.Resampling.LANCZOS)
    arr = np.asarray(g, dtype=np.float32) / 255.0
    hist, _ = np.histogram(arr, bins=16, range=(0.0, 1.0), density=True)

    # Dönmeye dayanıklı (0/90/180/270°) eşmerkezli radyal halka ortalamaları
    yy, xx = np.indices((64, 64), dtype=np.float32)
    cy = cx = 31.5
    radii = np.sqrt((yy - cy) ** 2 + (xx - cx) ** 2)
    max_r = float(np.sqrt(cy ** 2 + cx ** 2))
    ring_edges = np.linspace(0.0, max_r + 1e-5, 17)
    rings = np.zeros(16, dtype=np.float32)
    for i in range(16):
        mask = (radii >= ring_edges[i]) & (radii < ring_edges[i + 1])
        rings[i] = float(arr[mask].mean()) if np.any(mask) else 0.0

    vec = np.concatenate([hist.astype(np.float32), rings])
    norm = float(np.linalg.norm(vec)) or 1.0
    return [round(float(x / norm), 5) for x in vec]


def _compute_neural_seal_embedding(img: Image.Image, backend: str) -> Optional[List[float]]:
    try:
        import torch
        from transformers import AutoImageProcessor, AutoModel
    except Exception:
        return None
    model_id = (
        os.environ.get("OSMANLICA_SEAL_MODEL", DEFAULT_SEAL_ENCODER_MODEL)
        if backend == "seal"
        else os.environ.get("OSMANLICA_DINOV2_MODEL", DEFAULT_DINOV2_MODEL)
    )
    local_only = os.environ.get("OSMANLICA_HF_OFFLINE", "").strip().lower() in ("1", "true", "yes")
    try:
        import torchvision.transforms.functional as _tvf  # noqa: F401
    except Exception:
        pass
    try:
        mdl = AutoModel.from_pretrained(model_id, local_files_only=local_only)
        mdl.eval()
        is_dinov3 = backend == "seal" or getattr(mdl.config, "model_type", "") == "dinov3_vit"
        if is_dinov3:
            # Exact TÜYEK recipe (enesyila/ottoman-seal-embeddings notebook.ipynb):
            # 672x896 bicubic resize, ImageNet norm, concat([CLS, mean(patches)]) skipping register tokens.
            rgb = img.convert("RGB").resize((672, 896), Image.Resampling.BICUBIC)
            arr = np.asarray(rgb, dtype=np.float32) / 255.0
            mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
            std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
            arr = (arr - mean) / std
            pixel_values = torch.from_numpy(arr.transpose(2, 0, 1)).unsqueeze(0)
            with torch.inference_mode():
                out = mdl(pixel_values=pixel_values)
            hs = out.last_hidden_state
            n_reg = int(getattr(mdl.config, "num_register_tokens", 4) or 0)
            cls_tok = hs[:, 0, :]
            patch_mean = hs[:, 1 + n_reg :, :].mean(dim=1)
            feat = torch.cat([cls_tok, patch_mean], dim=-1)[0].float().cpu().numpy()
        else:
            proc = AutoImageProcessor.from_pretrained(model_id, local_files_only=local_only)
            inputs = proc(images=img.convert("RGB"), return_tensors="pt")
            with torch.inference_mode():
                out = mdl(**inputs)
            pooler = getattr(out, "pooler_output", None)
            if pooler is not None and pooler.ndim == 2:
                feat = pooler[0].float().cpu().numpy()
            else:
                feat = out.last_hidden_state[:, 0, :].squeeze(0).float().cpu().numpy()
        norm = float(np.linalg.norm(feat)) or 1.0
        return [round(float(x / norm), 5) for x in feat.tolist()]
    except Exception:
        return None


def search_seal_parquet_catalog(query_vec: List[float], parquet_path: Path, top_k: int = 5) -> List[Dict[str, object]]:
    """
    enesyila/ottoman-seal-embeddings Parquet kataloğunda vektörize kosinüs benzerlik araması.
    """
    q = np.asarray(query_vec, dtype=np.float32)
    q_norm = float(np.linalg.norm(q))
    if q.size == 0 or q_norm == 0.0:
        return []
    q = q / q_norm

    rows_dict: Dict[str, List[object]]
    try:
        import pyarrow.parquet as pq
        table = pq.read_table(str(parquet_path))
        rows_dict = table.to_pydict()
    except ImportError:
        import pandas as pd
        df = pd.read_parquet(str(parquet_path))
        rows_dict = {col: df[col].tolist() for col in df.columns}

    if not rows_dict:
        return []

    n_rows = len(next(iter(rows_dict.values())))
    if n_rows == 0:
        return []

    # Sorgu vektörüyle aynı boyuttaki embedding sütununu otomatik bul
    emb_col: Optional[str] = None
    for col, vals in rows_dict.items():
        sample = next((v for v in vals if v is not None), None)
        if sample is not None and isinstance(sample, (list, tuple, np.ndarray)) and len(sample) == q.size:
            emb_col = col
            break
    if emb_col is None:
        return []

    mat = np.vstack([np.asarray(v, dtype=np.float32) for v in rows_dict[emb_col]])
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    norms = np.where(norms == 0.0, 1.0, norms)
    sims = (mat / norms) @ q

    k = min(max(1, int(top_k)), n_rows)
    top_idx = np.argsort(-sims)[:k]
    ids = rows_dict.get("id")
    uris = rows_dict.get("uri")
    etikets = rows_dict.get("etiket")
    results: List[Dict[str, object]] = []
    for idx in top_idx.tolist():
        item: Dict[str, object] = {"benzerlik": round(float(sims[idx]), 4)}
        if ids is not None:
            item["id"] = ids[idx]
        if uris is not None:
            item["uri"] = uris[idx]
        if etikets is not None:
            item["etiket"] = etikets[idx]
        results.append(item)
    return results


def cosine_sim(a: List[float], b: List[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def main() -> int:
    parser = argparse.ArgumentParser(description="Osmanlı Mühür Parmak İzi ve Eşleştirici")
    parser.add_argument("--gorsel", required=True, help="Mühür veya belge görseli yolu")
    parser.add_argument("--katalog", default="", help="JSON veya Parquet mühür parmak izi kataloğu (opsiyonel)")
    parser.add_argument("--ekle-etiket", default="", help="Mührü verilen etiketle kataloğa ekle (yalnızca JSON)")
    parser.add_argument("--backend", choices=["auto", "lite", "seal", "dinov2"], default="auto")
    args = parser.parse_args()

    img = Image.open(args.gorsel)
    used_backend = "lite"
    if args.backend in ("seal", "dinov2"):
        fp = compute_seal_fingerprint(img, backend=args.backend)
        used_backend = args.backend
    elif args.backend == "auto":
        vec = _compute_neural_seal_embedding(img, "seal")
        if vec is not None:
            fp = vec
            used_backend = "seal"
        else:
            fp = compute_seal_fingerprint(img, backend="lite")
            used_backend = "lite"
    else:
        fp = compute_seal_fingerprint(img, backend="lite")

    out: Dict[str, object] = {
        "gorsel": args.gorsel,
        "boyut": list(img.size),
        "backend": used_backend,
        "donmeye_dayanikli": True,
        "parmak_izi_len": len(fp),
    }

    if args.katalog:
        kat_p = Path(args.katalog)
        if kat_p.suffix.lower() == ".parquet":
            out["en_yakin_muhurler"] = search_seal_parquet_catalog(fp, kat_p, top_k=5)
        else:
            items = json.loads(kat_p.read_text(encoding="utf-8")) if kat_p.exists() else []
            scored = [
                {"etiket": it["etiket"], "benzerlik": round(cosine_sim(fp, it["vec"]), 4), "gorsel": it.get("gorsel", "")}
                for it in items if len(it.get("vec", [])) == len(fp)
            ]
            scored.sort(key=lambda x: x["benzerlik"], reverse=True)
            out["en_yakin_muhurler"] = scored[:5]
            if args.ekle_etiket:
                items.append({"etiket": args.ekle_etiket, "gorsel": args.gorsel, "backend": used_backend, "vec": fp})
                kat_p.parent.mkdir(parents=True, exist_ok=True)
                kat_p.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
                out["eklendi"] = args.ekle_etiket

    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
