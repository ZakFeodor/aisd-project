import math


class FibonacciHeapNode:
    """Узел фибоначчиевой кучи."""

    def __init__(self, key: int):
        self.key = key
        self.degree = 0
        self.mark = False
        self.parent = None
        self.child = None
        self.left = self
        self.right = self


class FibonacciHeap:
    """Минимальная фибоначчиева куча с амортизированными операциями."""

    def __init__(self):
        self.minimum = None
        self.total_nodes = 0

    def __len__(self):
        return self.total_nodes

    def is_empty(self) -> bool:
        return self.minimum is None

    @staticmethod
    def _insert_after(reference, node):
        node.left = reference
        node.right = reference.right
        reference.right.left = node
        reference.right = node

    @staticmethod
    def _remove_from_list(node):
        node.left.right = node.right
        node.right.left = node.left
        node.left = node
        node.right = node

    @staticmethod
    def _iterate(start):
        if start is None:
            return

        node = start
        while True:
            yield node
            node = node.right
            if node is start:
                break

    def _add_to_root_list(self, node):
        node.parent = None
        if self.minimum is None:
            node.left = node
            node.right = node
            self.minimum = node
        else:
            self._insert_after(self.minimum, node)
            if node.key < self.minimum.key:
                self.minimum = node

    def insert(self, key: int) -> FibonacciHeapNode:
        """Добавляет ключ и возвращает узел для последующего decrease_key."""
        node = FibonacciHeapNode(key)
        self._add_to_root_list(node)
        self.total_nodes += 1
        return node

    def find_min(self):
        """Возвращает минимальный ключ или None для пустой кучи."""
        return None if self.minimum is None else self.minimum.key

    def _link(self, node, parent):
        self._remove_from_list(node)
        node.parent = parent
        node.mark = False

        if parent.child is None:
            parent.child = node
            node.left = node
            node.right = node
        else:
            self._insert_after(parent.child, node)

        parent.degree += 1

    def _consolidate(self):
        """Объединяет корни одинаковой степени после extract_min."""
        if self.minimum is None:
            return

        max_degree = 2 * int(math.log2(max(self.total_nodes, 1))) + 3
        degrees = [None] * (max_degree + 1)

        for root in list(self._iterate(self.minimum)):
            if root.parent is not None:
                continue

            current = root
            degree = current.degree

            while True:
                while degree >= len(degrees):
                    degrees.extend([None] * len(degrees))

                other = degrees[degree]
                if other is None:
                    break

                if current.key > other.key:
                    current, other = other, current

                self._link(other, current)
                degrees[degree] = None
                degree += 1

            degrees[degree] = current

        self.minimum = None
        for node in degrees:
            if node is None:
                continue

            node.left = node
            node.right = node
            if self.minimum is None:
                self.minimum = node
            else:
                self._insert_after(self.minimum, node)
                if node.key < self.minimum.key:
                    self.minimum = node

    def extract_min(self):
        """Удаляет и возвращает минимальный ключ или None."""
        minimum = self.minimum
        if minimum is None:
            return None

        if minimum.child is not None:
            children = list(self._iterate(minimum.child))
            for child in children:
                self._remove_from_list(child)
                child.parent = None
                child.mark = False
                self._add_to_root_list(child)

            minimum.child = None
            minimum.degree = 0

        if minimum.right is minimum:
            self.minimum = None
        else:
            next_root = minimum.right
            self._remove_from_list(minimum)
            self.minimum = next_root
            self._consolidate()

        self.total_nodes -= 1
        return minimum.key

    def _cut(self, node, parent):
        if node.right is node:
            parent.child = None
        else:
            if parent.child is node:
                parent.child = node.right
            self._remove_from_list(node)

        parent.degree -= 1
        node.parent = None
        node.mark = False
        self._add_to_root_list(node)

    def _cascading_cut(self, node):
        parent = node.parent
        if parent is None:
            return

        if not node.mark:
            node.mark = True
        else:
            self._cut(node, parent)
            self._cascading_cut(parent)

    def decrease_key(self, node: FibonacciHeapNode, new_key: int):
        """Уменьшает ключ узла, полученного при insert."""
        if node is None:
            raise ValueError("Узел для decrease_key не найден.")
        if new_key > node.key:
            raise ValueError("Новый ключ должен быть не больше текущего.")

        node.key = new_key
        parent = node.parent
        if parent is not None and node.key < parent.key:
            self._cut(node, parent)
            self._cascading_cut(parent)

        if self.minimum is None or node.key < self.minimum.key:
            self.minimum = node

        return node
