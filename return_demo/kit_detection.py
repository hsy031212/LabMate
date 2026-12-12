"""Inspect the selected area with the kit and Jetson return models."""

import cv2
import torch
from ultralytics.engine.results import Results

from check_materials import load_inference_model, normalize_name
from .weekly_catalog import KIT, KIT_PARTS

ALIASES = {
    "arduino uno": "arduino_uno",
    "breadboard": "breadboard",
    "ultrasonic": "ultrasonic",
    "sonar sensor": "ultrasonic",
    "servo": "servo",
    "servo motor": "servo",
}


class KitDetector:
    def __init__(self, args, device, return_items):
        self.device = device
        self.kit = load_inference_model(args.model, device)
        self.components = load_inference_model(args.components_model, device)
        self.kit_classes = {index: ALIASES[key] for index, label in self.kit.names.items()
                            if (key := normalize_name(label)) in ALIASES}
        external = return_items.keys() - {KIT}
        self.component_classes = {index: label for index, label in self.components.names.items() if label in external}
        available = sorted(set(self.kit_classes.values()) | set(self.component_classes.values()))
        self.names = dict(enumerate(available))
        self.ids = {name: index for index, name in self.names.items()}
        if not (KIT_PARTS.keys() | external) <= self.ids.keys():
            raise ValueError("키트와 Jetson 구성품 클래스가 있는 모델을 지정하세요.")

    def detect(self, frame, region, conf):
        height, width = frame.shape[:2]
        left, top, right, bottom = (round(value * size) for value, size in zip(region, (width, height, width, height)))
        image = frame[top:bottom, left:right]
        rows = []
        for model, classes in ((self.kit, self.kit_classes), (self.components, self.component_classes)):
            result = model.predict(image, conf=conf, device=self.device, classes=list(classes),
                                   agnostic_nms=False, save=False, verbose=False)[0]
            for x1, y1, x2, y2, score, index in result.boxes.data.tolist():
                if x1 < x2 and y1 < y2:
                    rows.append([x1 + left, y1 + top, x2 + left, y2 + top, score, self.ids[classes[int(index)]]])

        rects = [[x, y, right - x, bottom - y] for x, y, right, bottom, _, _ in rows]
        indices = cv2.dnn.NMSBoxesBatched(rects, [row[4] for row in rows], [row[5] for row in rows], conf, .45) if rows else ()
        boxes = torch.tensor([rows[index] for index in indices], dtype=torch.float32).reshape(-1, 6)
        return Results(orig_img=frame, path="", names=self.names, boxes=boxes)
