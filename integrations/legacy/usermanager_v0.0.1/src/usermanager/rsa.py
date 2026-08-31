from __future__ import annotations

import base64
import random
from typing import Tuple


# Same public key used by the portal's jsencrypt wrapper for login and add-user passwords.
PORTAL_PUBLIC_KEY_B64 = (
    "MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAhyGbxiGnZ4wxYFq6m7KFp5SHOf/5io9nZanE2XkRLbSqfO+JjXO1KxXwI/eNYOYkt3nCW9iscJCsBOL+0VgN9k5PEk+HOa4RNGfjM2fBF1Z9piDf9g1IRiKBsIPxcH+W1Jt9da3nCtdMh92JB3kwyq6wDbA2fwI45som+cqiCr3PCmbA//mDGGnl8SSJqsr7doyyzRWkjdzew8xk/1RfoSCY92OvT+t3YkAdPeuFAFhivzG49VJhEWfl/ZKAVVf8L/UVOI4T64pitlnATpcxldJRbyWAXOwtz+e9q4UwA2L5E/TkPQccCsSLTl4fSIG1ecJBGpb5YSy47yROcYVHeQIDAQAB"
)


def _read_tlv(data: bytes, offset: int) -> Tuple[int, bytes, int]:
    tag = data[offset]
    offset += 1
    length = data[offset]
    offset += 1
    if length & 0x80:
        count = length & 0x7F
        length = int.from_bytes(data[offset:offset + count], "big")
        offset += count
    end = offset + length
    return tag, data[offset:end], end


def _public_numbers() -> Tuple[int, int]:
    der = base64.b64decode(PORTAL_PUBLIC_KEY_B64)
    tag, sequence, _ = _read_tlv(der, 0)
    if tag != 0x30:
        raise ValueError("invalid RSA public key")
    offset = 0
    _, _, offset = _read_tlv(sequence, offset)  # AlgorithmIdentifier
    tag, bit_string, offset = _read_tlv(sequence, offset)
    if tag != 0x03 or not bit_string or bit_string[0] != 0:
        raise ValueError("invalid RSA public key bit string")
    tag, rsa_sequence, _ = _read_tlv(bit_string[1:], 0)
    if tag != 0x30:
        raise ValueError("invalid RSA public key sequence")
    tag, modulus, offset = _read_tlv(rsa_sequence, 0)
    if tag != 0x02:
        raise ValueError("invalid RSA modulus")
    tag, exponent, _ = _read_tlv(rsa_sequence, offset)
    if tag != 0x02:
        raise ValueError("invalid RSA exponent")
    return int.from_bytes(modulus, "big"), int.from_bytes(exponent, "big")


def encrypt_password(value: str) -> str:
    """Return the portal-compatible RSA/PKCS#1 v1.5 Base64 ciphertext."""
    message = value.encode("utf-8")
    modulus, exponent = _public_numbers()
    key_size = (modulus.bit_length() + 7) // 8
    if len(message) > key_size - 11:
        raise ValueError("密码过长，无法使用门户 RSA 公钥加密")
    padding_size = key_size - len(message) - 3
    rng = random.SystemRandom()
    padding = bytes(rng.randrange(1, 256) for _ in range(padding_size))
    encoded = b"\x00\x02" + padding + b"\x00" + message
    encrypted = pow(int.from_bytes(encoded, "big"), exponent, modulus)
    return base64.b64encode(encrypted.to_bytes(key_size, "big")).decode("ascii")
