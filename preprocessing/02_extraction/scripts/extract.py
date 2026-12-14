"""Extract page-aware text using native PDF text and Windows OCR."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
import hashlib
import re
import unicodedata

import pymupdf as pdf
from PIL import Image

from medileaf.corpus import MANIFESTS, json_filename, read_json, resolved_child, write_json


@lru_cache(maxsize=2)
def ocr_language_supported(code):
    from winrt.windows.globalization import Language
    from winrt.windows.media.ocr import OcrEngine

    return OcrEngine.is_language_supported(Language(code))


def recognize_pil_sync(image, lang):
    from winocr import recognize_pil_sync as recognize

    return recognize(image, lang=lang)


SEP='\n\n'
MIN_SCAN_TEXT=230
FORCE_OCR={'DR-XY46756','DRP-13914','DRP-14735','DR-XY44106','DRP-15301','DRP-9294','DR-XY43686','DRP-10779'}
CONTROL=re.compile(r'[\x00-\x08\x0b-\x1f\x7f-\x9f]')
WORDS=re.compile(r'[^\W\d_]{3,}',re.UNICODE)
BAD=re.compile(r'[�\ufffc\u25a0\u25a1]')

def clean(text):
    return CONTROL.sub('',text).strip()

def coverage(box, page):
    rect = pdf.Rect(box) & page
    return rect.get_area() / max(page.get_area(),1)

def score(regions):
    content=' '.join(r['text'] for r in regions)
    normal=clean(content)
    words=WORDS.findall(normal)
    return sum(min(18,len(word)) for word in words)+len(words)*.8-len(BAD.findall(normal))*4

def native_regions(page):
    regions=[]
    raw=page.get_text('dict',flags=pdf.TEXTFLAGS_DICT & ~pdf.TEXT_PRESERVE_IMAGES)
    for block in raw['blocks']:
        if block.get('type')!=0:
            continue
        for line in block['lines']:
            source=''.join(x['text'] for x in line['spans'])
            if clean(source):
                regions.append({'text':clean(source),'bbox':list(line['bbox']),'rotated':abs(line['dir'][1])>.22,'encoding_issues':len(CONTROL.findall(source))+len(BAD.findall(source))})
    return regions

def rounded_bbox(box):
    x0,y0,x1,y1=box
    return [round(x0,2),round(y0,2),round(x1,2),round(y1,2)]

def unrotate_xy(x,y,w,h,rotation):
    if rotation==90:
        return w-y,x
    if rotation==180:
        return w-x,h-y
    if rotation==270:
        return y,h-x
    return x,y

def regions_from_scan(image, rect, code, angle):
    if angle:
        recognized=recognize_pil_sync(image.rotate(angle,expand=True),lang=code)
    else:
        recognized=recognize_pil_sync(image,lang=code)
    image_w,image_h=image.size
    lines=[]
    for line in recognized['lines']:
        boxes=[]
        for word in line['words']:
            b=word['bounding_rect']
            x,y,w,h=(b[k] for k in ('x','y','width','height'))
            boxes.extend(unrotate_xy(px,py,image_w,image_h,angle) for px,py in ((x,y),(x+w,y),(x,y+h),(x+w,y+h)))
        if not boxes or not clean(line['text']):
            continue
        xs,ys=zip(*boxes)
        lines.append({'text':clean(line['text']), 'bbox':[
            rect.x0+min(xs)*rect.width/image_w,rect.y0+min(ys)*rect.height/image_h,
            rect.x0+max(xs)*rect.width/image_w,rect.y0+max(ys)*rect.height/image_h,
        ],'rotated':angle in (90,270),'encoding_issues':0})
    return lines

def render_scan(page, rect, maxpx=3200):
    scale=min(300/72,maxpx/max(rect.width,rect.height,1))
    pm=page.get_pixmap(matrix=pdf.Matrix(scale,scale),clip=rect,colorspace=pdf.csRGB,alpha=False)
    return Image.frombytes('RGB',(pm.width,pm.height),pm.samples)

def ocr_page(page, code):
    area=page.rect
    im=render_scan(page,area)
    options=[]
    try:
        primary=regions_from_scan(im,area,code,0)
        options.append((primary,0,area))
    except Exception:
        primary=[]
    primary_score=score(primary)
    if primary:
        geometry=pdf.Rect(primary[0]['bbox'])
        for reg in primary[1:]:
            geometry |= pdf.Rect(reg['bbox'])
        inset = pdf.Rect(geometry.x0-18,geometry.y0-18,geometry.x1+18,geometry.y1+18) & area
        if 0.04 < coverage(inset,area) < .70 and min(inset.width,inset.height)>28:
            options.append((regions_from_scan(render_scan(page,inset),inset,code,0),0,inset))
    if primary_score<160:
        for angle in (90,270,180):
            options.append((regions_from_scan(im,area,code,angle),angle,area))
    if not options:
        return [],0
    selected,rotation,_=max(options,key=lambda option:score(option[0]))
    return selected,rotation

def choose_layout(regions, page_rect):
    if len(regions)<12 or any(r['rotated'] for r in regions):
        return regions, 'source_order'
    x1=min(x['bbox'][0] for x in regions)
    x2=max(x['bbox'][2] for x in regions)
    span=x2-x1
    candidates=[]
    for f in (.32,.36,.40,.44,.48,.50,.52,.56,.60,.64,.68):
        mid=x1+f*span
        l=[x for x in regions if x['bbox'][2]<=mid]
        r=[x for x in regions if x['bbox'][0]>=mid]
        cross=[x for x in regions if x['bbox'][0]<mid<x['bbox'][2]]
        if min(len(l),len(r))<5 or len(cross)>max(3,.09*len(regions)):
            continue
        top=max(min(x['bbox'][1] for x in side) for side in (l,r))
        bottom=min(max(x['bbox'][3] for x in side) for side in (l,r))
        if bottom-top<.22*(max(x['bbox'][3] for x in regions)-min(x['bbox'][1] for x in regions)):
            continue
        left_gap=mid-max(x['bbox'][2] for x in l)
        right_gap=min(x['bbox'][0] for x in r)-mid
        if left_gap+right_gap>=max(8,span*.016):
            candidates.append((left_gap+right_gap-len(cross)*5,mid,l,r,cross))
    if not candidates:
        return regions,'source_order'
    _,mid,left,right,cross=max(candidates,key=lambda e:e[0])
    spanning=[]
    for item in cross:
        if item['bbox'][2]-item['bbox'][0] > .68*span:
            spanning.append(item)
        elif (item['bbox'][0]+item['bbox'][2])/2<mid:
            left.append(item)
        else:
            right.append(item)
    cross=spanning
    all_lines=[]
    floor=-1.0
    y_key=lambda x: (x['bbox'][1], x['bbox'][0])
    for divider in sorted(cross,key=y_key)+[None]:
        y=divider['bbox'][1] if divider else float('inf')
        for side in (left,right):
            all_lines.extend(sorted([x for x in side if floor<=x['bbox'][1]<y],key=y_key))
        if divider:
            all_lines.append(divider)
        floor=y
    assert len(all_lines)==len(regions)
    return all_lines,'two_columns_heuristic'

def make_page(page, entry, native_only=False):
    original=native_regions(page)
    native_score=score(original)
    text=' '.join(x['text'] for x in original)
    errors=sum(x['encoding_issues'] for x in original)
    images=page.get_image_info()
    max_image=max((coverage(x['bbox'],page.rect) for x in images),default=0)
    suspect=errors>max(5,len(text)*.005)
    force=entry['primary_product_id'] in FORCE_OCR
    need_ocr=force or suspect or native_score<MIN_SCAN_TEXT or (max_image>.35 and native_score<1050)
    reasons=[]
    attempted=False
    ocr_rot=0
    region_set=original
    method='native_pdf'
    callback_error=''
    if need_ocr and native_only:
        reasons.append('ocr_required_but_disabled')
    if need_ocr and not native_only:
        attempted=True
        try:
            code='es' if entry['language']=='Spanish' and ocr_language_supported('es') else 'en'
            ocr,ocr_rot=ocr_page(page,code)
        except Exception as exc:
            ocr=[]
            callback_error=type(exc).__name__
            reasons.append('ocr_engine_error')
        ocr_score=score(ocr)
        if callback_error=='' and entry['language']=='Spanish' and code!='es':
            reasons.append('spanish_ocr_language_pack_unavailable')
        if ocr_score>=80 and (not original or suspect or ocr_score>native_score*1.16 or (force and ocr_score>=native_score*.87)):
            method='ocr'
            region_set=ocr
            reasons.append('verify_ocr_text_against_page')
            if original and abs(ocr_score-native_score)>max(250,.4*max(ocr_score,native_score)):
                reasons.append('native_and_ocr_text_differ')
        elif max_image>.35 and native_score<1050:
            reasons.append('verify_image_panel_coverage')
        if force and method=='native_pdf':
            reasons.append('verify_artwork_and_reading_order')
    # Outlined artwork can contain a sparse text layer and no raster images.
    if score(region_set) < MIN_SCAN_TEXT:
        reasons.append('verify_sparse_page_against_render')
    if not region_set or score(region_set)<32:
        if images or (region_set and suspect):
            reasons.append('unreadable_or_incomplete')
            method='partial' if region_set else 'unreadable'
        elif not region_set:
            method='blank'
    if method=='native_pdf' and suspect:
        reasons.append('encoding_damage_possible')
    if any(x['rotated'] for x in region_set):
        reasons.append('verify_rotated_text_order')
    if page.rotation and method=='native_pdf':
        matrix=page.rotation_matrix
        region_set=[dict(r,bbox=list(pdf.Rect(r['bbox'])*matrix)) for r in region_set]
    regions,layout=choose_layout(region_set,page.rect)
    if layout=='two_columns_heuristic':
        reasons.append('verify_column_reading_order')
    elif entry['primary_product_id']=='DR-XY46756' and method=='ocr' and not ocr_rot:
        regions=sorted(regions,key=lambda line:(line['bbox'][1],line['bbox'][0]))
        layout='single_column_top_to_bottom'
    offset=0
    entries=[]
    for line in regions:
        end=offset+len(line['text'])
        entries.append({'bbox':rounded_bbox(line['bbox']),'start':offset,'end':end})
        offset=end+1
    page_text='\n'.join(r['text'] for r in regions)
    return {
      'page':page.number+1,'width_pt':round(page.rect.width,2),'height_pt':round(page.rect.height,2),
      'text':page_text,'method':method,'ocr_attempted':attempted,'ocr_rotation_deg':ocr_rot if method=='ocr' else 0,
      'layout':layout,'bbox_units':'PDF points, top-left origin','regions':entries,
      'review_flags':list(dict.fromkeys(reasons)), 'native_character_count':len(text),
    }

def extract_document(entry, repo, native_only, page_extractor=make_page):
    path = resolved_child(repo, entry["source_pdf"])
    with pdf.open(path) as document:
        pages = [page_extractor(page, entry, native_only) for page in document]
    canonical = SEP.join(p["text"] for p in pages)
    offset = 0
    for page in pages:
        page["start"] = offset
        page["end"] = offset + len(page["text"])
        offset = page["end"] + len(SEP)
    normalized = re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", canonical).casefold())
    return {
        "schema_version": "1.0",
        **{key: entry[key] for key in (
            "leaflet_id", "source_pdf", "source_pdf_sha256", "source_url", "group_id",
            "group", "brand", "language", "country", "primary_product_id", "printed_revision",
        )},
        "normalized_text_sha256": hashlib.sha256(normalized.encode()).hexdigest() if normalized else None,
        "canonical_text": canonical,
        "page_count": len(pages),
        "pages": pages,
        "review_required": any(p["review_flags"] for p in pages),
    }


def extract_corpus(repo, output, native_only=False, workers=4):
    repo = repo.resolve()
    output = resolved_child(repo, output)
    if not native_only:
        try:
            supported = ocr_language_supported("en")
        except ImportError as exc:
            raise RuntimeError("Full OCR requires the Windows OCR extras. See README.md.") from exc
        if not supported:
            raise RuntimeError("The Windows English OCR language pack is required")
    if (output / "direct").exists() or (output / "screened").exists():
        raise ValueError(f"Extraction output already exists: {output}")
    entries = read_json(repo / MANIFESTS / "leaflet_catalog.json")
    missing = [entry["source_pdf"] for entry in entries if not resolved_child(repo, entry["source_pdf"]).is_file()]
    if missing:
        raise ValueError(f"{len(missing)} input PDFs are missing. Import the local workspace first.")
    counts = Counter()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = pool.map(lambda entry: extract_document(entry, repo, native_only), entries)
        for entry, doc in zip(entries, results):
            filename = json_filename(doc["leaflet_id"])
            write_json(output / "direct" / filename, dict(doc, product_mappings=entry["product_mappings"]))
            counts["direct_pdfs"] += 1
            if entry["screened"]:
                screened = dict(doc, product_mappings=entry["screened_product_mappings"])
                write_json(output / "screened" / filename, screened)
                counts["screened_pdfs"] += 1
            counts["direct_pages"] += len(doc["pages"])
            counts["direct_ocr_pages"] += sum(page["method"] == "ocr" for page in doc["pages"])
            counts["direct_flagged_pages"] += sum(bool(page["review_flags"]) for page in doc["pages"])
    return dict(counts)
