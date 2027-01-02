#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
İsteğe Bağlı Akademik Sinirsel Osmanlıca Dil Modeli Katmanı (neural_lm.py — v3.0.0)

Helsinki Üniversitesi (Enes Yılandiloğlu) Osmanlıca dil ve NER modelleriyle uyumludur:
  - Genel MLM  : enesyila/ota-roberta-base
  - Kadı/Hukuk : enesyila/ota-roberta-base-kadisicilleri
  - NER        : enesyila/ota-mdeberta-v3-base-ner

Önemli:
  - Yalnızca ticari olmayan akademik kullanım içindir (model lisanslarına tabidir).
  - Görsel Kanıt Önceliği: `MAX_NEURAL_LM_BONUS = 6.0` — rasm katmanı önceliğini (100.0)
    ASLA aşmaz ve yalnızca verilen aday listesini yeniden sıralar (yeni kelime uydurmaz).
  - İzole `.venv_htr` alt-süreci üzerinden çağrılır; kurulu değilse sessizce devre dışı kalır.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

DEFAULT_MLM_GENERAL = "enesyila/ota-roberta-base"
DEFAULT_MLM_KADI = "enesyila/ota-roberta-base-kadisicilleri"
DEFAULT_NER_MODEL = "enesyila/ota-mdeberta-v3-base-ner"
DEFAULT_TRANSLIT_MODEL = "enesyila/Ota-Translit-Qwen3.5-4B"
DEFAULT_MODEL_REVISIONS = {
    DEFAULT_MLM_GENERAL: "e72330cba4d92be65609b346ec9ea22d620a7fed",
    DEFAULT_MLM_KADI: "635dfbe4b332bf8f73a85778a92896e5fcd0293f",
    DEFAULT_NER_MODEL: "465d423b9992aa5cc24978184615f499663d26bf",
}
MAX_NEURAL_LM_BONUS = 6.0

_LEGAL_HINT_RE = re.compile(
    r"\b(?:kadı|kadi|sicil|ilam|ilâm|fetva|hüccet|huccet|mahkeme|"
    r"şer['’‘`]?i(?:yye|ye)?|ser['’‘`]?i(?:yye|ye)?|şeriat|seriat)\b"
)


def select_mlm_model(belge_turu: str = "", fon_kodu: str = "") -> str:
    env_m = os.environ.get("OSMANLICA_LM_MODEL", "").strip()
    if env_m:
        return env_m
    probe = f"{belge_turu or ''} {fon_kodu or ''}".replace("İ", "i").replace("I", "ı").lower().replace("\u0307", "")
    if _LEGAL_HINT_RE.search(probe):
        return DEFAULT_MLM_KADI
    return DEFAULT_MLM_GENERAL


def select_ner_model() -> str:
    env_m = os.environ.get("OSMANLICA_NER_MODEL", "").strip()
    return env_m if env_m else DEFAULT_NER_MODEL


def rerank_with_visual_guard(
    candidates: Sequence[Dict[str, Any]],
    lm_logprobs: Dict[str, float],
    max_bonus: float = MAX_NEURAL_LM_BONUS,
) -> List[Dict[str, Any]]:
    """
    Görsel kanıt öncelikli yeniden sıralama (katı leksikografik öncelik):
      - Liste dışı yeni kelime üretmez.
      - Her adayın sinirsel LM bonusu [0, max_bonus] aralığına sıkıştırılır (varsayılan <= 6.0).
      - `rasm_tier` (ör. tam=3, esnek=2, bulanık=1, yok=0) değiştirilemez leksikografik
        öncelik olarak en başta yer alır; düşük rasm katmanındaki bir aday asla üst
        katmanın önüne geçemez.
    """
    if not candidates:
        return []
    cap = max(0.0, min(float(max_bonus), MAX_NEURAL_LM_BONUS))
    scored_vals = [float(lm_logprobs[str(c.get("kelime", "")).strip()]) for c in candidates if str(c.get("kelime", "")).strip() in lm_logprobs]
    lo = min(scored_vals) if scored_vals else 0.0
    hi = max(scored_vals) if scored_vals else 0.0
    span = (hi - lo) if hi > lo else 0.0

    out: List[Dict[str, Any]] = []
    for c in candidates:
        word = str(c.get("kelime", "")).strip()
        base = float(c.get("base_score", c.get("skor", 0.0)) or 0.0)
        tier = int(c.get("rasm_tier", 0) or 0)
        bonus = 0.0
        if word in lm_logprobs:
            lp = float(lm_logprobs[word])
            if span > 1e-9:
                bonus = cap * ((lp - lo) / span)
            else:
                bonus = cap * 0.5
        bonus = round(max(0.0, min(cap, bonus)), 3)
        item = dict(c)
        item["rasm_tier"] = tier
        item["neural_lm_bonus"] = bonus
        item["final_score"] = round(base + bonus, 3)
        out.append(item)

    out.sort(key=lambda x: (-int(x.get("rasm_tier", 0)), -x["final_score"], -float(x.get("base_score", x.get("skor", 0.0)) or 0.0)))
    return out


def _score_candidate_pll(model, tokenizer, prev_text: str, next_text: str, candidate: str) -> float:
    """
    Çok-maskeli pseudo-log-likelihood (PLL): adayın tüm alt-kelimelerini bağlama
    yerleştirip her alt-kelimeyi sırayla `<mask>` yaparak koşullu log-olasılıkların
    ortalamasını döndürür.
    """
    import torch

    mask_id = tokenizer.mask_token_id
    prefix_ids = tokenizer.encode(prev_text.strip() + " ", add_special_tokens=False) if prev_text.strip() else []
    cand_ids = tokenizer.encode(" " + candidate.strip(), add_special_tokens=False)
    if not cand_ids:
        cand_ids = tokenizer.encode(candidate.strip(), add_special_tokens=False)
    if not cand_ids:
        return -20.0
    suffix_ids = tokenizer.encode(" " + next_text.strip(), add_special_tokens=False) if next_text.strip() else []

    cls_ids = [tokenizer.cls_token_id] if tokenizer.cls_token_id is not None else []
    sep_ids = [tokenizer.sep_token_id] if tokenizer.sep_token_id is not None else []
    base_ids = cls_ids + prefix_ids + cand_ids + suffix_ids + sep_ids
    cand_start = len(cls_ids) + len(prefix_ids)

    batch_rows = []
    for i in range(len(cand_ids)):
        row = list(base_ids)
        row[cand_start + i] = mask_id
        batch_rows.append(row)

    input_tensor = torch.tensor(batch_rows, dtype=torch.long)
    try:
        model_device = next(model.parameters()).device
        input_tensor = input_tensor.to(model_device)
    except (StopIteration, AttributeError):
        pass
    with torch.inference_mode():
        logits = model(input_ids=input_tensor).logits
        total_lp = 0.0
        for i, true_tid in enumerate(cand_ids):
            lp = torch.log_softmax(logits[i, cand_start + i].float(), dim=-1)[true_tid].item()
            total_lp += float(lp)
    return round(total_lp / len(cand_ids), 4)


def _select_neural_device_and_dtype(torch_mod):
    if torch_mod.cuda.is_available():
        is_bf16 = getattr(torch_mod.cuda, "is_bf16_supported", None)
        use_bf16 = False
        try:
            use_bf16 = bool(callable(is_bf16) and is_bf16())
        except Exception:
            use_bf16 = False
        return "cuda", (torch_mod.bfloat16 if use_bf16 else torch_mod.float16)
    if hasattr(torch_mod.backends, "mps") and torch_mod.backends.mps.is_available():
        return "mps", torch_mod.bfloat16
    return "cpu", torch_mod.float32


def run_mlm_rerank(
    prev_text: str,
    next_text: str,
    candidates: Sequence[str],
    belge_turu: str = "",
    fon_kodu: str = "",
) -> Dict[str, Any]:
    import torch
    from transformers import AutoModelForMaskedLM, AutoTokenizer

    model_id = select_mlm_model(belge_turu=belge_turu, fon_kodu=fon_kodu)
    rev = os.environ.get("OSMANLICA_LM_REVISION", "").strip() or DEFAULT_MODEL_REVISIONS.get(model_id)
    local_only = os.environ.get("OSMANLICA_HF_OFFLINE", "").strip().lower() in ("1", "true", "yes")
    trust_rc = os.environ.get("OSMANLICA_TRUST_REMOTE_CODE", "").strip().lower() in ("1", "true", "yes")
    device, _ = _select_neural_device_and_dtype(torch)
    tokenizer = AutoTokenizer.from_pretrained(model_id, revision=rev, local_files_only=local_only, trust_remote_code=trust_rc)
    model = AutoModelForMaskedLM.from_pretrained(model_id, revision=rev, local_files_only=local_only, trust_remote_code=trust_rc)
    model = model.to(device)
    model.eval()
    if tokenizer.mask_token_id is None:
        return {"durum": "hata", "error": "Mask token kimliği bulunamadı.", "model": model_id}

    cand_lp: Dict[str, float] = {}
    for w in candidates:
        ws = str(w).strip()
        if not ws:
            continue
        cand_lp[ws] = _score_candidate_pll(model, tokenizer, prev_text, next_text, ws)

    raw_cands = [{"kelime": str(w).strip(), "base_score": float(len(candidates) - i), "rasm_tier": 0} for i, w in enumerate(candidates) if str(w).strip()]
    reranked = rerank_with_visual_guard(raw_cands, cand_lp, max_bonus=MAX_NEURAL_LM_BONUS)
    return {
        "durum": "ok",
        "task": "mlm_rerank",
        "scoring_method": "multi_token_pll",
        "model": model_id,
        "device": device,
        "revision": rev or "default",
        "max_bonus": MAX_NEURAL_LM_BONUS,
        "logprobs": cand_lp,
        "sonuclar": reranked,
    }


def run_ner(text: str) -> Dict[str, Any]:
    import torch
    from transformers import AutoModelForTokenClassification, AutoTokenizer, pipeline

    model_id = select_ner_model()
    rev = os.environ.get("OSMANLICA_NER_REVISION", "").strip() or DEFAULT_MODEL_REVISIONS.get(model_id)
    local_only = os.environ.get("OSMANLICA_HF_OFFLINE", "").strip().lower() in ("1", "true", "yes")
    trust_rc = os.environ.get("OSMANLICA_TRUST_REMOTE_CODE", "").strip().lower() in ("1", "true", "yes")
    device_name, _ = _select_neural_device_and_dtype(torch)
    pipeline_device = 0 if device_name == "cuda" else ("mps" if device_name == "mps" else -1)
    tok = AutoTokenizer.from_pretrained(model_id, revision=rev, local_files_only=local_only, trust_remote_code=trust_rc)
    mdl = AutoModelForTokenClassification.from_pretrained(model_id, revision=rev, local_files_only=local_only, trust_remote_code=trust_rc)
    ner = pipeline("token-classification", model=mdl, tokenizer=tok, aggregation_strategy="simple", device=pipeline_device)
    ents = ner(text or "")
    cleaned = [
        {
            "entity_group": str(e.get("entity_group", "")),
            "word": str(e.get("word", "")).strip(),
            "score": round(float(e.get("score", 0.0)), 4),
            "start": int(e.get("start", 0)),
            "end": int(e.get("end", 0)),
        }
        for e in ents
    ]
    return {"durum": "ok", "task": "ner", "model": model_id, "device": device_name, "entities": cleaned}


def run_neural_subprocess(
    task: str,
    text: str = "",
    prev_text: str = "",
    next_text: str = "",
    candidates: Optional[Sequence[str]] = None,
    belge_turu: str = "",
    fon_kodu: str = "",
    script_dir: Optional[Path] = None,
    timeout: int = 120,
) -> Dict[str, Any]:
    if os.environ.get("OSMANLICA_NEURAL_LM_DISABLE", "").strip().lower() in ("1", "true", "yes"):
        return {
            "durum": "yerel_model_yapilandirilmadi",
            "mesaj": "Sinirsel Osmanlıca dil modeli katmanı devre dışı (OSMANLICA_NEURAL_LM_DISABLE=1).",
        }
    try:
        import htr_engine
        py_bin = htr_engine.resolve_htr_python(script_dir=script_dir)
    except Exception:
        py_bin = None
    if py_bin is None:
        return {
            "durum": "yerel_model_yapilandirilmadi",
            "mesaj": "İzole Python ortamı (.venv_htr) bulunamadı; sinirsel Osmanlıca dil modeli isteğe bağlıdır.",
        }
    cmd = [
        str(py_bin),
        "-u",
        str(Path(__file__).resolve()),
        "--task",
        task,
        "--text",
        text,
        "--prev",
        prev_text,
        "--next",
        next_text,
        "--belge-turu",
        belge_turu,
        "--fon-kodu",
        fon_kodu,
    ]
    if candidates:
        cmd.extend(["--candidates-json", json.dumps(list(candidates), ensure_ascii=False)])

    env = {
        **os.environ,
        "HF_HUB_DISABLE_XET": "1",
        "TOKENIZERS_PARALLELISM": "false",
        "PYTHONUTF8": "1",
        "PYTHONIOENCODING": "utf-8",
    }
    proc = subprocess.run(
        cmd,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    if proc.returncode != 0:
        return {"durum": "backend_hatasi", "task": task, "error": (proc.stderr or proc.stdout)[-500:]}
    for line in reversed(proc.stdout.splitlines()):
        s = line.strip()
        if s.startswith("{") and s.endswith("}"):
            try:
                return json.loads(s)
            except json.JSONDecodeError:
                pass
    return {"durum": "backend_hatasi", "task": task, "error": f"JSON çıktı ayrıştırılamadı: {proc.stdout[-300:]}"}


def _detect_peft_adapter(model_id: str, local_only: bool = False) -> Optional[Dict[str, Any]]:
    """Yerel dizin veya HF deposunun PEFT LoRA adaptörü olup olmadığını tespit eder."""
    p = Path(model_id).expanduser()
    local_cfg = p / "adapter_config.json"
    if local_cfg.is_file():
        try:
            return json.loads(local_cfg.read_text(encoding="utf-8"))
        except Exception:
            return None
    try:
        from peft import PeftConfig
        cfg = PeftConfig.from_pretrained(model_id, local_files_only=local_only)
        base_name = getattr(cfg, "base_model_name_or_path", None)
        auto_map = getattr(cfg, "auto_mapping", None)
        if base_name:
            return {
                "base_model_name_or_path": base_name,
                "auto_mapping": auto_map if isinstance(auto_map, dict) else {},
            }
    except Exception:
        return None
    return None


def run_translit(arabic_text: str, model_id: Optional[str] = None, max_new_tokens: int = 256) -> Dict[str, Any]:
    """
    İki aşamalı okuma için isteğe bağlı Osmanlıca Arap harfli -> akademik Latin transliterasyon
    modeli (varsayılan: enesyila/Ota-Translit-Qwen3.5-4B — PEFT LoRA adaptörü). Ticari olmayan akademik kullanım.
    """
    src = (arabic_text or "").strip()
    if not src:
        return {"durum": "hata", "task": "translit", "error": "Boş metin translitere edilemez."}

    import transformers
    from transformers import AutoConfig, AutoModelForCausalLM, AutoTokenizer
    import torch

    eff_model = (model_id or os.environ.get("OSMANLICA_TRANSLIT_MODEL", "") or DEFAULT_TRANSLIT_MODEL).strip()
    local_only = os.environ.get("OSMANLICA_HF_OFFLINE", "").strip().lower() in ("1", "true", "yes")
    trust_rc = os.environ.get("OSMANLICA_TRUST_REMOTE_CODE", "").strip().lower() in ("1", "true", "yes")
    device, dtype = _select_neural_device_and_dtype(torch)

    adapter_cfg = _detect_peft_adapter(eff_model, local_only=local_only)
    base_model_id: Optional[str] = None

    if adapter_cfg is not None:
        from peft import PeftModel

        base_model_id = (
            os.environ.get("OSMANLICA_TRANSLIT_BASE_MODEL", "").strip()
            or str(adapter_cfg.get("base_model_name_or_path") or "").strip()
        )
        if not base_model_id:
            return {"durum": "hata", "task": "translit", "error": f"PEFT adaptörü için base_model_name_or_path bulunamadı: {eff_model}"}

        auto_map = adapter_cfg.get("auto_mapping") or {}
        base_cls_name = str(auto_map.get("base_model_class") or "")
        is_qwen35 = base_cls_name == "Qwen3_5ForConditionalGeneration"
        if not is_qwen35:
            try:
                bcfg = AutoConfig.from_pretrained(base_model_id, local_files_only=local_only, trust_remote_code=trust_rc)
                if getattr(bcfg, "model_type", "") == "qwen3_5":
                    is_qwen35 = True
            except Exception:
                pass

        try:
            tok = AutoTokenizer.from_pretrained(eff_model, local_files_only=local_only, trust_remote_code=trust_rc)
        except Exception:
            tok = AutoTokenizer.from_pretrained(base_model_id, local_files_only=local_only, trust_remote_code=trust_rc)

        if is_qwen35 and hasattr(transformers, "Qwen3_5ForConditionalGeneration"):
            base_mdl = transformers.Qwen3_5ForConditionalGeneration.from_pretrained(
                base_model_id,
                local_files_only=local_only,
                trust_remote_code=trust_rc,
                dtype=dtype,
            )
        else:
            base_mdl = AutoModelForCausalLM.from_pretrained(
                base_model_id,
                local_files_only=local_only,
                trust_remote_code=trust_rc,
                dtype=dtype,
            )
        mdl = PeftModel.from_pretrained(base_mdl, eff_model, local_files_only=local_only)
    else:
        tok = AutoTokenizer.from_pretrained(eff_model, local_files_only=local_only, trust_remote_code=trust_rc)
        mdl = AutoModelForCausalLM.from_pretrained(
            eff_model,
            local_files_only=local_only,
            trust_remote_code=trust_rc,
            dtype=dtype,
        )

    mdl = mdl.to(device)
    mdl.eval()

    prompt = f"Aşağıdaki Osmanlıca metni akademik Latin harflerine aktar:\n{src}\nTransliterasyon:"
    inp = tok(prompt, return_tensors="pt").to(device)
    with torch.inference_mode():
        out = mdl.generate(**inp, max_new_tokens=max_new_tokens, do_sample=False)
    gen_ids = out[0][inp["input_ids"].shape[1]:]
    latin = tok.decode(gen_ids, skip_special_tokens=True).strip()
    result: Dict[str, Any] = {
        "durum": "ok",
        "task": "translit",
        "model": eff_model,
        "kaynak_arapca": src,
        "transliterasyon": latin,
        "gorsel_dogrulama_gerekli": True,
    }
    if base_model_id:
        result["base_model"] = base_model_id
    return result


def main() -> int:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
    parser = argparse.ArgumentParser(description="İsteğe bağlı Helsinki Osmanlıca MLM/NER/Translit motoru (v3.1.1)")
    parser.add_argument("--task", choices=["ner", "mlm_rerank", "translit"], required=True)
    parser.add_argument("--text", default="")
    parser.add_argument("--prev", default="")
    parser.add_argument("--next", default="")
    parser.add_argument("--belge-turu", default="")
    parser.add_argument("--fon-kodu", default="")
    parser.add_argument("--model", default="")
    parser.add_argument("--candidates-json", default="[]")
    args = parser.parse_args()

    try:
        if args.task == "ner":
            res = run_ner(args.text)
        elif args.task == "translit":
            res = run_translit(args.text, model_id=args.model or None)
        else:
            cands = json.loads(args.candidates_json or "[]")
            res = run_mlm_rerank(args.prev, args.next, cands, belge_turu=args.belge_turu, fon_kodu=args.fon_kodu)
        print(json.dumps(res, ensure_ascii=False))
        return 0
    except Exception as exc:
        print(json.dumps({"durum": "backend_hatasi", "task": args.task, "error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
