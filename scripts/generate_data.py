#!/usr/bin/env python3
"""Generate reproducible, integer, non-rotatable strip-packing instances.

Standard library only. Run from any directory; default output is ../data.
Existing files are protected unless --overwrite is explicitly supplied.
"""
import argparse
import csv
import hashlib
import json
import random
from pathlib import Path

FAMILIES = ('uniform', 'narrow_tall', 'wide_short', 'bimodal',
            'positive_corr', 'negative_corr', 'heavy_tail', 'half_boundary',
            'equal', 'perfect_rows')
ORDERS = ('shuffled', 'height_asc', 'height_desc', 'width_desc')


def rectangles(family, n, width, rng):
    """Return dimensions and a proven optimum only for constructed cases.

All interval endpoints are inclusive. Heights scale with strip width.
The perfect_rows construction partitions W into positive integer widths,
with equal height within a row, making the area lower bound attainable.
    """
    rows = []
    optimum = None
    small = max(1, width // 10)
    if family == 'perfect_rows':
        optimum = 0
        while len(rows) < n:
            k = min(5, width, n - len(rows))
            cuts = [0] + sorted(rng.sample(range(1, width), k - 1)) + [width]
            h = rng.randint(1, width)
            rows.extend((cuts[i+1] - cuts[i], h) for i in range(k))
            optimum += h
        return rows, optimum
    for _ in range(n):
        w, h = rng.randint(1, width), rng.randint(1, width)
        if family == 'narrow_tall':
            w, h = rng.randint(1, small), rng.randint(width, 4 * width)
        elif family == 'wide_short':
            w, h = rng.randint((width + 1)//2, width), rng.randint(1, small)
        elif family == 'bimodal':
            w, h = ((rng.randint(1, small), rng.randint(width, 4*width))
                    if rng.random() < .5 else
                    (rng.randint((width+1)//2, width), rng.randint(1, small)))
        elif family in ('positive_corr', 'negative_corr'):
            base = w if family == 'positive_corr' else width + 1 - w
            h = max(1, min(width, base + rng.randint(-small, small)))
        elif family == 'heavy_tail':
            h = min(10 * width, max(1, int(small * rng.paretovariate(1.5))))
        elif family == 'half_boundary':
            w = max(1, min(width, width//2 + rng.choice((-1, 0, 1))))
        elif family == 'equal':
            w, h = max(1, width//4), max(1, width//8)
        rows.append((w, h))
    if family == 'equal':
        capacity = width // rows[0][0]
        optimum = ((n + capacity - 1)//capacity) * rows[0][1]
    return rows, optimum


def positive(value):
    """Reject invalid CLI bounds before creating any output."""
    result = int(value)
    if result <= 0:
        raise argparse.ArgumentTypeError('must be a positive integer')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path(__file__).resolve().parents[1]/'data')
    parser.add_argument('--sizes', nargs='+', type=positive, default=[10, 100, 500, 1000, 5000, 10000])
    parser.add_argument('--widths', nargs='+', type=positive, default=[100, 1000])
    parser.add_argument('--seeds', nargs='+', type=int, default=[0, 1, 2])
    parser.add_argument('--families', nargs='+', choices=FAMILIES, default=list(FAMILIES))
    parser.add_argument('--orders', nargs='+', choices=ORDERS, default=['shuffled'])
    parser.add_argument('--overwrite', action='store_true')
    args = parser.parse_args()
    # Sort and deduplicate all axes so repeated CLI arguments cannot collide.
    axes = [sorted(set(x)) for x in (args.sizes, args.widths, args.seeds, args.families, args.orders)]
    jobs = [(n, w, s, f, o) for n in axes[0] for w in axes[1]
            for s in axes[2] for f in axes[3] for o in axes[4]]
    def name(job):
        n, w, s, f, o = job
        return f'{f}_n{n}_W{w}_s{s}_{o}.txt'
    targets = [args.output/name(j) for j in jobs] + [args.output/'manifest.csv', args.output/'generation.json']
    if not args.overwrite and any(p.exists() for p in targets):
        parser.error('output exists; use a new directory or --overwrite')
    args.output.mkdir(parents=True, exist_ok=True)
    records = []
    for job in jobs:
        n, width, seed, family, order = job
        # Stable hashing avoids Python's process-randomized hash(). Order is
        # deliberately excluded so different orders use the same rectangles.
        key = f'v1|{family}|{n}|{width}|{seed}'.encode('ascii')
        effective_seed = int.from_bytes(hashlib.sha256(key).digest()[:8], 'big')
        rng = random.Random(effective_seed)
        dims, optimum = rectangles(family, n, width, rng)
        items = [(i+1, w, h) for i, (w, h) in enumerate(dims)]
        if order == 'shuffled':
            rng.shuffle(items)
        else:
            column = 1 if order == 'width_desc' else 2
            sign = 1 if order == 'height_asc' else -1
            items.sort(key=lambda r: (sign*r[column], r[0]))
        assert len(items) == n and all(1 <= w <= width and h >= 1 for _, w, h in items)
        content = f'{n} {width}\n' + ''.join(f'{i} {w} {h}\n' for i, w, h in items)
        payload = content.encode('ascii')
        (args.output/name(job)).write_bytes(payload)
        area = sum(w*h for w, h in dims)
        lb = max(max(h for _, h in dims), (area+width-1)//width)
        records.append(dict(file=name(job), n=n, W=width, family=family, seed=seed,
                            effective_seed=effective_seed, order=order, area=area,
                            lower_bound=lb, known_optimum=optimum if optimum is not None else '',
                            sha256=hashlib.sha256(payload).hexdigest()))
    with (args.output/'manifest.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    config = dict(generator_version=1, sizes=axes[0], widths=axes[1], seeds=axes[2],
                  families=axes[3], orders=axes[4], instance_count=len(jobs), rotation=False)
    (args.output/'generation.json').write_text(json.dumps(config, indent=2)+'\n', encoding='utf-8')
    print(f'Generated {len(jobs)} instances in {args.output.resolve()}')


if __name__ == '__main__':
    main()
