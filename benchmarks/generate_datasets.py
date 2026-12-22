#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""generate_datasets.py OUT [--scale PERCENT] [--public]

Writes the benchmark's files, the same ones for the same scale, and OUT/manifest.json with their sizes and checksums.
With --public, it also downloads the public logs. Contents are the same everywhere; compressed bytes are the same for
the same version of zlib, which the manifest names.
"""
import argparse, concurrent.futures, gzip, hashlib, json, pathlib, random, urllib.request, zlib

HOSTS = [f"web-{n:02}" for n in range(24)]
PATHS = ["/api/v1/orders", "/api/v1/users/{}", "/static/app.{}.js", "/health", "/api/v2/search?q={}", "/login", "/img/{}.png"]
LEVELS = ["INFO"] * 80 + ["DEBUG"] * 14 + ["WARN"] * 5
TURKISH = "İstanbul bağlantı şifre güncellendi çağrı ölçüm üretim değişken ağ geçidi ışık kullanıcı oturumu".split()
CHINESE = "连接 超时 服务器 用户 登录 数据库 请求 失败 成功 更新 缓存 队列".split()

# Traffic of NASA's web server in July 1995, from the Internet Traffic Archive; an hour of Wikipedia's page views, which
# Wikimedia puts in the public domain (CC0); and an hour of GitHub's public events, from GH Archive. None is copied here.
PUBLIC = {
    "nasa/access_log_Jul95.gz": "https://ita.ee.lbl.gov/traces/NASA_access_log_Jul95.gz",
    "wikipedia/pageviews-20251001-120000.gz":
        "https://dumps.wikimedia.org/other/pageviews/2025/2025-10/pageviews-20251001-120000.gz",
    "github/2025-10-01-3.json.gz": "https://data.gharchive.org/2025-10-01-3.json.gz",
}


def log(rng, size, sparse):
    """Lines of a service's log. ERROR is in 1 of 100, and NEEDLE_7f3a in 1 of `sparse`."""
    parts, total, clock = [], 0, 1_760_000_000_000
    while total < size:
        clock += rng.randrange(40)
        seconds = clock // 1000
        level = "ERROR" if rng.random() < 0.01 else rng.choice(LEVELS)
        path = rng.choice(PATHS).format(rng.getrandbits(24))
        line = (f"2025-10-09T{seconds // 3600 % 24:02}:{seconds // 60 % 60:02}:{seconds % 60:02}.{clock % 1000:03}Z {rng.choice(HOSTS)} "
                f"{level} request id={rng.getrandbits(48):012x} path={path} status={rng.choice((200, 200, 200, 304, 404, 500))} "
                f"took={rng.randrange(1, 900)}ms")
        if level == "ERROR":
            line += rng.choice((" connection reset by peer", " upstream timeout", " deadline exceeded"))
        if rng.random() * sparse < 1:
            line += " NEEDLE_7f3a"
        parts.append(line); total += len(line) + 1
    return ("\n".join(parts) + "\n").encode()


def json_lines(rng, size, length):
    parts, total = [], 0
    while total < size:
        items = [f'{{"id":{rng.getrandbits(40)},"name":"item-{rng.getrandbits(20):x}","ok":{rng.choice(("true", "false"))}}}'
                 for _ in range(length // 50)]
        line = '{"level":"%s","items":[%s]}' % ("ERROR" if rng.random() < 0.05 else "INFO", ",".join(items))
        parts.append(line); total += len(line) + 1
    return ("\n".join(parts) + "\n").encode()


def words(rng, size):
    parts, total = [], 0
    while total < size:
        line = " ".join(rng.choices(TURKISH + CHINESE + ["ERROR", "ok", "42"], k=rng.randrange(4, 16))).encode()
        parts.append(line); total += len(line) + 1
    return b"\n".join(parts) + b"\n"


def plans(scale):
    """Each file as (path, how to make its contents, arguments, compression level or None)."""
    mb = 10_000 * scale
    yield "large/service.log.gz", log, (256 * mb, 100_000), 6
    yield "large-fast/service.log.gz", log, (256 * mb, 100_000), 1
    for i in range(max(100, 50 * scale)):
        yield f"small/{i // 500:02}/app-{i:05}.log.gz", log, (4000 + i % 7 * 1500, 3_000), 6
    for i in range(32):
        yield f"rotated/service.log.{i:02}.gz", log, (8 * mb, 100_000), 6
    for i in range(16):
        yield f"mixed/service.log.{i:02}" + (".gz" if i % 2 else ""), log, (8 * mb, 100_000), 6 if i % 2 else None
    yield "plain/service.log", log, (256 * mb, 100_000), None
    yield "long-lines/events.json.gz", json_lines, (128 * mb, 1_000_000), 6
    yield "utf8/messages.log.gz", words, (64 * mb,), 6


def make(out, seed, path, kind, arguments, level):
    # The one large log is the same text in all its forms, so that they can be compared.
    name = "large/service.log.gz" if path in ("large-fast/service.log.gz", "plain/service.log") else path
    contents = kind(random.Random(f"{seed}:{name}"), *arguments)
    data = contents if level is None else gzip.compress(contents, level, mtime=0)
    (out / path).parent.mkdir(parents=True, exist_ok=True)
    (out / path).write_bytes(data)
    return path, {"bytes": len(data), "contents": len(contents), "sha256": hashlib.sha256(data).hexdigest(),
                  "contents_sha256": hashlib.sha256(contents).hexdigest()}


def fetch(out, path, url):
    """Some hosts refuse some networks. A file that can't be had is left out, and so is its workload."""
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "benchmark-datasets/1"})
        with urllib.request.urlopen(request, timeout=60) as answer:
            data = answer.read()
    except OSError as error:
        print(f"left out {path}: {url}: {error}")
        return None
    contents = gzip.decompress(data)
    (out / path).parent.mkdir(parents=True, exist_ok=True)
    (out / path).write_bytes(data)
    return path, {"bytes": len(data), "contents": len(contents), "sha256": hashlib.sha256(data).hexdigest(),
                  "contents_sha256": hashlib.sha256(contents).hexdigest(), "source": url}


def main():
    parser = argparse.ArgumentParser(); parser.add_argument("out", type=pathlib.Path)
    parser.add_argument("--scale", type=int, default=100); parser.add_argument("--seed", type=int, default=20251222)
    parser.add_argument("--public", action="store_true"); parser.add_argument("--jobs", type=int, default=4)
    options = parser.parse_args()
    if options.out.exists() and any(options.out.iterdir()):
        raise SystemExit(f"{options.out} isn't empty, and files of another run would mix with these")
    with concurrent.futures.ProcessPoolExecutor(options.jobs) as pool:
        futures = [pool.submit(make, options.out, options.seed, *plan) for plan in plans(options.scale)]
        if options.public:
            futures += [pool.submit(fetch, options.out, path, url) for path, url in PUBLIC.items()]
        files = dict(sorted(it for it in (future.result() for future in futures) if it))
    manifest = {"seed": options.seed, "scale": options.scale, "zlib": zlib.ZLIB_RUNTIME_VERSION, "files": files}
    (options.out / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    print(f"{len(files)} files, {sum(it['bytes'] for it in files.values()) >> 20} MiB, "
          f"{sum(it['contents'] for it in files.values()) >> 20} MiB of contents")


if __name__ == "__main__":
    main()
