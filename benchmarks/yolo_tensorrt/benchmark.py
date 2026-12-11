#!/usr/bin/env python3
"""Build and time static Ultralytics detection engines on a Jetson."""

import argparse
from collections import Counter
from datetime import datetime
import csv
import fcntl
import hashlib
from importlib import metadata
import json
import math
import os
from pathlib import Path
import re
import shlex
import shutil
import socket
import subprocess
import sys
from time import monotonic
from zoneinfo import ZoneInfo


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
KST = ZoneInfo("Asia/Seoul")
CAPTURE_BASELINE = HERE / "runs/20261208_145846_KST_41193"
SHAPE = (1, 3, 640, 640)
REPEATS, WARMUP_MS, DURATION_S, ITERATIONS = 3, 1000, 11, 200
MODES = ("FP32", "FP16", "INT8")
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}
METRICS = ("mean", "median", "p95")
INT8_METHOD = "TensorRT 10 IInt8MinMaxCalibrator on the base ONNX (FP16/FP32 fallback)"
NO_CALIBRATION = (
    "Add representative return-camera images to calibration/images/ and pass "
    "--calibration-dir plus a separate --check-image. See README.md."
)
CSV_FIELDS = (
    "precision", "status", "reason", "engine_bytes", "build_seconds", "repeat",
    "iterations", "measurement_seconds", "mean_ms", "median_ms", "p95_ms",
    "mean_speedup_vs_fp32", "median_speedup_vs_fp32", "p95_speedup_vs_fp32",
    "output_check", "gpu_clients", "build_log", "timing_log", "raw_timing",
    "layer_info", "check_result", "load_log",
)


def timestamp():
    return datetime.now(KST).isoformat(timespec="seconds")


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def artifact(mode, suffix):
    return Path("engines") / f"yolo_{mode.lower()}.{suffix}"


def deployment_regions():
    if str(PROJECT) not in sys.path:
        sys.path.append(str(PROJECT))
    from check_materials import BUTTON_TYPES, material_type, normalize_name

    def region_pixels(frame, region):
        height, width = frame.shape[:2]
        left, top, right, bottom = region
        return int(left * width), int(top * height), math.ceil(right * width), math.ceil(bottom * height)

    def is_button(label):
        return material_type(normalize_name(label)) in BUTTON_TYPES

    def small_part_kind(label):
        kind = material_type(normalize_name(label))
        if kind in BUTTON_TYPES:
            return "button"
        return kind if kind in {"led", "ldr", "resistor"} else None

    return region_pixels, small_part_kind, is_button


def read_image(path, expected_size=None):
    import cv2

    image = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError(f"Cannot decode image {path}")
    if expected_size is not None and list(image.shape[:2][::-1]) != expected_size:
        raise ValueError(f"Capture dimensions changed for {path}")
    return image


def preprocess(path, region=None, expected_size=None):
    image = read_image(path, expected_size)
    if region is not None:
        region_pixels, _, _ = deployment_regions()
        left, top, right, bottom = region_pixels(image, region)
        image = image[top:bottom, left:right]
    return preprocess_frame(image)


def preprocess_frame(image):
    import cv2
    import numpy as np

    height, width = image.shape[:2]
    target_h, target_w = SHAPE[2:]
    gain = min(target_w / width, target_h / height)
    resized_w, resized_h = round(width * gain), round(height * gain)
    image = cv2.resize(image, (resized_w, resized_h), interpolation=cv2.INTER_LINEAR)
    left = (target_w - resized_w) // 2
    top = (target_h - resized_h) // 2
    image = cv2.copyMakeBorder(
        image, top, target_h - resized_h - top, left, target_w - resized_w - left,
        cv2.BORDER_CONSTANT, value=(114, 114, 114),
    )
    tensor = np.ascontiguousarray(image[..., ::-1].transpose(2, 0, 1)[None], dtype=np.float32)
    tensor /= np.float32(255.0)
    return tensor, {"original_hw": [height, width], "gain": gain, "top_left": [top, left]}


def export_base(weights):
    import onnx
    import numpy as np
    import torch
    from ultralytics import YOLO

    torch.set_num_threads(2)
    model = YOLO(weights)
    if model.task != "detect":
        raise ValueError(f"Expected an Ultralytics object detection checkpoint, got {model.task}")
    names = model.names
    # TensorRT 10.3 on JetPack 6 can fail to build the YOLO26 NMS-free path in INT8.
    checkpoint_end2end = bool(getattr(model.model, "end2end", False))
    if checkpoint_end2end:
        model.model.end2end = False
    exported = Path(model.export(
        format="onnx", imgsz=640, batch=1, device="cpu", opset=18,
        dynamic=False, simplify=False, nms=None,
    ))
    onnx_path = Path("engines/base.onnx")
    exported.rename(onnx_path)
    graph = onnx.load(onnx_path)
    onnx.checker.check_model(graph)

    def tensor_info(value):
        tensor = value.type.tensor_type
        return {
            "name": value.name,
            "shape": [dim.dim_value for dim in tensor.shape.dim],
            "dtype": onnx.TensorProto.DataType.Name(tensor.elem_type),
        }

    inputs = [tensor_info(value) for value in graph.graph.input]
    outputs = [tensor_info(value) for value in graph.graph.output]
    if len(inputs) != 1 or tuple(inputs[0]["shape"]) != SHAPE or inputs[0]["dtype"] != "FLOAT":
        raise ValueError(f"Unexpected ONNX input {inputs}")
    if (len(outputs) != 1 or len(outputs[0]["shape"]) != 3
            or outputs[0]["shape"][:2] != [1, 4 + len(names)]
            or outputs[0]["shape"][2] < 1 or outputs[0]["dtype"] != "FLOAT"):
        raise ValueError(f"Expected a static one-to-many YOLO detection output, got {outputs}")
    if any(node.op_type in {"QuantizeLinear", "DequantizeLinear", "NonMaxSuppression"} for node in graph.graph.node):
        raise ValueError("The shared base ONNX must have floating-point outputs before NMS")

    image_records = read_json("inputs/sources.json")
    for role, info in image_records.items():
        tensor, transform = preprocess(info["file"])
        array_path = Path("inputs") / f"{role}.npy"
        np.save(array_path, tensor)
        info.update(transform, preprocessed=str(array_path), preprocessed_sha256=sha256(array_path))
    write_json("inputs/sources.json", image_records)
    write_json("model.json", {
        "weights_file": weights, "weights_sha256": sha256(weights),
        "onnx_file": str(onnx_path), "onnx_sha256": sha256(onnx_path),
        "opset": [op.version for op in graph.opset_import if not op.domain][0],
        "classes": names, "checkpoint_end2end": checkpoint_end2end,
        "head": "one-to-many, decoded xywh and class scores before external NMS",
        "inputs": inputs, "outputs": outputs,
    })


def inspect_engine(mode):
    import numpy as np
    import tensorrt as trt

    logger = trt.Logger(trt.Logger.WARNING)
    runtime = trt.Runtime(logger)
    engine = runtime.deserialize_cuda_engine(artifact(mode, "engine").read_bytes())
    if engine is None:
        raise RuntimeError(f"Cannot deserialize {mode} engine")
    tensors = []
    for index in range(engine.num_io_tensors):
        name = engine.get_tensor_name(index)
        tensors.append({
            "name": name,
            "mode": "input" if engine.get_tensor_mode(name) == trt.TensorIOMode.INPUT else "output",
            "shape": list(engine.get_tensor_shape(name)),
            "dtype": np.dtype(trt.nptype(engine.get_tensor_dtype(name))).name,
            "format": str(engine.get_tensor_format(name)),
        })
    model = read_json("model.json")
    for direction in ("input", "output"):
        expected = model[direction + "s"]
        actual = [tensor for tensor in tensors if tensor["mode"] == direction]
        if (len(actual) != 1 or actual[0]["name"] != expected[0]["name"]
                or actual[0]["shape"] != expected[0]["shape"]
                or actual[0]["dtype"] not in {"float32", "float16"}
                or engine.get_tensor_format(actual[0]["name"]) != trt.TensorFormat.LINEAR):
            raise ValueError(f"Unexpected {mode} {direction} binding: {actual}")
    inspector = engine.create_engine_inspector()
    layers = json.loads(inspector.get_engine_information(trt.LayerInformationFormat.JSON))
    write_json(artifact(mode, "layers.json"), layers)
    formats = Counter()
    for layer in layers.get("Layers", []):
        if isinstance(layer, dict):
            layer_formats = {
                tensor["Format/Datatype"] for direction in ("Inputs", "Outputs")
                for tensor in layer.get(direction, []) if "Format/Datatype" in tensor
            }
            formats.update(layer_formats)
    engine_input = next(tensor for tensor in tensors if tensor["mode"] == "input")
    inputs = {}
    for role, info in read_json("inputs/sources.json").items():
        tensor = np.load(info["preprocessed"], allow_pickle=False)
        path = Path("inputs") / f"{role}_{engine_input['dtype']}.bin"
        tensor.astype(engine_input["dtype"], copy=False).tofile(path)
        inputs[role] = {"file": str(path), "sha256": sha256(path),
                        "conversion": f"float32 NCHW -> {engine_input['dtype']} linear NCHW"}
    write_json(artifact(mode, "io.json"), {
        "tensorrt": trt.__version__, "aux_streams": engine.num_aux_streams, "tensors": tensors,
        "inputs": inputs, "layer_count": engine.num_layers, "layers_by_io_format": formats,
        "inspector_scope": "Layer I/O formats can show mixing, but do not establish kernel math or accumulator type.",
    })


def cuda_runtime():
    import ctypes as c
    from ctypes.util import find_library

    api = c.CDLL(find_library("cudart") or "libcudart.so")
    api.cudaSetDevice.argtypes = [c.c_int]
    api.cudaMalloc.argtypes = [c.POINTER(c.c_void_p), c.c_size_t]
    api.cudaMemcpy.argtypes = [c.c_void_p, c.c_void_p, c.c_size_t, c.c_int]
    api.cudaMemcpyAsync.argtypes = [c.c_void_p, c.c_void_p, c.c_size_t, c.c_int, c.c_void_p]
    api.cudaFree.argtypes = [c.c_void_p]
    api.cudaStreamCreate.argtypes = [c.POINTER(c.c_void_p)]
    api.cudaStreamSynchronize.argtypes = [c.c_void_p]
    api.cudaStreamDestroy.argtypes = [c.c_void_p]
    api.cudaGetErrorString.argtypes = [c.c_int]
    api.cudaGetErrorString.restype = c.c_char_p

    def check(status):
        if status:
            raise RuntimeError(api.cudaGetErrorString(status).decode())

    return api, check


def build_calibrated(workspace_mib, builder_level):
    import ctypes as c
    import tensorrt as trt

    if not hasattr(trt, "IInt8MinMaxCalibrator") or not hasattr(trt.IBuilderConfig, "int8_calibrator"):
        raise RuntimeError(f"TensorRT {trt.__version__} does not expose the required INT8 calibration API")
    manifest = read_json("calibration/manifest.json")
    model = read_json("model.json")
    if not manifest["images"] or sha256(model["onnx_file"]) != manifest["onnx_sha256"]:
        raise ValueError("Expected listed representative images and the matching base ONNX")
    expected_name = model["inputs"][0]["name"]
    logger = trt.Logger(trt.Logger.INFO)
    builder = trt.Builder(logger)
    if not builder.platform_has_fast_int8:
        raise RuntimeError("TensorRT does not report fast INT8 on the selected device")
    network = builder.create_network(0)
    parser = trt.OnnxParser(network, logger)
    if not parser.parse_from_file(model["onnx_file"]):
        raise RuntimeError("\n".join(str(parser.get_error(i)) for i in range(parser.num_errors)))
    config = builder.create_builder_config()
    config.clear_flag(trt.BuilderFlag.TF32)
    config.set_flag(trt.BuilderFlag.FP16)
    config.set_flag(trt.BuilderFlag.INT8)
    config.profiling_verbosity = trt.ProfilingVerbosity.DETAILED
    config.set_memory_pool_limit(trt.MemoryPoolType.WORKSPACE, workspace_mib * 1024**2)
    config.builder_optimization_level = builder_level
    config.max_aux_streams = 0

    cudart, check_cuda = cuda_runtime()
    device_buffer = c.c_void_p()
    check_cuda(cudart.cudaSetDevice(0))
    check_cuda(cudart.cudaMalloc(c.byref(device_buffer), math.prod(SHAPE) * 4))
    cache_path = Path("calibration/int8.cache")

    class Calibrator(trt.IInt8MinMaxCalibrator):
        def __init__(self):
            super().__init__()
            self.images = iter(manifest["images"])
            self.batches = 0
            self.error = None

        def get_batch_size(self):
            return 1

        def get_batch(self, names):
            item = next(self.images, None)
            if item is None:
                return None
            try:
                if list(names) != [expected_name] or sha256(item["file"]) != item["sha256"]:
                    raise ValueError(f"Calibration input mismatch for {item['file']}")
                tensor, _ = preprocess(item["file"], item.get("region"), item.get("size"))
                check_cuda(cudart.cudaMemcpy(device_buffer, tensor.ctypes.data, tensor.nbytes, 1))
                self.batches += 1
                return [device_buffer.value]
            except (OSError, ValueError, RuntimeError) as exc:
                self.error = str(exc)
                return None

        def read_calibration_cache(self):
            return None

        def write_calibration_cache(self, cache):
            cache_path.write_bytes(cache)

    try:
        calibrator = Calibrator()
        config.int8_calibrator = calibrator
        plan = builder.build_serialized_network(network, config)
        if calibrator.error:
            raise RuntimeError(calibrator.error)
        cache_written = cache_path.is_file() and cache_path.stat().st_size > 0
        if plan is None or calibrator.batches != len(manifest["images"]) or not cache_written:
            raise RuntimeError(f"INT8 build/calibration incomplete ({calibrator.batches}/{len(manifest['images'])} images)")
        artifact("INT8", "engine").write_bytes(bytes(plan))
        manifest.update(batches_used=calibrator.batches, cache=str(cache_path),
                        cache_sha256=sha256(cache_path), tensorrt=trt.__version__)
        write_json("calibration/manifest.json", manifest)
        print(f"Calibrated {calibrator.batches} images. Cache written to {cache_path}.")
    finally:
        check_cuda(cudart.cudaFree(device_buffer))


def extract_detections(output, names, sample, confidence, iou, *, agnostic=False):
    import cv2
    import numpy as np

    rows = np.asarray(output, dtype=np.float32)[0].T
    if not np.isfinite(rows).all():
        raise ValueError("Engine output contains non-finite values")
    classes = rows[:, 4:].argmax(axis=1)
    scores = rows[:, 4:].max(axis=1)
    keep = (scores > confidence) & (rows[:, 2:4] > 0).all(axis=1)
    boxes, classes, scores = rows[keep, :4].copy(), classes[keep], scores[keep]
    boxes[:, :2] -= boxes[:, 2:] / 2
    indices = []
    if len(boxes):
        if agnostic:
            indices = cv2.dnn.NMSBoxes(boxes.tolist(), scores.tolist(), confidence, iou)
        else:
            indices = cv2.dnn.NMSBoxesBatched(boxes.tolist(), scores.tolist(), classes.tolist(), confidence, iou)
    detections = []
    top, left = sample["top_left"]
    height, width = sample["original_hw"]
    for index in np.asarray(indices, dtype=int).reshape(-1)[:300]:
        x, y, w, h = boxes[index]
        xyxy = (np.array([x, y, x + w, y + h]) - [left, top, left, top]) / sample["gain"]
        xyxy = xyxy.clip([0, 0, 0, 0], [width, height, width, height])
        detections.append({
            "class": names[str(classes[index])],
            "confidence": float(scores[index]), "xyxy_original_pixels": xyxy.round(2).tolist(),
        })
    return detections


def check_output(mode, confidence, iou):
    import numpy as np

    model = read_json("model.json")
    output = model["outputs"][0]
    raw = read_json(artifact(mode, "output.json"))
    values = next(tensor["values"] for tensor in raw if tensor["name"] == output["name"])
    sample = read_json("inputs/sources.json")["check"]
    tensor = np.asarray(values, dtype=np.float32).reshape(output["shape"])
    detections = extract_detections(tensor, model["classes"], sample, confidence, iou)
    write_json(artifact(mode, "check.json"), {
        "sample": sample["file"], "sample_sha256": sample["sha256"],
        "confidence_threshold": confidence, "iou_threshold": iou, "max_detections": 300,
        "output_finite": True, "counts": Counter(item["class"] for item in detections),
        "detections": detections,
    })


def scene_detections(frame, names, infer, roi, confidence, roi_confidence, iou):
    tensor, transform = preprocess_frame(frame)
    full = extract_detections(infer(tensor), names, transform, confidence, iou, agnostic=True)
    if roi["mode"] == "none":
        return full, False

    region_pixels, small_kind, is_button = deployment_regions()
    left, top, right, bottom = region_pixels(frame, roi["bounds"])

    def inside(item):
        x1, y1, x2, y2 = map(int, item["xyxy_original_pixels"])
        return left <= (x1 + x2) / 2 < right and top <= (y1 + y2) / 2 < bottom

    if roi["mode"] == "button" and any(is_button(item["class"]) and inside(item) for item in full):
        return full, False
    crop, transform = preprocess_frame(frame[top:bottom, left:right])
    regional = extract_detections(infer(crop), names, transform, roi_confidence, iou, agnostic=True)
    if roi["mode"] == "small_parts":
        full = [item for item in full if not (small_kind(item["class"]) and inside(item))]
        regional = [
            item for item in regional if small_kind(item["class"])
            and 0 < int(item["xyxy_original_pixels"][0]) < int(item["xyxy_original_pixels"][2]) < right - left
            and 0 < int(item["xyxy_original_pixels"][1]) < int(item["xyxy_original_pixels"][3]) < bottom - top
        ]
    else:
        regional = [item for item in regional if is_button(item["class"])]
    for item in regional:
        item["xyxy_original_pixels"] = [round(value + offset, 2) for value, offset in
                                         zip(item["xyxy_original_pixels"], (left, top, left, top))]
    return full + regional, True


def evaluate_engine(mode, confidence, roi_confidence, iou):
    import ctypes as c
    import numpy as np
    import tensorrt as trt
    from capture_int8_images import key_for_label

    dataset = read_json("validation/dataset.json")
    model = read_json("model.json")
    info = read_json(artifact(mode, "io.json"))
    input_spec, output_spec = (next(t for t in info["tensors"] if t["mode"] == direction)
                               for direction in ("input", "output"))
    logger = trt.Logger(trt.Logger.WARNING)
    runtime = trt.Runtime(logger)
    engine = runtime.deserialize_cuda_engine(artifact(mode, "engine").read_bytes())
    context = engine.create_execution_context() if engine is not None else None
    if context is None:
        raise RuntimeError(f"Cannot create {mode} validation context")

    api, check = cuda_runtime()
    check(api.cudaSetDevice(0))
    stream = c.c_void_p()
    check(api.cudaStreamCreate(c.byref(stream)))
    buffers = {}
    output = np.empty(output_spec["shape"], dtype=output_spec["dtype"])

    def infer(tensor):
        inputs = np.ascontiguousarray(tensor, dtype=input_spec["dtype"])
        check(api.cudaMemcpyAsync(buffers["input"], inputs.ctypes.data, inputs.nbytes, 1, stream))
        if not context.execute_async_v3(stream.value):
            raise RuntimeError(f"{mode} execution failed")
        check(api.cudaMemcpyAsync(output.ctypes.data, buffers["output"], output.nbytes, 2, stream))
        check(api.cudaStreamSynchronize(stream))
        return output

    try:
        for spec in (input_spec, output_spec):
            pointer = c.c_void_p()
            size = math.prod(spec["shape"]) * np.dtype(spec["dtype"]).itemsize
            check(api.cudaMalloc(c.byref(pointer), size))
            buffers[spec["mode"]] = pointer
            if not context.set_tensor_address(spec["name"], pointer.value):
                raise RuntimeError(f"Cannot bind {spec['name']} for {mode}")
        log = Path("validation") / f"{mode.lower()}.jsonl"
        with log.open("w", encoding="utf-8") as handle:
            for item in dataset["images"]:
                if sha256(item["file"]) != item["sha256"]:
                    raise ValueError(f"Validation image changed: {item['file']}")
                frame = read_image(item["file"], item["size"])
                detections, used_roi = scene_detections(
                    frame, model["classes"], infer, dataset["roi"], confidence, roi_confidence, iou,
                )
                actual = Counter(item["expected_counts"])
                predicted = Counter(key_for_label(detection["class"]) for detection in detections)
                result = item | {
                    "detected_counts": dict(predicted), "missing": dict(actual - predicted), "extra": dict(predicted - actual),
                    "exact_match": predicted == actual, "roi_executed": used_roi, "detections": detections,
                }
                print(json.dumps(result, ensure_ascii=False), file=handle, flush=True)
        print(f"{mode} processed {len(dataset['images'])} validation scenes. {log}")
    finally:
        check(api.cudaStreamSynchronize(stream))
        for pointer in buffers.values():
            check(api.cudaFree(pointer))
        check(api.cudaStreamDestroy(stream))


class Run:
    def __init__(self):
        stamp = datetime.now(KST).strftime("%Y%m%d_%H%M%S_KST")
        self.path = HERE / "runs" / f"{stamp}_{os.getpid()}"
        for directory in ("engines", "inputs", "logs", "timings", "calibration", "tmp"):
            (self.path / directory).mkdir(parents=True)
        settings = {
            "TZ": "Asia/Seoul", "LC_ALL": "C", "PYTHONUNBUFFERED": "1", "YOLO_AUTOINSTALL": "false",
            "CUDA_MODULE_LOADING": "LAZY",
            "YOLO_CONFIG_DIR": str(self.path / "tmp/ultralytics"),
            "MPLCONFIGDIR": str(self.path / "tmp/matplotlib"),
            "CUDA_CACHE_PATH": str(self.path / "tmp/cuda_cache"),
            "TMPDIR": str(self.path / "tmp"), "OMP_NUM_THREADS": "2", "OPENBLAS_NUM_THREADS": "1",
        }
        self.env = os.environ | settings
        self.commands = self.path / "commands.sh"
        self.commands.write_text(
            "#!/bin/sh\n" + shlex.join(["cd", str(self.path)]) + "\n"
            + "".join(f"export {key}={shlex.quote(value)}\n" for key, value in settings.items()),
            encoding="utf-8",
        )
        self.worker = [sys.executable, str(Path(__file__).resolve()), "--worker"]

    def record(self, command, log, operator=">"):
        with self.commands.open("a", encoding="utf-8") as handle:
            handle.write(f"{shlex.join(map(str, command))} {operator} {shlex.quote(str(log))} 2>&1\n")

    def execute(self, command, log, *, append=False):
        self.record(command, log, ">>" if append else ">")
        start = monotonic()
        with (self.path / log).open("a" if append else "w", encoding="utf-8") as handle:
            print(f"\n[{timestamp()}] {shlex.join(map(str, command))}", file=handle, flush=True)
            try:
                code = subprocess.run(command, cwd=self.path, env=self.env, stdout=handle,
                                      stderr=subprocess.STDOUT, check=False).returncode
            except FileNotFoundError as exc:
                print(exc, file=handle)
                code = 127
            elapsed = monotonic() - start
            print(f"[{timestamp()}] exit={code} wall_seconds={elapsed:.3f}", file=handle)
        return code, round(elapsed, 3)

    def require(self, command, log):
        code, elapsed = self.execute(command, log)
        if code:
            raise RuntimeError(f"Exit {code}, see {log}")
        return elapsed

    def gpu_clients(self, log):
        devices = sorted(Path("/dev/nvgpu/igpu0").glob("*")) + sorted(Path("/dev/dri").glob("renderD*"))
        devices += [Path(name) for name in (
            "/dev/nvhost-gpu", "/dev/nvhost-ctrl-gpu", "/dev/nvidia0", "/dev/nvidiactl", "/dev/nvidia-modeset",
        ) if Path(name).exists()]
        if not devices or not shutil.which("fuser"):
            return {}
        command = ["fuser", "-v", *devices]
        self.record(command, log, ">>")
        result = subprocess.run(command, env=self.env, cwd=self.path, text=True, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, check=False)
        with (self.path / log).open("a", encoding="utf-8") as handle:
            print(f"[{timestamp()}] {shlex.join(map(str, command))}\n{result.stdout}", file=handle)
        return {int(pid): comm for pid, comm in re.findall(r"\s(\d+)\s+[.A-Za-z]{5}\s+(\S+)\s*$",
                                                           result.stdout, re.MULTILINE)}

    def time_engine(self, command, timing_log, load_log):
        clients = self.gpu_clients(load_log)
        monitor = ["tegrastats", "--interval", "1000"]
        monitor_log = load_log.with_suffix(".tegrastats.log")
        self.record(command, timing_log)
        with (self.path / timing_log).open("w", encoding="utf-8") as timing, \
                (self.path / monitor_log).open("w", encoding="utf-8") as telemetry:
            process = subprocess.Popen(command, cwd=self.path, env=self.env, stdout=timing,
                                       stderr=subprocess.STDOUT)
            sampler = None
            try:
                if shutil.which(monitor[0]):
                    with self.commands.open("a", encoding="utf-8") as handle:
                        handle.write(f"# During the command above: {shlex.join(monitor)} > {monitor_log}\n")
                    sampler = subprocess.Popen(monitor, cwd=self.path, env=self.env, stdout=telemetry,
                                               stderr=subprocess.STDOUT)
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    clients.update(self.gpu_clients(load_log))
                code = process.wait()
            finally:
                if sampler is not None:
                    sampler.terminate()
                    sampler.wait(timeout=5)
                if process.poll() is None:
                    process.terminate()
                    process.wait(timeout=5)
        clients.update(self.gpu_clients(load_log))
        clients.pop(process.pid, None)
        return code, " | ".join(f"{name} ({pid})" for pid, name in sorted(clients.items()))


def environment(run, trtexec):
    log = Path("logs/environment.log")
    device = Path("/proc/device-tree/model")
    release_file = Path("/etc/nv_tegra_release")
    release = release_file.read_text().splitlines()[0] if release_file.is_file() else None
    l4t_match = re.search(r"# R(\d+) \(release\), REVISION: ([\d.]+)", release or "")
    l4t = ".".join(l4t_match.groups()) if l4t_match else None
    packages = {}
    for name in ("ultralytics", "onnx", "torch", "torchvision", "opencv-python", "numpy"):
        try:
            packages[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            packages[name] = "unavailable"
    write_json(run.path / "environment.json", {
        "time_kst": timestamp(), "hostname": socket.gethostname(), "project": str(PROJECT),
        "device_tree_model": device.read_bytes().decode().strip("\0") if device.exists() else None,
        "l4t_release": l4t,
        "jetpack_for_l4t": "6.2.1 per NVIDIA JetPack archive" if l4t == "36.4.4" else None,
        "kernel": list(os.uname()), "python": sys.version, "python_path": sys.executable,
        "venv": sys.prefix, "packages": packages, "trtexec": trtexec,
        "cuda_visible_devices": os.environ.get("CUDA_VISIBLE_DEVICES"),
    })
    probes = (
        ["cat", "/etc/nv_tegra_release"],
        ["dpkg-query", "-W", "-f=${Package}\t${Version}\n", "nvidia-jetpack*", "nvidia-l4t-core",
         "cuda-toolkit-12-6", "libnvinfer10", "libnvinfer-bin", "python3-libnvinfer"],
        ["nvcc", "--version"],
        [sys.executable, "-c", "import tensorrt; print(tensorrt.__version__)"],
        ["nvpmodel", "-q"],
        ["nvidia-smi"],
        ["free", "-h"],
        ["ps", "-eo", "pid,ppid,user,comm,stat,pcpu,rss", "--sort=-rss"],
    )
    for probe in probes:
        run.execute(probe, log, append=True)
    run.gpu_clients(log)
    run.execute(["timeout", "5s", "tegrastats", "--interval", "1000"], Path("logs/gpu_idle_initial.log"))
    run.require([trtexec, "--help"], Path("logs/trtexec_help.log"))


def stage_inputs(run, args):
    records = {}
    for role, image, source in (
        ("timing", args.image, args.image_source),
        ("check", args.check_image or args.image, args.check_source or (args.image_source if not args.check_image else None)),
    ):
        image = image.resolve(strict=True)
        target = Path("inputs") / f"{role}{image.suffix.lower()}"
        shutil.copyfile(image, run.path / target)
        records[role] = {"file": str(target), "source_file": str(image), "source": source or str(image),
                         "sha256": sha256(run.path / target)}
    write_json(run.path / "inputs/sources.json", records)


def stage_validation_manifest(run, manifest):
    manifest = manifest.resolve(strict=True)
    images = read_json(manifest)["images"]
    if not images:
        raise ValueError("The validation manifest is empty")
    path = run.path / "validation"
    (path / "images").mkdir(parents=True)
    staged, ids, hashes = [], set(), set()
    for number, item in enumerate(images, 1):
        original = (manifest.parent / item["file"]).resolve(strict=True)
        if (original.suffix.lower() not in IMAGE_SUFFIXES or item["shot_id"] in ids
                or item["sha256"] in hashes or sha256(original) != item["sha256"]):
            raise ValueError(f"Invalid or duplicate validation image: {original}")
        counts = item["expected_counts"]
        if not isinstance(counts, dict) or any(type(count) is not int or count < 1 for count in counts.values()):
            raise ValueError(f"Expected positive per-class counts: {original}")
        ids.add(item["shot_id"])
        hashes.add(item["sha256"])
        target = Path("validation/images") / f"{number:05d}{original.suffix.lower()}"
        shutil.copyfile(original, run.path / target)
        staged.append(item | {"file": str(target)})
    write_json(path / "dataset.json", {"roi": {"mode": "none"}, "image_count": len(staged), "images": staged})


def stage_replay(run, source):
    source = source.resolve(strict=True)
    model = read_json(source / "model.json")
    records = read_json(source / "inputs/sources.json")
    verified_files = [(source / model["onnx_file"], Path("engines/base.onnx"), model["onnx_sha256"])]
    for item in records.values():
        for file_key, hash_key in (("file", "sha256"), ("preprocessed", "preprocessed_sha256")):
            path = Path(item[file_key])
            if path.parent != Path("inputs"):
                raise ValueError(f"Expected an input saved in the source run: {path}")
            verified_files.append((source / path, path, item[hash_key]))
    for original, relative_path, digest in verified_files:
        destination = run.path / relative_path
        shutil.copyfile(original, destination)
        if sha256(destination) != digest:
            raise ValueError(f"Checksum mismatch for {original}")
    model.update(onnx_file="engines/base.onnx", weights_file=str(source / model["weights_file"]),
                 replayed_from=str(source))
    write_json(run.path / "model.json", model)
    write_json(run.path / "inputs/sources.json", records)
    return source


def stage_calibration(run, args):
    manifest_path = run.path / "calibration/manifest.json"
    source = args.calibration_dir.resolve() if args.calibration_dir else None
    info = {
        "method": INT8_METHOD, "source_dir": str(source) if source else None,
        "source": args.calibration_source or (str(source) if source else None),
        "onnx_sha256": read_json(run.path / "model.json")["onnx_sha256"],
        "batch": 1, "image_count": 0, "images": [],
    }
    if source is None or not source.is_dir():
        info.update(status="skipped_no_calibration", reason=NO_CALIBRATION)
        write_json(manifest_path, info)
        return info
    reserved = {item["sha256"] for item in read_json(run.path / "inputs/sources.json").values()}
    validation = run.path / "validation/dataset.json"
    if validation.is_file():
        reserved.update(item["sha256"] for item in read_json(validation)["images"])
    candidates = sorted(path for path in source.rglob("*") if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES)
    seen = set()
    duplicate_count = 0
    for path in candidates:
        digest = sha256(path)
        if digest in reserved:
            raise ValueError(f"Calibration overlaps an evaluation or timing image: {path}")
        if digest in seen:
            duplicate_count += 1
            continue
        seen.add(digest)
        target = Path("calibration/images") / path.relative_to(source)
        (run.path / target).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, run.path / target)
        info["images"].append({"source_file": str(path), "file": str(target), "sha256": digest})
    info.update(image_count=len(seen), exact_duplicates_removed=duplicate_count)
    if not seen:
        info.update(status="skipped_no_calibration", reason=NO_CALIBRATION)
    write_json(manifest_path, info)
    return info


def parse_timing(log, raw):
    content = log.read_text(encoding="utf-8", errors="replace")
    timing = re.search(r"Timing trace has (\d+) queries over ([\d.]+) s", content)
    compute = re.search(r"\] GPU Compute Time: ([^\n]+)", content)
    if timing is None or compute is None or "Using values loaded from" not in content:
        raise ValueError("Expected fixed input, the post-warmup trace and GPU Compute Time in trtexec output")
    count, duration = int(timing[1]), float(timing[2])
    trace = read_json(raw)
    if count < ITERATIONS or duration < 10 or count != len(trace):
        raise ValueError(f"Timing requires at least 200 queries and 10 s, with matching raw trace ({count}, {duration}, {len(trace)})")
    stats = {"iterations": count, "measurement_seconds": duration}
    for field, label in zip(METRICS, ("mean", "median", r"percentile\(95%\)")):
        match = re.search(label + r"\s*=\s*([\d.eE+-]+) ms", compute[1])
        if match is None or not float(match[1]) > 0:
            raise ValueError(f"Missing or invalid GPU Compute Time {field}")
        stats[field + "_ms"] = float(match[1])
    return stats


def save_summary(run, rows):
    baselines = {row["repeat"]: row for row in rows if row["precision"] == "FP32" and row["status"] == "measured"}
    temporary = run.path / "summary.csv.tmp"
    with temporary.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for row in rows:
            result = row.copy()
            if row["status"] == "measured" and row["repeat"] in baselines:
                for field in METRICS:
                    key = field + "_ms"
                    result[field + "_speedup_vs_fp32"] = format(baselines[row["repeat"]][key] / row[key], ".6f")
            writer.writerow(result)
    temporary.replace(run.path / "summary.csv")


def build_and_inspect(run, args, trtexec, mode, row):
    if mode == "INT8":
        command = [*run.worker, "calibrate", str(args.workspace_mib), str(args.builder_level)]
        if args.captured_int8:
            command = ["/bin/sh", "-c", 'printf "%s\\n" 800 > /proc/self/oom_score_adj && exec "$@"',
                       "labmate-int8", *command]
    else:
        command = [
            trtexec, "--device=0", "--onnx=engines/base.onnx", f"--saveEngine={artifact(mode, 'engine')}",
            "--skipInference", "--noTF32", "--maxAuxStreams=0", "--profilingVerbosity=detailed",
            f"--memPoolSize=workspace:{args.workspace_mib}", f"--builderOptimizationLevel={args.builder_level}",
        ]
        if mode == "FP16":
            command.append("--fp16")
    log = Path(f"logs/build_{mode.lower()}.log")
    row["build_log"] = str(log)
    row["build_seconds"] = run.require(command, log)
    return inspect_for_timing(run, mode, row)


def inspect_for_timing(run, mode, row):
    row["engine_bytes"] = (run.path / artifact(mode, "engine")).stat().st_size
    run.require([*run.worker, "inspect", mode], Path(f"logs/inspect_{mode.lower()}.log"))
    row["layer_info"] = str(artifact(mode, "layers.json"))
    info = read_json(run.path / artifact(mode, "io.json"))
    if mode == "INT8" and not any(re.search(r"\bint8\b", fmt, re.I) for fmt in info["layers_by_io_format"]):
        raise RuntimeError("The calibrated engine inspector did not report any INT8 layer I/O")
    return info


def load_command(trtexec, mode, info, role):
    name = next(tensor["name"] for tensor in info["tensors"] if tensor["mode"] == "input")
    return [trtexec, f"--loadEngine={artifact(mode, 'engine')}", "--device=0", "--infStreams=1",
            f"--loadInputs={name}:{info['inputs'][role]['file']}"]


def measure(run, trtexec, info, row, repeat):
    mode = row["precision"]
    stem = f"{mode.lower()}_r{repeat}"
    timing_log, raw, load_log = Path(f"logs/{stem}.log"), Path(f"timings/{stem}.json"), Path(f"logs/{stem}.gpu.log")
    row.update(repeat=repeat, timing_log=str(timing_log), raw_timing=str(raw), load_log=str(load_log))
    command = [
        *load_command(trtexec, mode, info, "timing"), "--noDataTransfers",
        f"--warmUp={WARMUP_MS}", f"--duration={DURATION_S}", f"--iterations={ITERATIONS}",
        "--percentile=95", f"--exportTimes={raw}",
    ]
    code, row["gpu_clients"] = run.time_engine(command, timing_log, load_log)
    if code:
        raise RuntimeError(f"trtexec exit {code}, see {timing_log}")
    row.update(parse_timing(run.path / timing_log, run.path / raw), status="measured")


def sanity(run, args, trtexec, mode, info):
    raw = artifact(mode, "output.json")
    command = [
        *load_command(trtexec, mode, info, "check"), "--warmUp=0", "--duration=0", "--iterations=1",
        f"--exportOutput={raw}",
    ]
    run.require(command, Path(f"logs/output_{mode.lower()}.log"))
    run.require([*run.worker, "check", mode, str(args.conf), str(args.iou)], Path(f"logs/check_{mode.lower()}.log"))
    result = artifact(mode, "check.json")
    counts = read_json(run.path / result)["counts"]
    return ", ".join(f"{key}={value}" for key, value in sorted(counts.items())) or "0 detections", str(result)


def stage_captured_sets(run):
    from capture_int8_images import ENGINE_RUN, TOTALS, WEIGHTS, label_map, parse_roi, read_captures, read_counts

    source = stage_replay(run, ENGINE_RUN)
    model = read_json(run.path / "model.json")
    plan_path = HERE / "calibration/capture_plan.json"
    if not plan_path.is_file():
        raise ValueError("Finish the guided calibration and validation captures first.")
    with (HERE / ".capture.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("Close the capture tool before checking the completed sets.") from None
        plan = read_json(plan_path)
        if (plan["weights_sha256"] != model["weights_sha256"] or sha256(WEIGHTS) != model["weights_sha256"]
                or plan["onnx_sha256"] != model["onnx_sha256"] or plan["labels"] != label_map(model)):
            raise ValueError("The capture plan does not match the recovered model.")
        roi = plan["roi"]
        if roi["mode"] != "none":
            if roi["mode"] not in {"small_parts", "button"}:
                raise ValueError("Unknown capture ROI mode.")
            roi = parse_roi(roi["mode"], roi["bounds"])
        sets = {split: read_captures(HERE, plan, split) for split in TOTALS}
        for split, items in sets.items():
            if len(items) != TOTALS[split]:
                raise ValueError(f"{split} contains {len(items)}/{TOTALS[split]} verified original images.")
        combined = sets["calibration"] + sets["validation"]
        hashes = {image["sha256"] for image in combined}
        reserved = {item["sha256"] for item in read_json(run.path / "inputs/sources.json").values()}
        if len(hashes) != len(combined) or hashes & reserved:
            raise ValueError("Duplicate originals within a split, across splits or with the fixed benchmark images.")

        bundle_labels = read_json(HERE / "validation/bundle_counts.json")
        for item in sets["validation"]:
            expected = item["expected_counts"]
            key = f"{item['scene']}_B{item['bundle']:02d}"
            if (not isinstance(expected, dict) or bundle_labels.get(key) != expected
                    or read_counts(json.dumps(expected), plan["labels"], plan["inventory"]) != expected):
                raise ValueError(f"Invalid confirmed validation quantities for {item['shot_id']}")
        for split, items in sets.items():
            for item in items:
                original = HERE / item["file"]
                target = Path(split) / "images" / original.name
                (run.path / target).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(original, run.path / target)
                if sha256(run.path / target) != item["sha256"]:
                    raise ValueError(f"Image changed while staging: {original}")
                item.update(source_file=str(original), file=str(target))
        shutil.copyfile(plan_path, run.path / "calibration/capture_plan.json")

    full = [item | {"view": "full"} for item in sets["calibration"]]
    crops = [item | {"view": "roi", "region": roi["bounds"]} for item in full] if roi["mode"] != "none" else []
    write_json(run.path / "calibration/manifest.json", {
        "method": INT8_METHOD, "onnx_sha256": model["onnx_sha256"], "batch": 1,
        "source_originals": len(full), "image_count": len(full) + len(crops),
        "full_frame_inputs": len(full), "roi_inputs": len(crops), "roi": roi,
        "images": full + crops,
    })
    write_json(run.path / "validation/dataset.json", {
        "roi": roi, "image_count": len(sets["validation"]), "images": sets["validation"],
        "disjoint_verified": True,
    })
    print(f"Verified {len(full)} calibration originals, {len(crops)} ROI inputs and {len(sets['validation'])} independent validation scenes.")
    return source


def stage_fp32_fp16_reference(run, source):
    metadata = read_json(CAPTURE_BASELINE / "run.json")
    settings = (metadata["warmup_ms"], metadata["duration_s"], metadata["minimum_iterations"], metadata["repeats"],
                metadata["streams"], metadata["max_aux_streams"], metadata["cuda_graph"], metadata["data_transfers_during_timing"])
    if settings != (WARMUP_MS, DURATION_S, ITERATIONS, REPEATS, 1, 0, False, False):
        raise ValueError("The FP32/FP16 reference timing settings differ.")
    ref_model = read_json(CAPTURE_BASELINE / "model.json")
    ref_input = read_json(CAPTURE_BASELINE / "inputs/sources.json")["timing"]
    model = read_json(run.path / "model.json")
    timing = read_json(run.path / "inputs/sources.json")["timing"]
    if ref_model["onnx_sha256"] != model["onnx_sha256"] or ref_input["preprocessed_sha256"] != timing["preprocessed_sha256"]:
        raise ValueError("The FP32/FP16 reference used a different ONNX or fixed timing input.")
    replayed = read_json(CAPTURE_BASELINE / "replay.json")
    for mode in ("FP32", "FP16"):
        plan = artifact(mode, "engine")
        if sha256(source / plan) != replayed["engines"][mode]["sha256"]:
            raise ValueError(f"{mode} engine differs from the timed reference.")
        shutil.copyfile(source / plan, run.path / plan)
    with (CAPTURE_BASELINE / "summary.csv").open(newline="", encoding="utf-8") as handle:
        rows = [row for row in csv.DictReader(handle) if row["precision"] in {"FP32", "FP16"} and row["status"] == "measured"]
    required = {(mode, repeat) for mode in ("FP32", "FP16") for repeat in range(1, REPEATS + 1)}
    if len(rows) != len(required) or {(row["precision"], int(row["repeat"])) for row in rows} != required:
        raise ValueError("The FP32/FP16 reference must contain 3 completed repeats per precision.")
    for row in rows:
        row["repeat"] = int(row["repeat"])
        for metric in METRICS:
            row[metric + "_ms"] = float(row[metric + "_ms"])
        for key in ("timing_log", "raw_timing", "layer_info", "check_result", "load_log"):
            if row.get(key):
                row[key] = str(CAPTURE_BASELINE / row[key])
    shutil.copyfile(CAPTURE_BASELINE / "summary.csv", run.path / "baseline_summary.csv")
    return rows


def compare_captured(run, args, trtexec):
    rows = []
    try:
        source = stage_captured_sets(run)
        rows.extend(stage_fp32_fp16_reference(run, source))
        environment(run, trtexec)
    except (OSError, ValueError, RuntimeError, KeyError) as exc:
        save_summary(run, rows + [{"precision": "INT8", "status": "setup_failed", "reason": str(exc)}])
        print(str(exc), file=sys.stderr)
        return 1

    started = int(datetime.now(KST).timestamp())
    int8 = {"precision": "INT8", "status": "build_failed"}
    run.execute(["free", "-h"], Path("logs/memory_before_int8.log"))
    print("Building and calibrating INT8", flush=True)
    try:
        info = build_and_inspect(run, args, trtexec, "INT8", int8)
    except (OSError, ValueError, RuntimeError) as exc:
        int8["reason"] = str(exc)
        save_summary(run, rows + [int8])
        print(str(exc), file=sys.stderr)
        return 1
    finally:
        run.execute(["free", "-h"], Path("logs/memory_after_int8.log"))
        run.execute(["journalctl", "-k", "--since", f"@{started}", "--no-pager",
                     "--grep", "oom-kill:|Out of memory: Killed process|oom_reaper"], Path("logs/kernel_int8.log"))
    for repeat in range(1, REPEATS + 1):
        row = int8 | {"status": "timing_failed"}
        print(f"Timing INT8 ({repeat}/{REPEATS})", flush=True)
        try:
            measure(run, trtexec, info, row, repeat)
        except (OSError, ValueError, RuntimeError) as exc:
            row["reason"] = str(exc)
        rows.append(row)
        save_summary(run, rows)

    return validation_results(run, args, rows, MODES, inspect_reference=True)


def validation_results(run, args, rows, modes, inspect_reference=False):
    validation = []
    for mode in modes:
        result = {"precision": mode}
        try:
            if inspect_reference and mode != "INT8":
                inspect_for_timing(run, mode, {})
            print(f"Validating {mode} scene counts", flush=True)
            run.require([*run.worker, "evaluate", mode, str(args.conf), str(args.roi_conf), str(args.iou)],
                        Path(f"logs/validation_{mode.lower()}.log"))
            cases = Path("validation") / f"{mode.lower()}.jsonl"
            lines = [json.loads(line) for line in (run.path / cases).read_text().splitlines()]
            expected = read_json(run.path / "validation/dataset.json")["image_count"]
            if len(lines) != expected:
                raise ValueError(f"Only {len(lines)}/{expected} validation scenes completed.")
            matches = sum(item["exact_match"] for item in lines)
            result.update(status="completed", scenes=expected, exact_matches=matches,
                          count_match_rate=matches / expected, detail_log=str(cases),
                          roi_executions=sum(item["roi_executed"] for item in lines))
        except (OSError, ValueError, RuntimeError) as exc:
            result.update(status="failed", reason=str(exc))
        validation.append(result)
        with (run.path / "validation/summary.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, ("precision", "status", "reason", "scenes", "exact_matches",
                                             "count_match_rate", "roi_executions", "detail_log"))
            writer.writeheader()
            writer.writerows(validation)
        for row in rows:
            if row["precision"] == mode:
                row["output_check"] = (f"{result['exact_matches']}/{result['scenes']} exact count matches"
                                       if result["status"] == "completed" else result["reason"])
        save_summary(run, rows)
    print(f"Timing {run.path / 'summary.csv'} · scene counts {run.path / 'validation/summary.csv'}", flush=True)
    return int(any(row["status"] != "measured" for row in rows) or any(row["status"] != "completed" for row in validation))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--weights", type=Path, help="Checkpoint for a new export (default: circuitcoach-yolo26n.pt)")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--image", type=Path, help="Fixed timing image for new engines")
    source.add_argument("--measure-fp-engines-from", type=Path,
                        help="Reuse FP32/FP16 engine and image files from a previous run on this Jetson")
    source.add_argument("--captured-int8", action="store_true",
                        help="Build INT8 on the recovered ONNX and compare completed guided capture sets")
    parser.add_argument("--image-source", help="Provenance of the timing image")
    parser.add_argument("--check-image", type=Path, help="Calibration-excluded image for detection counts")
    parser.add_argument("--check-source", help="Provenance of the check image")
    parser.add_argument("--validation-manifest", type=Path, help="Independent images with reviewed per-class counts")
    parser.add_argument("--calibration-dir", type=Path, help="Representative return-camera images for INT8 PTQ")
    parser.add_argument("--calibration-source", help="Collection details for the calibration images")
    parser.add_argument("--trtexec", default=shutil.which("trtexec") or "/usr/src/tensorrt/bin/trtexec")
    parser.add_argument("--workspace-mib", type=int, help="Builder workspace (default 128 for captured INT8, otherwise 256)")
    parser.add_argument("--builder-level", type=int, choices=range(6), help="Builder level (default 0 for captured INT8, otherwise 3)")
    parser.add_argument("--conf", type=float, help="Validation confidence (default 0.40 for captured INT8, otherwise 0.25)")
    parser.add_argument("--roi-conf", type=float, default=0.25, help="Confidence for captured ROI validation")
    parser.add_argument("--iou", type=float, default=0.70)
    args = parser.parse_args()
    if args.workspace_mib is None:
        args.workspace_mib = 128 if args.captured_int8 else 256
    if args.builder_level is None:
        args.builder_level = 0 if args.captured_int8 else 3
    if args.conf is None:
        args.conf = 0.40 if args.captured_int8 else 0.25
    if args.workspace_mib < 1 or not all(0 < value < 1 for value in (args.conf, args.roi_conf, args.iou)):
        parser.error("Expected positive workspace and confidence/IoU thresholds between zero and one")
    if args.measure_fp_engines_from or args.captured_int8:
        if any((args.weights, args.image_source, args.check_image, args.check_source, args.validation_manifest,
                args.calibration_dir, args.calibration_source)):
            parser.error("Replay and guided INT8 use the source run's checkpoint and fixed timing input")
    else:
        args.weights = args.weights or PROJECT / "models/circuitcoach-yolo26n.pt"
        if not args.weights.is_file() or args.weights.suffix.lower() != ".pt":
            parser.error(f"Weights must be an existing .pt checkpoint: {args.weights}")
    for path in (args.image, args.check_image):
        if path is not None and (not path.is_file() or path.suffix.lower() not in IMAGE_SUFFIXES):
            parser.error(f"Expected a local image file: {path}")
    if args.calibration_dir and not args.check_image:
        parser.error("Specify a separate calibration-excluded sample with --check-image")
    trtexec = str(Path(shutil.which(args.trtexec) or args.trtexec).resolve())

    with (HERE / ".run.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.error("Another benchmark is running in this directory")
        return benchmark(args, trtexec)


def benchmark(args, trtexec):
    run = Run()
    print(f"Run directory: {run.path}", flush=True)
    write_json(run.path / "run.json", {
        "start": timestamp(), "cwd_at_invocation": str(Path.cwd()),
        "invocation": shlex.join([sys.executable, str(Path(__file__).resolve()), *sys.argv[1:]]),
        "script_sha256": sha256(__file__), "settings": {key: str(v) if isinstance(v, Path) else v for key, v in vars(args).items()},
        "device": 0, "warmup_ms": WARMUP_MS, "duration_s": DURATION_S, "minimum_iterations": ITERATIONS,
        "repeats": REPEATS, "streams": 1, "max_aux_streams": 0, "data_transfers_during_timing": False,
        "cuda_graph": False, "tf32": False,
        "preprocessing": "OpenCV centered 640x640 letterbox (linear, 114), BGR->RGB, NCHW float32 / 255",
    })
    if args.captured_int8:
        return compare_captured(run, args, trtexec)
    rows = []
    built = {}
    replay = None
    try:
        environment(run, trtexec)
        if args.measure_fp_engines_from:
            replay = stage_replay(run, args.measure_fp_engines_from)
        else:
            stage_inputs(run, args)
            if args.validation_manifest:
                stage_validation_manifest(run, args.validation_manifest)
            weights = Path("engines/checkpoint.pt")
            shutil.copyfile(args.weights, run.path / weights)
            run.require([*run.worker, "export", str(weights)], Path("logs/export.log"))
    except (OSError, ValueError, RuntimeError, KeyError) as exc:
        rows.extend({"precision": mode, "status": "setup_failed", "reason": str(exc)} for mode in MODES)
        save_summary(run, rows)
        print(str(exc), file=sys.stderr)
        return 1

    engine_hashes = {}
    for mode in MODES:
        row = {"precision": mode, "status": "load_failed" if replay else "build_failed"}
        if mode == "INT8":
            if replay:
                status = "skipped_no_calibration"
                reason = NO_CALIBRATION
                if (replay / artifact(mode, "engine")).is_file():
                    status, reason = "not_in_fp_replay", "FP32/FP16 engine replay"
                row.update(status=status, reason=reason)
                rows.append(row)
                continue
            try:
                calibration = stage_calibration(run, args)
            except (OSError, ValueError) as exc:
                row.update(status="calibration_failed", reason=str(exc))
                rows.append(row)
                continue
            if calibration["image_count"] == 0:
                row.update(status=calibration["status"], reason=calibration["reason"])
                rows.append(row)
                continue
        try:
            if replay:
                engine_path = artifact(mode, "engine")
                source_engine = replay / engine_path
                digest = sha256(source_engine)
                shutil.copyfile(source_engine, run.path / engine_path)
                if sha256(run.path / engine_path) != digest:
                    raise ValueError(f"Checksum mismatch for {source_engine}")
                engine_hashes[mode] = {"source": str(source_engine), "sha256": digest}
                info = inspect_for_timing(run, mode, row)
            else:
                print(f"Building {mode}", flush=True)
                info = build_and_inspect(run, args, trtexec, mode, row)
        except (OSError, ValueError, RuntimeError) as exc:
            row["reason"] = str(exc)
            rows.append(row)
        else:
            built[mode] = (row, info)
    if replay:
        write_json(run.path / "replay.json", {"source_run": str(replay), "engines": engine_hashes})
    save_summary(run, rows)

    if built:
        run.gpu_clients(Path("logs/gpu_before_timing.log"))
        run.execute(["timeout", "5s", "tegrastats", "--interval", "1000"], Path("logs/gpu_idle_before_timing.log"))
    modes = list(built)
    for repeat in range(1, REPEATS + 1):
        # Reverse the starting order in the middle round to limit clock/thermal ordering effects.
        order = modes if repeat % 2 else modes[::-1]
        for mode in order:
            template, info = built[mode]
            row = template | {"status": "timing_failed"}
            print(f"Timing {mode} ({repeat}/{REPEATS})", flush=True)
            try:
                measure(run, trtexec, info, row, repeat)
            except (OSError, ValueError, RuntimeError) as exc:
                row["reason"] = str(exc)
            rows.append(row)
            save_summary(run, rows)
    if built:
        run.gpu_clients(Path("logs/gpu_after_timing.log"))
        run.execute(["timeout", "5s", "tegrastats", "--interval", "1000"], Path("logs/gpu_idle_after_timing.log"))

    check_failed = False
    for mode, (_, info) in built.items():
        try:
            result, check_path = sanity(run, args, trtexec, mode, info)
        except (OSError, ValueError, RuntimeError) as exc:
            result, check_path = f"Check failed: {exc}", ""
            check_failed = True
        for row in rows:
            if row["precision"] == mode:
                row.update(output_check=result, check_result=check_path)
    rows.sort(key=lambda row: (MODES.index(row["precision"]), row.get("repeat", 0)))
    save_summary(run, rows)
    print(f"Summary: {run.path / 'summary.csv'}", flush=True)
    if args.validation_manifest and built:
        return max(int(check_failed), validation_results(run, args, rows, tuple(built)))
    return int(check_failed or any(
        row["status"] not in {"measured", "skipped_no_calibration", "not_in_fp_replay"} for row in rows
    ))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        task, *arguments = sys.argv[2:]
        if task == "export":
            export_base(*arguments)
        elif task == "inspect":
            inspect_engine(*arguments)
        elif task == "calibrate":
            build_calibrated(*map(int, arguments))
        elif task == "check":
            check_output(arguments[0], *map(float, arguments[1:]))
        elif task == "evaluate":
            evaluate_engine(arguments[0], *map(float, arguments[1:]))
        else:
            raise SystemExit(f"Unknown worker: {task}")
    else:
        raise SystemExit(main())
