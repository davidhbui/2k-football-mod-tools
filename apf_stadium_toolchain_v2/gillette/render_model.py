"""Quick shaded check render of the procedural model (matplotlib, no game art)."""
import sys, numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import gillette_model as GM

def srgb(h): return np.array([int(h[i:i+2],16) for i in (1,3,5)])/255.0

def render(out, views=((25, -60), (12, 200), (60, -90))):
    parts = GM.build()
    L = np.array([0.4, 0.8, -0.45]); L /= np.linalg.norm(L)
    fig = plt.figure(figsize=(18, 6.5))
    for vi, (el, az) in enumerate(views):
        ax = fig.add_subplot(1, len(views), vi + 1, projection='3d')
        for k, prt in parts.items():
            P, N, UV, T = prt.arrays()
            if not len(T): continue
            c = srgb(GM.COLORS.get(k, '#888888'))
            sh = 0.45 + 0.55 * np.clip(N[T[:, 0]] @ L, 0, 1)
            pc = Poly3DCollection([P[t][:, [0, 2, 1]] for t in T], facecolors=np.clip(c[None] * sh[:, None], 0, 1), linewidths=0)
            ax.add_collection3d(pc)
        # field
        ax.add_collection3d(Poly3DCollection([[(-26.7,-54.9,0),(26.7,-54.9,0),(26.7,54.9,0),(-26.7,54.9,0)]], facecolors=[(0.25,0.5,0.25)]))
        ax.set_xlim(150, -150); ax.set_ylim(-150, 150); ax.set_zlim(0, 100)
        ax.set_box_aspect((300, 300, 100)); ax.view_init(el, az); ax.set_axis_off()
    fig.tight_layout(); fig.savefig(out, dpi=90)

if __name__ == '__main__':
    render(sys.argv[1] if len(sys.argv) > 1 else 'checks/GS1_model.png')
