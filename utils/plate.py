"""车牌识别封装：hyperlpr3（ONNX，CPU 推理）。

权重已本地化到 settings.PLATE_MODEL_DIR，离线可运行。
"""
import time

import cv2
import numpy as np
from django.conf import settings

_catcher = None


def get_catcher():
    global _catcher
    if _catcher is None:
        import hyperlpr3 as lpr3
        _catcher = lpr3.LicensePlateCatcher(folder=str(settings.PLATE_MODEL_DIR))
    return _catcher


def recognize(image_bytes):
    """识别图片中的车牌。

    返回 dict：plate / confidence / box / elapsed / plates。
    无车牌时 plate 为空字符串、confidence 为 0。
    """
    start = time.time()
    arr = np.frombuffer(image_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        return {
            'plate': '',
            'confidence': 0.0,
            'box': [],
            'elapsed': round(time.time() - start, 3),
            'plates': [],
        }

    results = get_catcher()(img)
    elapsed = round(time.time() - start, 3)

    plates = []
    for r in results:
        # hyperlpr3 to_result(): [plate_code, rec_confidence, plate_type, det_bound_box]
        plates.append({
            'plate': r[0],
            'confidence': float(r[1]),
            'plate_type': int(r[2]),
            'box': r[3] if isinstance(r[3], list) else list(r[3]),
        })

    if not plates:
        return {'plate': '', 'confidence': 0.0, 'box': [], 'elapsed': elapsed, 'plates': []}

    best = max(plates, key=lambda p: p['confidence'])
    return {
        'plate': best['plate'],
        'confidence': best['confidence'],
        'box': best['box'],
        'elapsed': elapsed,
        'plates': plates,
    }
