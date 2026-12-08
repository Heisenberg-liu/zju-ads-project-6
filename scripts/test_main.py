"""Test only main.c. Run from the project root:

    python scripts/test_main.py --cc cl

For cl, use the VS x64 developer terminal; alternatively pass --cc gcc.
Needs matplotlib for the two plots. Original main.c is never modified.
Results go to results/simple_rerun so the report's existing measurements are
preserved. --limit 10 is useful for a quick smoke test.
"""
import argparse
import csv
import hashlib
import json
import statistics
import subprocess
from pathlib import Path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument('--out', type=Path)
    p.add_argument('--cc', choices=['cl', 'gcc'], default='gcc')
    p.add_argument('--limit', type=int, help='Only test the first N manifest entries')
    args = p.parse_args()
    if args.limit is not None and args.limit < 1:
        p.error('--limit must be positive')
    root = args.root.resolve()
    out = (args.out or root/'results/simple_rerun').resolve()
    out.mkdir(parents=True, exist_ok=True)
    source = (root/'main.c').read_text(encoding='utf-8-sig')
    # Insert timing into a COPY, checking anchors before making changes.
    # The timer includes sort/allocation/placement, excluding input and output.
    if source.count('qsort(squares,') != 1 or source.count('printf("%d",sum_height);') != 1:
        raise RuntimeError('main.c changed: update the two timing anchors first.')
    timed = '#include <windows.h>\n' + source
    timed = timed.replace('qsort(squares,',
        'LARGE_INTEGER f,t0,t1; QueryPerformanceFrequency(&f); QueryPerformanceCounter(&t0);\nqsort(squares,')
    timed = timed.replace('printf("%d",sum_height);',
        'QueryPerformanceCounter(&t1); fprintf(stderr,"%.9f\\n",1000.0*(t1.QuadPart-t0.QuadPart)/f.QuadPart); printf("%d",sum_height);')
    copy = out/'main_timed.c'
    copy.write_text(timed, encoding='utf-8')
    exe = out/'main_timed.exe'
    command = (['cl','/nologo','/O2','/std:c11','/D_CRT_SECURE_NO_WARNINGS',str(copy),
                '/Fe:'+str(exe),'/Fo:'+str(out/'main_timed.obj')]
               if args.cc == 'cl' else ['gcc','-O2','-std=c11',str(copy),'-o',str(exe)])
    subprocess.run(command, check=True)
    with (root/'data/manifest.csv').open(encoding='utf-8-sig') as f:
        manifest = list(csv.DictReader(f))
    if args.limit:
        manifest = manifest[:args.limit]
    runtime, quality = [], []
    for row in manifest:
        raw = (root/'data'/row['file']).read_bytes()
        assert hashlib.sha256(raw.replace(b'\r\n',b'\n')).hexdigest() == row['sha256']
        lines = raw.decode().splitlines()
        n, W = map(int, lines[0].split())
        items = sorted(tuple(map(int, line.split())) for line in lines[1:])
        assert len(items) == n and all(0 < w <= W and h > 0 for _, w, h in items)
        samples, heights = [], []
        for repeat in range(6):  # One warmup followed by five measured runs.
            proc = subprocess.run([str(exe)],input=raw,capture_output=True,check=True,timeout=60)
            heights.append(int(proc.stdout))
            if repeat:
                samples.append(float(proc.stderr))
        assert len(set(heights)) == 1
        H = heights[0]
        runtime.append(dict(file=row['file'],family=row['family'],n=n,W=W,seed=row['seed'],
                            original_H=H,original_ms=statistics.median(samples),
                            min_ms=min(samples),max_ms=max(samples)))
        if row['family'] == 'perfect_rows':
            # Verify the actual full-width construction before calling A/W OPT.
            for start in range(0,n,min(5,W)):
                group = items[start:start+min(5,W)]
                assert sum(w for _,w,h in group) == W and len({h for _,w,h in group}) == 1
            area = sum(w*h for _,w,h in items)
            assert area % W == 0
            optimum = area//W
            hmax = max(h for _,w,h in items)
            assert H >= optimum
            quality.append(dict(file=row['file'],n=n,W=W,seed=row['seed'],H=H,OPT=optimum,
                                ratio=H/optimum,hmax=hmax,pass_bound=H <= 2*optimum+hmax))
        print(f'{len(runtime)}/{len(manifest)} {row["file"]}: H={H}', flush=True)
    for name, rows in [('runtime.csv',runtime),('quality.csv',quality)]:
        if rows:
            with (out/name).open('w',newline='',encoding='utf-8') as f:
                writer = csv.DictWriter(f,fieldnames=list(rows[0]))
                writer.writeheader(); writer.writerows(rows)
    (out/'run_info.json').write_text(json.dumps(dict(compiler=args.cc,command=command,
        source_sha256=hashlib.sha256((root/'main.c').read_bytes()).hexdigest(),
        instances=len(runtime),quality_instances=len(quality),warmup=1,repetitions=5),indent=2),encoding='utf-8')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    for name,rows,key,label in [('runtime',runtime,'original_ms','Time (ms)'),('quality',quality,'ratio','H/OPT')]:
        if not rows:
            continue
        sizes = sorted({r['n'] for r in rows})
        values = [statistics.median(r[key] for r in rows if r['n']==n) if name=='runtime'
                  else statistics.mean(r[key] for r in rows if r['n']==n) for n in sizes]
        fig,ax = plt.subplots(figsize=(7,4))
        ax.plot(sizes,values,'o-');ax.set(xlabel='n',ylabel=label,xscale='log')
        ax.set_title('Median runtime' if name=='runtime' else 'Mean H/OPT on perfect_rows')
        if name=='runtime' and min(values)>0:
            ax.set_yscale('log')
        ax.grid(alpha=.25);fig.tight_layout();fig.savefig(out/(name+'.png'),dpi=180);plt.close(fig)
    print(f'Saved results to {out}. No Markdown report was overwritten.')


if __name__ == '__main__':
    main()
