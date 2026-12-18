DEFAULT_EDGES = [
    ("A", "B"),
    ("A", "D"),
    ("B", "C"),
    ("C", "A"),
    ("C", "D"),
    ("D", "E"),
    ("E", "C"),
    ("E", "F"),
    ("F", "C"),
]

# Сохраняем прежнее имя для совместимости с существующим кодом.
edges = DEFAULT_EDGES


def _build_graph(edge_list):
    adjacency = {}
    nodes = set()
    edge_count = 0

    for edge in edge_list:
        if len(edge) not in (2, 3):
            raise ValueError("Каждое ребро должно содержать 2 или 3 значения.")

        source, target = edge[0], edge[1]
        weight = 1.0 if len(edge) == 2 else float(edge[2])

        if source is None or target is None or str(source).strip() == "" or str(target).strip() == "":
            raise ValueError("В графе обнаружена вершина с пустым названием.")
        if not weight > 0 or weight == float("inf") or weight != weight:
            raise ValueError("Вес каждого ребра должен быть положительным конечным числом.")

        nodes.add(source)
        nodes.add(target)
        adjacency.setdefault(source, {})
        adjacency[source][target] = adjacency[source].get(target, 0.0) + weight
        edge_count += 1

    if not nodes:
        raise ValueError("Граф пустой. В CSV должны быть указаны связи между вершинами.")

    for node in nodes:
        adjacency.setdefault(node, {})

    return nodes, adjacency, edge_count


def _calculate_ranks(nodes, adjacency, damping, tolerance, max_iter, start_node=None):
    if not 0 < damping < 1:
        raise ValueError("Коэффициент damping должен быть от 0 до 1, не включая границы.")
    if tolerance <= 0:
        raise ValueError("Точность должна быть положительным числом.")
    if max_iter < 1:
        raise ValueError("Количество итераций должно быть положительным.")

    node_count = len(nodes)
    personalization = {
        node: (1.0 if node == start_node else 0.0) if start_node is not None
        else 1.0 / node_count
        for node in nodes
    }

    outgoing_weight = {
        node: sum(adjacency[node].values())
        for node in nodes
    }
    incoming = {node: [] for node in nodes}
    for source, targets in adjacency.items():
        for target, weight in targets.items():
            incoming[target].append((source, weight))

    ranks = dict(personalization)
    converged = False
    iterations = 0

    for iteration in range(1, max_iter + 1):
        dangling_sum = sum(
            ranks[node] for node in nodes if outgoing_weight[node] == 0
        )
        new_ranks = {}

        for node in nodes:
            incoming_sum = sum(
                ranks[source] * weight / outgoing_weight[source]
                for source, weight in incoming[node]
                if outgoing_weight[source] > 0
            )

            new_ranks[node] = (
                (1.0 - damping) * personalization[node]
                + damping * (
                    incoming_sum + dangling_sum * personalization[node]
                )
            )

        difference = sum(abs(new_ranks[node] - ranks[node]) for node in nodes)
        ranks = new_ranks
        iterations = iteration

        if difference < tolerance:
            converged = True
            break

    total = sum(ranks.values())
    if total:
        ranks = {node: score / total for node, score in ranks.items()}

    return ranks, iterations, converged


def pagerank(edge_list=DEFAULT_EDGES, d=0.85, eps=1e-6, max_iter=100):
    """Обычный PageRank. Сохраняет прежний интерфейс и возвращает словарь оценок."""
    nodes, adjacency, _ = _build_graph(edge_list)
    ranks, _, _ = _calculate_ranks(nodes, adjacency, d, eps, max_iter)
    return ranks


def analyze_pagerank(
    edge_list,
    damping=0.85,
    tolerance=1e-8,
    max_iter=100,
    personalized_node=None,
):
    """Считает глобальный PageRank и, при необходимости, персонализированный рейтинг."""
    nodes, adjacency, edge_count = _build_graph(edge_list)

    global_ranks, global_iterations, global_converged = _calculate_ranks(
        nodes, adjacency, damping, tolerance, max_iter
    )

    personalized_ranking = []
    personalized_iterations = 0
    personalized_converged = None

    if personalized_node is not None:
        if personalized_node not in nodes:
            raise ValueError(
                f"Вершина '{personalized_node}' не найдена в графе. "
                "Укажите значение из выбранного столбца источника или назначения."
            )

        personalized_ranks, personalized_iterations, personalized_converged = _calculate_ranks(
            nodes, adjacency, damping, tolerance, max_iter, personalized_node
        )
        personalized_ranking = sorted(
            [
                {"node": str(node), "score": float(score)}
                for node, score in personalized_ranks.items()
            ],
            key=lambda row: (-row["score"], row["node"])
        )

    global_ranking = sorted(
        [
            {"node": str(node), "score": float(score)}
            for node, score in global_ranks.items()
        ],
        key=lambda row: (-row["score"], row["node"])
    )

    return {
        "global_ranking": global_ranking,
        "personalized_ranking": personalized_ranking,
        "personalized_node": str(personalized_node) if personalized_node is not None else None,
        "nodes_count": len(nodes),
        "edges_count": edge_count,
        "damping": damping,
        "global_iterations": global_iterations,
        "global_converged": global_converged,
        "personalized_iterations": personalized_iterations,
        "personalized_converged": personalized_converged,
    }


if __name__ == "__main__":
    result = analyze_pagerank(DEFAULT_EDGES, personalized_node="A")
    print("Глобальный PageRank:")
    for row in result["global_ranking"]:
        print(f'{row["node"]}: {row["score"]:.4f}')
    print("Персонализированный PageRank от A:")
    for row in result["personalized_ranking"]:
        print(f'{row["node"]}: {row["score"]:.4f}')
