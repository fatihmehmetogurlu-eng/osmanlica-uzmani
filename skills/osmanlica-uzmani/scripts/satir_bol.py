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
import json
import math
import os
import sys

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
        step = h // 16
        return [(max(0, y - step // 2), y, min(h, y + step // 2)) for y in range(step, h - step // 2, step)]

    curved = detect_curved_text_lines(pil_img)
    return [(m["y_top"], m["y_merkez"], m["y_bot"]) for m in curved]


def detect_curved_text_lines(pil_img, num_strips=12):
    """
    Belgeyi önce otomatik Rik'a eğim analizinden geçirir; eğim >= 1.5° ise döndürülmüş uzayda
    satır merkezlerini bulup orijinal koordinatlara geri taşır, ardından dikey dilimlerde
    parçalı eğri taban çizgisini (piecewise curved baseline) takip eder.
    """
    w, h = pil_img.size
    if not HAS_CV2:
        step = h // 16
        return [
            {
                "satir_no": idx + 1,
                "y_top": max(0, y - step // 2),
                "y_merkez": y,
                "y_bot": min(h, y + step // 2),
                "egim_derece": 0.0,
                "sefine_kivrimi_px": 0,
                "curve_points": [(int(w * 0.08), y), (int(w * 0.92), y)],
            }
            for idx, y in enumerate(range(step, h - step // 2, step))
        ]

    _, thresh = _build_clean_binary(pil_img)
    best_angle = _estimate_skew_angle(thresh)

    use_rotated = abs(best_angle) >= 1.5
    if use_rotated:
        M = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), best_angle, 1.0)
        M_inv = cv2.invertAffineTransform(M)
        work_thresh = cv2.warpAffine(thresh, M, (w, h), flags=cv2.INTER_NEAREST, borderValue=0)
    else:
        M_inv = None
        work_thresh = thresh

    x1, x2 = int(w * 0.05), int(w * 0.95)
    roi = work_thresh[:, x1:x2]
    kernel_w = max(12, int((x2 - x1) * 0.035))
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (kernel_w, 2))
    connected = cv2.morphologyEx(roi, cv2.MORPH_CLOSE, kernel)

    proj = np.sum(connected > 0, axis=1).astype(np.float32)
    min_dist = max(16, int(h * 0.017))
    peaks, _ = _find_1d_peaks(proj, h, min_dist, min_thresh_ratio=0.20)

    # Gürültü/leke tepelerini filtrele (medyan satır yoğunluğunun %12'sinden az olanları ele)
    if peaks:
        peak_vals = [float(proj[p]) for p in peaks]
        med_val = float(np.median(peak_vals))
        peaks = [p for p in peaks if proj[p] >= max(12.0, med_val * 0.12)]

    # Orijinal görüntüde dikey dilim profilleri
    win = max(7, int(h * 0.012) | 1)
    kernel_1d = np.ones(win, dtype=np.float32) / win

    curved_metadata = []
    for idx, yc_rot in enumerate(peaks):
        half_h = min_dist // 2 + 5
        y_top_rot = max(0, (peaks[idx - 1] + yc_rot) // 2 if idx > 0 and (yc_rot - peaks[idx - 1]) < half_h * 2.4 else yc_rot - half_h)
        y_bot_rot = min(h, (yc_rot + peaks[idx + 1]) // 2 if idx + 1 < len(peaks) and (peaks[idx + 1] - yc_rot) < half_h * 2.4 else yc_rot + half_h)

        # Döndürülmüş uzayda bu satırın yatay mürekkep aralığını bul
        band_rot = work_thresh[y_top_rot:y_bot_rot, :]
        col_sum = np.sum(band_rot > 0, axis=0)
        ink_cols = np.where(col_sum > 0)[0]
        if len(ink_cols) > 0:
            rx_min, rx_max = int(ink_cols[0]), int(ink_cols[-1])
        else:
            rx_min, rx_max = int(w * 0.08), int(w * 0.92)

        if use_rotated and M_inv is not None:
            pt_left = M_inv @ np.array([rx_min, yc_rot, 1.0], dtype=np.float64)
            pt_right = M_inv @ np.array([rx_max, yc_rot, 1.0], dtype=np.float64)
            x_left_orig = max(int(w * 0.04), min(int(w * 0.96), int(round(pt_left[0]))))
            y_left_orig = max(0, min(h - 1, int(round(pt_left[1]))))
            x_right_orig = max(int(w * 0.04), min(int(w * 0.96), int(round(pt_right[0]))))
            y_right_orig = max(0, min(h - 1, int(round(pt_right[1]))))
            if x_left_orig > x_right_orig:
                x_left_orig, x_right_orig = x_right_orig, x_left_orig
                y_left_orig, y_right_orig = y_right_orig, y_left_orig
        else:
            x_left_orig, y_left_orig = max(int(w * 0.05), rx_min), int(yc_rot)
            x_right_orig, y_right_orig = min(int(w * 0.95), rx_max), int(yc_rot)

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
            pts_ltr.append((int(cx), int(cy)))

        if not pts_ltr:
            pts_ltr = [(x_left_orig, y_left_orig), (x_right_orig, y_right_orig)]

        y_right = pts_ltr[-1][1]
        y_left = pts_ltr[0][1]
        dx = max(1, pts_ltr[-1][0] - pts_ltr[0][0])
        dy = y_right - y_left
        slope_deg = round(math.degrees(math.atan2(dy, dx)), 2)

        all_y = [p[1] for p in pts_ltr]
        yc_orig = int(round(sum(all_y) / len(all_y)))
        poly_top = max(0, min(all_y) - half_band)
        poly_bot = min(h, max(all_y) + half_band)

        curved_metadata.append({
            "satir_no": idx + 1,
            "y_top": int(poly_top),
            "y_merkez": int(yc_orig),
            "y_bot": int(poly_bot),
            "y_bas_sag": int(y_right),
            "y_son_sol": int(y_left),
            "sefine_kivrimi_px": int(dy),
            "egim_derece": slope_deg,
            "genel_egim_derece": round(best_angle, 2),
            "curve_points": pts_ltr,
        })

    return curved_metadata


def extract_curved_line_crop(pil_img, line_meta, pad=8):
    """
    Eğri veya meyilli taban çizgisine (curve_points) sahip bir satırı dikey sütun kaydırma
    (piecewise rectification) ile yatay düz bir şerit haline getirerek keser.
    """
    w, h = pil_img.size
    pts = line_meta.get("curve_points") or []
    y_top = max(0, line_meta["y_top"] - pad)
    y_bot = min(h, line_meta["y_bot"] + pad)
    if not HAS_CV2 or len(pts) < 2 or abs(line_meta.get("sefine_kivrimi_px", 0)) < 4:
        crop = pil_img.crop((0, y_top, w, y_bot))
        return ImageEnhance.Contrast(crop).enhance(1.45)

    cv_img = np.array(pil_img.convert("RGB"))
    # Tekil satır yüksekliği: ortalama tepe yüksekliği civarı (aşırı kalın olmasın)
    all_y = [p[1] for p in pts]
    span_y = max(all_y) - min(all_y)
    raw_h = line_meta["y_bot"] - line_meta["y_top"]
    est_line_h = max(28, raw_h - span_y + pad * 2)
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


def create_numbered_lines_image(pil_img, lines=None):
    """
    Belge görüntüsünün sağ ve sol kenarına numaralı satır etiketleri (S.1, S.2...) ve
    parçalı eğri satır (curved baseline) kılavuz çizgileri ekleyerek satır atlamayı önleyen görüntü üretir.
    """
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


def main():
    parser = argparse.ArgumentParser(description="Osmanlıca Belge Satır Bölütleme, Eğri Satır Takibi ve Görsel Numaralandırma Aracı (v3)")
    parser.add_argument("girdi", help="Belge görseli yolu (JPG, PNG)")
    parser.add_argument("--outdir", "-o", default="./ciktilar/satirlar", help="Çıktı klasörü")
    parser.add_argument("--kes", action="store_true", help="Her satırı ayrı bir görüntü dosyası olarak da kaydet")
    parser.add_argument("--egri-duzlestir", action="store_true", default=True, help="Yukarı kıvrılan Divânî/Rik'a satırları düzleştirerek kes")

    args = parser.parse_args()
    if not os.path.exists(args.girdi):
        print(f"Hata: Girdi dosyası bulunamadı: {args.girdi}", file=sys.stderr)
        sys.exit(1)

    os.makedirs(args.outdir, exist_ok=True)
    img = ImageOps.exif_transpose(Image.open(args.girdi)).convert("RGB")
    curved_meta = detect_curved_text_lines(img)
    lines = [(m["y_top"], m["y_merkez"], m["y_bot"]) for m in curved_meta]
    annotated, _ = create_numbered_lines_image(img, lines)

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
        for idx, cmeta in enumerate(curved_meta, start=1):
            if args.egri_duzlestir:
                line_crop = extract_curved_line_crop(img, cmeta, pad=8)
            else:
                w, h = img.size
                pad_top = max(0, cmeta["y_top"] - 8)
                pad_bot = min(h, cmeta["y_bot"] + 8)
                line_crop = ImageEnhance.Contrast(img.crop((0, pad_top, w, pad_bot))).enhance(1.5)
            fname = f"satir_{idx:02d}.jpg"
            fpath = os.path.join(args.outdir, fname)
            line_crop.save(fpath, "JPEG", quality=90)
            cmeta["dosya"] = fname
            satir_dosyalari.append(cmeta)
        print(f"Kesilen Tekil Satır Görseli: {len(satir_dosyalari)} adet (Eğri/Meyilli Satır Düzleştirme: Aktif)")

    manifest_path = os.path.join(args.outdir, "satirlar_manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump({
            "girdi": os.path.abspath(args.girdi),
            "genel_egim_derece": genel_egim,
            "satir_sayisi": len(lines),
            "kilavuz_gorsel": os.path.abspath(guide_path),
            "satirlar": curved_meta,
        }, f, ensure_ascii=False, indent=2)
    print("=" * 68)


if __name__ == "__main__":
    main()
