"""Public synthetic hybrid-recipient fixtures; no private key counterparts."""
from __future__ import annotations

ALPHABET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
GENERATORS = (0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD, 0x2A1462B3)


def encode(payload: bytes, *, hrp: str = "age1pq") -> str:
    bits = "".join(f"{byte:08b}" for byte in payload)
    bits += "0" * (-len(bits) % 5)
    groups = [int(bits[index:index + 5], 2) for index in range(0, len(bits), 5)]
    values = [*(ord(char) >> 5 for char in hrp), 0, *(ord(char) & 31 for char in hrp)]
    checksum = 1
    for digit in values + groups + [0] * 6:
        top = checksum >> 25
        checksum = ((checksum & 0x1FFFFFF) << 5) ^ digit
        for bit, generator in enumerate(GENERATORS):
            if (top >> bit) & 1:
                checksum ^= generator
    checksum ^= 1
    suffix = [(checksum >> shift) & 31 for shift in range(25, -1, -5)]
    return hrp + "1" + "".join(ALPHABET[value] for value in groups + suffix)


OPERATIONAL = encode(bytes([0x11]) * 1216)
OFFLINE = encode(bytes([0x22]) * 1216)
NEW_OPERATIONAL = encode(bytes([0x33]) * 1216)
