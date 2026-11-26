"""Retrolens - mode JARI: kerangka tangan, status setiap jari, dan hitung jari yang tegak."""
import math

import cv2

NAMA_JARI = ["JEMPOL", "TELUNJUK", "TENGAH", "MANIS", "KELINGKING"]
UJUNG = [4, 8, 12, 16, 20]
SENDI_TENGAH = [3, 6, 10, 14, 18]

# Garis kerangka tangan MediaPipe (21 titik)
KERANGKA = [(0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8), (5, 9), (9, 10), (10, 11),
            (11, 12), (9, 13), (13, 14), (14, 15), (15, 16), (13, 17), (17, 18), (18, 19), (19, 20), (0, 17)]

HIJAU, MERAH = (80, 230, 80), (70, 70, 255)


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def fingers_up(p):
    """[jempol, telunjuk, tengah, manis, kelingking] -> True kalau tegak."""
    s = max(1.0, dist(p[0], p[9]))
    # Jempol: ujungnya jauh dari pangkal telunjuk DAN mengarah keluar (lebih jauh dari pangkal jari tengah
    # dibanding sendinya sendiri)
    thumb = dist(p[4], p[5]) > 0.55 * s and dist(p[4], p[9]) > dist(p[3], p[9])
    # Jari lain: ujung jari lebih jauh dari pergelangan daripada sendi tengahnya
    others = [dist(p[tip], p[0]) > dist(p[pip], p[0]) * 1.05 for tip, pip in zip(UJUNG[1:], SENDI_TENGAH[1:])]
    return [thumb] + others


def _text(img, text, org, scale, color, thick=1):
    for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1), (2, 2)):
        cv2.putText(img, text, (org[0] + dx, org[1] + dy), cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), thick, cv2.LINE_AA)
    cv2.putText(img, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, color, thick, cv2.LINE_AA)


def hand_label(label):
    return {"Left": "KIRI", "Right": "KANAN"}.get(label, "TANGAN")


def draw_fingers(img, hands, labels, top=0):
    """Gambar kerangka + nama jari (hijau = tegak, merah = terlipat) + angka total. Kembalikan total jari tegak."""
    h, w = img.shape[:2]
    s = max(0.5, w / 1280)
    total = 0
    for p, label in zip(hands, labels):
        up = fingers_up(p)
        total += sum(up)
        hs = max(1.0, dist(p[0], p[9]))
        for a, b in KERANGKA:
            cv2.line(img, (int(p[a][0]), int(p[a][1])), (int(p[b][0]), int(p[b][1])), (235, 235, 235), max(2, int(2 * s)), cv2.LINE_AA)
        for i, q in enumerate(p):
            cv2.circle(img, (int(q[0]), int(q[1])), max(3, int(4 * s)), (255, 200, 60), -1, cv2.LINE_AA)
        for name, tip, is_up in zip(NAMA_JARI, UJUNG, up):
            color = HIJAU if is_up else MERAH
            tx, ty = int(p[tip][0]), int(p[tip][1])
            cv2.circle(img, (tx, ty), max(6, int(0.12 * hs)), color, -1, cv2.LINE_AA)
            if not is_up:
                continue  # jari terlipat cukup titik merah (namanya ada di baris bawah), supaya tidak bertumpuk
            # Label sedikit di luar ujung jari, searah dari pergelangan
            dx, dy = p[tip][0] - p[0][0], p[tip][1] - p[0][1]
            d = math.hypot(dx, dy) or 1.0
            lx, ly = int(tx + dx / d * 0.35 * hs), int(ty + dy / d * 0.35 * hs)
            sc = max(0.35, min(0.6, hs / 220)) * (1 if s < 1 else s)
            tw = cv2.getTextSize(name, cv2.FONT_HERSHEY_SIMPLEX, sc, 1)[0][0]
            _text(img, name, (lx - tw // 2, ly), sc, color, 1)
        # Jumlah jari tegak per tangan, di bawah pergelangan
        info = f"{hand_label(label)}: {sum(up)}"
        tw = cv2.getTextSize(info, cv2.FONT_HERSHEY_SIMPLEX, 0.8 * s, 2)[0][0]
        base_y = int(p[0][1] + 0.5 * hs)
        _text(img, info, (int(p[0][0]) - tw // 2, base_y), 0.8 * s, (255, 255, 255), 2)
        # Baris status 5 jari: hijau = tegak, merah = terlipat
        parts = [(name[:3], HIJAU if is_up else MERAH) for name, is_up in zip(NAMA_JARI, up)]
        gap = int(8 * s)
        widths = [cv2.getTextSize(t, cv2.FONT_HERSHEY_SIMPLEX, 0.5 * s, 1)[0][0] for t, _ in parts]
        x = int(p[0][0]) - (sum(widths) + gap * 4) // 2
        for (t, color), tw2 in zip(parts, widths):
            _text(img, t, (x, base_y + int(26 * s)), 0.5 * s, color, 1)
            x += tw2 + gap

    # Angka besar di atas tengah
    num = str(total)
    sc = 3.0 * s
    (tw, th), _ = cv2.getTextSize(num, cv2.FONT_HERSHEY_SIMPLEX, sc, int(8 * s))
    y = top + th + int(20 * s)
    _text(img, num, ((w - tw) // 2, y), sc, (0, 255, 255), int(8 * s))
    sub = "JARI TEGAK"
    sw = cv2.getTextSize(sub, cv2.FONT_HERSHEY_SIMPLEX, 0.7 * s, 2)[0][0]
    _text(img, sub, ((w - sw) // 2, y + int(32 * s)), 0.7 * s, (255, 255, 255), 2)
    return total
