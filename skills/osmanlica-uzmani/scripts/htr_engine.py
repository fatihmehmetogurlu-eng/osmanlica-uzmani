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
from collections import deque
import json
import math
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
DEFAULT_CHURRO_MODEL = "stanford-oval/churro-3B"
DEFAULT_CHURRO_PROMPT = (
    "Transcribe ONLY the Ottoman Turkish (Arabic script) text visible in this image. "
    "Output raw transcription text only with no English explanation, translation, or XML tags."
)


def _clean_churro_text(raw: str) -> str:
    """CHURRO-3B çıktısındaki İngilizce sohbet ön/son-eklerini ve stray XML/boş etiketleri temizler."""
    s = (raw or "").strip()
    if not s:
        return ""
    s = re.sub(r"</?(?:NoScript|Figure|Caption|Line|Paragraph|TextBlock|Page)\s*>", " ", s, flags=re.IGNORECASE)
    s = re.sub(r"(?:<>\s*)+|(?:</>\s*)+", " ", s)
    lines = [ln.strip() for ln in s.splitlines() if ln.strip()]
    ar_lines: List[str] = []
    for ln in lines:
        if re.match(r"^(?:the\s+(?:provided\s+)?text|here\s+is|this\s+translates|please\s+note|note\s*:)", ln, flags=re.IGNORECASE):
            # Satır içinde tırnaklanmış Arapça ifade varsa koru
            quoted = re.findall(r'["“]([^"”]*[\u0600-\u06FF][^"”]*)["”]', ln)
            if quoted:
                ar_lines.extend(q.strip() for q in quoted if q.strip())
            continue
        if re.search(r"[\u0600-\u06FF]", ln):
            ar_lines.append(ln)
    if ar_lines:
        return re.sub(r"\s+", " ", " ".join(ar_lines)).strip()
    return re.sub(r"\s+", " ", s).strip()


def _has_repetition_loop(text: str, token_count: int = 0, max_new_tokens: int = 160) -> bool:
    """Detect degenerate consecutive/oscillating repetition loops in HTR output."""
    s = (text or "").strip()
    if not s:
        return False
    if re.search(r"(\S{3,})\1{4,}", s):
        return True
    words = [w for w in s.split() if re.search(r"[\w\u0600-\u06FF]", w)]
    if len(words) >= 3:
        # 1-word consecutive repetition >= 3
        run = 1
        for i in range(1, len(words)):
            if words[i] == words[i - 1]:
                run += 1
                if run >= 3:
                    return True
            else:
                run = 1
    # 2-to-5-word n-gram consecutive repetition >= 3
    for n in range(2, 6):
        if len(words) < n * 3:
            continue
        for i in range(len(words) - n * 3 + 1):
            chunk = words[i:i + n]
            if words[i + n:i + 2 * n] == chunk and words[i + 2 * n:i + 3 * n] == chunk:
                return True
    # Oscillating loop near token limit (e.g., "و علي و حسين و علي و حسين ...")
    if token_count >= max(24, int(max_new_tokens * 0.85)) and len(words) >= 10:
        if (len(set(words)) / len(words)) < 0.50:
            return True
    return False


def _trim_repetition_tail(text: str) -> str:
    """Collapse consecutive 1-to-4-word loops (>= 3 repeats) to a single occurrence."""
    words = (text or "").split()
    if not words:
        return ""
    trimmed_any = False
    for n in range(1, 5):
        out: List[str] = []
        i = 0
        while i < len(words):
            if i + n * 3 <= len(words):
                chunk = words[i:i + n]
                k = 1
                while i + (k + 1) * n <= len(words) and words[i + k * n:i + (k + 1) * n] == chunk:
                    k += 1
                if k >= 3:
                    out.extend(chunk)
                    i += k * n
                    trimmed_any = True
                    continue
            out.append(words[i])
            i += 1
        words = out
    res = " ".join(words).strip()
    if trimmed_any:
        res = re.sub(r"(?:\s+(?:و|ve|[\.,:;؛،\-]+))+$", "", res).strip()
    return res


def _clean_prob(value: Any, fallback: Optional[float]) -> Optional[float]:
    if value is None or isinstance(value, bool):
        return fallback
    try:
        p = float(value)
    except (TypeError, ValueError):
        return fallback
    if not math.isfinite(p):
        return fallback
    return max(0.0, min(1.0, p))


def align_token_probs_to_words(
    token_texts: Sequence[str],
    token_probs: Sequence[Optional[float]],
    fallback_conf: Optional[float] = None,
) -> List[Dict[str, Any]]:
    """
    Üretilen alt-kelime (subword) metinlerini ve olasılıklarını boşlukla ayrılan
    kelimelere hizalar; her kelime için ortalama token güven puanını hesaplar.
    Ölçülemeyen olasılıklar sahte varsayılan skor yerine None döndürür.
    """
    if not token_texts:
        return []
    clean_fb = _clean_prob(fallback_conf, None)
    full_text = "".join(token_texts)
    char_probs: List[Optional[float]] = []
    for idx, t in enumerate(token_texts):
        raw_p = token_probs[idx] if idx < len(token_probs) else None
        p = _clean_prob(raw_p, clean_fb)
        char_probs.extend([p] * len(t))

    entries: List[Dict[str, Any]] = []
    for m in re.finditer(r"\S+", full_text):
        word = m.group(0)
        sl = [p for p in char_probs[m.start():m.end()] if p is not None]
        conf = round(sum(sl) / len(sl), 4) if sl else clean_fb
        entries.append({"text": word, "confidence": conf})
    return entries


def align_qwen_tagged_token_probs(
    token_texts: Sequence[str],
    token_probs: Sequence[Optional[float]],
    fallback_conf: Optional[float] = None,
) -> Dict[str, List[Dict[str, Any]]]:
    """
    Qwen çıktısındaki `<arab>...</arab>` ve `<latn>...</latn>` etiketlerini kelime olasılıklarından
    tamamen arındırarak Arapça, Latin ve birincil (Arabic -> Latin -> etiketsiz ham) kelime listeleri döndürür.
    """
    if not token_texts:
        return {"primary": [], "arabic": [], "latin": []}

    clean_fb = _clean_prob(fallback_conf, None)
    full_text = "".join(token_texts)
    char_probs: List[Optional[float]] = []
    for idx, t in enumerate(token_texts):
        raw_p = token_probs[idx] if idx < len(token_probs) else None
        p = _clean_prob(raw_p, clean_fb)
        char_probs.extend([p] * len(t))

    def _slice_words(start: int, end: int) -> List[Dict[str, Any]]:
        seg = full_text[start:end]
        out: List[Dict[str, Any]] = []
        for m in re.finditer(r"\S+", seg):
            w_start = start + m.start()
            w_end = start + m.end()
            sl = [p for p in char_probs[w_start:w_end] if p is not None]
            conf = round(sum(sl) / len(sl), 4) if sl else clean_fb
            out.append({"text": m.group(0), "confidence": conf})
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
            keep_probs: List[float] = []
            for ci in range(ws, we):
                if any(ts <= ci < te for ts, te in tag_spans):
                    continue
                keep_chars.append(full_text[ci])
                cp = char_probs[ci] if ci < len(char_probs) else clean_fb
                if cp is not None:
                    keep_probs.append(cp)
            word = "".join(keep_chars).strip()
            if not word:
                continue
            conf = round(sum(keep_probs) / len(keep_probs), 4) if keep_probs else clean_fb
            primary.append({"text": word, "confidence": conf})

    return {"primary": primary, "arabic": ar_entries, "latin": lat_entries}


def resolve_htr_python(script_dir: Optional[Path] = None) -> Optional[Path]:
    env_py = os.environ.get("OSMANLICA_HTR_PYTHON", "").strip()
    if env_py:
        p = Path(env_py).expanduser()
        if p.is_file():
            return Path(os.path.abspath(str(p)))
    base = Path(script_dir).resolve() if script_dir else Path(__file__).resolve().parent
    roots: List[Path] = [base, base.parent, base.parent.parent, base.parent.parent.parent]
    env_home = os.environ.get("OSMANLICA_HOME", "").strip()
    if env_home:
        roots.append(Path(env_home).expanduser())
    rel_bins = (
        (("Scripts", "python.exe"), ("bin", "python"))
        if os.name == "nt"
        else (("bin", "python"), ("Scripts", "python.exe"))
    )
    for root in roots:
        for rel in rel_bins:
            cand = root / ".venv_htr" / rel[0] / rel[1]
            if cand.is_file():
                return Path(os.path.abspath(str(cand)))
    return None


def _select_cuda_dtype(torch_mod):
    is_bf16 = getattr(torch_mod.cuda, "is_bf16_supported", None)
    try:
        if callable(is_bf16) and is_bf16():
            return torch_mod.bfloat16
    except Exception:
        pass
    return torch_mod.float16


def _select_torch_device_and_dtype(device_arg: str = "auto"):
    import torch

    req = (device_arg or os.environ.get("OSMANLICA_HTR_DEVICE", "auto") or "auto").strip().lower()
    if req == "auto":
        if torch.cuda.is_available():
            return "cuda", _select_cuda_dtype(torch)
        if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            return "mps", torch.bfloat16
        return "cpu", torch.float32
    if req == "cuda":
        return "cuda", _select_cuda_dtype(torch)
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


def _azra_profile(model_id: str) -> str:
    """Set OSMANLICA_AZRA_PROFILE=legacy to restore pre-tuning behavior."""
    choice = os.environ.get("OSMANLICA_AZRA_PROFILE", "").strip().lower()
    if choice not in ("", "legacy", "line"):
        raise ValueError("OSMANLICA_AZRA_PROFILE must be legacy or line")
    return choice or ("line" if model_id == DEFAULT_AZRA_MODEL else "legacy")


def _trim_excess_horizontal_margins(im, pad_px: int = 24):
    """Gerçek metin satırındaki aşırı sol/sağ boş kenarı daraltır; düz/boş görsele dokunmaz."""
    w, h = im.size
    if w < 128 or h < 8:
        return im
    gray = im.convert("L")
    extrema = gray.getextrema()
    if extrema is None or (extrema[1] - extrema[0]) < 15:
        return im
    px = gray.load()
    step_x = max(1, w // 32)
    step_y = max(1, h // 32)
    edge_samples = [px[x, 0] for x in range(0, w, step_x)]
    edge_samples.extend(px[x, h - 1] for x in range(0, w, step_x))
    edge_samples.extend(px[0, y] for y in range(0, h, step_y))
    edge_samples.extend(px[w - 1, y] for y in range(0, h, step_y))
    edge_samples.sort()
    bg_l = int(edge_samples[len(edge_samples) // 2])
    thr = 22
    left = right = None
    scan_step_y = max(1, h // 64)
    for x in range(w):
        if any(abs(px[x, y] - bg_l) > thr for y in range(0, h, scan_step_y)):
            left = x
            break
    if left is None:
        return im
    for x in range(w - 1, -1, -1):
        if any(abs(px[x, y] - bg_l) > thr for y in range(0, h, scan_step_y)):
            right = x
            break
    if right is None or right <= left:
        return im
    new_l = max(0, left - pad_px)
    new_r = min(w, right + pad_px + 1)
    if (w - (new_r - new_l)) >= max(64, int(w * 0.10)):
        return im.crop((new_l, 0, new_r, h))
    return im


def _azra_line_with_meta(image_path: Path):
    """Preserve line proportions and align the canvas with visual patches."""
    target_height = 128
    from PIL import Image
    with Image.open(image_path) as source:
        im = source.convert("RGB")
    im = _trim_excess_horizontal_margins(im, pad_px=24)
    w, h = im.size
    scale = min(target_height / max(1, h), 4096 / max(1, w))
    size = (max(1, round(w * scale)), max(1, round(h * scale)))
    if size != im.size:
        im = im.resize(size, Image.Resampling.LANCZOS)
    width, height = (64 * ((n + 63) // 64) for n in size)
    if (width, height) == size:
        return im, size[1]
    background = im.resize((1, 1), Image.Resampling.BOX).getpixel((0, 0))
    canvas = Image.new("RGB", (width, height), background)
    canvas.paste(im, ((width - size[0]) // 2, (height - size[1]) // 2))
    return canvas, size[1]


def _azra_line(image_path: Path):
    """Preserve line proportions and align the canvas with visual patches."""
    canvas, _ = _azra_line_with_meta(image_path)
    return canvas


def run_azra(
    image_paths: Sequence[Path],
    model_id: Optional[str] = None,
    device_arg: str = "auto",
    prompt: str = DEFAULT_AZRA_PROMPT,
    max_new_tokens: int = 160,
) -> Dict[str, Any]:
    import torch
    from transformers import AutoProcessor, Qwen3_5ForConditionalGeneration

    mid = (model_id or os.environ.get("OSMANLICA_HTR_MODEL_PATH", "").strip() or DEFAULT_AZRA_MODEL)
    profile = _azra_profile(mid)
    legacy = profile == "legacy"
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
        if legacy:
            im = _round64_image(img_path)
            content_h = im.height
        else:
            im, content_h = _azra_line_with_meta(img_path)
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
        # Legacy uses the external resize pass. The new path lets the model
        # processor handle its own patch grid, as in the direct benchmark.
        if legacy:
            from qwen_vl_utils import process_vision_info
            image_inputs, _ = process_vision_info(messages)
        else:
            image_inputs = [im]
        inputs = processor(text=[text_input], images=image_inputs, padding=True, return_tensors="pt").to(device)

        def _generate_once(rep_penalty: float, no_repeat_ngram: int):
            if device == "mps":
                torch.mps.synchronize()
            t0_local = time.perf_counter()
            with torch.inference_mode():
                gen_out_local = model.generate(
                    **inputs,
                    max_new_tokens=max_new_tokens,
                    do_sample=False,
                    repetition_penalty=rep_penalty,
                    no_repeat_ngram_size=no_repeat_ngram,
                    pad_token_id=processor.tokenizer.pad_token_id,
                    eos_token_id=processor.tokenizer.eos_token_id,
                    return_dict_in_generate=True,
                    output_scores=True,
                )
            if device == "mps":
                torch.mps.synchronize()
            dt_local = time.perf_counter() - t0_local
            input_len_local = inputs.input_ids.shape[1]
            seq_ids_local = gen_out_local.sequences[0, input_len_local:]
            scores_local = list(getattr(gen_out_local, "scores", None) or [])
            raw_local = processor.decode(seq_ids_local, skip_special_tokens=True, clean_up_tokenization_spaces=False).strip()
            eos_id_local = processor.tokenizer.eos_token_id
            t_texts: List[str] = []
            t_probs: List[Optional[float]] = []
            for idx_t, tid in enumerate(seq_ids_local.tolist()):
                if eos_id_local is not None and tid == eos_id_local:
                    break
                piece = processor.tokenizer.decode([tid], skip_special_tokens=True, clean_up_tokenization_spaces=False)
                prob: Optional[float] = None
                if idx_t < len(scores_local):
                    try:
                        probs = torch.softmax(scores_local[idx_t][0].float(), dim=-1)
                        prob = _clean_prob(probs[tid].item(), None)
                    except Exception:
                        prob = None
                t_texts.append(piece)
                t_probs.append(prob)
            entries_local = align_token_probs_to_words(t_texts, t_probs, fallback_conf=None)
            if not entries_local and raw_local:
                entries_local = [{"text": w, "confidence": None} for w in raw_local.split()]
            return raw_local, t_texts, entries_local, dt_local

        raw_text, tok_texts, token_entries, dt = _generate_once(
            rep_penalty=1.2 if legacy else 1.0,
            no_repeat_ngram=3 if legacy else 0,
        )
        loop_detected = _has_repetition_loop(raw_text, len(tok_texts), max_new_tokens)
        loop_recovered = False
        loop_unresolved = False
        if loop_detected and not legacy:
            raw2, tok2, ent2, dt2 = _generate_once(rep_penalty=1.25, no_repeat_ngram=4)
            dt += dt2
            raw_text, tok_texts, token_entries = raw2, tok2, ent2
            still_looping = _has_repetition_loop(raw_text, len(tok_texts), max_new_tokens)
            if still_looping:
                trimmed = _trim_repetition_tail(raw_text)
                if trimmed and trimmed != raw_text:
                    conf_queues: Dict[str, deque] = {}
                    for e in token_entries:
                        conf_queues.setdefault(str(e.get("text", "")), deque()).append(e.get("confidence"))
                    raw_text = trimmed
                    new_entries: List[Dict[str, Any]] = []
                    for w in trimmed.split():
                        q = conf_queues.get(w)
                        c_val = _clean_prob(q.popleft(), None) if q else None
                        new_entries.append({"text": w, "confidence": None if c_val is None else round(c_val, 4)})
                    token_entries = new_entries
                still_looping = _has_repetition_loop(raw_text, len(token_entries), max_new_tokens)
            loop_recovered = not still_looping
            loop_unresolved = still_looping

        results.append(
            {
                "dosya": img_path.name,
                "ham_metin": raw_text,
                "token_entries": token_entries,
                "seconds": round(dt, 3),
                "new_tokens": len(tok_texts),
                "hit_token_limit": len(tok_texts) >= max_new_tokens,
                "loop_detected": bool(loop_detected),
                "loop_recovered": bool(loop_recovered),
                "loop_unresolved": bool(loop_unresolved),
                "scaled_image_size": [im.width, im.height],
                "aspect_squashed": bool(content_h < 96),
            }
        )

    return {
        "durum": "ok",
        "backend": "azra",
        "azra_profile": profile,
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
    prompt: Optional[str] = None,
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
    prompt = prompt or (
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
        tok_probs: List[Optional[float]] = []
        for idx, tid in enumerate(seq_ids.tolist()):
            if eos_id is not None and tid == eos_id:
                break
            piece = processor.tokenizer.decode([tid], skip_special_tokens=True, clean_up_tokenization_spaces=False)
            prob: Optional[float] = None
            if idx < len(scores):
                try:
                    probs = torch.softmax(scores[idx][0].float(), dim=-1)
                    prob = _clean_prob(probs[tid].item(), None)
                except Exception:
                    prob = None
            tok_texts.append(piece)
            tok_probs.append(prob)
        tagged_entries = align_qwen_tagged_token_probs(tok_texts, tok_probs, fallback_conf=None)
        token_entries = tagged_entries["primary"]
        token_entries_ar = tagged_entries["arabic"]
        token_entries_lat = tagged_entries["latin"]
        if not token_entries and ham_metin:
            token_entries = [{"text": w, "confidence": None} for w in ham_metin.split()]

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
            valid_confs = [c for c in (_clean_prob(x, None) for x in confs) if c is not None]
            line_avg: Optional[float] = float(sum(valid_confs) / len(valid_confs)) if valid_confs else None
            for m in re.finditer(r"\S+", pred_text):
                if len(confs) == len(pred_text) and m.end() > m.start():
                    sc = [c for c in (_clean_prob(x, None) for x in confs[m.start():m.end()]) if c is not None]
                    tok_conf: Optional[float] = float(sum(sc) / len(sc)) if sc else None
                else:
                    tok_conf = line_avg
                token_entries.append({
                    "text": m.group(0),
                    "confidence": None if tok_conf is None else round(tok_conf, 4),
                })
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


def resolve_kraken_python(script_dir=None):
    from satir_bol import resolve_kraken_yolo_python
    return resolve_kraken_yolo_python(script_dir)


def run_htr_subprocess(
    image_paths: Sequence[Path],
    backend: str = "azra",
    device: str = "auto",
    model_path: Optional[str] = None,
    script_dir: Optional[Path] = None,
    timeout: int = 180,
) -> Dict[str, Any]:
    if backend == "kraken":
        try:
            py_bin = resolve_kraken_python(script_dir=script_dir)
        except RuntimeError as exc:
            return {
                "durum": "yerel_model_yapilandirilmadi",
                "backend": "kraken",
                "mesaj": str(exc),
            }
        if py_bin is None:
            return {
                "durum": "yerel_model_yapilandirilmadi",
                "backend": "kraken",
                "mesaj": "İzole Kraken Python ortamı (.venv_kraken_yolo) veya OSMANLICA_KRAKEN_YOLO_PYTHON bulunamadı.",
            }
    else:
        py_bin = resolve_htr_python(script_dir=script_dir)
        if py_bin is None:
            return {
                "durum": "yerel_model_yapilandirilmadi",
                "mesaj": "İzole HTR Python ortamı (.venv_htr) veya OSMANLICA_HTR_PYTHON bulunamadı.",
            }
    if not py_bin.is_file() or not os.access(py_bin, os.X_OK):
        return {"durum": "backend_hatasi", "backend": backend, "error": "Python çalıştırılamıyor"}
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

    env = {
        **os.environ,
        "HF_HUB_DISABLE_XET": "1",
        "TOKENIZERS_PARALLELISM": "false",
        "PYTHONUTF8": "1",
        "PYTHONIOENCODING": "utf-8",
    }
    try:
        proc = subprocess.run(cmd, env=env, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout)
    except (subprocess.TimeoutExpired, OSError) as exc:
        return {"durum": "backend_hatasi", "backend": backend, "error": str(exc)}
    if proc.returncode != 0:
        return {
            "durum": "backend_hatasi",
            "backend": backend,
            "returncode": proc.returncode,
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


def run_churro(
    image_paths: Sequence[Path],
    model_id: Optional[str] = None,
    device_arg: str = "auto",
    prompt: str = DEFAULT_CHURRO_PROMPT,
    max_new_tokens: int = 512,
) -> Dict[str, Any]:
    """
    Stanford OVAL CHURRO-3B tarihi belge OCR/HTR VLM arka ucu (isteğe bağlı yerel model).
    Model indirilmediyse veya OSMANLICA_HF_OFFLINE=1 iken önbellekte yoksa kapalı hata döndürür.
    """
    import torch
    from PIL import Image
    from transformers import AutoModelForImageTextToText, AutoProcessor

    eff_model = (model_id or os.environ.get("OSMANLICA_CHURRO_MODEL", "") or DEFAULT_CHURRO_MODEL).strip()
    local_only = os.environ.get("OSMANLICA_HF_OFFLINE", "").strip().lower() in ("1", "true", "yes")
    trust_rc = os.environ.get("OSMANLICA_TRUST_REMOTE_CODE", "").strip().lower() in ("1", "true", "yes")
    device, dtype = _select_torch_device_and_dtype(device_arg)
    t0 = time.perf_counter()

    t_load0 = time.perf_counter()
    processor = AutoProcessor.from_pretrained(eff_model, local_files_only=local_only, trust_remote_code=trust_rc)
    model = AutoModelForImageTextToText.from_pretrained(
        eff_model,
        dtype=dtype,
        local_files_only=local_only,
        trust_remote_code=trust_rc,
    ).to(device)
    model.eval()
    if device == "mps":
        torch.mps.synchronize()
    load_sec = time.perf_counter() - t_load0

    results: List[Dict[str, Any]] = []
    for p in image_paths:
        ti = time.perf_counter()
        im = Image.open(p).convert("RGB")
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "image", "image": im},
                    {"type": "text", "text": prompt},
                ],
            }
        ]
        prompt_text = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = processor(text=[prompt_text], images=[im], return_tensors="pt").to(device)
        with torch.inference_mode():
            gen = model.generate(
                **inputs,
                max_new_tokens=max_new_tokens,
                do_sample=False,
                repetition_penalty=1.12,
                return_dict_in_generate=True,
                output_scores=True,
            )
        if device == "mps":
            torch.mps.synchronize()
        in_len = inputs["input_ids"].shape[1]
        out_ids = gen.sequences[0][in_len:]
        raw_text = processor.tokenizer.decode(out_ids, skip_special_tokens=True).strip()
        text = _clean_churro_text(raw_text)
        tok_texts = [processor.tokenizer.decode([tid], skip_special_tokens=True) for tid in out_ids.tolist()]
        tok_probs: List[Optional[float]] = []
        if getattr(gen, "scores", None):
            for step_idx, sc in enumerate(gen.scores):
                if step_idx >= len(out_ids):
                    break
                try:
                    pr = _clean_prob(torch.softmax(sc[0].float(), dim=-1)[int(out_ids[step_idx])].item(), None)
                except Exception:
                    pr = None
                tok_probs.append(pr)
        words = align_token_probs_to_words(tok_texts, tok_probs, fallback_conf=None)
        elapsed = round(time.perf_counter() - ti, 3)
        results.append({
            "dosya": p.name,
            "ham_metin": text,
            "token_entries": words,
            "seconds": elapsed,
            "image": str(p),
            "text": text,
            "tokens": words,
            "elapsed_sec": elapsed,
        })

    total_sec = time.perf_counter() - t0
    return {
        "durum": "ok",
        "backend": "churro",
        "model": eff_model,
        "device": device,
        "dtype": str(dtype),
        "load_seconds": round(load_sec, 2),
        "elapsed_sec": round(total_sec, 3),
        "results": results,
        "sonuclar": results,
    }


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
    parser = argparse.ArgumentParser(description="Osmanlıca yerel HTR motoru (v3.1.1)")
    parser.add_argument("--backend", choices=["auto", "azra", "qwen_lora", "churro", "kraken"], default="auto")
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
        elif backend == "churro":
            out = run_churro(imgs, model_id=args.model or None, device_arg=args.device, max_new_tokens=max(args.max_new_tokens, 320))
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
