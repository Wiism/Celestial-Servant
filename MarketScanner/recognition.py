
import cv2

SHOP_THRESHOLD = 0.80
WINDOW_THRESHOLD = 0.80

target_template = cv2.imread("target.png")
window_template = cv2.imread("leave_store.png")

if target_template is None:
    raise FileNotFoundError("target.png")

if window_template is None:
    raise FileNotFoundError("leave_store.png")


def find_shops(frame):
    h, w = target_template.shape[:2]

    result = cv2.matchTemplate(
        frame,
        target_template,
        cv2.TM_CCOEFF_NORMED
    )

    shops = []

    while True:
        _, confidence, _, location = cv2.minMaxLoc(result)

        if confidence < SHOP_THRESHOLD:
            break

        x, y = location

        shops.append({
            "x": x,
            "y": y,
            "width": w,
            "height": h,
            "confidence": confidence,
            "center": (x + w // 2, y + h // 2)
        })

        x1 = max(0, x - w // 2)
        y1 = max(0, y - h // 2)
        x2 = min(result.shape[1], x + w // 2 + 1)
        y2 = min(result.shape[0], y + h // 2 + 1)

        result[y1:y2, x1:x2] = -1

    return shops


def find_shop_window(frame):
    h, w = window_template.shape[:2]

    result = cv2.matchTemplate(
        frame,
        window_template,
        cv2.TM_CCOEFF_NORMED
    )

    _, confidence, _, location = cv2.minMaxLoc(result)

    if confidence < WINDOW_THRESHOLD:
        return None

    x, y = location

    return {
        "x": x,
        "y": y,
        "width": w,
        "height": h,
        "confidence": confidence,
        "center": (x + w // 2, y + h // 2)
    }
