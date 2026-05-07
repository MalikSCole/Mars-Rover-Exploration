import math
from collections import deque
from planet_intel import PlanetIntel
from rover import Rover

### Scaffold LAST UPDATED April 2. V: 1.1

# Hidden planets provided by the project API
planet_1 = PlanetIntel.get_planet_1()
planet_2 = PlanetIntel.get_planet_2()
planet_3 = PlanetIntel.get_planet_3()

# We treat the rover's starting location as coordinate (0, 0)
HOME = (0, 0)


# ============================================================
# Shared helper functions
# ============================================================

def create_rover(planet, battery_life):
    """
    Create and return a rover for a given planet and battery life.
    """
    return Rover(planet, battery_life)


def initialize_state():
    """
    Create the main data structures used while exploring.

    discovered:
        Dictionary mapping coordinates -> terrain character
        Example: {(0, 0): 'H', (0, 1): '.', (1, 0): 'X'}

    visited:
        Set of coordinates we have already explored
    """
    discovered = {}
    visited = set()
    return discovered, visited


def initialize_graph():
    """
    Create an adjacency-list graph for Phase 2.
    This stores only known traversable cells.
    """
    return {}


def initialize_distance_map():
    """
    Create a distance map for Phase 2.
    Stores shortest known distance from HOME to each known open cell.
    """
    return {HOME: 0}


def get_directions():
    """
    Return the four legal rover directions.
    """
    return ["N", "E", "S", "W"]


def get_neighbor_coordinate(row, col, direction):
    """
    Given a current coordinate and a direction,
    return the coordinate of the neighboring cell.
    """
    if direction == "N":
        return (row - 1, col)
    if direction == "S":
        return (row + 1, col)
    if direction == "E":
        return (row, col + 1)
    if direction == "W":
        return (row, col - 1)
    raise ValueError("Invalid direction")


def get_opposite_direction(direction):
    """
    Return the opposite direction.
    Used for backtracking after exploring a branch.
    """
    opposites = {
        "N": "S",
        "S": "N",
        "E": "W",
        "W": "E"
    }
    return opposites[direction]


def direction_between(current_pos, next_pos):
    """
    Given two adjacent coordinates, determine the direction needed
    to move from current_pos to next_pos.
    """
    r1, c1 = current_pos
    r2, c2 = next_pos

    if r2 == r1 - 1 and c2 == c1:
        return "N"
    if r2 == r1 + 1 and c2 == c1:
        return "S"
    if r2 == r1 and c2 == c1 + 1:
        return "E"
    if r2 == r1 and c2 == c1 - 1:
        return "W"

    raise ValueError("Positions are not adjacent")


def is_unvisited(next_pos, visited):
    """
    Check whether a coordinate has not been explored yet.
    """
    return next_pos not in visited


def try_move(rover, direction):
    """
    Ask the rover to attempt a move in the given direction.
    Returns a tuple like:
        (True, "Success")
        (False, "Obstructed Space")
        (False, "Drained Battery")
    """
    return rover.move(direction)


def record_current_cell(rover, row, col, discovered, visited):
    """
    Record the terrain at the rover's current location
    and mark that coordinate as visited.
    """
    discovered[(row, col)] = rover.get_current_location()
    visited.add((row, col))


def handle_failed_move(next_pos, move_result, discovered):
    """
    If a move fails because the space is obstructed,
    mark that coordinate as X in the discovered map.
    """
    success, message = move_result
    if not success and message == "Obstructed Space":
        discovered[next_pos] = "X"


def backtrack(rover, reverse_direction):
    """
    Move the rover one step back to its previous location.
    """
    rover.move(reverse_direction)


def trim_outer_x_border(grid_rows):
    """
    Remove outer rows/columns that are entirely X.

    Why this is needed:
    When the rover tries to move off the edge of the planet, the API may
    report "Obstructed Space". That can create a fake border of X cells
    around the real map. This helper trims that fake outer border away.
    """
    if not grid_rows:
        return grid_rows

    # Remove top rows made entirely of X
    while grid_rows and all(ch == "X" for ch in grid_rows[0]):
        grid_rows.pop(0)

    # Remove bottom rows made entirely of X
    while grid_rows and all(ch == "X" for ch in grid_rows[-1]):
        grid_rows.pop()

    if not grid_rows:
        return []

    # Remove leftmost columns made entirely of X
    while grid_rows and all(row[0] == "X" for row in grid_rows):
        grid_rows = [row[1:] for row in grid_rows]

    # Remove rightmost columns made entirely of X
    while grid_rows and all(row[-1] == "X" for row in grid_rows):
        grid_rows = [row[:-1] for row in grid_rows]

    return grid_rows


def build_map_output(discovered):
    """
    Convert the discovered coordinate dictionary into the required output:
    a list of strings.

    Example output:
        ['..X..', 'X....', 'ww.H.', 'w...X']
    """
    if not discovered:
        return []

    rows = [pos[0] for pos in discovered]
    cols = [pos[1] for pos in discovered]

    min_row = min(rows)
    max_row = max(rows)
    min_col = min(cols)
    max_col = max(cols)

    result = []

    # Build a full rectangular map from min/max row/col bounds
    for r in range(min_row, max_row + 1):
        row_str = ""
        for c in range(min_col, max_col + 1):
            row_str += discovered.get((r, c), "X")
        result.append(row_str)

    # Remove any fake off-map X border
    result = trim_outer_x_border(result)

    return result


def is_traversable(discovered, pos):
    """
    Return True if a position is known and is not blocked.
    """
    return pos in discovered and discovered[pos] != "X"


def add_edge(graph, pos_a, pos_b):
    """
    Add an undirected edge between two traversable cells in the graph.

    This means:
        pos_a connects to pos_b
        pos_b connects to pos_a
    """
    if pos_a not in graph:
        graph[pos_a] = set()
    if pos_b not in graph:
        graph[pos_b] = set()

    graph[pos_a].add(pos_b)
    graph[pos_b].add(pos_a)


# ============================================================
# Phase 1: Map the full planet with unlimited battery
# Strategy: DFS + backtracking
# ============================================================

def explore_from_position(rover, row, col, discovered, visited):
    """
    Recursively explore the planet using depth-first search.

    Steps:
    1. Record the current cell
    2. Try all 4 directions
    3. If a move succeeds, recursively explore that cell
    4. After exploring, backtrack to the previous cell
    5. If a move fails because of an obstruction, mark it as X
    """
    record_current_cell(rover, row, col, discovered, visited)

    for direction in get_directions():
        next_row, next_col = get_neighbor_coordinate(row, col, direction)
        next_pos = (next_row, next_col)

        # Skip cells we have already explored
        if not is_unvisited(next_pos, visited):
            continue

        move_result = try_move(rover, direction)
        success, message = move_result

        if success:
            # Explore deeper into this branch
            explore_from_position(rover, next_row, next_col, discovered, visited)

            # Move back so we can continue exploring from the current cell
            reverse_direction = get_opposite_direction(direction)
            backtrack(rover, reverse_direction)
        else:
            # If the move failed because of a wall/obstacle, record X
            handle_failed_move(next_pos, move_result, discovered)


def map_surface(planet):
    """
    Phase 1 controller.

    Creates a rover with unlimited battery, explores the full map,
    and returns the discovered planet as a list of strings.
    """
    rover = create_rover(planet, math.inf)
    discovered, visited = initialize_state()

    # Start exploration from the home position
    explore_from_position(rover, 0, 0, discovered, visited)

    return build_map_output(discovered)


# ------------------------------------------------------------
# Phase 1 submission helpers
# These return the discovered maps for the 3 hidden planets
# ------------------------------------------------------------

def submit_planet_1_map():
    return map_surface(planet_1)


def submit_planet_2_map():
    return map_surface(planet_2)


def submit_planet_3_map():
    return map_surface(planet_3)


# ============================================================
# Phase 2 helper functions
# Strategy:
#   - build a graph of known open cells
#   - use shortest paths from home to frontier cells
#   - inspect one unknown neighbor at a time
#   - always return home to recharge
# ============================================================

def compute_next_distance(current_pos, next_pos, distance_from_home):
    """
    Compute the distance from HOME to a neighboring cell.

    Since next_pos is one step away from current_pos:
        distance(next_pos) = distance(current_pos) + 1
    """
    return distance_from_home[current_pos] + 1


def shortest_path(graph, start, goal):
    """
    Use BFS to find the shortest path between start and goal
    in the known traversable graph.

    Returns:
        A list of coordinates from start to goal, inclusive
        or None if no path exists.
    """
    if start == goal:
        return [start]

    queue = deque([start])
    parent = {start: None}

    while queue:
        current = queue.popleft()

        for neighbor in graph.get(current, set()):
            if neighbor not in parent:
                parent[neighbor] = current
                queue.append(neighbor)

                if neighbor == goal:
                    path = []
                    node = goal

                    # Reconstruct path by following parents backward
                    while node is not None:
                        path.append(node)
                        node = parent[node]

                    path.reverse()
                    return path

    return None


def path_to_directions(path):
    """
    Convert a coordinate path into a list of rover directions.

    Example:
        [(0,0), (0,1), (1,1)] -> ['E', 'S']
    """
    directions = []
    for i in range(len(path) - 1):
        directions.append(direction_between(path[i], path[i + 1]))
    return directions


def follow_path(rover, directions):
    """
    Move the rover along a known safe path.
    If a move fails here, something is inconsistent in the graph.
    """
    for direction in directions:
        success, message = rover.move(direction)
        if not success:
            raise RuntimeError(f"Failed to follow known path: {message}")


def can_safely_explore(path_length_to_frontier):
    """
    Check if the rover can safely explore one unknown neighbor
    from a frontier cell and still make it back home.

    If the frontier is distance d from home, worst-case battery cost is:
        d to get to frontier
        1 to move into unknown cell
        1 to move back
        d to return home

    Total = 2d + 2
    This must be <= 20.
    """
    return 2 * path_length_to_frontier + 2 <= 20


def update_distance_map(graph, distance_from_home):
    """
    Recompute shortest known distances from HOME to every reachable
    traversable cell using BFS.
    """
    queue = deque([HOME])
    distance_from_home.clear()
    distance_from_home[HOME] = 0

    while queue:
        current = queue.popleft()

        for neighbor in graph.get(current, set()):
            if neighbor not in distance_from_home:
                distance_from_home[neighbor] = distance_from_home[current] + 1
                queue.append(neighbor)


def get_frontier_actions(discovered, graph):
    """
    Find all frontier actions.

    A frontier action is:
        a known traversable cell
        plus a direction leading to an unknown neighbor

    Returns:
        list of tuples like (frontier_position, direction)
    """
    actions = []

    for pos in graph:
        row, col = pos

        for direction in get_directions():
            neighbor = get_neighbor_coordinate(row, col, direction)

            # If this neighbor has not been discovered yet,
            # then this is a frontier action worth considering
            if neighbor not in discovered:
                actions.append((pos, direction))

    return actions


def choose_reachable_frontier_action(discovered, graph, distance_from_home):
    """
    Choose the best reachable frontier action.

    Current strategy:
        - collect all frontier actions
        - keep only the ones that are battery-safe
        - choose the one closest to home
    """
    frontier_actions = get_frontier_actions(discovered, graph)
    reachable = []

    for frontier_pos, direction in frontier_actions:
        if frontier_pos not in distance_from_home:
            continue

        d = distance_from_home[frontier_pos]

        if can_safely_explore(d):
            reachable.append((d, frontier_pos, direction))

    if not reachable:
        return None

    # Sort by distance so we choose the nearest safe frontier
    reachable.sort(key=lambda item: item[0])
    _, frontier_pos, direction = reachable[0]

    return frontier_pos, direction


def inspect_unknown_neighbor(rover, frontier_pos, direction, discovered, visited, graph):
    """
    From a known frontier cell, try to inspect one unknown neighbor.

    If the move succeeds:
        - record the new cell
        - add it to the graph
        - connect it to the frontier cell
        - move back to the frontier cell

    If the move fails:
        - mark the target cell as X
    """
    next_pos = get_neighbor_coordinate(frontier_pos[0], frontier_pos[1], direction)
    move_result = try_move(rover, direction)
    success, message = move_result

    if success:
        next_row, next_col = next_pos

        # Record the newly discovered traversable cell
        record_current_cell(rover, next_row, next_col, discovered, visited)

        # Add it to the graph if not already present
        if next_pos not in graph:
            graph[next_pos] = set()

        # Connect the frontier cell to the new cell
        add_edge(graph, frontier_pos, next_pos)

        # Move back to the frontier cell
        reverse_direction = get_opposite_direction(direction)
        backtrack(rover, reverse_direction)
    else:
        # If blocked, record an X on the map
        handle_failed_move(next_pos, move_result, discovered)


def return_home(rover, path_from_home):
    """
    Return the rover back to HOME by reversing the path it used
    to travel outward.
    """
    if len(path_from_home) <= 1:
        return

    forward_dirs = path_to_directions(path_from_home)
    reverse_dirs = [get_opposite_direction(d) for d in reversed(forward_dirs)]
    follow_path(rover, reverse_dirs)


def explore_with_battery(rover, discovered, visited, graph, distance_from_home):
    """
    Main Phase 2 exploration loop.

    Strategy:
    1. Keep the rover at HOME between trips so it recharges
    2. Recompute shortest known distances to all open cells
    3. Pick the nearest reachable frontier action
    4. Travel to that frontier
    5. Inspect one unknown neighbor
    6. Return HOME
    7. Repeat until no reachable frontier remains
    """
    if HOME not in graph:
        graph[HOME] = set()

    while True:
        # Recompute shortest known distances from HOME
        update_distance_map(graph, distance_from_home)

        # Choose a safe frontier to explore next
        choice = choose_reachable_frontier_action(discovered, graph, distance_from_home)

        # Stop when there are no more reachable frontier actions
        if choice is None:
            break

        frontier_pos, direction = choice

        # Find shortest known path from HOME to the frontier cell
        path = shortest_path(graph, HOME, frontier_pos)
        if path is None:
            break

        # Travel from HOME to the frontier
        directions_to_frontier = path_to_directions(path)
        follow_path(rover, directions_to_frontier)

        # Inspect one unknown neighbor from that frontier
        inspect_unknown_neighbor(rover, frontier_pos, direction, discovered, visited, graph)

        # Return HOME so the rover can recharge
        return_home(rover, path)


# ============================================================
# Phase 2: Map the planet with battery limit 20
# ============================================================

def map_surface_with_battery_constraint(planet):
    """
    Phase 2 controller.

    Creates a rover with battery 20 and explores the map using
    repeated safe trips from HOME.
    """
    rover = create_rover(planet, 20)

    discovered, visited = initialize_state()
    graph = initialize_graph()
    distance_from_home = initialize_distance_map()

    # Record the starting HOME cell
    record_current_cell(rover, HOME[0], HOME[1], discovered, visited)
    graph[HOME] = set()

    # Perform battery-safe exploration
    explore_with_battery(rover, discovered, visited, graph, distance_from_home)

    return build_map_output(discovered)


