#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Osmanlıca Belge Satır Bölütleme, Otomatik Rik'a Eğim Düzeltme, Parçalı Eğri Satır (Divânî / Sefine) Takibi
ve Görsel Satır Numaralandırma Aracı (satir_bol.py v3 — eScriptorium/Kraken Standardı)

Özellikler:
1. Otomatik Rik'a/Divânî Metin Eğim Tespiti (-14°..+14°) ve Çerçeve Maskeleme
2. Yatay Projeksiyon Profili (Horizontal Projection Profile) ile satır merkezi tespiti
3. Parçalı Eğri Satır (Piecewise Curved Baseline) Takibi:
   - Belgeyi dikey dilimlere (strips) ayırarak sağdan sola (Osmanlıca yazı yönünde)
     yukarı kıvrılan Divânî / Ferman ('sefine') veya eğimli Rik'a satırlarını takip eder.
   - Eğri satırları düzleştirerek (unwarp/rectify) tekil satır görselleri keser.
4. Sağ ve sol kenara S.1, S.2... rozetleri ve eğri taban kılavuz çizgisi basar.

Kullanım:
  python3 satir_bol.py belge.jpg --outdir ./ciktilar/satirlar --kes
  python3 satir_bol.py ferman.jpg --egri-duzlestir --kes
"""

import argparse
import importlib.util
import json
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps

try:
    import cv2
    import numpy as np
    HAS_CV2 = True
except ImportError:
    HAS_CV2 = False


def _find_1d_peaks(proj, h, min_dist, min_thresh_ratio=0.22):
    win = max(7, int(h * 0.012) | 1)
    kernel_1d = np.ones(win, dtype=np.float32) / win
    smooth = np.convolve(proj, kernel_1d, mode="same")
    nonzero = smooth[smooth > 0]
    mean_val = float(np.mean(nonzero)) if len(nonzero) > 0 else 1.0
    min_thresh = mean_val * min_thresh_ratio

    peaks = []
    for y in range(min_dist // 2, h - min_dist // 2):
        val = smooth[y]
        if val < min_thresh:
            continue
        window_slice = smooth[max(0, y - min_dist // 2) : min(h, y + min_dist // 2 + 1)]
        if val >= np.max(window_slice):
            if not peaks or (y - peaks[-1]) >= min_dist:
                peaks.append(int(y))
            elif val > smooth[peaks[-1]]:
                peaks[-1] = int(y)
    return peaks, smooth


def _build_clean_binary(pil_img):
    """Belgedeki tarayıcı siyah kenarlıklarını maskeleyerek temiz ikili (binary) mürekkep maskesi üretir."""
    w, h = pil_img.size
    cv_img = np.array(pil_img.convert("RGB"))
    gray = cv2.cvtColor(cv_img, cv2.COLOR_RGB2GRAY)

    # Kenar siyahlıklarını nötrleştir (dış %5.5 çerçeve ve çok koyu tarayıcı kenarı)
    bx, by = max(6, int(w * 0.055)), max(6, int(h * 0.045))
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    thresh = cv2.adaptiveThreshold(
        blurred, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 25, 12
    )
    thresh[:by, :] = 0
    thresh[h - by :, :] = 0
    thresh[:, :bx] = 0
    thresh[:, w - bx :] = 0

    # Çok büyük siyah blokları (tarayıcı çerçeve kalıntıları) temizle
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(thresh, connectivity=8)
    for lbl in range(1, num_labels):
        cw, ch, area = stats[lbl, cv2.CC_STAT_WIDTH], stats[lbl, cv2.CC_STAT_HEIGHT], stats[lbl, cv2.CC_STAT_AREA]
        if ch > h * 0.30 or (cw > w * 0.80 and ch > h * 0.10) or area > (w * h * 0.08):
            thresh[labels == lbl] = 0

    return gray, thresh


def _estimate_skew_angle(thresh, angle_range=(-14.0, 14.0), step=0.5) -> float:
    """
    En yoğun ana metin kuşağı üzerinde yatay projeksiyon türev varyansını maksimize ederek
    Rik'a/Divânî satır eğim açısını bulur.
    """
    h, w = thresh.shape
    scale = min(1.0, 560.0 / max(1, w))
    sw, sh = max(64, int(w * scale)), max(64, int(h * scale))
    small = cv2.resize(thresh, (sw, sh), interpolation=cv2.INTER_AREA)

    # En yoğun metin kuşağını bul (sayfa yüksekliğinin %35'lik kayan penceresi)
    row_ink = np.sum(small > 64, axis=1).astype(np.float32)
    win_h = max(40, int(sh * 0.35))
    if sh > win_h:
        csum = np.cumsum(np.insert(row_ink, 0, 0))
        win_sums = csum[win_h:] - csum[:-win_h]
        best_y0 = int(np.argmax(win_sums))
        focus = small[best_y0 : best_y0 + win_h, :]
    else:
        focus = small

    fh, fw = focus.shape
    center = (fw / 2.0, fh / 2.0)
    best_angle = 0.0
    best_score = -1.0

    angles = np.arange(angle_range[0], angle_range[1] + 1e-6, step)
    for ang in angles:
        M = cv2.getRotationMatrix2D(center, float(ang), 1.0)
        rot = cv2.warpAffine(focus, M, (fw, fh), flags=cv2.INTER_LINEAR, borderValue=0)
        proj = np.sum(rot > 64, axis=1).astype(np.float32)
        score = float(np.sum(np.diff(proj) ** 2))
        if score > best_score:
            best_score = score
            best_angle = float(ang)

    return best_angle


def detect_text_lines(pil_img):
    """
    Belgedeki satırların dikey (y_baslangic, y_merkez, y_bitis) koordinatlarını tespit eder.
    Geriye dönük uyumluluk için [(y_top, yc, y_bot), ...] listesi döndürür.
    """
    w, h = pil_img.size
    if not HAS_CV2:
        if h < 4:
            return []
        step = max(1, h // 16)
        return [(max(0, y - step // 2), y, min(h, y + step // 2)) for y in range(step, max(step + 1, h - step // 2), step)]

    curved = detect_curved_text_lines(pil_img)
    return [(m["y_top"], m["y_merkez"], m["y_bot"]) for m in curved]


def detect_columns(thresh):
    """
    Dikey mürekkep projeksiyonu kullanarak çok sütunlu (tahrir/tereke defteri, iki sütunlu kayıt)
    sayfalarda temiz boşluk kanallarını (gutter) tespit eder.
    Sütun aralıklarını Osmanlıca okuma yönüne göre SAĞDAN SOLA [(x0, x1), ...] döndürür.
    Temiz bir çok sütunlu ayrım yoksa [(0, w)] döndürür.
    """
    h, w = thresh.shape
    if w < 120 or h < 80:
        return [(0, w)]

    y1, y2 = int(h * 0.05), int(h * 0.95)
    body = thresh[y1:y2, :]
    bh = max(1, body.shape[0])

    # Kelime içi boşlukların sahte sütun kanalı yaratmaması için hafif yatay kapama uygula
    k_w = max(7, int(w * 0.016))
    h_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (k_w, 3))
    bridged = cv2.morphologyEx(body, cv2.MORPH_CLOSE, h_kernel)

    raw_col_ink = np.sum(body > 0, axis=0).astype(np.float32)
    col_ink = np.sum(bridged > 0, axis=0).astype(np.float32)
    win = max(5, int(w * 0.008) | 1)
    smooth = np.convolve(col_ink, np.ones(win, dtype=np.float32) / win, mode="same")

    nonzero = smooth[smooth > 0]
    if len(nonzero) < int(w * 0.18):
        return [(0, w)]
    med_ink = float(np.median(nonzero))

    gutter_thresh = min(bh * 0.008, max(2.0, med_ink * 0.10))
    min_gutter_w = max(12, int(w * 0.03))
    min_col_w = int(w * 0.20)

    is_empty = smooth <= gutter_thresh
    ink_xs = np.where(raw_col_ink > max(2.0, med_ink * 0.10))[0]
    if len(ink_xs) < min_col_w:
        return [(0, w)]
    left_bound, right_bound = int(ink_xs[0]), int(ink_xs[-1])

    split_points = []
    run_start = None
    for x in range(left_bound, right_bound + 1):
        if is_empty[x]:
            if run_start is None:
                run_start = x
        else:
            if run_start is not None:
                run_w = x - run_start
                if run_w >= min_gutter_w:
                    split_points.append((run_start + x) // 2)
                run_start = None

    if not split_points:
        ruling_mask = raw_col_ink > (bh * 0.65)
        r_start = None
        for x in range(left_bound + min_col_w, max(left_bound + min_col_w, right_bound - min_col_w)):
            if ruling_mask[x]:
                if r_start is None:
                    r_start = x
            else:
                if r_start is not None:
                    if (x - r_start) <= max(14, int(w * 0.02)):
                        split_points.append((r_start + x) // 2)
                    r_start = None

    if not split_points:
        return [(0, w)]

    edges = [0] + sorted(split_points) + [w]
    cols_ltr = []
    for i in range(len(edges) - 1):
        cx0, cx1 = edges[i], edges[i + 1]
        if (cx1 - cx0) < min_col_w:
            continue
        sub_ink = int(np.count_nonzero(body[:, cx0:cx1]))
        if sub_ink > bh * 1.5:
            cols_ltr.append((cx0, cx1))

    if len(cols_ltr) <= 1:
        return [(0, w)]

    return sorted(cols_ltr, key=lambda c: c[0], reverse=True)


def _refine_merged_peaks(proj, h, peaks):
    """Yoğun/birleşmiş Divânî veya Ta'lîk satır bandını iç projeksiyon vadisiyle ayırır."""
    if len(peaks) < 2:
        return peaks
    gaps = [peaks[i + 1] - peaks[i] for i in range(len(peaks) - 1)]
    med_gap = float(np.median(gaps))
    if med_gap < 16:
        return peaks

    win = max(5, int(h * 0.008) | 1)
    smooth = np.convolve(proj, np.ones(win, dtype=np.float32) / win, mode="same")

    refined = [peaks[0]]
    for i in range(len(peaks) - 1):
        p_cur, p_next = peaks[i], peaks[i + 1]
        gap = p_next - p_cur
        if gap > 1.85 * med_gap:
            mid1 = p_cur + int(gap * 0.25)
            mid2 = p_next - int(gap * 0.25)
            if mid2 > mid1 + 6:
                seg = smooth[mid1:mid2]
                valley_val = float(np.min(seg))
                min_idxs = np.where(seg <= valley_val + 1e-6)[0]
                valley_rel = int(min_idxs[len(min_idxs) // 2])
                flank = min(float(smooth[p_cur]), float(smooth[p_next]))
                if flank > 0 and valley_val < flank * 0.65:
                    refined.append(int(mid1 + valley_rel))
        refined.append(p_next)
    return sorted(set(refined))


def resolve_kraken_yolo_python(script_dir=None):
    """
    Kraken ve Ultralytics YOLO işlemleri için izole Python yorumlayıcısını çözümler.
    Öncelik: OSMANLICA_KRAKEN_YOLO_PYTHON -> $OSMANLICA_HOME/.venv_kraken_yolo/bin/python
    -> ~/.osmanlica-uzmani/.venv_kraken_yolo/bin/python -> proje/skill göreli yolları.
    Symlink'lerin base Python'a çözülmemesi için Path.resolve() yerine os.path.abspath kullanılır.
    """
    key = "OSMANLICA_KRAKEN_YOLO_PYTHON"
    override = os.environ.get(key, "").strip()
    if override:
        p = Path(override).expanduser()
        if not p.is_absolute() or not p.is_file() or not os.access(p, os.X_OK):
            raise RuntimeError(f"{key}: geçersiz Python yolu: {override}")
        return p
    base = Path(script_dir).resolve() if script_dir else Path(__file__).resolve().parent
    roots = [Path.home() / ".osmanlica-uzmani", base, *list(base.parents)[:3]]
    if os.environ.get("OSMANLICA_HOME"):
        roots.insert(0, Path(os.environ["OSMANLICA_HOME"]).expanduser())
    rel = "Scripts/python.exe" if os.name == "nt" else "bin/python"
    for root in roots:
        p = root / ".venv_kraken_yolo" / rel
        if p.is_absolute() and p.is_file() and os.access(p, os.X_OK):
            return p
    return None


def resolve_yolo_line_model(model_path=None):
    """
    YOLO satır bölütleme (.pt) model dosyasının yolunu açıkça çözümler.
    Öncelik: açık model_path -> OSMANLICA_YOLO_LINE_MODEL -> $OSMANLICA_HOME/models/...
    -> ~/.osmanlica-uzmani/models/... -> depo models/...
    """
    if model_path is not None and str(model_path).strip():
        p = Path(str(model_path).strip()).expanduser()
        if p.is_file():
            return Path(os.path.abspath(str(p)))
        raise RuntimeError(f"YOLO satır modeli bulunamadı: {model_path}")

    env_mp = os.environ.get("OSMANLICA_YOLO_LINE_MODEL", "").strip()
    if env_mp:
        p = Path(env_mp).expanduser()
        if p.is_file():
            return Path(os.path.abspath(str(p)))
        raise RuntimeError(
            f"OSMANLICA_YOLO_LINE_MODEL ile belirtilen model dosyası bulunamadı: {env_mp}"
        )

    model_name = "yolo26s_line_ota-printed-naskh.pt"
    candidates = []
    env_home = os.environ.get("OSMANLICA_HOME", "").strip()
    if env_home:
        candidates.append(Path(env_home).expanduser() / "models" / model_name)
    candidates.append(Path.home() / ".osmanlica-uzmani" / "models" / model_name)
    candidates.append(Path(__file__).resolve().parent.parent.parent / "models" / model_name)

    for c in candidates:
        if c.is_file():
            return Path(os.path.abspath(str(c)))

    raise RuntimeError(
        "YOLO satır modeli bulunamadı; OSMANLICA_YOLO_LINE_MODEL ortam değişkenini yerel .pt ağırlık yoluna ayarlayın."
    )


def _run_isolated_line_detector(pil_img, backend, model_path=None, timeout=180):
    """
    Kraken veya YOLO satır tespitini izole `.venv_kraken_yolo` alt-sürecinde çalıştırır.
    Geçersiz ortam veya başarısız işlem açık hata döndürür.
    """
    py_bin = resolve_kraken_yolo_python()
    if py_bin is None:
        raise RuntimeError("OSMANLICA_KRAKEN_YOLO_PYTHON veya .venv_kraken_yolo gerekli")

    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
            tmp_path = tf.name
        pil_img.convert("RGB").save(tmp_path, "PNG")

        cmd = [
            str(py_bin),
            "-u",
            str(Path(__file__).resolve()),
            "--worker-detect",
            str(backend),
            "--worker-image",
            tmp_path,
        ]
        if backend == "yolo" and model_path:
            cmd.extend(["--worker-yolo-model", str(model_path)])

        env = {**os.environ, "TOKENIZERS_PARALLELISM": "false"}
        try:
            proc = subprocess.run(cmd, env=env, capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=timeout)
        except (subprocess.TimeoutExpired, OSError) as exc:
            raise RuntimeError(f"{backend} alt süreci: {exc}") from exc
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass

    payload = None
    for line in reversed((proc.stdout or "").splitlines()):
        s = line.strip()
        if s.startswith("{") and s.endswith("}"):
            try:
                payload = json.loads(s)
                break
            except json.JSONDecodeError:
                pass

    if proc.returncode != 0 or not isinstance(payload, dict) or payload.get("durum") != "ok":
        err = (
            payload.get("error")
            if isinstance(payload, dict) and payload.get("error")
            else (proc.stderr or proc.stdout or f"returncode={proc.returncode}")[-600:]
        )
        raise RuntimeError(f"İzole {backend} satır bölütleme hatası (exit={proc.returncode}): {err} {proc.stderr[-400:]}")

    if not isinstance(payload.get("lines"), list):
        raise RuntimeError(f"{backend}: eksik satır listesi")
    return payload["lines"]


def _detect_lines_kraken_inproc(pil_img):
    """İsteğe bağlı Kraken (blla) satır/baseline bölütleme arka ucu (süreç içi)."""
    from kraken import blla  # type: ignore[import-not-found]

    w, h = pil_img.size
    seg = blla.segment(pil_img.convert("RGB"))
    lines_raw = getattr(seg, "lines", None)
    if lines_raw is None and isinstance(seg, dict):
        lines_raw = seg.get("lines", [])
    if not lines_raw:
        return []

    parsed = []
    for ln in lines_raw:
        baseline = ln.get("baseline", []) if isinstance(ln, dict) else getattr(ln, "baseline", [])
        boundary = ln.get("boundary", []) if isinstance(ln, dict) else getattr(ln, "boundary", [])
        pts = [(int(round(p[0])), int(round(p[1]))) for p in (baseline or [])]
        if len(pts) < 2 and boundary:
            xs = [p[0] for p in boundary]
            ys = [p[1] for p in boundary]
            ym = int(round((min(ys) + max(ys)) / 2.0))
            pts = [(int(min(xs)), ym), (int(max(xs)), ym)]
        if len(pts) < 2:
            continue
        pts.sort(key=lambda p: p[0])
        if boundary:
            by = [int(round(p[1])) for p in boundary]
            y_top = max(0, min(by))
            y_bot = min(h, max(by))
        else:
            all_y = [p[1] for p in pts]
            y_top = max(0, min(all_y) - 18)
            y_bot = min(h, max(all_y) + 18)
        cx_avg = sum(p[0] for p in pts) / len(pts)
        all_y = [p[1] for p in pts]
        yc = int(round(sum(all_y) / len(all_y)))
        y_left, y_right = pts[0][1], pts[-1][1]
        dx = max(1, pts[-1][0] - pts[0][0])
        dy = y_right - y_left
        parsed.append({
            "cx_avg": cx_avg,
            "y_top": int(y_top),
            "y_merkez": int(yc),
            "y_bot": int(y_bot),
            "y_bas_sag": int(y_right),
            "y_son_sol": int(y_left),
            "sefine_kivrimi_px": int(dy),
            "egim_derece": round(math.degrees(math.atan2(dy, dx)), 2),
            "genel_egim_derece": 0.0,
            "curve_points": pts,
            "boundary": [(int(round(p[0])), int(round(p[1]))) for p in (boundary or [])],
            "backend": "kraken",
        })

    col_bucket_w = max(1, int(w * 0.35))
    parsed.sort(key=lambda item: (-(int(item["cx_avg"]) // col_bucket_w), item["y_merkez"]))

    out = []
    seen_buckets = {}
    for idx, item in enumerate(parsed, start=1):
        bkey = int(item["cx_avg"]) // col_bucket_w
        if bkey not in seen_buckets:
            seen_buckets[bkey] = len(seen_buckets) + 1
        item["satir_no"] = idx
        item["sutun_no"] = seen_buckets[bkey]
        item.pop("cx_avg", None)
        out.append(item)
    return out


def _detect_lines_kraken(pil_img):
    """Kraken (blla) satır/baseline bölütlemeyi önce izole ortamda çalıştırır."""
    isolated = _run_isolated_line_detector(pil_img, "kraken")
    return isolated


def _detect_curved_lines_in_region(thresh, x_off, y_h, w_full, num_strips=12, sutun_no=1):
    h, rw = thresh.shape
    best_angle = _estimate_skew_angle(thresh)

    use_rotated = abs(best_angle) >= 1.5
    if use_rotated:
        M = cv2.getRotationMatrix2D((rw / 2.0, h / 2.0), best_angle, 1.0)
        M_inv = cv2.invertAffineTransform(M)
        work_thresh = cv2.warpAffine(thresh, M, (rw, h), flags=cv2.INTER_NEAREST, borderValue=0)
    else:
        M_inv = None
        work_thresh = thresh

    pad_x = max(4, int(rw * 0.05))
    x1, x2 = pad_x, max(pad_x + 8, rw - pad_x)
    roi = work_thresh[:, x1:x2]
    kernel_w = max(12, int((x2 - x1) * 0.035))
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (kernel_w, 2))
    connected = cv2.morphologyEx(roi, cv2.MORPH_CLOSE, kernel)

    proj = np.sum(connected > 0, axis=1).astype(np.float32)
    min_dist = max(16, int(h * 0.017))
    peaks, _ = _find_1d_peaks(proj, h, min_dist, min_thresh_ratio=0.20)

    if peaks:
        peak_vals = [float(proj[p]) for p in peaks]
        med_val = float(np.median(peak_vals))
        peaks = [p for p in peaks if proj[p] >= max(12.0, med_val * 0.12)]

    peaks = _refine_merged_peaks(proj, h, peaks)

    win = max(7, int(h * 0.012) | 1)
    kernel_1d = np.ones(win, dtype=np.float32) / win

    curved_metadata = []
    for idx_p, yc_rot in enumerate(peaks):
        half_h = min_dist // 2 + 5
        y_top_rot = max(0, (peaks[idx_p - 1] + yc_rot) // 2 if idx_p > 0 and (yc_rot - peaks[idx_p - 1]) < half_h * 2.4 else yc_rot - half_h)
        y_bot_rot = min(h, (yc_rot + peaks[idx_p + 1]) // 2 if idx_p + 1 < len(peaks) and (peaks[idx_p + 1] - yc_rot) < half_h * 2.4 else yc_rot + half_h)

        band_rot = work_thresh[y_top_rot:y_bot_rot, :]
        col_sum = np.sum(band_rot > 0, axis=0)
        ink_cols = np.where(col_sum > 0)[0]
        if len(ink_cols) > 0:
            rx_min, rx_max = int(ink_cols[0]), int(ink_cols[-1])
        else:
            rx_min, rx_max = int(rw * 0.08), int(rw * 0.92)

        if use_rotated and M_inv is not None:
            pt_left = M_inv @ np.array([rx_min, yc_rot, 1.0], dtype=np.float64)
            pt_right = M_inv @ np.array([rx_max, yc_rot, 1.0], dtype=np.float64)
            x_left_orig = max(0, min(rw - 1, int(round(pt_left[0]))))
            y_left_orig = max(0, min(h - 1, int(round(pt_left[1]))))
            x_right_orig = max(0, min(rw - 1, int(round(pt_right[0]))))
            y_right_orig = max(0, min(h - 1, int(round(pt_right[1]))))
            if x_left_orig > x_right_orig:
                x_left_orig, x_right_orig = x_right_orig, x_left_orig
                y_left_orig, y_right_orig = y_right_orig, y_left_orig
        else:
            x_left_orig, y_left_orig = max(0, rx_min), int(yc_rot)
            x_right_orig, y_right_orig = min(rw - 1, rx_max), int(yc_rot)

        span_w = max(24, x_right_orig - x_left_orig)
        strip_w = max(12, span_w // num_strips)
        half_band = max(10, (y_bot_rot - y_top_rot) // 2 + 3)

        pts_ltr = []
        for s in range(num_strips):
            sx1 = x_left_orig + s * strip_w
            sx2 = min(x_right_orig, sx1 + strip_w) if s < num_strips - 1 else x_right_orig
            if sx2 <= sx1:
                continue
            cx = (sx1 + sx2) // 2
            t_ratio = (cx - x_left_orig) / max(1, (x_right_orig - x_left_orig))
            y_pred = int(round(y_left_orig + t_ratio * (y_right_orig - y_left_orig)))

            p = np.sum(thresh[:, sx1:sx2] > 0, axis=1).astype(np.float32)
            sp = np.convolve(p, kernel_1d, mode="same")
            sy1 = max(0, y_pred - half_band)
            sy2 = min(h, y_pred + half_band + 1)
            band_slice = sp[sy1:sy2]
            if len(band_slice) > 0 and np.max(band_slice) > max(1.0, np.mean(sp) * 0.15):
                local_y = sy1 + int(np.argmax(band_slice))
                cy = int(round(0.55 * local_y + 0.45 * y_pred))
            else:
                cy = y_pred
            pts_ltr.append((int(x_off + cx), int(cy)))

        if not pts_ltr:
            pts_ltr = [(int(x_off + x_left_orig), int(y_left_orig)), (int(x_off + x_right_orig), int(y_right_orig))]

        y_right = pts_ltr[-1][1]
        y_left = pts_ltr[0][1]
        dx = max(1, pts_ltr[-1][0] - pts_ltr[0][0])
        dy = y_right - y_left
        slope_deg = round(math.degrees(math.atan2(dy, dx)), 2)

        all_y = [p[1] for p in pts_ltr]
        yc_orig = int(round(sum(all_y) / len(all_y)))
        poly_top = max(0, min(all_y) - half_band)
        poly_bot = min(y_h, max(all_y) + half_band)

        curved_metadata.append({
            "satir_no": 0,
            "sutun_no": int(sutun_no),
            "y_top": int(poly_top),
            "y_merkez": int(yc_orig),
            "y_bot": int(poly_bot),
            "y_bas_sag": int(y_right),
            "y_son_sol": int(y_left),
            "sefine_kivrimi_px": int(dy),
            "egim_derece": slope_deg,
            "genel_egim_derece": round(best_angle, 2),
            "curve_points": pts_ltr,
            "backend": "opencv",
        })
    return curved_metadata


_detect_columns_fn = detect_columns


def _sort_lines_rtl_columns(parsed, page_w):
    """Çok sütunlu satırları x-aralığı boşluğuna (gutter) göre sağdan sola (RTL) sütunlayıp sıralar."""
    if not parsed:
        return parsed
    if len(parsed) < 2 or page_w < 80:
        parsed.sort(key=lambda it: it["y_merkez"])
        for idx, item in enumerate(parsed, start=1):
            item["sutun_no"] = 1
            item["satir_no"] = idx
        return parsed

    spans = []
    widths = []
    for it in parsed:
        pts = it.get("boundary") or it.get("curve_points") or []
        if pts:
            xs = [p[0] for p in pts]
            x0, x1 = max(0, int(min(xs))), min(int(page_w) - 1, int(max(xs)))
        else:
            x0, x1 = 0, max(0, int(page_w) - 1)
        spans.append((x0, x1))
        widths.append(max(1, x1 - x0))

    med_w = float(sorted(widths)[len(widths) // 2])
    if med_w > 0.55 * float(page_w):
        parsed.sort(key=lambda it: it["y_merkez"])
        for idx, item in enumerate(parsed, start=1):
            item["sutun_no"] = 1
            item["satir_no"] = idx
        return parsed

    pw = int(page_w)
    occ = [0] * pw
    for x0, x1 in spans:
        for x in range(max(0, x0), min(pw, x1 + 1)):
            occ[x] += 1

    active_xs = [x for x, v in enumerate(occ) if v > 0]
    if not active_xs:
        parsed.sort(key=lambda it: it["y_merkez"])
        for idx, item in enumerate(parsed, start=1):
            item["sutun_no"] = 1
            item["satir_no"] = idx
        return parsed

    min_gutter = max(12, int(pw * 0.02))
    splits = []
    run_start = None
    for x in range(active_xs[0], active_xs[-1] + 1):
        if occ[x] == 0:
            if run_start is None:
                run_start = x
        else:
            if run_start is not None:
                if (x - run_start) >= min_gutter:
                    splits.append((run_start + x) // 2)
                run_start = None

    if not splits:
        parsed.sort(key=lambda it: it["y_merkez"])
        for idx, item in enumerate(parsed, start=1):
            item["sutun_no"] = 1
            item["satir_no"] = idx
        return parsed

    edges = [0] + sorted(splits) + [pw]
    n_cols = len(edges) - 1

    def _col_index_ltr(cx):
        for ci in range(n_cols):
            if edges[ci] <= cx < edges[ci + 1]:
                return ci
        return n_cols - 1

    tagged = []
    for it, (x0, x1) in zip(parsed, spans):
        cx = (x0 + x1) * 0.5
        col_ltr = _col_index_ltr(cx)
        tagged.append((col_ltr, it["y_merkez"], it))

    # RTL: en büyük col_ltr (en sağ sütun) = sutun_no 1
    used_cols_rtl = sorted({t[0] for t in tagged}, reverse=True)
    col_map = {cltr: idx + 1 for idx, cltr in enumerate(used_cols_rtl)}
    tagged.sort(key=lambda t: (-t[0], t[1]))
    out = []
    for idx, (col_ltr, _, it) in enumerate(tagged, start=1):
        it["sutun_no"] = col_map[col_ltr]
        it["satir_no"] = idx
        out.append(it)
    return out


def _detect_lines_yolo_inproc(pil_img, model_path=None):
    """
    İsteğe bağlı YOLO-Seg / OBB Osmanlıca satır bölütleme arka ucu (süreç içi).
    Varsayılan model yolu: OSMANLICA_YOLO_LINE_MODEL (ör. enesyila/yolo26s_ottoman_printed_line ağırlığı).
    """
    from ultralytics import YOLO  # type: ignore[import-not-found]

    mp = str(resolve_yolo_line_model(model_path))
    w, h = pil_img.size
    model = YOLO(mp)
    img_np = np.array(pil_img.convert("RGB")) if HAS_CV2 else pil_img.convert("RGB")
    results = model.predict(source=img_np, verbose=False)
    if not results:
        return []
    r0 = results[0]
    parsed = []
    boxes = getattr(r0, "boxes", None)
    masks = getattr(r0, "masks", None)
    masks_xy = getattr(masks, "xy", None) if masks is not None else None
    xyxy_list = boxes.xyxy.tolist() if (boxes is not None and getattr(boxes, "xyxy", None) is not None) else []
    num_dets = max(len(xyxy_list), len(masks_xy) if masks_xy is not None else 0)

    for idx_det in range(num_dets):
        poly_pts = None
        if masks_xy is not None and idx_det < len(masks_xy) and len(masks_xy[idx_det]) >= 3:
            poly_pts = [
                (max(0, min(w - 1, int(round(float(p[0]))))), max(0, min(h - 1, int(round(float(p[1]))))))
                for p in masks_xy[idx_det]
            ]

        if poly_pts is not None:
            xs = [p[0] for p in poly_pts]
            ys = [p[1] for p in poly_pts]
            x0, x1 = min(xs), max(xs)
            y0, y1 = min(ys), max(ys)
            if y1 <= y0 or x1 <= x0:
                continue
            ym = int(round(sum(ys) / len(ys)))
            n_bins = min(8, max(2, (x1 - x0) // 40))
            edges = np.linspace(x0, x1 + 1e-6, n_bins + 1)
            curve_pts = []
            for b in range(n_bins):
                bx_lo, bx_hi = edges[b], edges[b + 1]
                bin_ys = [py for px, py in poly_pts if bx_lo <= px < bx_hi]
                if bin_ys:
                    curve_pts.append((int(round((bx_lo + min(bx_hi, x1)) / 2.0)), int(round(float(np.median(bin_ys))))))
            if len(curve_pts) < 2:
                curve_pts = [(x0, ym), (x1, ym)]
            y_left = curve_pts[0][1]
            y_right = curve_pts[-1][1]
            dx = max(1, curve_pts[-1][0] - curve_pts[0][0])
            dy = y_right - y_left
            parsed.append({
                "satir_no": 0,
                "sutun_no": 1,
                "y_top": y0,
                "y_merkez": ym,
                "y_bot": y1,
                "y_bas_sag": int(y_right),
                "y_son_sol": int(y_left),
                "sefine_kivrimi_px": int(dy),
                "egim_derece": round(math.degrees(math.atan2(dy, dx)), 2),
                "genel_egim_derece": 0.0,
                "curve_points": curve_pts,
                "boundary": poly_pts,
                "backend": "yolo",
            })
        elif idx_det < len(xyxy_list):
            x0, y0, x1, y1 = [int(round(v)) for v in xyxy_list[idx_det][:4]]
            x0, x1 = max(0, x0), min(w - 1, x1)
            y0, y1 = max(0, y0), min(h - 1, y1)
            if y1 <= y0 or x1 <= x0:
                continue
            ym = int(round((y0 + y1) / 2.0))
            parsed.append({
                "satir_no": 0,
                "sutun_no": 1,
                "y_top": y0,
                "y_merkez": ym,
                "y_bot": y1,
                "y_bas_sag": ym,
                "y_son_sol": ym,
                "sefine_kivrimi_px": 0,
                "egim_derece": 0.0,
                "genel_egim_derece": 0.0,
                "curve_points": [(x0, ym), (x1, ym)],
                "boundary": [(x0, y0), (x1, y0), (x1, y1), (x0, y1)],
                "backend": "yolo",
            })
    return _sort_lines_rtl_columns(parsed, w)


def _detect_lines_yolo(pil_img, model_path=None):
    """YOLO satır bölütlemeyi önce model yolunu doğrulayarak izole ortamda çalıştırır."""
    mp = str(resolve_yolo_line_model(model_path))
    isolated = _run_isolated_line_detector(pil_img, "yolo", model_path=mp)
    return isolated


def detect_curved_text_lines(pil_img, num_strips=12, backend="auto", detect_columns=True):
    """
    Belgeyi otomatik olarak sütunlara (RTL) ayırır, eğim analizi yapar ve parçalı eğri taban
    çizgisini takip eder. `backend`: 'auto' | 'opencv' | 'kraken' | 'yolo'.
    """
    w, h = pil_img.size
    eff_backend = (backend or "auto").strip().lower()

    if eff_backend == "yolo":
        try:
            return _detect_lines_yolo(pil_img)
        except ImportError as exc:
            raise RuntimeError(
                "ultralytics paketi bulunamadı; OSMANLICA_KRAKEN_YOLO_PYTHON / .venv_kraken_yolo "
                "ortamını yapılandırın veya backend='opencv' kullanın."
            ) from exc

    if eff_backend == "kraken":
        try:
            return _detect_lines_kraken(pil_img)
        except ImportError as exc:
            raise RuntimeError(
                "kraken paketi bulunamadı; OSMANLICA_KRAKEN_YOLO_PYTHON / .venv_kraken_yolo "
                "ortamını yapılandırın veya backend='opencv' kullanın."
            ) from exc

    if not HAS_CV2:
        if h < 4:
            return []
        step = max(1, h // 16)
        return [
            {
                "satir_no": idx + 1,
                "sutun_no": 1,
                "y_top": max(0, y - step // 2),
                "y_merkez": y,
                "y_bot": min(h, y + step // 2),
                "egim_derece": 0.0,
                "sefine_kivrimi_px": 0,
                "genel_egim_derece": 0.0,
                "curve_points": [(int(w * 0.08), y), (int(w * 0.92), y)],
                "backend": "fallback_grid",
                "uyari": "OpenCV (cv2) yok; sabit ızgara şeritleri kullanıldı.",
            }
            for idx, y in enumerate(range(step, max(step + 1, h - step // 2), step))
        ]

    _, thresh = _build_clean_binary(pil_img)
    columns = _detect_columns_fn(thresh) if detect_columns else [(0, w)]

    all_meta = []
    for col_idx, (cx0, cx1) in enumerate(columns, start=1):
        sub_thresh = thresh[:, cx0:cx1]
        col_lines = _detect_curved_lines_in_region(
            sub_thresh, x_off=cx0, y_h=h, w_full=w, num_strips=num_strips, sutun_no=col_idx
        )
        all_meta.extend(col_lines)

    for idx, meta in enumerate(all_meta, start=1):
        meta["satir_no"] = idx

    return all_meta


def _apply_polygon_mask(pil_img, line_meta, pad=8, feather_px=1):
    """
    Satır poligonu (kraken boundary) veya eğri taban çizgisi etrafındaki dar koridor dışında kalan
    komşu satır uzantılarını (ى، ن، ر، و، ج kuyrukları) medyan kağıt arka plan rengiyle yumuşak maskeler.
    """
    if not HAS_CV2:
        return pil_img
    rgb = np.array(pil_img.convert("RGB"), dtype=np.float32)
    h, w = rgb.shape[:2]
    if h < 4 or w < 4:
        return pil_img

    gray = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
    q65 = float(np.percentile(gray, 65))
    bg_pixels = rgb[gray >= q65]
    bg_color = np.median(bg_pixels, axis=0) if len(bg_pixels) >= 16 else np.median(rgb.reshape(-1, 3), axis=0)

    mask = np.zeros((h, w), dtype=np.uint8)
    boundary = line_meta.get("boundary") or []
    pts = line_meta.get("curve_points") or []

    line_h = max(18, int(line_meta.get("y_bot", 0)) - int(line_meta.get("y_top", 0)))
    v_pad = min(18, max(int(pad), int(round(line_h * 0.18)), 6))
    h_pad = max(2, int(pad) // 2)

    if len(boundary) >= 3:
        poly = np.array(boundary, dtype=np.int32).reshape((-1, 1, 2))
        cv2.fillPoly(mask, [poly], 255)
        if pad > 0:
            kw = max(3, int(2 * h_pad + 1) | 1)
            kh = max(3, int(2 * v_pad + 1) | 1)
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kw, kh))
            dilated = cv2.dilate(mask, kernel, iterations=1)
            # Genişletilmiş kuşaktaki (i'câm noktaları dahil) izole koyu bileşenleri koru.
            band_extra = cv2.bitwise_and(dilated, cv2.bitwise_not(mask))
            if np.any(band_extra):
                ink = (gray < max(120.0, q65 - 28.0)).astype(np.uint8)
                n_lbl, labels, stats, _ = cv2.connectedComponentsWithStats(ink, connectivity=8)
                max_dot_area = max(36, int(line_h * line_h * 0.12))
                for lbl in range(1, n_lbl):
                    area = int(stats[lbl, cv2.CC_STAT_AREA])
                    if area == 0 or area > max_dot_area:
                        continue
                    comp = labels == lbl
                    if np.any(band_extra[comp]):
                        # Bileşen dikey genişletilmiş poligon içinde tamamen kalıyorsa koru
                        if np.all(dilated[comp] > 0):
                            dilated[comp] = 255
            mask = dilated
    elif len(pts) >= 2:
        raw_h = line_h
        span_y = max(p[1] for p in pts) - min(p[1] for p in pts)
        half_corridor = max(12, int(round((raw_h - span_y) * 0.46)) + max(4, int(pad) // 2))
        upper = [(int(p[0]), max(0, int(p[1]) - half_corridor)) for p in pts]
        lower = [(int(p[0]), min(h - 1, int(p[1]) + half_corridor)) for p in reversed(pts)]
        poly = np.array(upper + lower, dtype=np.int32).reshape((-1, 1, 2))
        cv2.fillPoly(mask, [poly], 255)
    else:
        return pil_img

    alpha = mask.astype(np.float32) / 255.0
    if feather_px > 0:
        ks = max(3, (int(feather_px) * 2 + 1) | 1)
        alpha = cv2.GaussianBlur(alpha, (ks, ks), 0)
    alpha3 = alpha[:, :, None]
    out = rgb * alpha3 + bg_color[None, None, :] * (1.0 - alpha3)
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def extract_curved_line_crop(pil_img, line_meta, pad=8, polygon_mask=True):
    """
    Eğri veya meyilli taban çizgisine (curve_points) sahip bir satırı dikey sütun kaydırma
    (piecewise rectification) ile yatay düz bir şerit haline getirerek keser.
    `polygon_mask=True` ise komşu satır uzantıları medyan kağıt rengiyle maskelenir.
    """
    slope_deg = abs(float(line_meta.get("egim_derece") or 0.0))
    gen_slope_deg = abs(float(line_meta.get("genel_egim_derece") or 0.0))
    eff_pad = max(int(pad), 12) if max(slope_deg, gen_slope_deg) > 2.0 else int(pad)
    work_img = _apply_polygon_mask(pil_img, line_meta, pad=eff_pad) if polygon_mask else pil_img
    w, h = work_img.size
    pts = line_meta.get("curve_points") or []
    y_top = max(0, line_meta["y_top"] - eff_pad)
    y_bot = min(h, line_meta["y_bot"] + eff_pad)
    if not HAS_CV2 or len(pts) < 2 or abs(line_meta.get("sefine_kivrimi_px", 0)) < 4:
        crop = work_img.crop((0, y_top, w, y_bot))
        return ImageEnhance.Contrast(crop).enhance(1.45)

    cv_img = np.array(work_img.convert("RGB"))
    # Tekil satır yüksekliği: ortalama tepe yüksekliği civarı (aşırı kalın olmasın)
    all_y = [p[1] for p in pts]
    span_y = max(all_y) - min(all_y)
    raw_h = line_meta["y_bot"] - line_meta["y_top"]
    est_line_h = max(28, raw_h - span_y + eff_pad * 2)
    half_bh = est_line_h // 2

    x1 = max(0, pts[0][0] - 24)
    x2 = min(w, pts[-1][0] + 24)
    cw = max(16, x2 - x1)

    xs = np.array([p[0] for p in pts], dtype=np.float32)
    ys = np.array([p[1] for p in pts], dtype=np.float32)
    full_x = np.arange(x1, x2, dtype=np.float32)
    interp_y = np.interp(full_x, xs, ys).astype(np.int32)

    out_strip = np.full((est_line_h, cw, 3), (245, 240, 230), dtype=np.uint8)
    for idx_x, x in enumerate(range(x1, x2)):
        cy = interp_y[idx_x]
        src_y1 = cy - half_bh
        src_y2 = src_y1 + est_line_h
        dst_y1 = 0
        dst_y2 = est_line_h
        if src_y1 < 0:
            dst_y1 = -src_y1
            src_y1 = 0
        if src_y2 > h:
            dst_y2 -= (src_y2 - h)
            src_y2 = h
        if src_y2 > src_y1 and dst_y2 > dst_y1:
            out_strip[dst_y1:dst_y2, idx_x] = cv_img[src_y1:src_y2, x]

    pil_strip = Image.fromarray(out_strip)
    return ImageEnhance.Contrast(pil_strip).enhance(1.45)


def create_numbered_lines_image(pil_img, lines=None, curved_meta=None):
    """
    Belge görüntüsünün sağ ve sol kenarına numaralı satır etiketleri (S.1, S.2...) ve
    parçalı eğri satır (curved baseline) kılavuz çizgileri ekleyerek satır atlamayı önleyen görüntü üretir.
    """
    if curved_meta is None:
        curved_meta = detect_curved_text_lines(pil_img)
    if lines is None:
        lines = [(m["y_top"], m["y_merkez"], m["y_bot"]) for m in curved_meta]
    meta_by_no = {m["satir_no"]: m for m in curved_meta}

    w, h = pil_img.size
    margin_w = max(56, int(w * 0.07))
    new_w = w + margin_w * 2

    canvas = Image.new("RGB", (new_w, h), (242, 236, 223))
    enhanced_doc = ImageEnhance.Contrast(pil_img.convert("RGB")).enhance(1.35)
    canvas.paste(enhanced_doc, (margin_w, 0))

    draw = ImageDraw.Draw(canvas, "RGBA")
    font_size = max(13, min(26, int(h * 0.016)))
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", font_size)
    except Exception:
        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", font_size)
        except Exception:
            font = ImageFont.load_default()

    for idx, (y_top, yc, y_bot) in enumerate(lines, start=1):
        cmeta = meta_by_no.get(idx)
        if idx % 2 == 1:
            draw.rectangle([(margin_w, y_top), (margin_w + w, y_bot)], fill=(180, 140, 60, 18))

        if cmeta and len(cmeta.get("curve_points", [])) >= 2:
            shifted_pts = [(margin_w + px, py) for px, py in cmeta["curve_points"]]
            draw.line(shifted_pts, fill=(185, 45, 35, 130), width=2)
            y_right_badge = cmeta.get("y_bas_sag", yc)
            y_left_badge = cmeta.get("y_son_sol", yc)
        else:
            draw.line([(margin_w, yc), (margin_w + w, yc)], fill=(185, 45, 35, 85), width=1)
            y_right_badge = yc
            y_left_badge = yc

        badge_h = max(18, font_size + 6)
        label = f"S.{idx}"

        r_by1 = max(0, y_right_badge - badge_h // 2)
        r_by2 = min(h, y_right_badge + badge_h // 2)
        rx1, rx2 = margin_w + w + 4, new_w - 4
        draw.rectangle([(rx1, r_by1), (rx2, r_by2)], fill=(155, 28, 28, 235), outline=(212, 175, 55, 255), width=1)
        draw.text((rx1 + 6, r_by1 + 2), label, fill=(255, 248, 230, 255), font=font)

        l_by1 = max(0, y_left_badge - badge_h // 2)
        l_by2 = min(h, y_left_badge + badge_h // 2)
        lx1, lx2 = 4, margin_w - 4
        draw.rectangle([(lx1, l_by1), (lx2, l_by2)], fill=(45, 55, 72, 225), outline=(212, 175, 55, 255), width=1)
        draw.text((lx1 + 6, l_by1 + 2), label, fill=(255, 248, 230, 255), font=font)

    return canvas, lines


def detect_page_stamp_regions(pil_img):
    """
    Sayfa düzeyinde çerçeveli arşiv damgalarını (ör. BOA alt damga kutusu) yatay ve dikey
    çizgi morfolojisiyle tespit eder. Tam sayfa kenarlığını ve geniş tabloları dışlar.
    """
    if not HAS_CV2:
        return []
    gray = np.asarray(pil_img.convert("L"), dtype=np.uint8)
    page_h, page_w = gray.shape[:2]
    if page_h < 100 or page_w < 100:
        return []

    bw = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 25, 12
    )
    h_kw = max(25, page_w // 30)
    v_kh = max(18, page_h // 80)
    h_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (h_kw, 1))
    v_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, v_kh))

    h_lines = cv2.morphologyEx(bw, cv2.MORPH_OPEN, h_kernel)
    v_lines = cv2.morphologyEx(bw, cv2.MORPH_OPEN, v_kernel)
    grid = cv2.bitwise_or(h_lines, v_lines)
    grid = cv2.dilate(grid, cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5)), iterations=1)

    contours, _ = cv2.findContours(grid, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    regions = []
    for cnt in contours:
        x, y, box_w, box_h = cv2.boundingRect(cnt)
        # Sayfa çerçevesini veya çok küçük / tam genişlikteki tabloları dışla
        if box_w < 0.08 * page_w or box_w > 0.45 * page_w:
            continue
        if box_h < 0.02 * page_h or box_h > 0.18 * page_h:
            continue
        if x <= 5 or (x + box_w) >= page_w - 5 or y <= 5 or (y + box_h) >= page_h - 5:
            continue
        h_roi = h_lines[y:y + box_h, x:x + box_w]
        v_roi = v_lines[y:y + box_h, x:x + box_w]
        h_cols = float((h_roi > 0).any(axis=0).mean())
        v_rows = float((v_roi > 0).any(axis=1).mean())
        if h_cols >= 0.40 and v_rows >= 0.35:
            regions.append({
                "bbox_px": [int(x), int(y), int(x + box_w), int(y + box_h)],
                "tur": "cerceveli_arsiv_damgasi",
                "h_cizgi_orani": round(h_cols, 3),
                "v_cizgi_orani": round(v_rows, 3),
            })
    regions.sort(key=lambda r: (r["bbox_px"][1], r["bbox_px"][0]))
    return regions


def extract_raw_line_crop(pil_img, line_meta, pad=8):
    """
    Orijinal görüntüden hiçbir maskeleme, eğri düzeltme veya kontrast değişikliği yapmadan
    kayıpsız ham kesit alır ve orijinal sayfa koordinat kutusunu [x1, y1, x2, y2] döndürür.
    """
    w, h = pil_img.size
    pts = line_meta.get("curve_points") or []
    y_top = max(0, int(line_meta.get("y_top", 0)) - int(pad))
    y_bot = min(h, int(line_meta.get("y_bot", h)) + int(pad))
    if y_bot <= y_top:
        y_top, y_bot = 0, min(h, 1)
    if len(pts) >= 2:
        x1 = max(0, min(int(p[0]) for p in pts) - 24)
        x2 = min(w, max(int(p[0]) for p in pts) + 24)
    else:
        x1, x2 = 0, w
    if x2 <= x1:
        x1, x2 = 0, w
    bbox = [int(x1), int(y_top), int(x2), int(y_bot)]
    return pil_img.crop((x1, y_top, x2, y_bot)), bbox


def assess_line_crop_quality(line_crop, line_meta, page_size, all_lines=None, stamp_regions=None):
    """
    Tekil satır kesiti için bölge türü (ana metin / başlık veya tarih / mühür veya damga / boşluk)
    ve kalite kontrol bayraklarını (kenar kırpma, komşu satır taşması, eksik mürekkep, sayfa damgası) hesaplar.
    """
    page_w, page_h = int(page_size[0]), int(page_size[1])
    gray = np.asarray(line_crop.convert("L"), dtype=np.float32)
    h, w = gray.shape[:2] if gray.ndim == 2 else (0, 0)
    if h == 0 or w == 0:
        return {
            "bolge_turu": "bos_veya_gurultu",
            "qc_durum": "metin_disi",
            "qc_uyarilari": ["eksik_murekkep", "metin_disi_bolge"],
            "murekkep_orani": 0.0,
        }

    p50 = float(np.percentile(gray, 50))
    thr = min(180.0, max(90.0, p50 - 25.0))
    ink = gray < thr
    ink_ratio = float(ink.mean())
    std_val = float(gray.std())
    aspect = float(w) / float(max(1, h))
    width_ratio = float(w) / float(max(1, page_w))
    y_center = float(line_meta.get("y_merkez", (int(line_meta.get("y_top", 0)) + int(line_meta.get("y_bot", h))) / 2.0))

    # Önce sayfa düzeyinde tespit edilen çerçeveli arşiv damgalarıyla çakışma kontrolü
    damga_kutusu = None
    damga_cakisma_bilgisi = None
    stamp_is_pure = False
    if stamp_regions:
        orig_box = line_meta.get("orijinal_sayfa_bbox_px")
        if orig_box and len(orig_box) == 4:
            lx1, ly1, lx2, ly2 = [int(v) for v in orig_box]
        else:
            lx1, ly1, lx2, ly2 = 0, int(line_meta.get("y_top", 0)), page_w, int(line_meta.get("y_bot", h))
        lw = max(1, lx2 - lx1)
        lh = max(1, ly2 - ly1)
        for reg in stamp_regions:
            rx1, ry1, rx2, ry2 = reg["bbox_px"]
            ov_y = min(ly2, ry2) - max(ly1, ry1)
            ov_x = min(lx2, rx2) - max(lx1, rx1)
            if ov_y > 0 and ov_x > 0 and (ov_y / float(lh)) >= 0.30:
                ov_x_ratio = ov_x / float(lw)
                ov_y_ratio = ov_y / float(lh)
                ov_area_ratio = (ov_x * ov_y) / float(lw * lh)
                sx1 = max(0, min(w, int(round((rx1 - lx1) * (w / float(lw))))))
                sx2 = max(sx1, min(w, int(round((rx2 - lx1) * (w / float(lw))))))
                outside_cols = []
                if sx1 > 0:
                    outside_cols.append(ink[:, :sx1])
                if sx2 < w:
                    outside_cols.append(ink[:, sx2:])
                if outside_cols and sum(c.shape[1] for c in outside_cols) > 20:
                    outside_concat = np.concatenate(outside_cols, axis=1)
                    outside_ink_ratio = float(outside_concat.mean())
                    outside_dark_cols_ratio = float(outside_concat.any(axis=0).mean())
                    # Tek başına %55 yatay örtüşme eşiğiyle satırı dışlama:
                    # damga dışında seyrek de olsa mürekkep/yazı varsa incelemeye bırak.
                    stamp_is_pure = bool(outside_ink_ratio < 0.012 and outside_dark_cols_ratio < 0.04)
                else:
                    outside_ink_ratio = 0.0
                    outside_dark_cols_ratio = 0.0
                    stamp_is_pure = True
                damga_kutusu = list(reg["bbox_px"])
                damga_cakisma_bilgisi = {
                    "damga_kutusu": damga_kutusu,
                    "yatay_ortusme_orani": round(ov_x_ratio, 3),
                    "dikey_ortusme_orani": round(ov_y_ratio, 3),
                    "alan_ortusme_orani": round(ov_area_ratio, 3),
                    "damga_disi_murekkep_orani": round(outside_ink_ratio, 4),
                    "damga_disi_murekkep_sutun_orani": round(outside_dark_cols_ratio, 4),
                }
                break

    ink_cols = np.where(ink.any(axis=0))[0]
    ink_rows = np.where(ink.any(axis=1))[0]
    if ink_cols.size > 0 and ink_rows.size > 0:
        ink_w = int(ink_cols[-1] - ink_cols[0] + 1)
        ink_h = int(ink_rows[-1] - ink_rows[0] + 1)
        ink_aspect = float(ink_w) / float(max(1, ink_h))
        ink_width_ratio = float(ink_w) / float(max(1, page_w))
        max_row_ink_run = float(ink.mean(axis=1).max())
    else:
        ink_w = 0
        ink_h = 0
        ink_aspect = 0.0
        ink_width_ratio = 0.0
        max_row_ink_run = 0.0

    if damga_kutusu is not None and stamp_is_pure:
        bolge_turu = "muhur_veya_damga"
    elif damga_kutusu is not None and not stamp_is_pure:
        # Damga gerçek yazının bir kısmına basıyor: satırı otomatik dışlama!
        bolge_turu = "ana_metin"
    elif ink_ratio < 0.006 or w < 16 or h < 10 or std_val < 10.0:
        bolge_turu = "bos_veya_gurultu"
    elif (aspect < 2.2 and ink_ratio >= 0.04) or (
        ink_aspect < 2.5
        and ink_width_ratio < 0.30
        and ink_ratio >= 0.015
        and (y_center > 0.72 * page_h or y_center < 0.16 * page_h)
    ) or (
        y_center > 0.72 * page_h
        and ink_width_ratio < 0.42
        and ink_aspect < 4.5
        and max_row_ink_run >= 0.18
    ):
        bolge_turu = "muhur_veya_damga"
    elif width_ratio < 0.45 and (y_center < 0.14 * page_h or y_center > 0.85 * page_h):
        bolge_turu = "baslik_veya_tarih"
    else:
        bolge_turu = "ana_metin"

    uyarilar = []
    if damga_kutusu is not None:
        if stamp_is_pure:
            uyarilar.append("sayfa_duzeyi_damga_bolgesi")
        else:
            uyarilar.append("damga_metin_cakismasi")
    if bolge_turu != "bos_veya_gurultu":
        edge_w = min(2, w)
        right_ratio = float(ink[:, w - edge_w:w].any(axis=1).mean())
        left_ratio = float(ink[:, 0:edge_w].any(axis=1).mean())
        if right_ratio >= 0.15:
            uyarilar.append("sag_kenar_kirpilmis")
        if left_ratio >= 0.15:
            uyarilar.append("sol_kenar_kirpilmis")

        edge_h = min(2, h)
        top_ratio = float(ink[0:edge_h, :].any(axis=0).mean())
        bot_ratio = float(ink[h - edge_h:h, :].any(axis=0).mean())
        neighbor_overlap = False
        line_tilt = abs(float(line_meta.get("egim_derece") or line_meta.get("genel_egim_derece") or 0.0))
        if all_lines:
            cur_no = line_meta.get("satir_no")
            cur_top = int(line_meta.get("y_top", 0))
            cur_bot = int(line_meta.get("y_bot", cur_top + h))
            cur_h = max(1, cur_bot - cur_top)
            for other in all_lines:
                if other is line_meta or (cur_no is not None and other.get("satir_no") == cur_no):
                    continue
                if other.get("sutun_no", 1) != line_meta.get("sutun_no", 1):
                    continue
                o_top = int(other.get("y_top", 0))
                o_bot = int(other.get("y_bot", 0))
                o_yc = float(other.get("y_merkez", (o_top + o_bot) / 2.0))
                if line_tilt < 1.5:
                    ov = min(cur_bot, o_bot) - max(cur_top, o_top)
                    if ov > 0 and (ov / float(cur_h)) > 0.25:
                        neighbor_overlap = True
                        break
                elif abs(y_center - o_yc) < 0.55 * float(h):
                    neighbor_overlap = True
                    break
        if top_ratio >= 0.12 or bot_ratio >= 0.12 or neighbor_overlap:
            uyarilar.append("komsu_satir_karismasi")

    if ink_ratio < 0.012 or std_val < 12.0:
        uyarilar.append("eksik_murekkep")

    if bolge_turu in ("bos_veya_gurultu", "muhur_veya_damga"):
        uyarilar.append("metin_disi_bolge")

    if "metin_disi_bolge" in uyarilar:
        qc_durum = "metin_disi"
    elif uyarilar:
        qc_durum = "inceleme_gerekli"
    else:
        qc_durum = "temiz"

    out_qc = {
        "bolge_turu": bolge_turu,
        "qc_durum": qc_durum,
        "qc_uyarilari": uyarilar,
        "murekkep_orani": round(ink_ratio, 4),
    }
    if damga_kutusu is not None:
        out_qc["damga_kutusu"] = damga_kutusu
        if damga_cakisma_bilgisi is not None:
            out_qc["damga_cakisma_bilgisi"] = damga_cakisma_bilgisi
    return out_qc


def summarize_line_qc(lines_meta):
    """Satır QC sonuçlarının özet dağılımını döndürür."""
    bolge_dagilimi = {}
    uyari_dagilimi = {}
    temiz = inceleme = metin_disi = 0
    for m in lines_meta or []:
        durum = m.get("qc_durum", "temiz")
        if durum == "metin_disi":
            metin_disi += 1
        elif durum == "inceleme_gerekli":
            inceleme += 1
        else:
            temiz += 1
        bt = m.get("bolge_turu", "ana_metin")
        bolge_dagilimi[bt] = bolge_dagilimi.get(bt, 0) + 1
        for u in m.get("qc_uyarilari") or []:
            uyari_dagilimi[u] = uyari_dagilimi.get(u, 0) + 1
    return {
        "toplam_satir": len(lines_meta or []),
        "temiz_sayisi": temiz,
        "inceleme_gerekli_sayisi": inceleme,
        "metin_disi_sayisi": metin_disi,
        "bolge_dagilimi": bolge_dagilimi,
        "uyari_dagilimi": uyari_dagilimi,
    }


def _worker_detect_main(argv):
    parser = argparse.ArgumentParser(description="İzole Kraken/YOLO satır bölütleme işçisi")
    parser.add_argument("--worker-detect", required=True, choices=["kraken", "yolo"])
    parser.add_argument("--worker-image", required=True)
    parser.add_argument("--worker-yolo-model", default="")
    args = parser.parse_args(argv)
    try:
        img = Image.open(args.worker_image).convert("RGB")
        if args.worker_detect == "kraken":
            lines = _detect_lines_kraken_inproc(img)
        else:
            mp = args.worker_yolo_model or None
            lines = _detect_lines_yolo_inproc(img, model_path=mp)
        print(json.dumps({"durum": "ok", "lines": lines}, ensure_ascii=False))
        return 0
    except Exception as exc:
        print(json.dumps({"durum": "hata", "error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False))
        return 1


def main():
    if "--worker-detect" in sys.argv[1:]:
        raise SystemExit(_worker_detect_main(sys.argv[1:]))

    parser = argparse.ArgumentParser(description="Osmanlıca Belge Satır Bölütleme, Eğri Satır Takibi ve Görsel Numaralandırma Aracı (v3)")
    parser.add_argument("girdi", help="Belge görseli yolu (JPG, PNG)")
    parser.add_argument("--outdir", "-o", default="./ciktilar/satirlar", help="Çıktı klasörü")
    parser.add_argument("--kes", action="store_true", help="Her satırı ayrı bir görüntü dosyası olarak da kaydet")
    parser.add_argument("--egri-duzlestir", action="store_true", default=True, help="Yukarı kıvrılan Divânî/Rik'a satırları düzleştirerek kes")
    parser.add_argument("--backend", default="auto", choices=["auto", "opencv", "kraken", "yolo"], help="Satır bölütleme motoru (varsayılan: auto)")
    parser.add_argument("--pagexml", default="", help="PAGE-XML çıktı dosya yolu (isteğe bağlı)")
    parser.add_argument("--tek-sutun", action="store_true", help="Çok sütunlu RTL ayrıştırmayı devre dışı bırak")
    parser.add_argument("--poligon-maske", dest="poligon_maske", action="store_true", default=True, help="Komşu satır kuyruklarını poligon/koridor maskesiyle temizle (varsayılan: açık)")
    parser.add_argument("--no-poligon-maske", dest="poligon_maske", action="store_false", help="Poligon maskelemeyi kapat")
    parser.add_argument("--format", dest="kesit_formati", default="png", choices=["png", "jpg"], help="Kesilen satır görsel formatı (varsayılan: kayıpsız png)")

    args = parser.parse_args()
    if not os.path.exists(args.girdi):
        print(f"Hata: Girdi dosyası bulunamadı: {args.girdi}", file=sys.stderr)
        sys.exit(1)

    os.makedirs(args.outdir, exist_ok=True)
    img = ImageOps.exif_transpose(Image.open(args.girdi)).convert("RGB")
    stamp_regions = detect_page_stamp_regions(img)
    curved_meta = detect_curved_text_lines(img, backend=args.backend, detect_columns=not args.tek_sutun)
    lines = [(m["y_top"], m["y_merkez"], m["y_bot"]) for m in curved_meta]
    annotated, _ = create_numbered_lines_image(img, lines, curved_meta=curved_meta)

    guide_path = os.path.join(args.outdir, "00_numarali_satir_kilavuzu.jpg")
    annotated.save(guide_path, "JPEG", quality=92)

    genel_egim = curved_meta[0].get("genel_egim_derece", 0.0) if curved_meta else 0.0
    print("=" * 68)
    print("📏  OTOMATİK EĞİMLİ RİK'A / DİVÂNÎ SATIR BÖLÜTLEME (v3)")
    print(f"Tespit Edilen Genel Eğim   : {genel_egim}°")
    print(f"Tespit Edilen Satır Sayısı : {len(lines)}")
    print(f"Numaralı Kılavuz Görsel    : {os.path.abspath(guide_path)}")

    satir_dosyalari = []
    if args.kes:
        ext = "png" if args.kesit_formati == "png" else "jpg"
        for idx, cmeta in enumerate(curved_meta, start=1):
            raw_crop, orig_bbox = extract_raw_line_crop(img, cmeta, pad=8)
            raw_fname = f"satir_{idx:02d}_ham.png"
            raw_fpath = os.path.join(args.outdir, raw_fname)
            raw_crop.save(raw_fpath, "PNG")

            transforms = []
            if args.poligon_maske:
                transforms.append("poligon_maske")
            if args.egri_duzlestir:
                line_crop = extract_curved_line_crop(img, cmeta, pad=8, polygon_mask=args.poligon_maske)
                transforms.extend(["egri_duzlestirme", "kontrast_1.45"])
            else:
                work_img = _apply_polygon_mask(img, cmeta, pad=8) if args.poligon_maske else img
                w, h = work_img.size
                pad_top = max(0, cmeta["y_top"] - 8)
                pad_bot = min(h, cmeta["y_bot"] + 8)
                line_crop = ImageEnhance.Contrast(work_img.crop((0, pad_top, w, pad_bot))).enhance(1.5)
                transforms.append("kontrast_1.50")

            fname = f"satir_{idx:02d}.{ext}"
            fpath = os.path.join(args.outdir, fname)
            if ext == "png":
                line_crop.save(fpath, "PNG")
            else:
                line_crop.save(fpath, "JPEG", quality=93)

            cmeta["orijinal_sayfa_bbox_px"] = orig_bbox
            cmeta["ham_dosya"] = raw_fname
            cmeta["uygulanan_donusumler"] = transforms
            qc = assess_line_crop_quality(
                line_crop, cmeta, img.size, all_lines=curved_meta, stamp_regions=stamp_regions
            )
            cmeta.update(qc)
            cmeta["dosya"] = fname
            cmeta["poligon_maske"] = bool(args.poligon_maske)
            satir_dosyalari.append(cmeta)
        qc_ozeti = summarize_line_qc(satir_dosyalari)
        print(
            f"Kesilen Tekil Satır Görseli: {len(satir_dosyalari)} adet "
            f"(Format: {ext.upper()}, Ham PNG + İşlenmiş)"
        )
        print(
            f"QC Özeti                   : temiz={qc_ozeti['temiz_sayisi']}, "
            f"inceleme={qc_ozeti['inceleme_gerekli_sayisi']}, "
            f"metin_disi={qc_ozeti['metin_disi_sayisi']}, "
            f"damga_bolgesi={len(stamp_regions)}"
        )
    else:
        qc_ozeti = summarize_line_qc(curved_meta)

    manifest_path = os.path.join(args.outdir, "satirlar_manifest.json")
    pagexml_out = None
    if args.pagexml:
        try:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            from pagexml_iiif import export_pagexml
            px_path = export_pagexml(img.size, curved_meta, os.path.basename(args.girdi), args.pagexml)
            pagexml_out = str(px_path)
            print(f"PAGE-XML Çıktısı           : {pagexml_out}")
        except Exception as exc:
            print(f"Uyarı: PAGE-XML yazılamadı: {exc}", file=sys.stderr)

    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump({
            "girdi": os.path.abspath(args.girdi),
            "genel_egim_derece": genel_egim,
            "satir_sayisi": len(lines),
            "kesit_formati": args.kesit_formati,
            "sayfa_damga_bolgeleri": stamp_regions,
            "qc_ozeti": qc_ozeti,
            "kilavuz_gorsel": os.path.abspath(guide_path),
            "pagexml_yolu": pagexml_out,
            "satirlar": curved_meta,
        }, f, ensure_ascii=False, indent=2)
    print("=" * 68)


if __name__ == "__main__":
    main()
