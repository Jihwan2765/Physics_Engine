import math
import random
from time import perf_counter_ns
import pygame
import constants as c
import AABB
import dynamic_aabb_tree as AABBTree
from narrow_phase import sat_overlaps


def gameloop():

    ######## 0. 초기화 ########
    screen = pygame.display.set_mode((c.WIDTH, c.HEIGHT))
    # R로 재시작하면 새 실험으로 보고 화면의 누적 통계도 초기화
    metrics_font = pygame.font.Font(None, 22)
    measured_frames = 0
    total_reinsertions = 0
    total_update_ns = 0
    total_broad_phase_ns = 0
    total_sat_ns = 0
    total_candidate_pairs = 0
    total_collision_pairs = 0

    # 중심을 기준으로 한 꼭짓점 좌표
    local_vertices = []

    for i in range(c.VERTEX_COUNT):
        angle = i * math.tau / c.VERTEX_COUNT

        x = c.RADIUS * math.cos(angle)
        y = c.RADIUS * math.sin(angle)

        local_vertices.append((x, y))

    # local vertices를 기준으로 local AABB 경계 계산
    min_x = min(x for x, y in local_vertices)
    max_x = max(x for x, y in local_vertices)
    min_y = min(y for x, y in local_vertices)
    max_y = max(y for x, y in local_vertices)

    local_bounds = (min_x, min_y, max_x, max_y)

    # 재시작할 때마다 같은 시드로 초기 속도를 생성
    rng = random.Random(c.RANDOM_SEED)
    
    # 폴리곤 초기화
    polygons = []

    for row in range(c.ROWS):
        for col in range(c.COLS):
            center_x = c.START_X + col * c.SPACING_X
            center_y = c.START_Y + row * c.SPACING_Y

            # 시작 방향을 무작위로 지정
            angle = rng.randrange(c.DIRECT_COUNT) * math.tau / c.DIRECT_COUNT

            vx = c.INITIAL_SPEED * math.cos(angle)
            vy = c.INITIAL_SPEED * math.sin(angle)

            polygon = {
                "center_x": center_x,
                "center_y": center_y,
                "vx": vx,
                "vy": vy,
            }

            polygons.append(polygon)

    # AABB 트리 생성 및 초기화
    tree = AABBTree.DynamicAABBTree(margin=c.FAT_AABB_MARGIN)

    for object_id, polygon in enumerate(polygons):
        bounds = AABB.calculate_bounds(polygon, local_bounds)
        tree.insert(object_id, bounds)

    # 프레임 반복
    while True:
        # 동일한 프레임에는 동일한 시간 간격을 사용
        dt = 1/60

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False # 종료
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_r:
                    return True # 재시작
                elif event.key == pygame.K_ESCAPE:
                    return False # 종료


        screen.fill(c.BACKGROUND_COLOR)

        # 프레임마다 초기화. 물체 ID 순서대로 꼭짓점을 저장
        world_vertices = []
        frame_bounds = []

        ######## 1. 개별 다각형 이동 및 벽 충돌 처리 ########
        for polygon in polygons:
            # 위치 = 이전 위치 + 속도 × 시간
            polygon["center_x"] += polygon["vx"] * dt
            polygon["center_y"] += polygon["vy"] * dt

            # 왼쪽 벽
            if polygon["center_x"] + min_x < 0:
                polygon["center_x"] = -min_x
                polygon["vx"] = abs(polygon["vx"])

            # 오른쪽 벽
            elif polygon["center_x"] + max_x > c.WIDTH:
                polygon["center_x"] = c.WIDTH - max_x
                polygon["vx"] = -abs(polygon["vx"])

            # 위쪽 벽
            if polygon["center_y"] + min_y < 0:
                polygon["center_y"] = -min_y
                polygon["vy"] = abs(polygon["vy"])

            # 아래쪽 벽
            elif polygon["center_y"] + max_y > c.HEIGHT:
                polygon["center_y"] = c.HEIGHT - max_y
                polygon["vy"] = -abs(polygon["vy"])

            center_x = polygon["center_x"]
            center_y = polygon["center_y"]
            world_vertices.append([(center_x + x, center_y + y) for x, y in local_vertices])

            # AABB 계산 및 트리 갱신을 위해 저장
            frame_bounds.append(AABB.calculate_bounds(polygon, local_bounds))

        ######## 2. 전체 트리 갱신 ########
        update_start_ns = perf_counter_ns()
        reinsertions = 0
        for object_id, bounds in enumerate(frame_bounds):
            if tree.update(object_id, bounds):
                reinsertions += 1
        update_ns = perf_counter_ns() - update_start_ns

        ######## 3. Broad Phase 충돌 후보 찾기 ########
        broad_phase_start_ns = perf_counter_ns()
        candidate_pairs = tree.find_candidate_pairs()
        broad_phase_ns = perf_counter_ns() - broad_phase_start_ns

        ######## 4. Broad Phase 후보에 대해서만 SAT 충돌 판정 수행 ########
        sat_start_ns = perf_counter_ns()
        collision_pairs = [
            (a, b) for a, b in candidate_pairs
            if sat_overlaps(world_vertices[a], world_vertices[b])
        ]
        sat_ns = perf_counter_ns() - sat_start_ns

        ######### 5. 통계 집계 ########

        # 개별 측정값의 합계로 총 충돌 계산 시간 측정
        collision_compute_ns = update_ns + broad_phase_ns + sat_ns

        total_reinsertions += reinsertions
        total_update_ns += update_ns
        total_broad_phase_ns += broad_phase_ns
        total_sat_ns += sat_ns
        

        # 타이머가 끝난 뒤 기존 쌍 목록의 길이만 집계
        candidate_count = len(candidate_pairs)
        collision_count = len(collision_pairs)
        total_candidate_pairs += candidate_count
        total_collision_pairs += collision_count

        measured_frames += 1
        # ㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡ
        # 렌더링 구간 (렌더링과 HUD 자체의 비용은 위 측정에 포함하지 않음)
        # ㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡㅡ

        candidate_ids = {object_id for pair in candidate_pairs for object_id in pair}
        collision_ids = {object_id for pair in collision_pairs for object_id in pair}

        # 모든 폴리곤 그리기. 충돌한 다각형은 빨간색으로 표시
        for object_id, vertices in enumerate(world_vertices):
            color = c.COLLISION_COLOR if object_id in collision_ids else c.POLYGON_COLOR
            pygame.draw.polygon(screen, color, vertices)

        # AABB 트리 그리기
        AABBTree.draw_aabb_tree(screen, tree)

        # Broad Phase AABB를 노란색으로 그리기
        for object_id in candidate_ids:
            rect = AABB.to_rect(tree.leaves[object_id].bounds)
            pygame.draw.rect(screen, (255, 230, 80), rect, width=1)

        # HUD 표시
        avg_candidate_pairs = total_candidate_pairs / measured_frames if measured_frames else 0.0
        avg_collision_pairs = total_collision_pairs / measured_frames if measured_frames else 0.0
        frame_hit_rate = f"{collision_count / candidate_count:.1%}" if candidate_count else "N/A"
        overall_hit_rate = (
            f"{total_collision_pairs / total_candidate_pairs:.1%}" if total_candidate_pairs else "N/A"
        )
        metrics_lines = (
            f"Margin per side: {tree.margin:.1%} | Speed: {c.INITIAL_SPEED:g} px/s"
            f" | Frames: {measured_frames}",
            f"1. Tree update: {update_ns / 1_000_000:.3f} ms"
            f" | avg {total_update_ns / measured_frames / 1_000_000:.3f} ms",
            f"   Reinsertions: {reinsertions} | avg {total_reinsertions / measured_frames if measured_frames > 0 else 0:.2f}",
            f"2. Broad Phase query: {broad_phase_ns / 1_000_000:.3f} ms"
            f" | avg {total_broad_phase_ns / measured_frames / 1_000_000:.3f} ms",
            f"   Candidate pairs: {candidate_count}  | avg {avg_candidate_pairs:.2f}",
            f"3. SAT: {sat_ns / 1_000_000:.3f} ms"
            f" | avg {total_sat_ns / measured_frames / 1_000_000:.3f} ms",
            f"   Collision pairs: {collision_count}  | avg {avg_collision_pairs:.2f}",
            f"   Candidate hit rate: {frame_hit_rate}  | overall {overall_hit_rate}",
            f"4. Collision compute (sum): {collision_compute_ns / 1_000_000:.3f} ms"
            f" | avg {(total_update_ns + total_broad_phase_ns + total_sat_ns) / measured_frames / 1_000_000:.3f} ms",
        )
        labels = [metrics_font.render(line, True, (245, 245, 245)) for line in metrics_lines]
        line_height = metrics_font.get_linesize()
        panel_width = max(label.get_width() for label in labels) + 16
        panel_height = line_height * len(labels) + 12
        pygame.draw.rect(screen, c.BACKGROUND_COLOR, (0, 0, panel_width, panel_height))
        for index, label in enumerate(labels):
            screen.blit(label, (8, 6 + index * line_height))

        pygame.display.flip()


if __name__ == "__main__":
    pygame.init()

    restart = True
    while restart:
        restart = gameloop()

    pygame.quit()
