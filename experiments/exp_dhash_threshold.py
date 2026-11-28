"""실험 1: 유사 사진 임계값 T 정하기 (SPEC 3.4, 결정 13).

고정 시드로 합성 이미지 30장과 변형 4종을 임시 폴더에 만들고,
원본-변형 거리("유사")와 서로 다른 원본 사이 거리("비유사")를 잰다.
오분류 수(유사인데 거리 > T + 비유사인데 거리 ≤ T)가 가장 적은 T를 고른다 (동점이면 작은 값).
"""
import csv
import os
import random
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image, ImageDraw, ImageEnhance  # noqa: E402

from storage_greedy.similar import dhash, hamming  # noqa: E402

RESULTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
SIZE = 256


def make_original(rng: random.Random, i: int) -> Image.Image:
    """종류를 돌아가며 도형·그라데이션·노이즈 이미지를 만든다."""
    kind = i % 3
    if kind == 0:  # 도형
        img = Image.new("RGB", (SIZE, SIZE), tuple(rng.randrange(256) for _ in range(3)))
        draw = ImageDraw.Draw(img)
        for _ in range(6):
            x0, y0 = rng.randrange(SIZE), rng.randrange(SIZE)
            x1, y1 = x0 + rng.randrange(20, 120), y0 + rng.randrange(20, 120)
            color = tuple(rng.randrange(256) for _ in range(3))
            (draw.ellipse if rng.random() < 0.5 else draw.rectangle)([x0, y0, x1, y1], fill=color)
        return img
    if kind == 1:  # 방향과 색이 다른 그라데이션 + 띠
        a, b = rng.random() * 2 - 1, rng.random() * 2 - 1
        stripes = rng.randrange(2, 8)
        img = Image.new("L", (SIZE, SIZE))
        img.putdata([int(127 + 60 * (a * x + b * y) / SIZE + 60 * ((x * stripes // SIZE) % 2))
                     for y in range(SIZE) for x in range(SIZE)])
        return img.convert("RGB")
    # 큰 블록 노이즈
    small = Image.new("L", (16, 16))
    small.putdata([rng.randrange(256) for _ in range(256)])
    return small.resize((SIZE, SIZE), Image.Resampling.BILINEAR).convert("RGB")


def variants(img: Image.Image, folder: str, name: str) -> list[str]:
    """변형 4종(50% 축소, JPEG 품질 30, 밝기 +20%, 가장자리 5% 자르기)을 저장하고 경로를 돌려준다."""
    paths = []
    out = os.path.join(folder, f"{name}_half.png")
    img.resize((SIZE // 2, SIZE // 2)).save(out)
    paths.append(out)
    out = os.path.join(folder, f"{name}_q30.jpg")
    img.save(out, quality=30)
    paths.append(out)
    out = os.path.join(folder, f"{name}_bright.png")
    ImageEnhance.Brightness(img).enhance(1.2).save(out)
    paths.append(out)
    m = int(SIZE * 0.05)
    out = os.path.join(folder, f"{name}_crop.png")
    img.crop((m, m, SIZE - m, SIZE - m)).save(out)
    paths.append(out)
    return paths


def main() -> None:
    """실험을 실행하고 CSV와 추천 T를 출력한다."""
    rng = random.Random(2026)
    os.makedirs(RESULTS, exist_ok=True)
    rows = []
    with tempfile.TemporaryDirectory() as folder:
        originals = []
        for i in range(30):
            path = os.path.join(folder, f"o{i}.png")
            img = make_original(rng, i)
            img.save(path)
            h = dhash(path)
            originals.append(h)
            for v in variants(img, folder, f"o{i}"):
                rows.append(("유사", f"o{i}", os.path.basename(v), hamming(h, dhash(v))))
        for i in range(30):
            for j in range(i + 1, 30):
                rows.append(("비유사", f"o{i}", f"o{j}", hamming(originals[i], originals[j])))

    with open(os.path.join(RESULTS, "dhash_distances.csv"), "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["구분", "이미지1", "이미지2", "거리"])
        writer.writerows(rows)

    similar_d = [r[3] for r in rows if r[0] == "유사"]
    other_d = [r[3] for r in rows if r[0] == "비유사"]
    errors = [(sum(d > t for d in similar_d) + sum(d <= t for d in other_d), t) for t in range(65)]
    best_err, best_t = min(errors)
    print(f"유사 {len(similar_d)}쌍: 거리 최소 {min(similar_d)}, 최대 {max(similar_d)}")
    print(f"비유사 {len(other_d)}쌍: 거리 최소 {min(other_d)}, 최대 {max(other_d)}")
    for t in (5, 8, 10, 12, 15, best_t):
        print(f"T={t:2d}: 오분류 {errors[t][0]}개")
    print(f"추천 T = {best_t} (오분류 {best_err}개)")


if __name__ == "__main__":
    main()
