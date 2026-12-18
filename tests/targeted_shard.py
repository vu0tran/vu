"""Assign paths in one process with the same buckets as POSIX cksum."""
import sys


def remainder(byte):
    value = byte << 24
    for _ in range(8):
        value = (value << 1) ^ (0x04C11DB7 if value >> 31 else 0)
        value &= 0xffffffff
    return value


TABLE = tuple(map(remainder, range(256)))


def cksum(path):
    # POSIX appends the length in bytes, least significant octet first.
    length = len(path).to_bytes((len(path).bit_length() + 7) // 8, 'little')
    crc = 0
    for c in path + length:
        crc = ((crc << 8) & 0xffffffff) ^ TABLE[(crc >> 24) ^ c]
    return crc ^ 0xffffffff


if __name__ == '__main__':
    i, n = map(int, sys.argv[1].split('/'))
    if not 1 <= i <= n:
        raise SystemExit('expected SHARD=I/N with 1 <= I <= N')
    for line in sys.stdin.buffer:
        if cksum(line.rstrip(b'\n')) % n + 1 == i:
            sys.stdout.buffer.write(line)
