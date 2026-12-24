"""1997 Mitsubishi 3000GT VR-4: the 1995 SL's model in another colour."""
import mitsubishi_3000gt_1995 as sl

MOVES = sl.MOVES
PAINT = ((0.010, 0.010, 0.012), 0.30, 0.25)


def build(root, mat):
    return sl.build(root, mat, "VR-4 97")
