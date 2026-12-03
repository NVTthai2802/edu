"""Upgraded ONNX Runtime CPU recognizer extracted from NVTthai2802/Do-an-co-so."""
import ast
import base64
import binascii
from dataclasses import dataclass
import io
from pathlib import Path
import re
import threading
import time
from typing import Any

from fastapi import HTTPException
import numpy as np
from PIL import Image, ImageOps

from app.core.config import get_settings

DEFAULT_INPUT_SIZE = 640


@dataclass(frozen=True)
class ModelConfig:
    key: str
    filename: str
    class_names_filename: str
    default_input_size: int = DEFAULT_INPUT_SIZE
    crop_foreground: bool = False
    invert_light_background: bool = False
    optional: bool = False


MODEL_CONFIGS: dict[str, ModelConfig] = {
    "number": ModelConfig(
        key="number",
        filename="best.onnx",
        class_names_filename="classes.txt",
        default_input_size=640,
    ),
    "shape": ModelConfig(
        key="shape",
        filename="quickdraw.onnx",
        class_names_filename="quickdraw_classes.txt",
        default_input_size=28,
        crop_foreground=True,
        invert_light_background=True,
    ),
    "letter": ModelConfig(
        key="letter",
        filename="letter.onnx",
        class_names_filename="letter_classes.txt",
        default_input_size=28,
        crop_foreground=True,
        invert_light_background=True,
        optional=True,
    ),
    "object": ModelConfig(
        key="object",
        filename="yolo11n.onnx",
        class_names_filename="coco_classes_vi.txt",
        default_input_size=640,
        optional=True,
    ),
}

_SESSION_INFO: dict[str, dict[str, Any]] = {}
_SESSION_LOCK = threading.Lock()


def _to_positive_int(value: Any, fallback: int) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return fallback
    return number if number > 0 else fallback


def _get_int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _get_input_spec(input_shape: list[Any], default_input_size: int) -> tuple[str, int, int, int]:
    layout = "nchw"
    height = default_input_size
    width = default_input_size
    channels = 3

    if len(input_shape) == 4:
        if _get_int(input_shape[-1]) in (1, 3):
            layout = "nhwc"
            channels = _get_int(input_shape[-1]) or channels
            height = _to_positive_int(input_shape[1], default_input_size)
            width = _to_positive_int(input_shape[2], default_input_size)
        else:
            channels = _get_int(input_shape[1]) or channels
            height = _to_positive_int(input_shape[2], default_input_size)
            width = _to_positive_int(input_shape[3], default_input_size)

    return layout, width, height, channels


def _normalize_class_names(value: Any) -> dict[int, str]:
    if isinstance(value, dict):
        names = {}
        for key, label in value.items():
            try:
                names[int(key)] = str(label)
            except (TypeError, ValueError):
                continue
        return names
    if isinstance(value, (list, tuple)):
        return {index: str(label) for index, label in enumerate(value)}
    return {}


def _parse_class_names(value: str) -> dict[int, str]:
    value = value.strip()
    if not value:
        return {}
    try:
        return _normalize_class_names(ast.literal_eval(value))
    except (SyntaxError, ValueError):
        pass
    if "," in value:
        return {idx: label.strip() for idx, label in enumerate(value.split(",")) if label.strip()}
    return {}


def _load_class_names_file(path: Path) -> dict[int, str]:
    if not path.exists():
        return {}
    names: dict[int, str] = {}
    for fallback_idx, line in enumerate(path.read_text(encoding="utf-8").splitlines()):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if ":" in line:
            raw_idx, label = line.split(":", 1)
            try:
                names[int(raw_idx.strip())] = label.strip()
                continue
            except ValueError:
                pass
        names[fallback_idx] = line
    return names


def _load_class_names(session: Any, path: Path) -> dict[int, str]:
    file_names = _load_class_names_file(path)
    if file_names:
        return file_names
    metadata = session.get_modelmeta().custom_metadata_map
    for key in ("names", "classes", "labels"):
        names = _parse_class_names(metadata.get(key, ""))
        if names:
            return names
    return {}


def _build_session_info(config: ModelConfig) -> dict[str, Any]:
    import onnxruntime as ort

    settings = get_settings()
    model_path = settings.models_path / config.filename
    class_path = settings.models_path / config.class_names_filename
    if not model_path.exists():
        raise HTTPException(
            status_code=503,
            detail=f"Model {config.filename} chưa được cài đặt trong models_store.",
        )

    opts = ort.SessionOptions()
    opts.intra_op_num_threads = settings.ort_intra_op_num_threads
    opts.inter_op_num_threads = settings.ort_inter_op_num_threads
    opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL

    session = ort.InferenceSession(
        str(model_path),
        sess_options=opts,
        providers=["CPUExecutionProvider"],
    )
    input_meta = session.get_inputs()[0]
    layout, width, height, channels = _get_input_spec(
        list(input_meta.shape), config.default_input_size
    )
    return {
        "config": config,
        "session": session,
        "model_path": str(model_path),
        "input_name": input_meta.name,
        "layout": layout,
        "width": width,
        "height": height,
        "channels": channels,
        "class_names": _load_class_names(session, class_path),
    }


def get_session_info(model_key: str) -> dict[str, Any]:
    if model_key not in MODEL_CONFIGS:
        raise HTTPException(status_code=404, detail=f"Model '{model_key}' không được hỗ trợ.")
    if model_key in _SESSION_INFO:
        return _SESSION_INFO[model_key]

    with _SESSION_LOCK:
        if model_key not in _SESSION_INFO:
            _SESSION_INFO[model_key] = _build_session_info(MODEL_CONFIGS[model_key])
    return _SESSION_INFO[model_key]


def preload_models() -> dict[str, bool]:
    """Preload available ONNX models at FastAPI startup to keep inference <40ms."""
    settings = get_settings()
    status_map: dict[str, bool] = {}
    for key, cfg in MODEL_CONFIGS.items():
        path = settings.models_path / cfg.filename
        if not path.exists():
            status_map[key] = False
            continue
        try:
            get_session_info(key)
            status_map[key] = True
        except Exception:
            status_map[key] = False
    return status_map


def get_models_status() -> list[dict[str, Any]]:
    settings = get_settings()
    statuses: list[dict[str, Any]] = []
    for key, cfg in MODEL_CONFIGS.items():
        path = settings.models_path / cfg.filename
        loaded = key in _SESSION_INFO
        if not loaded and path.exists():
            try:
                get_session_info(key)
                loaded = True
            except Exception:
                loaded = False
        info = _SESSION_INFO.get(key)
        statuses.append(
            {
                "model_key": key,
                "filename": cfg.filename,
                "available": path.exists(),
                "loaded": loaded,
                "optional": cfg.optional,
                "input_spec": (
                    {
                        "layout": info["layout"],
                        "width": info["width"],
                        "height": info["height"],
                        "channels": info["channels"],
                        "num_classes": len(info["class_names"]),
                    }
                    if info
                    else None
                ),
            }
        )
    return statuses


def decode_image(image_data: str) -> Image.Image:
    settings = get_settings()
    if "," in image_data:
        image_data = image_data.split(",", 1)[1]

    if len(image_data) > int(settings.max_vision_image_bytes * 1.4):
        raise HTTPException(status_code=413, detail="Ảnh vượt quá dung lượng tối đa 5MB.")

    try:
        raw = base64.b64decode(image_data, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise HTTPException(status_code=400, detail="Dữ liệu ảnh base64 không hợp lệ.") from exc

    if len(raw) > settings.max_vision_image_bytes:
        raise HTTPException(status_code=413, detail="Ảnh vượt quá dung lượng tối đa 5MB.")

    try:
        return Image.open(io.BytesIO(raw)).convert("RGB")
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Không đọc được định dạng ảnh.") from exc


def _resize_with_padding(image: Image.Image, width: int, height: int, fill: Any) -> Image.Image:
    scale = min(width / image.width, height / image.height)
    resized_w = max(1, int(round(image.width * scale)))
    resized_h = max(1, int(round(image.height * scale)))
    resized = image.resize((resized_w, resized_h))
    canvas = Image.new(image.mode, (width, height), fill)
    canvas.paste(resized, ((width - resized_w) // 2, (height - resized_h) // 2))
    return canvas


def _crop_foreground(image: Image.Image) -> Image.Image:
    arr = np.asarray(image)
    if arr.size == 0:
        return image
    background_is_light = float(arr.mean()) > 127.0
    mask = arr < 245 if background_is_light else arr > 10
    if not mask.any():
        return image
    y_idx, x_idx = np.where(mask)
    x_min, x_max = int(x_idx.min()), int(x_idx.max())
    y_min, y_max = int(y_idx.min()), int(y_idx.max())
    pad = max(4, int(max(x_max - x_min, y_max - y_min) * 0.18))
    return image.crop(
        (
            max(0, x_min - pad),
            max(0, y_min - pad),
            min(image.width, x_max + pad + 1),
            min(image.height, y_max + pad + 1),
        )
    )


def _preprocess_image(image: Image.Image, session_info: dict[str, Any]) -> np.ndarray:
    config: ModelConfig = session_info["config"]
    if session_info["channels"] == 1:
        working = ImageOps.grayscale(image)
        if config.invert_light_background and float(np.asarray(working).mean()) > 127.0:
            working = ImageOps.invert(working)
        if config.crop_foreground:
            working = _crop_foreground(working)
        resized = _resize_with_padding(working, session_info["width"], session_info["height"], 0)
        arr = np.asarray(resized, dtype=np.float32) / 255.0
        if session_info["layout"] == "nchw":
            arr = np.expand_dims(arr, axis=0)
        else:
            arr = np.expand_dims(arr, axis=-1)
    else:
        resized = _resize_with_padding(
            image.convert("RGB"), session_info["width"], session_info["height"], (114, 114, 114)
        )
        arr = np.asarray(resized, dtype=np.float32) / 255.0
        if session_info["layout"] == "nchw":
            arr = np.transpose(arr, (2, 0, 1))
    return np.expand_dims(arr, axis=0).astype(np.float32)


def _extract_number(label: str) -> int | None:
    for value in re.findall(r"\d+", label):
        num = int(value)
        if 0 <= num <= 10:
            return num
    words = {
        "zero": 0, "khong": 0, "mot": 1, "one": 1, "hai": 2, "two": 2,
        "ba": 3, "three": 3, "bon": 4, "four": 4, "nam": 5, "five": 5,
        "sau": 6, "six": 6, "bay": 7, "seven": 7, "tam": 8, "eight": 8,
        "chin": 9, "nine": 9, "muoi": 10, "ten": 10,
    }
    normalized = label.lower().strip().replace("_", " ").replace("-", " ")
    return words.get(normalized)


def _extract_letter(label: str) -> str | None:
    match = re.search(r"[A-Z]", label.upper().strip())
    return match.group(0) if match else None


def _normalize_scores(scores: np.ndarray) -> np.ndarray:
    scores = scores.astype(np.float32)
    if scores.size == 0:
        return scores
    total = float(scores.sum())
    if scores.min() < 0 or scores.max() > 1 or not 0.8 <= total <= 1.2:
        shifted = scores - scores.max()
        exp_scores = np.exp(shifted)
        return exp_scores / exp_scores.sum()
    return scores


def _parse_outputs(outputs: list[Any], names: dict[int, str]) -> tuple[str, int | None, float] | None:
    best: tuple[str, int | None, float] | None = None
    for output in outputs:
        arr = np.asarray(output)
        squeezed = np.squeeze(arr)
        pred: tuple[str, int | None, float] | None = None

        if squeezed.ndim == 1 and squeezed.size <= 1000:
            scores = _normalize_scores(squeezed)
            cid = int(np.argmax(scores))
            label = str(names.get(cid, cid))
            pred = (label, _extract_number(label), float(scores[cid]))
        elif squeezed.ndim == 2 and 0 not in squeezed.shape:
            preds = squeezed
            if preds.shape[1] == 6:
                best_idx = int(np.argmax(preds[:, 4]))
                cid = int(round(float(preds[best_idx, 5])))
                label = str(names.get(cid, cid))
                pred = (label, _extract_number(label), float(preds[best_idx, 4]))
            else:
                if preds.shape[0] <= preds.shape[1] and preds.shape[0] <= 256:
                    preds = preds.T
                attr_count = preds.shape[1]
                class_count = len(names)
                class_start = (attr_count - class_count) if (class_count and attr_count >= class_count + 4) else 4
                if attr_count > class_start:
                    class_scores = preds[:, class_start:]
                    if class_start == 5:
                        class_scores = class_scores * preds[:, 4:5]
                    best_flat = int(np.argmax(class_scores))
                    _, cid = np.unravel_index(best_flat, class_scores.shape)
                    conf = float(class_scores.reshape(-1)[best_flat])
                    label = str(names.get(int(cid), int(cid)))
                    pred = (label, _extract_number(label), conf)

        if pred is not None and (best is None or pred[2] > best[2]):
            best = pred
    return best


def recognize_from_image(model_key: str, image_data: str) -> dict[str, Any]:
    settings = get_settings()
    t0 = time.perf_counter()
    image = decode_image(image_data)
    session_info = get_session_info(model_key)
    input_tensor = _preprocess_image(image, session_info)
    outputs = session_info["session"].run(None, {session_info["input_name"]: input_tensor})
    prediction = _parse_outputs(outputs, session_info["class_names"])
    latency_ms = round((time.perf_counter() - t0) * 1000, 2)

    threshold = settings.kidlearn_recognition_confidence
    if prediction is None or prediction[2] < threshold:
        return {
            "model_key": model_key,
            "label": None,
            "confidence": 0.0,
            "number": None if model_key == "number" else None,
            "letter": None if model_key == "letter" else None,
            "latency_ms": latency_ms,
        }

    label, number, confidence = prediction
    return {
        "model_key": model_key,
        "label": label,
        "confidence": round(confidence, 4),
        "number": number if model_key == "number" else None,
        "letter": _extract_letter(label) if model_key == "letter" else None,
        "latency_ms": latency_ms,
    }
