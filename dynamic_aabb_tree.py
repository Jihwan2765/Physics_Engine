from dataclasses import dataclass
from math import isfinite
import pygame
import AABB

def draw_aabb_tree(screen, tree, max_internal_depth=None):
    """리프 경계와 내부 노드를 그립니다. None이면 내부 노드의 깊이를 제한하지 않습니다."""
    if tree.root is None:
        return

    internal_colors = (100, 170, 255)
    
    leaf_color = (190, 120, 255) if tree.margin > 0 else (80, 255, 120)
    stack = [(tree.root, 0)]

    while stack:
        node, depth = stack.pop()

        if node.left is None:
            pygame.draw.rect(screen, leaf_color, AABB.to_rect(node.bounds), width=1)
            continue

        if max_internal_depth is None or depth <= max_internal_depth:
            pygame.draw.rect(screen, internal_colors, AABB.to_rect(node.bounds), width=1)

        stack.append((node.right, depth + 1))
        stack.append((node.left, depth + 1))


def merge(a, b):
    """두 AABB를 합친 AABB를 반환합니다."""
    return (
        min(a[0], b[0]), min(a[1], b[1]),
        max(a[2], b[2]), max(a[3], b[3]),
    )


def perimeter(box):
    """AABB의 둘레를 계산합니다."""
    left, top, right, bottom = box
    return 2 * ((right - left) + (bottom - top))


def contains(outer, inner):
    """outer AABB가 inner AABB를 완전히 포함하면 True를 반환합니다."""
    return (
        outer[0] <= inner[0] and outer[1] <= inner[1]
        and inner[2] <= outer[2] and inner[3] <= outer[3]
    )

# Dynamic AABB Tree의 노드를 데코레이터로 정의
@dataclass
class Node:
    bounds: tuple
    parent: "Node | None" = None
    left: "Node | None" = None
    right: "Node | None" = None
    object_id: object = None


class DynamicAABBTree:
    def __init__(self, margin=0):
        """margin은 실제 AABB의 각 변에 더하는 여유 비율입니다."""
        if not isfinite(margin) or margin < 0:
            raise ValueError("margin must be a finite, non-negative ratio")
        self.margin = margin
        self.root = None
        self.leaves = {}

    def insert(self, object_id, bounds):
        """object_id에 해당하는 AABB를 트리에 삽입합니다. bounds는 (left, top, right, bottom) 튜플입니다."""
        if object_id in self.leaves:
            raise ValueError(f"duplicate object ID: {object_id}")

        leaf = Node(self._expand(bounds), object_id=object_id)
        self._insert_leaf(leaf)
        self.leaves[object_id] = leaf

    def update(self, object_id, bounds):
        """object_id에 해당하는 AABB를 갱신합니다. bounds는 (left, top, right, bottom) 튜플입니다."""
        leaf = self.leaves[object_id]
        if contains(leaf.bounds, bounds):
            return False

        self._detach_leaf(leaf) # 기존 위치에서 분리
        leaf.bounds = self._expand(bounds) # 경계 확장
        self._insert_leaf(leaf) # 새 위치에 삽입
        return True

    def find_candidate_pairs(self):
        """저장된 AABB가 겹치는 물체 ID 쌍을 중복 없이 반환합니다."""
        if self.root is None:
            return []

        pairs = []
        stack = [(self.root, self.root)]
        while stack:
            a, b = stack.pop()
            if a is b:
                # 같은 서브트리 안의 쌍과 자식 서브트리 사이의 쌍을 나눔
                if a.left is not None:
                    stack.extend(((a.left, a.left), (a.right, a.right), (a.left, a.right)))
                continue

            if not AABB.overlaps(a.bounds, b.bounds):
                continue

            if a.left is None and b.left is None:
                pairs.append((a.object_id, b.object_id))
            elif a.left is not None and (b.left is None or perimeter(a.bounds) >= perimeter(b.bounds)):
                stack.extend(((a.left, b), (a.right, b)))
            else:
                stack.extend(((a, b.left), (a, b.right)))

        return pairs

    def _expand(self, bounds):
        """AABB를 margin 비율만큼 확장합니다."""
        left, top, right, bottom = bounds
        # 실제 AABB의 크기를 기준으로 가로와 세로의 여유를 따로 계산합니다.
        margin_x = (right - left) * self.margin
        margin_y = (bottom - top) * self.margin
        return left - margin_x, top - margin_y, right + margin_x, bottom + margin_y

    def _insert_leaf(self, leaf):
        """leaf 노드를 트리에 삽입합니다."""
        if self.root is None:
            self.root = leaf
            return

        sibling = self.root
        while sibling.left is not None:
            sibling = min(
                (sibling.left, sibling.right),
                key=lambda node: (
                    perimeter(merge(node.bounds, leaf.bounds)) - perimeter(node.bounds),
                    perimeter(node.bounds),
                ),
            )

        old_parent = sibling.parent
        parent = Node(merge(sibling.bounds, leaf.bounds), old_parent, sibling, leaf)
        self._replace_child(old_parent, sibling, parent)
        sibling.parent = leaf.parent = parent
        self._refit(old_parent)

    def _detach_leaf(self, leaf):
        """leaf 노드를 트리에서 제거합니다."""
        parent = leaf.parent
        if parent is None:
            self.root = None
            return

        sibling = parent.right if parent.left is leaf else parent.left
        grandparent = parent.parent
        self._replace_child(grandparent, parent, sibling)
        leaf.parent = None
        self._refit(grandparent)

    def _replace_child(self, parent, old_child, new_child):
        """parent의 자식 old_child를 new_child로 교체합니다. parent가 None이면 루트를 교체합니다."""
        new_child.parent = parent
        if parent is None:
            self.root = new_child
        elif parent.left is old_child:
            parent.left = new_child
        else:
            parent.right = new_child

    def _refit(self, node):
        """node와 그 조상들의 AABB를 갱신합니다."""
        while node is not None:
            node.bounds = merge(node.left.bounds, node.right.bounds)
            node = node.parent
