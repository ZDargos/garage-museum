"""1991 Mitsubishi 3000GT in beige: the same car as mitsubishi_3000gt_1991.py in another colour."""
import mitsubishi_3000gt_1991 as red_car

BEIGE = (0.72, 0.65, 0.53)   # sRGB, as painted into the texture
MOVES = red_car.MOVES
PAINT = ((0.477, 0.380, 0.243), 0.0, 0.30)   # the same beige, for the mirrors


def build(root, mat):
    return red_car.build(root, mat, BEIGE)
