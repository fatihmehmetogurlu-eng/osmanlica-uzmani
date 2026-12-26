#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Modüler Yerel Osmanlıca HTR Motoru (htr_engine.py — v2.8.0)

Desteklenen arka uçlar:
  - azra   : OttomanNLP/Azra-1-Mini-0.8b (veya OSMANLICA_HTR_MODEL_PATH) — Qwen3_5 VLM
  - kraken : Yerel Kraken .mlmodel (OSMANLICA_KRAKEN_MODEL)

Hafif MCP sunucusunu ağır PyTorch/Transformers bağımlılıklarıyla kirletmemek için
izole `.venv_htr` (veya OSMANLICA_HTR_PYTHON) üzerinden alt-süreç olarak çağrılabilir.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

DEFAULT_AZRA_MODEL = "OttomanNLP/Azra-1-Mini-0.8b"
DEFAULT_AZRA_REVISION = "7c1c429e9f3d3bad1d59b6ef802264f694b171be"
DEFAULT_AZRA_PROMPT = "Görseldeki Osmanlıca metni transkribe et:"


def align_token_probs_to_words(
    token_texts: Sequence[str],
    token_probs: Sequence[float],
    fallback_conf: float = 0.70,
) -> List[Dict[str, Any]]:
    """
    Üretilen alt-kelime (subword) metinlerini ve olasılıklarını boşlukla ayrılan
    kelimelere hizalar; her kelime için ortalama token güven puanını hesaplar.
    """
    if not token_texts:
        return []
    full_text = "".join(token_texts)
    char_probs: List[float] = []
    for idx, t in enumerate(token_texts):
        p = float(token_probs[idx]) if idx < len(token_probs) else float(fallback_conf)
        p = max(0.0, min(1.0, p))
        char_probs.extend([p] * len(t))

    entries: List[Dict[str, Any]] = []
    for m in re.finditer(r"\S+", full_text):
        word = m.group(0)
        sl = char_probs[m.start():m.end()]
        conf = (sum(sl) / len(sl)) if sl else float(fallback_conf)
        entries.append({"text": word, "confidence": round(conf, 4)})
    return entries


def align_qwen_tagged_token_probs(
    token_texts: Sequence[str],
    token_probs: Sequence[float],
    fallback_conf: float = 0.70,
) -> Dict[str, List[Dict[str, Any]]]:
    """
    Qwen çıktısındaki `<arab>...</arab>` ve `<latn>...</latn>` etiketlerini kelime olasılıklarından
    tamamen arındırarak Arapça, Latin ve birincil (Arabic -> Latin -> etiketsiz ham) kelime listeleri döndürür.
    """
    if not token_texts:
        return {"primary": [], "arabic": [], "latin": []}

    full_text = "".join(token_texts)
    char_probs: List[float] = []
    for idx, t in enumerate(token_texts):
        p = float(token_probs[idx]) if idx < len(token_probs) else float(fallback_conf)
        p = max(0.0, min(1.0, p))
        char_probs.extend([p] * len(t))

    def _slice_words(start: int, end: int) -> List[Dict[str, Any]]:
        seg = full_text[start:end]
        out: List[Dict[str, Any]] = []
        for m in re.finditer(r"\S+", seg):
            w_start = start + m.start()
            w_end = start + m.end()
            sl = char_probs[w_start:w_end]
            conf = (sum(sl) / len(sl)) if sl else float(fallback_conf)
            out.append({"text": m.group(0), "confidence": round(conf, 4)})
        return out

    m_ar = re.search(r"<arab>(.*?)</arab>", full_text, flags=re.S)
    m_lat = re.search(r"<latn>(.*?)</latn>", full_text, flags=re.S)
    ar_entries = _slice_words(m_ar.start(1), m_ar.end(1)) if m_ar else []
    lat_entries = _slice_words(m_lat.start(1), m_lat.end(1)) if m_lat else []

    if ar_entries:
        primary = ar_entries
    elif lat_entries:
        primary = lat_entries
    else:
        # Etiketler yoksa veya yarımsa tüm XML etiket parçalarını dışarıda bırak.
        primary = []
        tag_spans = [m.span() for m in re.finditer(r"</?(?:arab|latn)>", full_text)]
        for m in re.finditer(r"\S+", full_text):
            ws, we = m.start(), m.end()
            # Token içinde kalan etiket karakterlerini temizle
            keep_chars = []
            keep_probs = []
            for ci in range(ws, we):
                if any(ts <= ci < te for ts, te in tag_spans):
                    continue
                keep_chars.append(full_text[ci])
                keep_probs.append(char_probs[ci] if ci < len(char_probs) else float(fallback_conf))
            word = "".join(keep_chars).strip()
            if not word:
                continue
            conf = (sum(keep_probs) / len(keep_probs)) if keep_probs else float(fallback_conf)
            primary.append({"text": word, "confidence": round(conf, 4)})

    return {"primary": primary, "arabic": ar_entries, "latin": lat_entries}


def resolve_htr_python(script_dir: Optional[Path] = None) -> Optional[Path]:
    env_py = os.environ.get("OSMANLICA_HTR_PYTHON", "").strip()
    if env_py:
        p = Path(env_py).expanduser()
        if p.is_file():
            return Path(os.path.abspath(str(p)))
    base = Path(script_dir).resolve() if script_dir else Path(__file__).resolve().parent
    candidates = [
        base / ".venv_htr" / "bin" / "python",
        base.parent / ".venv_htr" / "bin" / "python",
        base.parent.parent / ".venv_htr" / "bin" / "python",
        base.parent.parent.parent / ".venv_htr" / "bin" / "python",
    ]
    for c in candidates:
        if c.is_file():
            return Path(os.path.abspath(str(c)))
    return None


def _select_torch_device_and_dtype(device_arg: str = "auto"):
    import torch

    req = (device_arg or os.environ.get("OSMANLICA_HTR_DEVICE", "auto") or "auto").strip().lower()
    if req == "auto":
        if torch.cuda.is_available():
            return "cuda", torch.bfloat16
        if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            return "mps", torch.bfloat16
        return "cpu", torch.float32
    if req == "cuda":
        return "cuda", torch.bfloat16
    if req == "mps":
        return "mps", torch.bfloat16
    return "cpu", torch.float32


def _round64_image(image_path: Path):
    from PIL import Image

    im = Image.open(image_path).convert("RGB")
    w, h = im.size
    new_w = max(64, ((w + 63) // 64) * 64)
    new_h = max(64, ((h + 63) // 64) * 64)
    if (new_w, new_h) != (w, h):
        im = im.resize((new_w, new_h), Image.Resampling.LANCZOS)
    return im


def run_azra(
    image_paths: Sequence[Path],
    model_id: Optional[str] = None,
    device_arg: str = "auto",
    prompt: str = DEFAULT_AZRA_PROMPT,
    max_new_tokens: int = 160,
) -> Dict[str, Any]:
    import torch
    from qwen_vl_utils import process_vision_info
    from transformers import AutoProcessor, Qwen3_5ForConditionalGeneration

    mid = (model_id or os.environ.get("OSMANLICA_HTR_MODEL_PATH", "").strip() or DEFAULT_AZRA_MODEL)
    rev = os.environ.get("OSMANLICA_HTR_REVISION", "").strip() or (DEFAULT_AZRA_REVISION if mid == DEFAULT_AZRA_MODEL else None)
    trust_rc = os.environ.get("OSMANLICA_TRUST_REMOTE_CODE", "").strip().lower() in ("1", "true", "yes")
    local_only = os.environ.get("OSMANLICA_HF_OFFLINE", "").strip().lower() in ("1", "true", "yes")
    device, dtype = _select_torch_device_and_dtype(device_arg)

    t_load0 = time.perf_counter()
    processor = AutoProcessor.from_pretrained(mid, revision=rev, trust_remote_code=trust_rc, local_files_only=local_only)
    model = Qwen3_5ForConditionalGeneration.from_pretrained(mid, revision=rev, dtype=dtype, trust_remote_code=trust_rc, local_files_only=local_only)
    model = model.to(device)
    model.eval()
    if device == "mps":
        torch.mps.synchronize()
    load_sec = time.perf_counter() - t_load0

    results: List[Dict[str, Any]] = []
    for img_path in image_paths:
        im = _round64_image(img_path)
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "image", "image": im},
                    {"type": "text", "text": prompt},
                ],
            }
        ]
        text_input = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        image_inputs, _ = process_vision_info(messages)
        inputs = processor(text=[text_input], images=image_inputs, padding=True, return_tensors="pt").to(device)

        if device == "mps":
            torch.mps.synchronize()
        t0 = time.perf_counter()
        with torch.inference_mode():
            gen_out = model.generate(
                **inputs,
                max_new_tokens=max_new_tokens,
                do_sample=False,
                repetition_penalty=1.2,
                no_repeat_ngram_size=3,
                pad_token_id=processor.tokenizer.pad_token_id,
                eos_token_id=processor.tokenizer.eos_token_id,
                return_dict_in_generate=True,
                output_scores=True,
            )
        if device == "mps":
            torch.mps.synchronize()
        dt = time.perf_counter() - t0

        input_len = inputs.input_ids.shape[1]
        seq_ids = gen_out.sequences[0, input_len:]
        scores = list(getattr(gen_out, "scores", None) or [])

        raw_text = processor.decode(seq_ids, skip_special_tokens=True, clean_up_tokenization_spaces=False).strip()

        eos_id = processor.tokenizer.eos_token_id
        tok_texts: List[str] = []
        tok_probs: List[float] = []
        for idx, tid in enumerate(seq_ids.tolist()):
            if eos_id is not None and tid == eos_id:
                break
            piece = processor.tokenizer.decode([tid], skip_special_tokens=True, clean_up_tokenization_spaces=False)
            prob = 0.70
            if idx < len(scores):
                try:
                    probs = torch.softmax(scores[idx][0].float(), dim=-1)
                    prob = float(probs[tid].item())
                except Exception:
                    prob = 0.70
            tok_texts.append(piece)
            tok_probs.append(prob)

        token_entries = align_token_probs_to_words(tok_texts, tok_probs, fallback_conf=0.70)
        if not token_entries and raw_text:
            token_entries = [{"text": w, "confidence": 0.70} for w in raw_text.split()]

        results.append(
            {
                "dosya": img_path.name,
                "ham_metin": raw_text,
                "token_entries": token_entries,
                "seconds": round(dt, 3),
                "new_tokens": len(tok_texts),
            }
        )

    return {
        "durum": "ok",
        "backend": "azra",
        "model": mid,
        "device": device,
        "dtype": str(dtype),
        "load_seconds": round(load_sec, 2),
        "results": results,
    }


def run_qwen_lora(
    image_paths: Sequence[Path],
    adapter_dir: str,
    device_arg: str = "auto",
    max_new_tokens: int = 220,
) -> Dict[str, Any]:
    """Colab/Kaggle'da eğitilen Qwen2.5-VL-3B Chain-of-Paleography LoRA adaptörüyle çıkarım."""
    import torch
    from peft import PeftModel
    from PIL import Image
    from qwen_vl_utils import process_vision_info
    from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration

    ad_path = Path(adapter_dir).expanduser().resolve()
    cfg_path = ad_path / "adapter_config.json"
    if not cfg_path.is_file():
        return {"durum": "yerel_model_bulunamadi", "backend": "qwen_lora", "error": f"adapter_config.json yok: {ad_path}"}
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    base_model_id = str(cfg.get("base_model_name_or_path") or "Qwen/Qwen2.5-VL-3B-Instruct")
    local_only = os.environ.get("OSMANLICA_HF_OFFLINE", "").strip().lower() in ("1", "true", "yes")
    device, dtype = _select_torch_device_and_dtype(device_arg)
    prompt = (
        "Bu Osmanlıca satır görüntüsünü iki aşamada aktar: "
        "Önce gördüğün Arap harfli ham metni <arab>...</arab> içinde, "
        "ardından TTK/TDV Latin çeviriyazısını <latn>...</latn> içinde yaz."
    )

    t_load0 = time.perf_counter()
    processor = AutoProcessor.from_pretrained(str(ad_path), min_pixels=128 * 28 * 28, max_pixels=512 * 28 * 28)
    base_model = Qwen2_5_VLForConditionalGeneration.from_pretrained(
        base_model_id, dtype=dtype, local_files_only=local_only
    )
    model = PeftModel.from_pretrained(base_model, str(ad_path))
    model = model.to(device)
    model.eval()
    if device == "mps":
        torch.mps.synchronize()
    load_sec = time.perf_counter() - t_load0

    results: List[Dict[str, Any]] = []
    for img_path in image_paths:
        im = Image.open(img_path).convert("RGB")
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "image", "image": im},
                    {"type": "text", "text": prompt},
                ],
            }
        ]
        text_input = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        image_inputs, _ = process_vision_info(messages)
        inputs = processor(text=[text_input], images=image_inputs, padding=True, return_tensors="pt").to(device)

        if device == "mps":
            torch.mps.synchronize()
        t0 = time.perf_counter()
        with torch.inference_mode():
            gen_out = model.generate(
                **inputs,
                max_new_tokens=max_new_tokens,
                do_sample=False,
                pad_token_id=processor.tokenizer.pad_token_id,
                eos_token_id=processor.tokenizer.eos_token_id,
                return_dict_in_generate=True,
                output_scores=True,
            )
        if device == "mps":
            torch.mps.synchronize()
        dt = time.perf_counter() - t0

        input_len = inputs.input_ids.shape[1]
        seq_ids = gen_out.sequences[0, input_len:]
        scores = list(getattr(gen_out, "scores", None) or [])
        raw_out = processor.decode(seq_ids, skip_special_tokens=True, clean_up_tokenization_spaces=False).strip()

        m_ar = re.search(r"<arab>(.*?)</arab>", raw_out, flags=re.S)
        m_lat = re.search(r"<latn>(.*?)</latn>", raw_out, flags=re.S)
        ham_ar = m_ar.group(1).strip() if m_ar else ""
        ham_lat = m_lat.group(1).strip() if m_lat else ""
        ham_metin = ham_ar or ham_lat or raw_out

        eos_id = processor.tokenizer.eos_token_id
        tok_texts: List[str] = []
        tok_probs: List[float] = []
        for idx, tid in enumerate(seq_ids.tolist()):
            if eos_id is not None and tid == eos_id:
                break
            piece = processor.tokenizer.decode([tid], skip_special_tokens=True, clean_up_tokenization_spaces=False)
            prob = 0.70
            if idx < len(scores):
                try:
                    probs = torch.softmax(scores[idx][0].float(), dim=-1)
                    prob = float(probs[tid].item())
                except Exception:
                    prob = 0.70
            tok_texts.append(piece)
            tok_probs.append(prob)
        tagged_entries = align_qwen_tagged_token_probs(tok_texts, tok_probs, fallback_conf=0.70)
        token_entries = tagged_entries["primary"]
        token_entries_ar = tagged_entries["arabic"]
        token_entries_lat = tagged_entries["latin"]
        if not token_entries and ham_metin:
            token_entries = [{"text": w, "confidence": 0.70} for w in ham_metin.split()]

        results.append(
            {
                "dosya": img_path.name,
                "ham_metin": ham_metin,
                "ham_arapca": ham_ar,
                "ham_latin": ham_lat,
                "ham_cikti": raw_out,
                "token_entries": token_entries,
                "token_entries_arabic": token_entries_ar,
                "token_entries_latin": token_entries_lat,
                "seconds": round(dt, 3),
                "new_tokens": len(tok_texts),
            }
        )

    return {
        "durum": "ok",
        "backend": "qwen_lora",
        "base_model": base_model_id,
        "model": str(ad_path.name),
        "device": device,
        "dtype": str(dtype),
        "load_seconds": round(load_sec, 2),
        "results": results,
    }


def run_kraken(image_paths: Sequence[Path], model_path: str) -> Dict[str, Any]:
    from PIL import Image
    from kraken import blla, rpred
    from kraken.lib import models

    t_load0 = time.perf_counter()
    model = models.load_any(model_path)
    load_sec = time.perf_counter() - t_load0

    results: List[Dict[str, Any]] = []
    for img_path in image_paths:
        t0 = time.perf_counter()
        im = Image.open(img_path).convert("RGB")
        preds = list(rpred.rpred(model, im, blla.segment(im)))
        raw_text = " ".join(p.prediction for p in preds if getattr(p, "prediction", "")).strip()
        token_entries: List[Dict[str, Any]] = []
        for p in preds:
            pred_text = getattr(p, "prediction", "") or ""
            confs = list(getattr(p, "confidences", None) or [])
            line_avg = float(sum(confs) / len(confs)) if confs else 0.70
            for m in re.finditer(r"\S+", pred_text):
                if len(confs) == len(pred_text) and m.end() > m.start():
                    sc = confs[m.start():m.end()]
                    tok_conf = float(sum(sc) / len(sc))
                else:
                    tok_conf = line_avg
                token_entries.append({"text": m.group(0), "confidence": round(tok_conf, 4)})
        dt = time.perf_counter() - t0
        results.append(
            {
                "dosya": img_path.name,
                "ham_metin": raw_text,
                "token_entries": token_entries,
                "seconds": round(dt, 3),
            }
        )

    return {
        "durum": "ok",
        "backend": "kraken",
        "model": Path(model_path).name,
        "load_seconds": round(load_sec, 2),
        "results": results,
    }


def run_htr_subprocess(
    image_paths: Sequence[Path],
    backend: str = "azra",
    device: str = "auto",
    model_path: Optional[str] = None,
    script_dir: Optional[Path] = None,
    timeout: int = 180,
) -> Dict[str, Any]:
    py_bin = resolve_htr_python(script_dir=script_dir)
    if py_bin is None:
        return {
            "durum": "yerel_model_yapilandirilmadi",
            "mesaj": "İzole HTR Python ortamı (.venv_htr) veya OSMANLICA_HTR_PYTHON bulunamadı.",
        }
    engine_path = Path(__file__).resolve()
    cmd = [
        str(py_bin),
        "-u",
        str(engine_path),
        "--backend",
        backend,
        "--device",
        device,
        "--images",
        *[str(Path(p).resolve()) for p in image_paths],
    ]
    if model_path:
        cmd.extend(["--model", str(model_path)])

    env = {**os.environ, "HF_HUB_DISABLE_XET": "1", "TOKENIZERS_PARALLELISM": "false"}
    proc = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=timeout)
    if proc.returncode != 0:
        return {
            "durum": "backend_hatasi",
            "backend": backend,
            "error": (proc.stderr or proc.stdout or f"returncode={proc.returncode}")[-600:],
        }
    # Parse last JSON line emitted on stdout
    for line in reversed(proc.stdout.splitlines()):
        s = line.strip()
        if s.startswith("{") and s.endswith("}"):
            try:
                return json.loads(s)
            except json.JSONDecodeError:
                pass
    return {
        "durum": "backend_hatasi",
        "backend": backend,
        "error": f"JSON çıktı ayrıştırılamadı: {proc.stdout[-300:]}",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Osmanlıca yerel HTR motoru (v2.8.0)")
    parser.add_argument("--backend", choices=["auto", "azra", "qwen_lora", "kraken"], default="auto")
    parser.add_argument("--device", choices=["auto", "mps", "cpu", "cuda"], default="auto")
    parser.add_argument("--model", default="", help="Model yolu veya Hugging Face kimliği")
    parser.add_argument("--images", nargs="+", type=Path, required=True, help="Satır görsel yolları")
    parser.add_argument("--max-new-tokens", type=int, default=160)
    args = parser.parse_args()

    imgs = [p.resolve() for p in args.images]
    missing = [str(p) for p in imgs if not p.is_file()]
    if missing:
        print(json.dumps({"durum": "hata", "error": f"Görsel bulunamadı: {missing}"}, ensure_ascii=False))
        return 1

    backend = args.backend
    if backend == "auto":
        k_model = os.environ.get("OSMANLICA_KRAKEN_MODEL", "").strip()
        if args.model and (Path(args.model) / "adapter_config.json").is_file():
            backend = "qwen_lora"
        elif args.model.endswith(".mlmodel") or (k_model and Path(k_model).is_file() and not os.environ.get("OSMANLICA_HTR_MODEL_PATH", "").strip()):
            backend = "kraken"
        else:
            backend = "azra"

    try:
        if backend == "qwen_lora":
            ad_path = args.model or os.environ.get("OSMANLICA_HTR_MODEL_PATH", "").strip()
            out = run_qwen_lora(imgs, ad_path, device_arg=args.device, max_new_tokens=max(args.max_new_tokens, 220))
        elif backend == "kraken":
            k_path = args.model or os.environ.get("OSMANLICA_KRAKEN_MODEL", "").strip()
            if not k_path or not Path(k_path).is_file():
                print(json.dumps({"durum": "yerel_model_bulunamadi", "backend": "kraken", "model": k_path}, ensure_ascii=False))
                return 0
            out = run_kraken(imgs, k_path)
        else:
            out = run_azra(
                imgs,
                model_id=args.model or None,
                device_arg=args.device,
                max_new_tokens=args.max_new_tokens,
            )
        print(json.dumps(out, ensure_ascii=False))
        return 0
    except Exception as exc:
        print(json.dumps({"durum": "backend_hatasi", "backend": backend, "error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
