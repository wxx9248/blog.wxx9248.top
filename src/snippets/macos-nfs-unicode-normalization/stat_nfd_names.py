import os, unicodedata as u

os.chdir("/Volumes/NAS/some/folder")
for n in sorted(os.listdir(".")):
    nfd = u.normalize("NFD", n)
    if nfd == n:
        continue          # no decomposable characters, unaffected
    try:
        os.stat(nfd); r = "ok"
    except OSError as e:
        r = e.strerror
    print(f"{n}: stat(NFD name) -> {r}")
