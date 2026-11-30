def sat_overlaps(a, b):
    """경계 순서로 주어진 두 볼록 다각형이 겹치거나 맞닿는지 판정합니다."""
    if len(a) < 3 or len(b) < 3:
        return False

    for polygon in (a, b):
        previous_x, previous_y = polygon[-1]
        for x, y in polygon:
            # 두 점을 연결하는 변에 수직인 벡터를 축으로 사용
            dx = x - previous_x
            dy = y - previous_y
            axis_x, axis_y = -dy, dx  # 수직 벡터

            previous_x, previous_y = x, y
            if axis_x == 0 and axis_y == 0:
                continue
            
            # 내적 계산으로 투영된 점들의 범위 구함
            projection_a = [px * axis_x + py * axis_y for px, py in a]
            projection_b = [px * axis_x + py * axis_y for px, py in b]
            if max(projection_a) < min(projection_b) or max(projection_b) < min(projection_a):
                return False

    return True
