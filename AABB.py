import math


def calculate_bounds(polygon, local_bounds):
    """다각형의 AABB 경계를 계산합니다. local_bounds는 다각형의 로컬 좌표계에서의 경계입니다."""
    min_x, min_y, max_x, max_y = local_bounds
    cx = polygon["center_x"]
    cy = polygon["center_y"]
    return cx + min_x, cy + min_y, cx + max_x, cy + max_y


def to_rect(bounds):
    """AABB를 정수 사각형 튜플로 변환합니다. 결과값은 (x, y, width, height) 튜플입니다."""
    left, top, right, bottom = bounds
    x = math.floor(left)
    y = math.floor(top)
    return x, y, math.ceil(right) - x, math.ceil(bottom) - y


def overlaps(a, b):
    """두 AABB가 겹치거나 경계에서 맞닿으면 True를 반환합니다."""
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]
