"""Recover overlapping return components from the current camera frame."""

import cv2
import torch

from check_materials import detection_boxes


def recover_components(model, frame, detection, *, device, confidence):
    classes = {name: index for index, name in detection.names.items()}
    if "jetson_box" not in classes or "hdmi_cable" not in classes:
        return detection

    def predict(image, name):
        return model.predict(image, device=device, conf=confidence, classes=[classes[name]],
                             verbose=False, agnostic_nms=True, save=False)[0].boxes.data

    boxes = detection_boxes(detection)
    originals = [coords for name, coords, _ in boxes if name == "jetson_box"]
    cables = [((x1 + x2) / 2, (y1 + y2) / 2) for name, (x1, y1, x2, y2), _ in boxes
              if name in ("hdmi_cable", "usb_cable")]
    recovered = []
    height, width = frame.shape[:2]

    def search_hdmi(left, top, right, bottom, *, reflect=False):
        gray = cv2.cvtColor(frame[top:bottom, left:right], cv2.COLOR_BGR2GRAY)
        image = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
        rows = predict(image, "hdmi_cable").clone()
        if reflect and not len(rows):
            rows = predict(cv2.flip(image, 1), "hdmi_cable").clone()
            rows[:, [0, 2]] = image.shape[1] - rows[:, [2, 0]]
        if len(rows):
            rows[:, :4] += rows.new_tensor((left, top, left, top))
            recovered.append(rows)
            cables.extend(((rows[:, :2] + rows[:, 2:4]) / 2).tolist())

    # Search the center of the inspection area even when the lid is not detected.
    if not cables:
        search_hdmi(round(.09 * width), round(.04 * height), round(.94 * width), round(.73 * height), reflect=True)

    for left, top, right, bottom in originals:
        if any(left <= x < right and top <= y < bottom for x, y in cables):
            continue
        box_height = bottom - top
        upper = max(0, int(top - .08 * box_height))
        lower = min(height, int(top + .75 * box_height))
        if right > left and lower > upper:
            search_hdmi(left, upper, right, lower)

    if recovered and not originals:
        # View the surrounding lid with extra margin when the cable obscures it.
        top, bottom, right = round(.095 * height), round(.87 * height), round(.95 * width)
        region = frame[top:bottom, :right]
        pad_y, pad_x = region.shape[0] // 4, region.shape[1] // 4
        padded = cv2.copyMakeBorder(region, pad_y, pad_y, pad_x, pad_x, cv2.BORDER_CONSTANT, value=(114, 114, 114))
        rows = predict(padded, "jetson_box").clone()
        if len(rows):
            rows[:, :4] += rows.new_tensor((-pad_x, top - pad_y, -pad_x, top - pad_y))
        else:
            dark = cv2.convertScaleAbs(frame[top:bottom], alpha=.76)
            rows = predict(dark, "jetson_box").clone()
            rows[:, [1, 3]] += top
        if len(rows):
            recovered.append(rows)

    if recovered:
        detection.update(boxes=torch.cat([detection.boxes.data, *recovered]))
    return detection
