#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PAGE-XML, ALTO-XML v4 ve IIIF Presentation API (v2/v3) Birlikte Çalışabilirlik Aracı
(pagexml_iiif.py)

Transkribus, eScriptorium, Kraken ve uluslararası kütüphane IIIF arşivleriyle
(Staatsbibliothek, ÖNB, Gallica, Leiden, Princeton vb.) standart alışveriş sağlar.
Sıfır dış bağımlılık (yalnızca Python standart kütüphanesi).
"""

from __future__ import annotations

import argparse
import ipaddress
import json
import re
import socket
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

PAGE_NS = "http://schema.primaresearch.org/PAGE/gts/pagecontent/2019-07-15"
PAGE_NS_COMPAT = (
    PAGE_NS,
    "http://schema.primaresearch.org/PAGE/gts/pagecontent/2013-07-15",
)
ALTO_NS = "http://www.loc.gov/standards/alto/ns-v4#"


def _clamp_pt(x: float, y: float, w: int, h: int) -> Tuple[int, int]:
    cx = max(0, min(max(0, w - 1), int(round(x))))
    cy = max(0, min(max(0, h - 1), int(round(y))))
    return cx, cy


def _points_to_str(pts: Sequence[Sequence[float]], w: int, h: int) -> str:
    clamped = [_clamp_pt(p[0], p[1], w, h) for p in pts if len(p) >= 2]
    return " ".join(f"{x},{y}" for x, y in clamped)


def _str_to_points(pts_str: str) -> List[List[int]]:
    out: List[List[int]] = []
    for tok in (pts_str or "").strip().split():
        if "," not in tok:
            continue
        xs, ys = tok.split(",", 1)
        try:
            out.append([int(round(float(xs))), int(round(float(ys)))])
        except ValueError:
            continue
    return out


def _line_geometry(line: Dict[str, Any], w: int, h: int) -> Tuple[List[List[int]], Optional[List[List[int]]]]:
    """Satır metadata'sından (coords_polygon, baseline_points_or_None) üretir; gerçek baseline yoksa uydurmaz."""
    y_top = float(line.get("y_top", 0))
    y_bot = float(line.get("y_bot", max(y_top + 10, min(h - 1, y_top + 40))))
    x0 = float(line.get("x_left", line.get("x0", 0)))
    x1 = float(line.get("x_right", line.get("x1", w - 1)))

    raw_boundary = line.get("boundary") or line.get("coords")
    if isinstance(raw_boundary, list) and len(raw_boundary) >= 3:
        coords = [list(_clamp_pt(p[0], p[1], w, h)) for p in raw_boundary if len(p) >= 2]
    else:
        coords = [
            list(_clamp_pt(x0, y_top, w, h)),
            list(_clamp_pt(x1, y_top, w, h)),
            list(_clamp_pt(x1, y_bot, w, h)),
            list(_clamp_pt(x0, y_bot, w, h)),
        ]

    raw_base = line.get("baseline") or line.get("curve_points")
    if isinstance(raw_base, list) and len(raw_base) >= 2:
        pts = [list(_clamp_pt(p[0], p[1], w, h)) for p in raw_base if len(p) >= 2]
        baseline: Optional[List[List[int]]] = pts if len(pts) >= 2 else None
    else:
        baseline = None
    return coords, baseline


def export_pagexml(
    image_size: Tuple[int, int],
    lines: Sequence[Dict[str, Any]],
    image_filename: str,
    out_path: Union[str, Path],
    transcriptions: Optional[Dict[Union[int, str], str]] = None,
) -> Path:
    """Satır ve transkripsiyonları PAGE-XML (2019-07-15) standardında diske yazar."""
    w, h = max(1, int(image_size[0])), max(1, int(image_size[1]))
    trans = transcriptions or {}

    ET.register_namespace("", PAGE_NS)
    root = ET.Element(f"{{{PAGE_NS}}}PcGts")
    meta = ET.SubElement(root, f"{{{PAGE_NS}}}Metadata")
    creator = ET.SubElement(meta, f"{{{PAGE_NS}}}Creator")
    creator.text = "osmanlica-uzmani"
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    created = ET.SubElement(meta, f"{{{PAGE_NS}}}Created")
    created.text = now_iso
    last_chg = ET.SubElement(meta, f"{{{PAGE_NS}}}LastChange")
    last_chg.text = now_iso

    page = ET.SubElement(
        root,
        f"{{{PAGE_NS}}}Page",
        {
            "imageFilename": str(image_filename),
            "imageWidth": str(w),
            "imageHeight": str(h),
        },
    )
    region = ET.SubElement(page, f"{{{PAGE_NS}}}TextRegion", {"id": "r1"})
    reg_coords = ET.SubElement(region, f"{{{PAGE_NS}}}Coords")
    reg_coords.set("points", _points_to_str([(0, 0), (w - 1, 0), (w - 1, h - 1), (0, h - 1)], w, h))

    for idx, line in enumerate(lines or [], start=1):
        line_id = str(line.get("id") or f"l{line.get('satir_no', idx)}")
        coords, baseline = _line_geometry(line, w, h)
        tl = ET.SubElement(region, f"{{{PAGE_NS}}}TextLine", {"id": line_id})
        ET.SubElement(tl, f"{{{PAGE_NS}}}Coords", {"points": _points_to_str(coords, w, h)})
        if baseline:
            ET.SubElement(tl, f"{{{PAGE_NS}}}Baseline", {"points": _points_to_str(baseline, w, h)})

        text_val = (
            trans.get(line_id)
            or trans.get(idx)
            or trans.get(str(idx))
            or trans.get(line.get("satir_no", idx))
            or line.get("text")
            or ""
        )
        if text_val:
            te = ET.SubElement(tl, f"{{{PAGE_NS}}}TextEquiv")
            uni = ET.SubElement(te, f"{{{PAGE_NS}}}Unicode")
            uni.text = str(text_val)

    dest = Path(out_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tree = ET.ElementTree(root)
    ET.indent(tree, space="  ")
    tree.write(str(dest), encoding="utf-8", xml_declaration=True)
    return dest


def import_pagexml(xml_path: Union[str, Path]) -> Dict[str, Any]:
    """PAGE-XML (2013 veya 2019 şeması) dosyasını güvenli biçimde okuyup normalize eder."""
    src = Path(xml_path)
    raw_bytes = src.read_bytes()
    # XXE / entity expansion koruması (tüm belge üzerinde)
    if re.search(rb"<!\s*(?:doctype|entity)\b", raw_bytes, flags=re.IGNORECASE):
        raise ValueError("Güvensiz XML bildirimi (DOCTYPE/ENTITY) reddedildi.")

    root = ET.fromstring(raw_bytes)
    ns = ""
    if root.tag.startswith("{"):
        ns = root.tag.split("}", 1)[0][1:]
    prefix = f"{{{ns}}}" if ns else ""

    page = root.find(f"{prefix}Page")
    if page is None:
        raise ValueError("PAGE-XML içinde <Page> elemanı bulunamadı.")

    img_w = int(page.attrib.get("imageWidth", 0) or 0)
    img_h = int(page.attrib.get("imageHeight", 0) or 0)
    img_fn = page.attrib.get("imageFilename", "")

    lines: List[Dict[str, Any]] = []
    for tl in page.iter(f"{prefix}TextLine"):
        lid = tl.attrib.get("id", f"l{len(lines) + 1}")
        coords_el = tl.find(f"{prefix}Coords")
        base_el = tl.find(f"{prefix}Baseline")
        te_el = tl.find(f"{prefix}TextEquiv")
        uni_el = te_el.find(f"{prefix}Unicode") if te_el is not None else None

        coords = _str_to_points(coords_el.attrib.get("points", "")) if coords_el is not None else []
        baseline = _str_to_points(base_el.attrib.get("points", "")) if base_el is not None else []
        text = (uni_el.text or "") if uni_el is not None else ""

        if coords:
            xs = [p[0] for p in coords]
            ys = [p[1] for p in coords]
            bbox = [min(xs), min(ys), max(xs), max(ys)]
        elif baseline:
            xs = [p[0] for p in baseline]
            ys = [p[1] for p in baseline]
            bbox = [min(xs), min(ys), max(xs), max(ys)]
        else:
            bbox = [0, 0, 0, 0]

        lines.append({
            "id": lid,
            "coords": coords,
            "baseline": baseline,
            "has_baseline": len(baseline) >= 2,
            "text": text,
            "bbox": bbox,
        })

    return {
        "schema_namespace": ns or "none",
        "image_filename": img_fn,
        "image_width": img_w,
        "image_height": img_h,
        "line_count": len(lines),
        "lines": lines,
    }


def export_altoxml(
    image_size: Tuple[int, int],
    lines: Sequence[Dict[str, Any]],
    image_filename: str,
    out_path: Union[str, Path],
    transcriptions: Optional[Dict[Union[int, str], str]] = None,
) -> Path:
    """Satır ve transkripsiyonları ALTO-XML v4 standardında diske yazar."""
    w, h = max(1, int(image_size[0])), max(1, int(image_size[1]))
    trans = transcriptions or {}

    ET.register_namespace("", ALTO_NS)
    root = ET.Element(f"{{{ALTO_NS}}}alto")
    desc = ET.SubElement(root, f"{{{ALTO_NS}}}Description")
    mu = ET.SubElement(desc, f"{{{ALTO_NS}}}MeasurementUnit")
    mu.text = "pixel"
    src_info = ET.SubElement(desc, f"{{{ALTO_NS}}}sourceImageInformation")
    fn_el = ET.SubElement(src_info, f"{{{ALTO_NS}}}fileName")
    fn_el.text = str(image_filename)

    layout = ET.SubElement(root, f"{{{ALTO_NS}}}Layout")
    page = ET.SubElement(
        layout,
        f"{{{ALTO_NS}}}Page",
        {"ID": "p1", "PHYSICAL_IMG_NR": "1", "WIDTH": str(w), "HEIGHT": str(h)},
    )
    ps = ET.SubElement(
        page,
        f"{{{ALTO_NS}}}PrintSpace",
        {"HPOS": "0", "VPOS": "0", "WIDTH": str(w), "HEIGHT": str(h)},
    )
    tb = ET.SubElement(
        ps,
        f"{{{ALTO_NS}}}TextBlock",
        {"ID": "tb1", "HPOS": "0", "VPOS": "0", "WIDTH": str(w), "HEIGHT": str(h)},
    )

    for idx, line in enumerate(lines or [], start=1):
        line_id = str(line.get("id") or f"l{line.get('satir_no', idx)}")
        coords, _ = _line_geometry(line, w, h)
        xs = [p[0] for p in coords]
        ys = [p[1] for p in coords]
        x0, y0 = min(xs), min(ys)
        lw, lh = max(1, max(xs) - x0), max(1, max(ys) - y0)

        tl = ET.SubElement(
            tb,
            f"{{{ALTO_NS}}}TextLine",
            {"ID": line_id, "HPOS": str(x0), "VPOS": str(y0), "WIDTH": str(lw), "HEIGHT": str(lh)},
        )
        text_val = (
            trans.get(line_id)
            or trans.get(idx)
            or trans.get(str(idx))
            or trans.get(line.get("satir_no", idx))
            or line.get("text")
            or ""
        )
        if text_val:
            ET.SubElement(
                tl,
                f"{{{ALTO_NS}}}String",
                {"ID": f"{line_id}_s1", "CONTENT": str(text_val), "HPOS": str(x0), "VPOS": str(y0), "WIDTH": str(lw), "HEIGHT": str(lh)},
            )

    dest = Path(out_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tree = ET.ElementTree(root)
    ET.indent(tree, space="  ")
    tree.write(str(dest), encoding="utf-8", xml_declaration=True)
    return dest


def _validate_safe_iiif_url(url: str) -> str:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme.lower() != "https":
        raise ValueError(f"IIIF ağ isteği yalnızca HTTPS destekler: {parsed.scheme}")
    host = (parsed.hostname or "").strip().lower()
    if not host or host in ("localhost", "ip6-localhost"):
        raise ValueError(f"Güvensiz veya yerel ana bilgisayar reddedildi: {host}")

    # IP literal kontrolü
    try:
        ip_obj = ipaddress.ip_address(host)
        if not ip_obj.is_global:
            raise ValueError(f"Özel/yerel IP adresi reddedildi: {ip_obj}")
    except ValueError as e:
        if "reddedildi" in str(e):
            raise
        # Hostname çözümle ve her dönen IP'nin global olduğunu doğrula
        try:
            infos = socket.getaddrinfo(host, parsed.port or 443, proto=socket.IPPROTO_TCP)
        except OSError as dns_err:
            raise ValueError(f"IIIF ana bilgisayar çözümlenemedi ({host}): {dns_err}") from dns_err
        if not infos:
            raise ValueError(f"IIIF ana bilgisayar için IP bulunamadı: {host}")
        for info in infos:
            addr = info[4][0]
            ip_obj = ipaddress.ip_address(addr)
            if not ip_obj.is_global:
                raise ValueError(f"Özel/yerel IP adresine çözümlenen host reddedildi ({host} -> {ip_obj})")
    return url


def _extract_label(val: Any) -> str:
    if isinstance(val, str):
        return val
    if isinstance(val, list) and val:
        return str(val[0])
    if isinstance(val, dict):
        # IIIF v3 language map: {"en": ["..."], "none": ["..."]}
        for pref in ("tr", "en", "none"):
            if pref in val and isinstance(val[pref], list) and val[pref]:
                return str(val[pref][0])
        for v in val.values():
            if isinstance(v, list) and v:
                return str(v[0])
    return ""


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Her HTTP yönlendirmesinde (301/302/307/308) hedef URL'yi SSRF denetiminden geçirir."""

    max_redirections = 5

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _validate_safe_iiif_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def parse_iiif_manifest(
    manifest_data_or_url: Union[str, Dict[str, Any], Path],
    allow_network: bool = False,
    timeout: int = 15,
    max_bytes: int = 5_000_000,
) -> Dict[str, Any]:
    """IIIF Presentation API v2 ve v3 manifestlerini SSRF korumalı olarak çözümler."""
    data: Dict[str, Any]
    if isinstance(manifest_data_or_url, dict):
        data = manifest_data_or_url
    elif isinstance(manifest_data_or_url, Path):
        data = json.loads(manifest_data_or_url.read_text(encoding="utf-8"))
    else:
        raw_str = str(manifest_data_or_url).strip()
        if raw_str.startswith(("http://", "https://")):
            if not allow_network:
                raise PermissionError("Ağdan IIIF manifesti indirmek için allow_network=True gereklidir.")
            safe_url = _validate_safe_iiif_url(raw_str)
            req = urllib.request.Request(safe_url, headers={"User-Agent": "osmanlica-uzmani-iiif/1.0"})
            opener = urllib.request.build_opener(_SafeRedirectHandler())
            with opener.open(req, timeout=timeout) as resp:
                body = resp.read(max_bytes + 1)
                if len(body) > max_bytes:
                    raise ValueError(f"IIIF manifesti izin verilen boyut sınırını aşıyor ({max_bytes} byte).")
            data = json.loads(body.decode("utf-8"))
        elif Path(raw_str).is_file():
            data = json.loads(Path(raw_str).read_text(encoding="utf-8"))
        else:
            data = json.loads(raw_str)

    ctx = str(data.get("@context", ""))
    is_v3 = ("/presentation/3/" in ctx) or ("items" in data and "sequences" not in data)
    canvases: List[Dict[str, Any]] = []

    if is_v3:
        version = "3"
        for cv in data.get("items", []) or []:
            if not isinstance(cv, dict):
                continue
            img_url = ""
            service_id = ""
            for ap in cv.get("items", []) or []:
                for ann in (ap.get("items", []) if isinstance(ap, dict) else []) or []:
                    body = ann.get("body", {}) if isinstance(ann, dict) else {}
                    if isinstance(body, dict) and body.get("id"):
                        img_url = str(body["id"])
                        svc = body.get("service")
                        if isinstance(svc, list) and svc and isinstance(svc[0], dict):
                            service_id = str(svc[0].get("id") or svc[0].get("@id") or "")
                        elif isinstance(svc, dict):
                            service_id = str(svc.get("id") or svc.get("@id") or "")
                        break
                if img_url:
                    break
            canvases.append({
                "id": str(cv.get("id", "")),
                "label": _extract_label(cv.get("label")),
                "width": int(cv.get("width", 0) or 0),
                "height": int(cv.get("height", 0) or 0),
                "image_url": img_url,
                "service_id": service_id,
            })
    else:
        version = "2"
        seqs = data.get("sequences", []) or []
        seq0 = seqs[0] if seqs and isinstance(seqs[0], dict) else {}
        for cv in seq0.get("canvases", []) or []:
            if not isinstance(cv, dict):
                continue
            img_url = ""
            service_id = ""
            imgs = cv.get("images", []) or []
            if imgs and isinstance(imgs[0], dict):
                res = imgs[0].get("resource", {}) or {}
                if isinstance(res, dict):
                    img_url = str(res.get("@id") or res.get("id") or "")
                    svc = res.get("service")
                    if isinstance(svc, dict):
                        service_id = str(svc.get("@id") or svc.get("id") or "")
                    elif isinstance(svc, list) and svc and isinstance(svc[0], dict):
                        service_id = str(svc[0].get("@id") or svc[0].get("id") or "")
            canvases.append({
                "id": str(cv.get("@id") or cv.get("id") or ""),
                "label": _extract_label(cv.get("label")),
                "width": int(cv.get("width", 0) or 0),
                "height": int(cv.get("height", 0) or 0),
                "image_url": img_url,
                "service_id": service_id,
            })

    req_stmt = data.get("requiredStatement")
    req_val = req_stmt.get("value", "") if isinstance(req_stmt, dict) else ""
    return {
        "iiif_version": version,
        "label": _extract_label(data.get("label")),
        "attribution": _extract_label(data.get("attribution") or req_val),
        "canvas_count": len(canvases),
        "canvases": canvases,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="PAGE-XML, ALTO-XML ve IIIF Manifest Aracı")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_imp = sub.add_parser("import-pagexml", help="PAGE-XML dosyasını JSON olarak oku")
    p_imp.add_argument("xml_path", help="PAGE-XML dosya yolu")

    p_iiif = sub.add_parser("parse-iiif", help="IIIF v2/v3 manifestini oku")
    p_iiif.add_argument("source", help="Manifest dosyası veya HTTPS URL")
    p_iiif.add_argument("--allow-network", action="store_true", help="HTTPS URL indirmeye izin ver")

    args = parser.parse_args()
    if args.cmd == "import-pagexml":
        print(json.dumps(import_pagexml(args.xml_path), ensure_ascii=False, indent=2))
    elif args.cmd == "parse-iiif":
        print(json.dumps(parse_iiif_manifest(args.source, allow_network=args.allow_network), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
