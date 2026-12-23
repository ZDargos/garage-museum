"""2005 Suzuki GSX-R1000, the same machine as the 2006 one, in yellow and black."""
from vehicles.suzuki_gsxr1000_2006 import VIEW, build as same

PAINT = ((0.640, 0.330, 0.004), 0.0, 0.28)


def build(root, mat):
    return same(root, mat, (0.008, 0.008, 0.009))
