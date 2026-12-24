import unittest

import numpy as np

from check_surface import check, distance_squared


class SurfaceTest(unittest.TestCase):
    def setUp(self):
        self.tri = np.array([[[0., 0., 0.], [1., 0., 0.], [0., 1., 0.]]])

    def test_face_edge_vertex_and_degenerate(self):
        points = np.array([[0.25, 0.25, 2], [1, 1, 0], [-1, -1, 0]])
        flat = np.zeros_like(self.tri)
        result = distance_squared(points, np.concatenate([self.tri, flat]))
        np.testing.assert_allclose(result, [[4, 4.125], [0.5, 2], [2, 2]])

    def test_subdivision_and_winding(self):
        a, b, c = self.tri[0]
        ab, bc, ca = (a + b) / 2, (b + c) / 2, (c + a) / 2
        pieces = np.array([[a, ab, ca], [ab, b, bc], [ca, bc, c], [ab, bc, ca]])
        self.assertIn("inconclusive", check(self.tri, pieces, 0.01, depth=0))
        self.assertIsNone(check(self.tri, pieces[:, ::-1], 0.01))
        self.assertIsNone(check(pieces, self.tri, 0.01))
        # A hole in the center is invisible to a vertex-only comparison.
        self.assertIn("outside", check(self.tri, pieces[:3], 0.01))

    def test_missing_tip_requires_both_directions(self):
        original = np.concatenate([self.tri, self.tri + [0, 0, 0.2]])
        self.assertIsNone(check(self.tri, original, 0.1))
        self.assertIn("outside", check(original, self.tri, 0.1))
        self.assertIsNone(check(original, self.tri, 0.21))


if __name__ == "__main__":
    unittest.main()
