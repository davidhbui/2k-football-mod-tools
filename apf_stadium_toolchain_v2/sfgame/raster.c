// ID-buffer rasterizer: triangles already projected to pixel coords (x, y) and w = 1/z (larger = nearer).
#include <math.h>
void render(int n, const float *t, int W, int H, int *id, float *zb) {
    for (int i = 0; i < n; i++) {
        const float *v = t + i * 9;
        float x0 = v[0], y0 = v[1], w0 = v[2], x1 = v[3], y1 = v[4], w1 = v[5], x2 = v[6], y2 = v[7], w2 = v[8];
        float den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2);
        if (fabsf(den) < 1e-9f) continue;
        int bx0 = (int)floorf(fminf(x0, fminf(x1, x2))), bx1 = (int)ceilf(fmaxf(x0, fmaxf(x1, x2)));
        int by0 = (int)floorf(fminf(y0, fminf(y1, y2))), by1 = (int)ceilf(fmaxf(y0, fmaxf(y1, y2)));
        if (bx0 < 0) bx0 = 0; if (by0 < 0) by0 = 0; if (bx1 > W - 1) bx1 = W - 1; if (by1 > H - 1) by1 = H - 1;
        for (int y = by0; y <= by1; y++) for (int x = bx0; x <= bx1; x++) {
            float px = x + 0.5f, py = y + 0.5f;
            float l0 = ((y1 - y2) * (px - x2) + (x2 - x1) * (py - y2)) / den;
            float l1 = ((y2 - y0) * (px - x2) + (x0 - x2) * (py - y2)) / den;
            float l2 = 1.f - l0 - l1;
            if (l0 < 0 || l1 < 0 || l2 < 0) continue;
            float w = l0 * w0 + l1 * w1 + l2 * w2;
            int o = y * W + x;
            if (w > zb[o]) { zb[o] = w; id[o] = i; }
        }
    }
}
