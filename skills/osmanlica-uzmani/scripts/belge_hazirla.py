#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Osmanlı Arşiv Belgesi Ön-İşleme, Sauvola Kağıt Temizleme ve Paleografik Kesit Aracı (belge_hazirla.py v2)
Arşiv belgeleri, fermanlar, beratlar ve kitabeleri:
- Eğim düzeltme (Deskew)
- CLAHE adaptif kontrast
- Sauvola Adaptif İkilileştirme (Sararmış, lekeli ve mürekkebi arkaya geçmiş kağıtları temizler)
- Otomatik Eğri/Düz Satır Numaralandırma Kılavuzu (S.1, S.2...)
- 3x bindirmeli şerit kırpma ve ±55° derkenar döndürmeleri ile paleografik analize hazırlar.

Kullanım:
  python3 belge_hazirla.py belge.jpg --outdir ./ciktilar/parcalar
  python3 belge_hazirla.py belge.jpg --sauvola --outdir ./ciktilar/temiz
  python3 belge_hazirla.py kitabe.png --clahe --rotate 55 --outdir ./ciktilar/kitabe
  python3 belge_hazirla.py belge.pdf --sayfa 1 --outdir ./ciktilar/sayfa1
"""

import argparse
import json
import os
import sys
import unicodedata
from pathlib import Path

try:
    from PIL import Image, ImageEnhance, ImageFilter, ImageOps
    Image.MAX_IMAGE_PIXELS = 120_000_000  # Büyük arşiv taramalarını güvenli sınırla destekle
    HAS_PIL = True
except ImportError:
    Image = ImageEnhance = ImageFilter = ImageOps = None  # type: ignore[assignment]
    HAS_PIL = False

try:
    import cv2
    import numpy as np
    HAS_CV2 = True
except ImportError:
    HAS_CV2 = False


def _resolve_unicode_path(input_path: str) -> str:
    """macOS NFD / Linux NFC Türkçe karakterli dosya adlarını güvenle çözer."""
    if os.path.exists(input_path):
        return input_path
    for form in ("NFC", "NFD"):
        cand = unicodedata.normalize(form, input_path)
        if os.path.exists(cand):
            return cand
    return input_path


def load_image(input_path, page_num=0):
    if not HAS_PIL:
        raise RuntimeError(
            "Pillow (PIL) kütüphanesi bu Python ortamında kurulu değil. "
            "Doğru .venv Python yorumlayıcısını kullanın veya 'pip install pillow' çalıştırın."
        )
    resolved = _resolve_unicode_path(str(input_path))
    if not os.path.isfile(resolved):
        raise FileNotFoundError(f"Girdi belge dosyası bulunamadı veya erişilemiyor: {input_path}")
    ext = os.path.splitext(resolved)[1].lower()
    if ext == ".pdf":
        try:
            import fitz
            doc = fitz.open(resolved)
            try:
                if len(doc) == 0:
                    raise ValueError(f"PDF belgesi boş (0 sayfa): {resolved}")
                if page_num < 0 or page_num >= len(doc):
                    raise ValueError(
                        f"Geçersiz PDF sayfa numarası: {page_num} (toplam {len(doc)} sayfa, 0 tabanlı)."
                    )
                page = doc[page_num]
                pix = page.get_pixmap(dpi=220)
                img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            finally:
                doc.close()
            return img
        except ImportError:
            raise RuntimeError("PDF okumak için PyMuPDF (fitz) gerekli; .venv içinde pymupdf kurulu olmalıdır.")
    else:
        with Image.open(resolved) as raw:
            raw.load()
            img = ImageOps.exif_transpose(raw).convert("RGB")
        return img


def remove_bleed_through(img):
    """
    Çift taraflı el yazması/arşiv taramalarında arka yüz mürekkep kusmasını (bleed-through)
    LAB renk uzayı + morfolojik arka plan tahminiyle bastırır; ön yüzün ince noktalarını korur.
    """
    if not HAS_CV2:
        return img
    rgb = np.array(img.convert("RGB"))
    h, w = rgb.shape[:2]
    if h < 16 or w < 16:
        return img

    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    L, a, b = lab[:, :, 0], lab[:, :, 1], lab[:, :, 2]

    k_sz = min(75, max(21, (min(h, w) // 25) | 1))
    bg_L = cv2.GaussianBlur(cv2.dilate(L, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))), (k_sz, k_sz), 0)
    diff = bg_L - L

    diff_u8 = np.clip(diff, 0, 255).astype(np.uint8)
    otsu_val, _ = cv2.threshold(diff_u8, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    fg_thresh = max(14.0, float(otsu_val) * 0.62)
    bg_thresh = max(6.0, fg_thresh * 0.38)

    chroma = np.sqrt((a - 128.0) ** 2 + (b - 128.0) ** 2)
    med_chroma = float(np.median(chroma))
    is_faint_bleed = (diff >= bg_thresh) & (diff < fg_thresh) & (chroma <= med_chroma + 18.0)

    out_L = L.copy()
    out_L[is_faint_bleed] = np.clip(0.82 * bg_L[is_faint_bleed] + 0.18 * L[is_faint_bleed], 0, 255)
    is_fg = diff >= fg_thresh
    out_L[is_fg] = np.clip(L[is_fg] * 0.90, 0, 255)

    lab_out = np.stack([out_L, a, b], axis=2).astype(np.uint8)
    return Image.fromarray(cv2.cvtColor(lab_out, cv2.COLOR_LAB2RGB))


def extract_red_ink_surh(img, min_ratio: float = 0.0015):
    """
    Yazma eser, sicil ve defterlerdeki kırmızı mürekkep (sürh) başlık/tarih/sahh kayıtlarını
    HSV + LAB renk uzayıyla sararmış/sepya kağıttan ayırır.
    Döner: (surh_mask_pil, black_only_pil, meta_dict)
    """
    if not HAS_CV2:
        return None, img, {"surh_tespit": False, "surh_oran_yuzde": 0.0, "surh_piksel": 0}
    rgb = np.array(img.convert("RGB"))
    h, w = rgb.shape[:2]
    total_px = max(1, h * w)
    if h < 16 or w < 16:
        return None, img, {"surh_tespit": False, "surh_oran_yuzde": 0.0, "surh_piksel": 0}

    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
    H, S, V = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
    a_ch = lab[:, :, 1]

    # Gerçek kırmızı/kızıl sürh: düşük veya en yüksek Hue + belirgin doygunluk + yüksek LAB a*
    # Sepya/sarı kağıt a* ~ 128-136 bandında kaldığından red_mask'e düşmez.
    red_mask = (
        ((H <= 12) | (H >= 168))
        & (S >= 65)
        & (V >= 35)
        & (V <= 255)
        & (a_ch >= 145)
    ).astype(np.uint8)

    # Tekil 1 px tuz-biber gürültüsünü temizle; >=2 px kırmızı noktaları koru
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(red_mask, connectivity=8)
    for lbl in range(1, num_labels):
        if stats[lbl, cv2.CC_STAT_AREA] <= 1:
            red_mask[labels == lbl] = 0

    surh_px = int(np.count_nonzero(red_mask))
    ratio = float(surh_px) / float(total_px)
    detected = ratio >= float(min_ratio)

    meta = {
        "surh_tespit": bool(detected),
        "surh_oran_yuzde": round(ratio * 100.0, 4),
        "surh_piksel": surh_px,
    }
    if not detected:
        return None, img, meta

    # Sürh katmanı: temiz açık zemin üzerinde kırmızı mürekkep vurgusu
    surh_out = np.full_like(rgb, 250)
    surh_out[red_mask == 1] = rgb[red_mask == 1]

    # Siyah/kahve gövde katmanı: sürh piksellerini arka plan medyan rengiyle bastır
    paper_color = np.median(rgb.reshape(-1, 3), axis=0).astype(np.uint8)
    black_out = rgb.copy()
    black_out[red_mask == 1] = paper_color

    return Image.fromarray(surh_out), Image.fromarray(black_out), meta


def detect_coarse_orientation(img):
    """
    0° vs 90°/270° kaba metin yönelimini kenar kırpma, yumuşatılmış/kırpılmış projeksiyon
    türev enerjisi ve morfolojik yatay/dikey birleşme oranıyla tahmin eder.
    """
    if not HAS_CV2:
        return {"onerilen_aci": 0, "yatay_enerji": 0.0, "dikey_enerji": 0.0, "oran": 1.0, "guven": "dusuk"}
    rgb = np.array(img.convert("RGB"))
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    h, w = gray.shape
    scale = min(1.0, 800.0 / max(1, max(h, w)))
    if scale < 1.0:
        gray = cv2.resize(gray, (max(32, int(w * scale)), max(32, int(h * scale))), interpolation=cv2.INTER_AREA)

    # Dış %10 kenar boşluğunu kırp (kitap çerçevesi ve tarayıcı gölgelerini dışla)
    gh, gw = gray.shape
    if min(gh, gw) >= 100:
        my, mx = int(gh * 0.10), int(gw * 0.10)
        gray = gray[my : gh - my, mx : gw - mx]

    thr = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 25, 12)
    h_proj = np.sum(thr > 64, axis=1).astype(np.float64)
    v_proj = np.sum(thr > 64, axis=0).astype(np.float64)

    # 1D yumuşatma + p95 kırpma: tekil dikey çerçeve sıçramalarının v_energy'yi bozmasını önler
    kern = np.array([0.1, 0.2, 0.4, 0.2, 0.1], dtype=np.float64)
    if h_proj.size >= 7:
        h_proj = np.convolve(h_proj, kern, mode="same")
    if v_proj.size >= 7:
        v_proj = np.convolve(v_proj, kern, mode="same")

    def _clipped_diff_energy(proj: np.ndarray) -> float:
        if proj.size <= 1:
            return 0.0
        d = np.abs(np.diff(proj))
        p95 = float(np.percentile(d, 95))
        if p95 > 0.0:
            d = np.clip(d, 0.0, p95)
        return float(np.mean(d ** 2))

    h_energy = _clipped_diff_energy(h_proj)
    v_energy = _clipped_diff_energy(v_proj)
    # Boyut/en-boy farkından bağımsız normalize et
    h_norm = h_energy / max(1.0, float(thr.shape[1]) ** 2)
    v_norm = v_energy / max(1.0, float(thr.shape[0]) ** 2)

    if max(h_norm, v_norm) < 1e-9:
        return {
            "onerilen_aci": 0,
            "yatay_enerji": 0.0,
            "dikey_enerji": 0.0,
            "oran": 1.0,
            "guven": "dusuk",
        }

    # Morfolojik birleşme testi: yatay satırlı metinler yatay genişletmede çok daha az bileşene birleşir
    k_h = cv2.getStructuringElement(cv2.MORPH_RECT, (15, 1))
    k_v = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 15))
    n_cc_h = max(1, cv2.connectedComponents(cv2.dilate(thr, k_h))[0] - 1)
    n_cc_v = max(1, cv2.connectedComponents(cv2.dilate(thr, k_v))[0] - 1)
    morph_ratio = float(n_cc_v) / float(n_cc_h)  # > 1.0 -> yatay (0°) baskın

    proj_ratio = h_norm / max(1e-12, v_norm)
    # Birleşik skor: projeksiyon oranı + morfolojik yataylık oyu
    combined = (proj_ratio ** 0.5) * (morph_ratio ** 0.5)
    if (proj_ratio < 0.60 and morph_ratio <= 1.02) or combined < 0.62:
        rec_angle = 90
        conf = "yuksek" if combined < 0.50 else "orta"
    else:
        rec_angle = 0
        conf = "yuksek" if combined > 1.4 else "orta"
    return {
        "onerilen_aci": rec_angle,
        "yatay_enerji": round(h_norm * 1e6, 3),
        "dikey_enerji": round(v_norm * 1e6, 3),
        "oran": round(proj_ratio, 3),
        "morfolojik_oran": round(morph_ratio, 3),
        "guven": conf,
    }


def detect_layout_zones(img):
    """
    Belgedeki temel diplomatik yerleşim bölgelerini okuma sırasıyla döndürür:
    bala -> ana_metin -> derkenar -> muhur.
    """
    w, h = img.size
    zones = [
        {"tur": "bala", "reading_order": 1, "bbox": [0, 0, w, int(h * 0.22)], "bbox_yuzde": [0.0, 0.0, 100.0, 22.0], "aciklama": "Üst antet, tuğra, serlevha veya buyruldu alanı"},
        {"tur": "ana_metin", "reading_order": 2, "bbox": [int(w * 0.08), int(h * 0.18), int(w * 0.94), int(h * 0.80)], "bbox_yuzde": [8.0, 18.0, 94.0, 80.0], "aciklama": "Ana gövde metin satırları (sağdan sola okuma)"},
    ]
    if HAS_CV2:
        try:
            rgb = np.array(img.convert("RGB"))
            gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
            thr = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 25, 14)
            right_ink = float(np.mean(thr[:, int(w * 0.82) :] > 0))
            left_ink = float(np.mean(thr[:, : int(w * 0.18)] > 0))
            if has_diagonal_margin_text(img) or right_ink > 0.035 or left_ink > 0.035:
                zones.append({
                    "tur": "derkenar",
                    "reading_order": 3,
                    "bbox": [0, int(h * 0.15), int(w * 0.22) if left_ink >= right_ink else w, int(h * 0.88)],
                    "bbox_yuzde": [0.0, 15.0, 22.0, 88.0] if left_ink >= right_ink else [78.0, 15.0, 100.0, 88.0],
                    "yon": "sol" if left_ink >= right_ink else "sag",
                    "aciklama": "Kenar/çapraz derkenar, hülâsa veya havale kayıtları",
                })
        except Exception:
            pass
    zones.append({
        "tur": "muhur",
        "reading_order": len(zones) + 1,
        "bbox": [0, int(h * 0.72), w, h],
        "bbox_yuzde": [0.0, 72.0, 100.0, 100.0],
        "tespit_edildi": bool(extract_seal_crop(img) is not None),
        "aciklama": "Alt tarih, mühür, pençe ve imza bölgesi",
    })
    return zones


def prepare_document_bundle(
    input_path: str,
    outdir: str,
    page_num: int = 0,
    rotate: float = None,
    clean_bleed_through: bool = False,
    auto_orient: bool = False,
):
    """
    Programatik belge ön-işleme API'si (CLI ve MCP `belge_hazirla` tarafından ortak kullanılır).
    WEBP, JPEG, PNG, TIFF, PDF, büyük görüntüler ve Türkçe karakterli dosya adlarını destekler.
    Orijinal görüntüyü korur, kesitlerin diske yazılıp okunabilir olduğunu doğrular.
    """
    resolved = _resolve_unicode_path(str(input_path))
    raw_img = load_image(resolved, page_num=page_num)
    os.makedirs(outdir, exist_ok=True)

    yon_bilgisi = detect_coarse_orientation(raw_img)
    working_img = raw_img
    if auto_orient and yon_bilgisi.get("onerilen_aci", 0) in (90, 180, 270):
        working_img = working_img.rotate(
            int(yon_bilgisi["onerilen_aci"]),
            expand=True,
            resample=Image.BICUBIC,
            fillcolor=(245, 242, 235),
        )

    deskewed, angle = detect_and_deskew(working_img)
    if clean_bleed_through:
        deskewed = remove_bleed_through(deskewed)
    if rotate is not None:
        deskewed = deskewed.rotate(rotate, expand=True, resample=Image.BICUBIC, fillcolor=(245, 242, 235))

    surh_img, black_only_img, surh_meta = extract_red_ink_surh(deskewed)
    bolgeler = detect_layout_zones(deskewed)
    crops = create_paleographic_crops(deskewed, deskew_angle=angle)
    if surh_img is not None:
        crops.append({
            "id": "07_surh_kirmizi_murekkep",
            "title": "7. Sürh (Kırmızı Mürekkep) İzole Katmanı",
            "desc": "Başlık, tarih, sahh ve kırmızı kayıtları sararmış kağıttan izole eder",
            "image": surh_img,
        })
        crops.append({
            "id": "07b_siyah_murekkep_ayrik",
            "title": "7b. Sürhten Arındırılmış Ana Mürekkep Katmanı",
            "desc": "Kırmızı kayıtların bastırıldığı gövde metin görüntüsü",
            "image": black_only_img,
        })
    manifest = {
        "orijinal_dosya": os.path.abspath(resolved),
        "orijinal_korundu": True,
        "orijinal_boyut": [raw_img.width, raw_img.height],
        "egim_acisi": round(angle, 2),
        "oto_yon_uygulandi": bool(auto_orient),
        "yon_analizi": yon_bilgisi,
        "surh_analizi": surh_meta,
        "arka_kusma_temizlendi": bool(clean_bleed_through),
        "bolgeler": bolgeler,
        "kesit_sayisi": len(crops),
        "kesitler": [],
    }
    for c in crops:
        out_filename = f"{c['id']}.jpg"
        out_filepath = os.path.join(outdir, out_filename)
        c["image"].save(out_filepath, "JPEG", quality=88)
        # Diske yazılan görüntünün gerçekten açılabildiğini doğrula
        with Image.open(out_filepath) as chk:
            chk.verify()
        manifest["kesitler"].append({
            "id": c["id"],
            "dosya": out_filename,
            "tam_yol": os.path.abspath(out_filepath),
            "baslik": c["title"],
            "aciklama": c["desc"],
            "boyut": [c["image"].width, c["image"].height],
            "dogrulandi": True,
        })

    manifest_path = os.path.join(outdir, "manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    manifest["manifest_yolu"] = os.path.abspath(manifest_path)
    return manifest


def segment_document_lines(
    input_path: str,
    outdir: str,
    page_num: int = 0,
    cut_lines: bool = True,
    straighten_curved: bool = True,
    backend: str = "auto",
    detect_columns: bool = True,
    dual_view: bool = False,
    polygon_mask: bool = True,
    lossless_crops: bool = True,
):
    """
    Programatik satır numaralandırma ve tekil satır bölütleme API'si (MCP `satir_bol` için).
    Çok sütunlu RTL tespiti, isteğe bağlı Kraken arka ucu, poligon kuyruk maskeleme,
    kayıpsız PNG satır kesiti, QC bayrakları ve çift görünümlü (CLAHE + Sauvola) satır kesiti üretimini destekler.
    """
    resolved = _resolve_unicode_path(str(input_path))
    img = load_image(resolved, page_num=page_num)
    os.makedirs(outdir, exist_ok=True)

    from satir_bol import (
        _apply_polygon_mask,
        assess_line_crop_quality,
        create_numbered_lines_image,
        detect_curved_text_lines,
        detect_page_stamp_regions,
        extract_curved_line_crop,
        extract_raw_line_crop,
        summarize_line_qc,
    )

    stamp_regions = detect_page_stamp_regions(img)
    curved_meta = detect_curved_text_lines(img, backend=backend, detect_columns=detect_columns)
    lines = [(m["y_top"], m["y_merkez"], m["y_bot"]) for m in curved_meta]
    annotated, _ = create_numbered_lines_image(img, lines, curved_meta=curved_meta)

    guide_path = os.path.join(outdir, "00_numarali_satir_kilavuzu.jpg")
    annotated.save(guide_path, "JPEG", quality=92)
    with Image.open(guide_path) as chk:
        chk.verify()

    genel_egim = curved_meta[0].get("genel_egim_derece", 0.0) if curved_meta else 0.0
    used_backend = curved_meta[0].get("backend", backend) if curved_meta else backend
    sutun_sayisi = len({int(m.get("sutun_no", 1)) for m in curved_meta}) if curved_meta else 1
    ext = "png" if lossless_crops else "jpg"
    satir_dosyalari = []
    if cut_lines:
        for idx, cmeta in enumerate(curved_meta, start=1):
            raw_crop, orig_bbox = extract_raw_line_crop(img, cmeta, pad=8)
            raw_fname = f"satir_{idx:02d}_ham.png"
            raw_fpath = os.path.join(outdir, raw_fname)
            raw_crop.save(raw_fpath, "PNG")
            with Image.open(raw_fpath) as chk:
                chk.verify()

            transforms = []
            if polygon_mask:
                transforms.append("poligon_maske")
            if straighten_curved:
                line_crop = extract_curved_line_crop(img, cmeta, pad=8, polygon_mask=polygon_mask)
                transforms.extend(["egri_duzlestirme", "kontrast_1.45"])
            else:
                work_img = _apply_polygon_mask(img, cmeta, pad=8) if polygon_mask else img
                w, h = work_img.size
                pad_top = max(0, cmeta["y_top"] - 8)
                pad_bot = min(h, cmeta["y_bot"] + 8)
                line_crop = ImageEnhance.Contrast(work_img.crop((0, pad_top, w, pad_bot))).enhance(1.5)
                transforms.append("kontrast_1.50")

            fname = f"satir_{idx:02d}.{ext}"
            fpath = os.path.join(outdir, fname)
            if lossless_crops:
                line_crop.save(fpath, "PNG")
            else:
                line_crop.save(fpath, "JPEG", quality=93)
            with Image.open(fpath) as chk:
                chk.verify()
            row = dict(cmeta)
            row["satir_no"] = idx
            row["orijinal_sayfa_bbox_px"] = orig_bbox
            row["ham_dosya"] = raw_fname
            row["ham_tam_yol"] = os.path.abspath(raw_fpath)
            row["uygulanan_donusumler"] = transforms
            row.update(
                assess_line_crop_quality(
                    line_crop, row, img.size, all_lines=curved_meta, stamp_regions=stamp_regions
                )
            )
            row["dosya"] = fname
            row["tam_yol"] = os.path.abspath(fpath)
            row["boyut"] = [line_crop.width, line_crop.height]
            row["poligon_maske"] = bool(polygon_mask)
            row["dogrulandi"] = True
            if dual_view:
                sauv_crop = apply_sauvola(line_crop)
                sfname = f"satir_{idx:02d}_sauvola.{ext}"
                sfpath = os.path.join(outdir, sfname)
                if lossless_crops:
                    sauv_crop.save(sfpath, "PNG")
                else:
                    sauv_crop.save(sfpath, "JPEG", quality=93)
                with Image.open(sfpath) as chk:
                    chk.verify()
                row["sauvola_dosya"] = sfname
                row["sauvola_tam_yol"] = os.path.abspath(sfpath)
            satir_dosyalari.append(row)

    out_rows = satir_dosyalari if cut_lines else curved_meta
    qc_ozeti = summarize_line_qc(out_rows)
    result = {
        "girdi": os.path.abspath(resolved),
        "orijinal_boyut": [img.width, img.height],
        "genel_egim_derece": genel_egim,
        "backend": used_backend,
        "sutun_sayisi": sutun_sayisi,
        "cift_gorunum": bool(dual_view),
        "poligon_maske": bool(polygon_mask),
        "kesit_formati": ext,
        "sayfa_damga_bolgeleri": stamp_regions,
        "qc_ozeti": qc_ozeti,
        "satir_sayisi": len(lines),
        "kilavuz_gorsel": os.path.abspath(guide_path),
        "satirlar": out_rows,
    }
    manifest_path = os.path.join(outdir, "satirlar_manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    result["manifest_yolu"] = os.path.abspath(manifest_path)
    return result


def zoom_region_triptych(
    input_path: str,
    outdir: str,
    x1_pct: float = 0.0,
    y1_pct: float = 0.0,
    x2_pct: float = 100.0,
    y2_pct: float = 100.0,
    page_num: int = 0,
    scale: float = 3.0,
):
    """
    Seçilen bölgeyi (yüzde koordinatlı) 1.5x–4.0x büyütür ve yan yana/alt alta
    (1) Orijinal, (2) CLAHE, (3) Sauvola 3'lü panel (triptych) görseli olarak üretir.
    """
    from PIL import ImageDraw, ImageFont

    resolved = _resolve_unicode_path(str(input_path))
    img = load_image(resolved, page_num=page_num)
    os.makedirs(outdir, exist_ok=True)

    x1p = max(0.0, min(99.0, float(x1_pct)))
    y1p = max(0.0, min(99.0, float(y1_pct)))
    x2p = max(x1p + 1.0, min(100.0, float(x2_pct)))
    y2p = max(y1p + 1.0, min(100.0, float(y2_pct)))
    eff_scale = max(1.5, min(4.0, float(scale)))

    w, h = img.size
    bx1 = int(round(w * x1p / 100.0))
    by1 = int(round(h * y1p / 100.0))
    bx2 = max(bx1 + 8, min(w, int(round(w * x2p / 100.0))))
    by2 = max(by1 + 8, min(h, int(round(h * y2p / 100.0))))

    crop = img.crop((bx1, by1, bx2, by2))
    target_w = max(16, int(round(crop.width * eff_scale)))
    target_h = max(16, int(round(crop.height * eff_scale)))
    if max(target_w, target_h) > 2800:
        ratio = 2800.0 / float(max(target_w, target_h))
        target_w = max(16, int(round(target_w * ratio)))
        target_h = max(16, int(round(target_h * ratio)))

    p_orig = crop.resize((target_w, target_h), Image.LANCZOS).convert("RGB")
    p_clahe = apply_clahe(p_orig).convert("RGB")
    p_sauv = apply_sauvola(p_orig).convert("RGB")

    panels = [("Orijinal", p_orig), ("CLAHE", p_clahe), ("Sauvola", p_sauv)]
    header_h = 26
    gap = 8
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 15)
    except Exception:
        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 15)
        except Exception:
            font = ImageFont.load_default()

    vertical = target_w >= target_h * 1.3
    if vertical:
        cw = target_w
        ch = 3 * (header_h + target_h) + 2 * gap
    else:
        cw = 3 * target_w + 2 * gap
        ch = header_h + target_h

    canvas = Image.new("RGB", (cw, ch), (240, 236, 226))
    draw = ImageDraw.Draw(canvas)
    for idx, (label, panel) in enumerate(panels):
        px, py = (0, idx * (header_h + target_h + gap)) if vertical else (idx * (target_w + gap), 0)
        draw.rectangle([(px, py), (px + target_w, py + header_h)], fill=(45, 55, 72))
        draw.text((px + 8, py + 5), label, fill=(255, 248, 230), font=font)
        canvas.paste(panel, (px, py + header_h))

    fname = "zoom_triptych.jpg"
    fpath = os.path.join(outdir, fname)
    canvas.save(fpath, "JPEG", quality=94)
    with Image.open(fpath) as chk:
        chk.verify()

    return {
        "dosya": fname,
        "tam_yol": os.path.abspath(fpath),
        "boyut": [canvas.width, canvas.height],
        "orijinal_boyut": [w, h],
        "bolge_yuzde": [round(x1p, 2), round(y1p, 2), round(x2p, 2), round(y2p, 2)],
        "olcek": round(eff_scale, 2),
        "duzen": "dikey" if vertical else "yatay",
        "dogrulandi": True,
    }


def detect_and_deskew(img):
    """OpenCV ile metin satırlarının eğim açısını tespit eder ve düzeltir."""
    if not HAS_CV2:
        return img, 0.0

    cv_img = np.array(img)
    gray = cv2.cvtColor(cv_img, cv2.COLOR_RGB2GRAY)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    thresh = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]

    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (30, 3))
    dilate = cv2.dilate(thresh, kernel, iterations=2)

    contours, _ = cv2.findContours(dilate, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    angles = []
    for c in contours:
        area = cv2.contourArea(c)
        if area > 1000:
            (_, _), (rw, rh), angle = cv2.minAreaRect(c)
            # OpenCV 3 ([-90, 0)) ve OpenCV 4.5+ ((0, 90]) uyumlu uzun eksen eğimi
            if rw < rh:
                angle = angle - 90.0 if angle > 0 else angle + 90.0
            if abs(angle) < 25:
                angles.append(angle)

    if angles:
        median_angle = float(np.median(angles))
        if abs(median_angle) > 0.4:
            rotated = img.rotate(median_angle, expand=True, resample=Image.BICUBIC, fillcolor=(245, 242, 235))
            return rotated, median_angle

    return img, 0.0


def apply_clahe(img):
    """Arşiv mürekkebini ve soluk yazıları netleştiren CLAHE (Adaptif Kontrast) uygular."""
    if HAS_CV2:
        cv_img = np.array(img)
        lab = cv2.cvtColor(cv_img, cv2.COLOR_RGB2LAB)
        l, a, b = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=2.8, tileGridSize=(8, 8))
        cl = clahe.apply(l)
        limg = cv2.merge((cl, a, b))
        enhanced_bgr = cv2.cvtColor(limg, cv2.COLOR_LAB2RGB)
        return Image.fromarray(enhanced_bgr)
    else:
        enhanced = ImageEnhance.Contrast(img).enhance(1.6)
        return ImageEnhance.Sharpness(enhanced).enhance(1.4)


def apply_sauvola(img, window_size=29, k=0.18, r=128.0):
    """
    Akademik HTR (eScriptorium / Kraken) standardı Sauvola Adaptif İkilileştirme (Binarization).
    Sararmış, lekeli, mürekkebi arkaya geçmiş (bleed-through) kağıtların arka planını temizlerken
    ince Osmanlıca noktaları (diyakritik) ve harf kuyruklarını korur.
    Formül: T(x,y) = m(x,y) * [1 + k * (s(x,y) / R - 1)]
    """
    if not HAS_CV2:
        gray = ImageOps.grayscale(img)
        return ImageEnhance.Contrast(gray).enhance(2.2).convert("RGB")

    cv_img = np.array(img.convert("RGB"))
    gray = cv2.cvtColor(cv_img, cv2.COLOR_RGB2GRAY).astype(np.float64)

    # Hafif gürültü sönümleme (noktaları kaybetmeden kağıt dokusunu yumuşatır)
    gray_smooth = cv2.GaussianBlur(gray, (3, 3), 0)

    win = max(15, int(window_size) | 1)
    mean = cv2.boxFilter(gray_smooth, cv2.CV_64F, (win, win), normalize=True)
    sqmean = cv2.boxFilter(gray_smooth * gray_smooth, cv2.CV_64F, (win, win), normalize=True)
    variance = np.maximum(sqmean - mean * mean, 0.0)
    std = np.sqrt(variance)

    thresh = mean * (1.0 + k * ((std / r) - 1.0))
    # Mürekkep yoğunluğunu koruyan yumuşak geçişli temiz kağıt (parşömen tonlu)
    ink_mask = (gray_smooth < thresh).astype(np.uint8)

    # Çok küçük 1-piksellik tuz-biber gürültüsünü temizle ama noktaları (>=3 px) koru
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(ink_mask, connectivity=8)
    for lbl in range(1, num_labels):
        if stats[lbl, cv2.CC_STAT_AREA] <= 2:
            ink_mask[labels == lbl] = 0

    # Göz yormayan yüksek kontrastlı arşiv parşömeni (Arka plan: #FAF6EE, Mürekkep: koyu ton)
    out = np.zeros((gray.shape[0], gray.shape[1], 3), dtype=np.uint8)
    out[:, :] = (250, 246, 238)
    # Mürekkep piksellerinde orijinal koyuluk derecesini koruyarak doğal hat görünümü ver
    ink_darkness = np.clip((gray[ink_mask == 1] / np.maximum(thresh[ink_mask == 1], 1.0)) * 55.0, 12, 65).astype(np.uint8)
    out[ink_mask == 1, 0] = ink_darkness
    out[ink_mask == 1, 1] = np.clip(ink_darkness - 4, 8, 60)
    out[ink_mask == 1, 2] = np.clip(ink_darkness - 8, 5, 55)

    return Image.fromarray(out)


def has_diagonal_margin_text(img) -> bool:
    """
    OpenCV ile belge kenarlarında 30°-75° eğimli belirgin mürekkep bileşeni (çapraz derkenar/hülâsa)
    bulunup bulunmadığını güvenli biçimde kontrol eder. Hata durumunda True döner (kesit atılmaz).
    """
    if not HAS_CV2:
        return True
    try:
        cv_img = np.array(img.convert("RGB"))
        gray = cv2.cvtColor(cv_img, cv2.COLOR_RGB2GRAY)
        h, w = gray.shape
        # Yüksek boyutlu görselleri hız için küçült
        scale = 1.0
        if max(h, w) > 1000:
            scale = 1000.0 / float(max(h, w))
            gray = cv2.resize(gray, (int(w * scale), int(h * scale)))
            h, w = gray.shape

        thresh = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 25, 14
        )
        # Kenar bölgelerine odaklan (üst %35, sol %28, sağ %28, alt %28)
        mask = np.zeros_like(thresh)
        mask[: int(h * 0.35), :] = 255
        mask[int(h * 0.72) :, :] = 255
        mask[:, : int(w * 0.28)] = 255
        mask[:, int(w * 0.72) :] = 255
        edge_bin = cv2.bitwise_and(thresh, mask)

        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        dil = cv2.dilate(edge_bin, kernel, iterations=2)
        contours, _ = cv2.findContours(dil, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        diag_hits = 0
        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area < 350 or area > (h * w * 0.18):
                continue
            rect = cv2.minAreaRect(cnt)
            rw, rh = rect[1]
            if min(rw, rh) < 6:
                continue
            aspect = max(rw, rh) / max(1.0, min(rw, rh))
            if aspect < 2.2:
                continue
            angle = rect[-1]
            if rw < rh:
                angle += 90.0
            abs_a = abs(angle) % 90.0
            if 28.0 <= abs_a <= 72.0:
                diag_hits += 1
        return diag_hits >= 2
    except Exception:
        return True


def extract_seal_crop(img):
    """
    Belgenin alt/alt-kenar bölgesindeki mühür, pençe veya imza yoğunluğunu tespit edip
    3x–4x büyütülmüş yüksek kontrastlı mikro-kesit döndürür. Bulamazsa None döner.
    """
    if not HAS_CV2:
        return None
    try:
        rgb = img.convert("RGB")
        w, h = rgb.size
        y_start = int(h * 0.62)
        roi_pil = rgb.crop((0, y_start, w, h))
        cv_roi = np.array(roi_pil)
        gray = cv2.cvtColor(cv_roi, cv2.COLOR_RGB2GRAY)
        thresh = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 25, 16
        )
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
        closed = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)
        contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        best = None
        best_score = 0.0
        rh, rw = gray.shape
        for cnt in contours:
            x, y, cw, ch = cv2.boundingRect(cnt)
            area = cw * ch
            if area < (rw * rh * 0.004) or area > (rw * rh * 0.18):
                continue
            aspect = max(cw, ch) / max(1.0, min(cw, ch))
            if aspect > 2.8:
                continue
            fill_ratio = float(cv2.countNonZero(thresh[y : y + ch, x : x + cw])) / max(1.0, float(area))
            if fill_ratio < 0.08:
                continue
            score = area * fill_ratio
            if score > best_score:
                best_score = score
                best = (x, y, cw, ch)

        if not best:
            return None
        x, y, cw, ch = best
        pad = max(16, int(max(cw, ch) * 0.25))
        crop_box = (
            max(0, x - pad),
            max(0, y - pad),
            min(rw, x + cw + pad),
            min(rh, y + ch + pad),
        )
        seal_pil = roi_pil.crop(crop_box)
        scale = min(4.0, 900.0 / max(1, max(seal_pil.width, seal_pil.height)))
        if scale > 1.05:
            seal_pil = seal_pil.resize(
                (int(seal_pil.width * scale), int(seal_pil.height * scale)), Image.LANCZOS
            )
        seal_pil = apply_clahe(seal_pil)
        seal_pil = ImageEnhance.Sharpness(seal_pil).enhance(1.45)
        return seal_pil
    except Exception:
        return None


def create_paleographic_crops(img, deskew_angle=0.0, force_diagonal=False):
    """
    Belgeyi paleografik analiz için parçalara ayırır:
    1. Tam görünüm
    1b. Otomatik Eğri/Düz Satır Numaralandırma Kılavuzu (S.1, S.2...)
    1c. Sauvola Adaptif İkilileştirme (Leke ve Arka Plan Temizlenmiş Kopya)
    2. Üst Antet / Serlevha - 2x Yüksek Kontrast
    3. Ana Metin ve Alt Derkenar - 1.5x
    4. 3 Şerit (%20 bindirmeli: Üst, Orta, Alt)
    5. Çapraz Derkenar (+55°)
    6. Ters Çapraz Derkenar (-55°)
    """
    w, h = img.size
    crops = []

    orig_copy = img.copy()
    if max(w, h) > 2600:
        orig_copy.thumbnail((2600, 2600), Image.LANCZOS)
    crops.append({
        "id": "01_tam_belge",
        "title": "1. Tam Belge Görünümü (Genel Düzen)",
        "desc": f"{orig_copy.width}x{orig_copy.height} px orijinal sayfa mizanpajı",
        "image": orig_copy
    })

    # 1b. Numaralı Satır Kılavuzu (Eğri/Düz Satır Takibi)
    try:
        from satir_bol import create_numbered_lines_image
        numbered_img, detected_lines = create_numbered_lines_image(orig_copy)
        crops.append({
            "id": "01b_numarali_satir_kilavuzu",
            "title": f"1b. Otomatik Satır Numaralandırma Kılavuzu ({len(detected_lines)} Satır)",
            "desc": "Sağ ve sol kenarda S.1, S.2... rozetleri ve eğri satır (sefine) takibiyle hizalı görünüm",
            "image": numbered_img
        })
    except Exception:
        pass

    # 1c. Sauvola Adaptif İkilileştirme (Leke & Bleed-Through Temizlenmiş Kopya)
    try:
        sauvola_img = apply_sauvola(orig_copy)
        crops.append({
            "id": "01c_sauvola_temiz_kagit",
            "title": "1c. Sauvola Kağıt Temizleme (Leke & Arka Plan Arındırılmış)",
            "desc": "Sararmış/lekeli kağıt dokusunu temizleyip harf gövdelerini ve noktaları öne çıkaran görünüm",
            "image": sauvola_img
        })
    except Exception:
        pass

    # 2. Üst Antet / Serlevha (0 - %38)
    top_box = (0, 0, w, int(h * 0.38))
    top_crop = img.crop(top_box)
    top_up = top_crop.resize((top_crop.width * 2, top_crop.height * 2), Image.LANCZOS)
    top_up = apply_clahe(top_up)
    top_up = ImageEnhance.Sharpness(top_up).enhance(1.4)
    crops.append({
        "id": "02_ust_antet_serlevha",
        "title": "2. Üst Antet, Kalem Kayıtları ve Hülâsa (2x Keskinleştirilmiş)",
        "desc": "Sadaret/Evrak Odası anteti, numara, tarih ve hülâsa kutusu için büyütülmüş görünüm",
        "image": top_up
    })

    # 3. Ana Metin ve Alt Bölge (%25 - %100)
    body_box = (0, int(h * 0.25), w, h)
    body_crop = img.crop(body_box)
    body_up = body_crop.resize((int(body_crop.width * 1.5), int(body_crop.height * 1.5)), Image.LANCZOS)
    body_up = apply_clahe(body_up)
    crops.append({
        "id": "03_ana_metin_ve_derkenar",
        "title": "3. Ana Metin ve Alt Derkenar Kayıtları",
        "desc": "Rika/Divânî gövde satırları, imza, mühür ve alt havale notları",
        "image": body_up
    })

    # 4. 3x Dikey Şerit (%20 Bindirmeli)
    s1 = img.crop((0, 0, w, int(h * 0.42)))
    crops.append({
        "id": "04_serit_1_ust",
        "title": "4. Şerit 1 (Üst Dilim, %20 Bindirmeli)",
        "desc": "Satırların bölünmemesi için üstten %42'lik kesit",
        "image": apply_clahe(s1)
    })

    s2 = img.crop((0, int(h * 0.32), w, int(h * 0.72)))
    crops.append({
        "id": "05_serit_2_orta",
        "title": "5. Şerit 2 (Orta Dilim, %20 Bindirmeli)",
        "desc": "Merkezi metin satırları",
        "image": apply_clahe(s2)
    })

    s3 = img.crop((0, int(h * 0.62), w, h))
    crops.append({
        "id": "06_serit_3_alt",
        "title": "6. Şerit 3 (Alt Dilim: Tarih, Mühür, İmza)",
        "desc": "Tarih-i tahrir, kâtip imzaları ve pençeler",
        "image": apply_clahe(s3)
    })

    # 4b. Mühür / Pençe / İmza Mikro-Kesiti (3x-4x)
    seal_crop = extract_seal_crop(img)
    if seal_crop is not None:
        crops.append({
            "id": "06b_muhur_imza_kesiti",
            "title": "6b. Mühür / Pençe / İmza Mikro-Kesiti (3x-4x)",
            "desc": "Alt bölgedeki mühür, imza veya pençe için büyütülmüş ve CLAHE ile keskinleştirilmiş kesit",
            "image": seal_crop
        })

    # 5. Çapraz Derkenar Döndürmeleri (yalnızca tespit edilirse veya force_diagonal=True)
    if force_diagonal or has_diagonal_margin_text(img):
        rot_p55 = img.rotate(55, expand=True, resample=Image.BICUBIC, fillcolor=(245, 242, 235))
        rot_p55 = ImageEnhance.Contrast(rot_p55).enhance(1.45)
        crops.append({
            "id": "07_capraz_derkenar_arti55",
            "title": "7. Çapraz Hülâsa / Derkenar Okuma (+55° Döndürülmüş)",
            "desc": "Sağ-alttan sol-üste eğimli satırları yataylaştırır",
            "image": rot_p55
        })

        rot_m55 = img.rotate(-55, expand=True, resample=Image.BICUBIC, fillcolor=(245, 242, 235))
        rot_m55 = ImageEnhance.Contrast(rot_m55).enhance(1.45)
        crops.append({
            "id": "08_ters_capraz_eksi55",
            "title": "8. Ters Çapraz Notlar (-55° Döndürülmüş)",
            "desc": "Sol-alttan sağ-üste eğimli derkenar ve kenar havaleleri",
            "image": rot_m55
        })

    return crops


def main():
    parser = argparse.ArgumentParser(description="Osmanlı Belgesi Ön-İşleme, Sauvola Temizleme ve Paleografik Kesit Aracı")
    parser.add_argument("girdi", help="Girdi belge görseli (JPG, PNG, TIFF veya PDF)")
    parser.add_argument("--outdir", "-o", default="./ciktilar/parcalar", help="Kesitlerin kaydedileceği klasör")
    parser.add_argument("--sayfa", type=int, default=0, help="PDF ise sayfa numarası (0-indeksli)")
    parser.add_argument("--clahe", action="store_true", help="Ekstra CLAHE kontrast uygula")
    parser.add_argument("--sauvola", action="store_true", help="Ana görüntüye Sauvola kağıt temizleme uygula")
    parser.add_argument("--arka-kusma-temizle", action="store_true", help="Çift taraflı arka yüz mürekkep kusmasını bastır")
    parser.add_argument("--oto-yon", action="store_true", help="0/90 kaba metin yönelimini otomatik düzelt")
    parser.add_argument("--rotate", type=float, default=None, help="Özel döndürme açısı (örn: 55, -45)")

    args = parser.parse_args()

    if not os.path.exists(args.girdi):
        print(f"Hata: Girdi dosyası bulunamadı: {args.girdi}", file=sys.stderr)
        sys.exit(1)

    os.makedirs(args.outdir, exist_ok=True)

    print("=" * 68)
    print(f"🖼️  OSMANLI BELGESİ ÖN-İŞLEME, SAUVOLA VE KESİT HAZIRLAMA (v2)")
    print(f"Girdi Dosyası : {args.girdi}")
    print(f"Çıktı Klasörü : {os.path.abspath(args.outdir)}")
    print("=" * 68)

    raw_img = load_image(args.girdi, page_num=args.sayfa)
    print(f"1. Belge yüklendi: {raw_img.width}x{raw_img.height} px")

    if args.oto_yon:
        yon = detect_coarse_orientation(raw_img)
        if yon["onerilen_aci"] in (90, 180, 270):
            raw_img = raw_img.rotate(yon["onerilen_aci"], expand=True, resample=Image.BICUBIC, fillcolor=(245, 242, 235))
            print(f"   -> Otomatik yön düzeltmesi uygulandı: {yon['onerilen_aci']}°")

    deskewed, angle = detect_and_deskew(raw_img)
    if abs(angle) > 0.4:
        print(f"2. Eğim açısı tespit edildi ve düzeltildi: {angle:.2f}°")
    else:
        print("2. Eğim açısı kontrol edildi (belge düzgün).")

    if args.arka_kusma_temizle:
        deskewed = remove_bleed_through(deskewed)
        print("   -> Arka yüz mürekkep kusması (bleed-through) temizlendi.")

    if args.rotate is not None:
        deskewed = deskewed.rotate(args.rotate, expand=True, resample=Image.BICUBIC, fillcolor=(245, 242, 235))
        print(f"   -> Kullanıcı isteğiyle {args.rotate}° döndürüldü.")

    crops = create_paleographic_crops(deskewed, deskew_angle=angle)
    manifest = {
        "orijinal_dosya": os.path.abspath(args.girdi),
        "orijinal_boyut": [raw_img.width, raw_img.height],
        "egim_acisi": round(angle, 2),
        "kesitler": []
    }

    print(f"\n3. {len(crops)} paleografik kesit üretiliyor ve kaydediliyor:")
    for c in crops:
        out_filename = f"{c['id']}.jpg"
        out_filepath = os.path.join(args.outdir, out_filename)
        c["image"].save(out_filepath, "JPEG", quality=88)
        print(f"   [+] {c['title']} -> {out_filename} ({c['image'].width}x{c['image'].height} px)")
        manifest["kesitler"].append({
            "id": c["id"],
            "dosya": out_filename,
            "tam_yol": os.path.abspath(out_filepath),
            "baslik": c["title"],
            "aciklama": c["desc"],
            "boyut": [c["image"].width, c["image"].height]
        })

    manifest_path = os.path.join(args.outdir, "manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    print(f"\n✅ Tüm kesitler hazırlandı. Kesit bilgi dosyası: {manifest_path}")
    print("=" * 68)


if __name__ == "__main__":
    main()
