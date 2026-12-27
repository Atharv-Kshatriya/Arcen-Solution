"""Part 2: finger-hole size and gold weight of a 3D ring."""
import numpy as np
import trimesh
from scipy.optimize import minimize
from scipy.spatial import cKDTree

GOLD_18K_YELLOW = 15.58  # g/cm3
STONE_MM = 6.5           # true width of an object called "stone"
MIN_D, MAX_D = 12.0, 26.0


def load(path):
    """Return (metal mesh, everything, stone or None), all in millimetres."""
    scene = trimesh.load(path, force="scene")
    metal, stones = [], []
    for node in scene.graph.nodes_geometry:
        matrix, name = scene.graph[node]
        mesh = scene.geometry[name].copy()
        mesh.apply_transform(matrix)
        is_stone = any(str(n).lower().startswith("stone") for n in (node, name))
        (stones if is_stone else metal).append(mesh)
    stone = trimesh.util.concatenate(stones) if stones else None
    scale = 1.0
    if stone is not None:
        v = stone.vertices - stone.vertices.mean(axis=0)
        axes = np.linalg.eigh(v.T @ v)[1]
        flat = v @ axes[:, 1:]  # seen along the thinnest direction
        angles = np.linspace(0, np.pi, 180, endpoint=False)
        widths = np.ptp(flat @ np.c_[np.cos(angles), np.sin(angles)].T, axis=0)
        scale = STONE_MM / widths.max()
    for mesh in metal + stones:
        mesh.apply_scale(scale)
    stone = trimesh.util.concatenate(stones) if stones else None  # rebuild at the new scale
    metal = trimesh.util.concatenate(metal)
    metal.merge_vertices(merge_tex=True, merge_norm=True)
    everything = trimesh.util.concatenate([metal] + ([stone] if stone is not None else []))
    return metal, everything, stone


def basis(axis):
    axis = axis / np.linalg.norm(axis)
    helper = [1, 0, 0] if abs(axis[0]) < 0.9 else [0, 1, 0]
    u = np.cross(axis, helper)
    u /= np.linalg.norm(u)
    return np.c_[u, np.cross(axis, u)]


def clearance(centre, a, ab, len2):
    """Exact distance from a 2D point to the nearest projected edge."""
    t = np.clip(((centre - a) * ab).sum(axis=1) / len2, 0, 1)
    d = centre - a - t[:, None] * ab
    return np.sqrt((d * d).sum(axis=1).min())


def surrounded(centre, pts, radius):
    """Is there material in every direction close to the circle (a hole, not open air)?"""
    d = pts - centre
    near = (d * d).sum(axis=1) < (radius + 4) ** 2
    angles = np.arctan2(d[near, 1], d[near, 0])
    return bool((np.histogram(angles, 36, (-np.pi, np.pi))[0] > 0).all())


def inside_triangle(centre, tri):
    s = [(tri[:, (k + 1) % 3, 0] - tri[:, k, 0]) * (centre[1] - tri[:, k, 1])
         - (tri[:, (k + 1) % 3, 1] - tri[:, k, 1]) * (centre[0] - tri[:, k, 0]) for k in range(3)]
    s = np.array(s)
    return bool(((s > 1e-12).all(axis=0) | (s < -1e-12).all(axis=0)).any())


def coarse(points, axis):
    """Approximate largest enclosed circle looking along one axis."""
    q = points @ basis(axis)
    tree = cKDTree(q)
    lo, hi = q.min(axis=0), q.max(axis=0)
    g = np.stack(np.meshgrid(*[np.linspace(lo[i], hi[i], 25) for i in (0, 1)]), -1).reshape(-1, 2)
    radius = tree.query(g)[0]
    for i in np.argsort(-radius):
        if radius[i] * 2 < 2:
            break
        if surrounded(g[i], q, radius[i]):
            return radius[i], g[i] @ basis(axis).T
    return 0.0, None


def gauge(mesh):
    """Widest straight cylinder through the ring: search axis direction and position."""
    edges = mesh.vertices[mesh.edges_unique]
    rng = np.random.default_rng(0)
    points = np.vstack([mesh.vertices, trimesh.sample.sample_surface(mesh, 6000, seed=0)[0]])
    points = points[rng.permutation(len(points))]
    n = 300  # directions spread evenly over a half sphere
    z = (np.arange(n) + 0.5) / n
    phi = np.arange(n) * 2.399963
    dirs = np.c_[np.sqrt(1 - z * z) * np.cos(phi), np.sqrt(1 - z * z) * np.sin(phi), z]
    pca = np.linalg.eigh(np.cov(points.T))[1].T
    dirs = np.vstack([dirs, pca])
    ranked = sorted(((*coarse(points, d), i) for i, d in enumerate(dirs)), key=lambda r: -r[0])

    best = 0.0
    for radius, centre3, i in [r for r in ranked if r[1] is not None][:4]:
        axis = dirs[i]
        frame = basis(axis)  # fixed frame to tilt the axis in
        centre = centre3 @ frame

        def project(p):
            tilted = axis + frame @ p[2:]
            b = basis(tilted)
            c3 = frame @ p[:2]
            return b, c3 @ b

        def cost(p):
            b, c = project(p)
            e = edges @ b
            a, ab = e[:, 0], e[:, 1] - e[:, 0]
            return -clearance(c, a, ab, np.maximum((ab * ab).sum(axis=1), 1e-12))

        p = np.r_[centre, 0.0, 0.0]
        for step in (0.6, 0.15, 0.04, 0.01):  # restarts stop the simplex stalling
            simplex = np.vstack([p, p + np.diag([step, step, step / 10, step / 10])])
            p = minimize(cost, p, method="Nelder-Mead",
                         options={"initial_simplex": simplex, "xatol": 1e-5, "fatol": 1e-6, "maxiter": 600}).x
        radius = -cost(p)
        b, c = project(p)
        if radius > best and surrounded(c, mesh.vertices @ b, radius) and not inside_triangle(c, mesh.triangles @ b):
            best = radius
    return 2 * best


def winding_number(points, tri):
    total = np.zeros(len(points))
    for i, p in enumerate(points):
        a, b, c = tri[:, 0] - p, tri[:, 1] - p, tri[:, 2] - p
        la, lb, lc = (np.linalg.norm(v, axis=1) for v in (a, b, c))
        num = np.einsum("ij,ij->i", a, np.cross(b, c))
        den = (la * lb * lc + np.einsum("ij,ij->i", a, b) * lc
               + np.einsum("ij,ij->i", b, c) * la + np.einsum("ij,ij->i", c, a) * lb)
        total[i] = np.arctan2(num, den).sum() / (2 * np.pi)
    return total


def volume_problem(mesh):
    """Why the volume cannot be trusted, or None."""
    if not mesh.is_watertight:
        return "The metal surface is not closed (it has gaps), so the weight cannot be trusted."
    if not mesh.is_winding_consistent:
        return "Some faces are turned inside out, so the weight cannot be trusted."
    bodies = mesh.split(only_watertight=False)
    for i, body in enumerate(bodies):
        for j, other in enumerate(bodies):
            if i == j or body.volume <= 0 or other.volume <= 0:
                continue  # a negative body is a hollow inside another, which is fine
            if (body.bounds[0] > other.bounds[1]).any() or (other.bounds[0] > body.bounds[1]).any():
                continue
            sample = body.vertices[:: max(1, len(body.vertices) // 100)]
            sample = sample + 1e-3 * (body.centroid - sample)
            if (np.abs(winding_number(sample, other.triangles)) > 0.5).any():
                return "Separate metal parts overlap, so the weight would be counted twice."
    return None


def measure(path):
    metal, everything, _ = load(path)
    closed = bool(metal.is_watertight)
    problem = volume_problem(metal)
    diameter = gauge(everything)
    is_ring = MIN_D <= diameter <= MAX_D
    weight = None if problem else round(float(abs(metal.volume)) * GOLD_18K_YELLOW / 1000, 3)
    result = {"id": path.name, "is_ring": bool(is_ring),
              "inner_diameter_mm": round(float(diameter), 3) if is_ring else None,
              "closed": closed, "weight_g_18k_yellow": weight}
    reasons = [] if is_ring else ["There is no finger hole between 12 and 26 mm wide."]
    if problem:
        reasons.append(problem)
    if reasons:
        result["reason"] = " ".join(reasons)
    return result


def solve(source):
    results = []
    for path in sorted(source.iterdir()):
        if path.suffix.lower() not in (".stl", ".glb", ".gltf", ".obj", ".ply"):
            continue
        try:
            results.append(measure(path))
        except Exception as error:  # one broken file must not stop the others
            results.append({"id": path.name, "is_ring": False, "inner_diameter_mm": None, "closed": False,
                            "weight_g_18k_yellow": None, "reason": f"The file could not be read: {error}"})
    return results
