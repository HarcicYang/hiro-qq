import hashlib
import secrets

from .curve import EllipticCurve, EllipticPoint


class ECDHProvider:
    def __init__(self, curve: EllipticCurve):
        self._curve = curve
        self._secret = self._create_secret()
        self._public = self._create_public(self._secret)

    def key_exchange(self, bob_pub: bytes, hashed: bool) -> bytes:
        unpacked = self.unpack_public(bob_pub)
        shared = self._create_shared(self._secret, unpacked)
        return self._pack_shared(shared, hashed)

    def unpack_public(self, pub: bytes) -> EllipticPoint:
        length = len(pub)
        if length != self._curve.size * 2 + 1 and length != self._curve.size + 1:
            raise AssertionError("Length of public key does not match")

        x = bytes(1) + pub[1 : self._curve.size + 1]
        if pub[0] == 0x04:  # uncompressed
            y = bytes(1) + pub[self._curve.size + 1 : self._curve.size * 2 + 1]
            return EllipticPoint(int.from_bytes(x, "big"), int.from_bytes(y, "big"))

        px = int.from_bytes(x, "big")
        x_3 = pow(px, 3) % self._curve.P
        ax = px * self._curve.P
        right = (x_3 + ax + self._curve.B) % self._curve.P

        tmp = (self._curve.P + 1) >> 2
        py = pow(right, tmp, self._curve.P)

        if py % 2 == 0:
            tmp = self._curve.P
            tmp -= py
            py = tmp

        return EllipticPoint(px, py)

    def pack_public(self, compress: bool) -> bytes:
        if compress:
            result = bytearray(self._public.x.to_bytes(self._curve.size, "big"))
            result = bytearray(1) + result
            result[0] = 0x02 if (((self._public.y % 2) == 0) ^ ((self._public.y > 0) < 0)) else 0x03
            return bytes(result)

        x = self._public.x.to_bytes(self._curve.size, "big")
        y = self._public.y.to_bytes(self._curve.size, "big")
        result = bytearray(1) + x + y
        result[0] = 0x04
        return bytes(result)

    def _pack_shared(self, shared: EllipticPoint, hashed: bool) -> bytes:
        x = shared.x.to_bytes(self._curve.size, "big")
        if hashed:
            x = hashlib.md5(x[0 : self._curve.pack_size]).digest()
        return x

    def _create_public(self, sec: int) -> EllipticPoint:
        return self._create_shared(sec, self._curve.G)

    def _create_secret(self) -> int:
        return secrets.randbelow(self._curve.N - 1) + 1

    def _create_shared(self, sec: int, pub: EllipticPoint) -> EllipticPoint:
        if sec % self._curve.N == 0 or pub.is_default:
            return EllipticPoint(0, 0)  # default
        if sec < 0:
            return self._create_shared(-sec, -pub)

        if not self._curve.check_on(pub):
            raise AssertionError("Incorrect public key")

        x, y, z = 0, 1, 0
        px, py, pz = pub.x, pub.y, 1
        for bit in bin(sec)[2:]:
            x, y, z = _point_double(self._curve, x, y, z)
            if bit == "1":
                x, y, z = _point_add_jacobian(self._curve, x, y, z, px, py, pz)

        pr = _jacobian_to_affine(self._curve, x, y, z)
        if not self._curve.check_on(pr):
            raise AssertionError("Incorrect result assertion")
        return pr


def _point_add(curve: EllipticCurve, p1: EllipticPoint, p2: EllipticPoint) -> EllipticPoint:
    if p1.is_default:
        return p2
    if p2.is_default:
        return p1

    if p1.x == p2.x:
        if p1.y == p2.y:
            m = (3 * p1.x * p1.x + curve.A) * _mod_inverse(p1.y << 1, curve.P)
        else:
            return EllipticPoint(0, 0)  # default
    else:
        m = (p1.y - p2.y) * _mod_inverse(p1.x - p2.x, curve.P)

    xr = _mod(m * m - p1.x - p2.x, curve.P)
    yr = _mod(m * (p1.x - xr) - p1.y, curve.P)
    return EllipticPoint(xr, yr)


def _point_double(curve: EllipticCurve, x: int, y: int, z: int) -> tuple[int, int, int]:
    if z == 0 or y == 0:
        return 0, 1, 0

    p = curve.P
    yy = y * y % p
    yyyy = yy * yy % p
    zz = z * z % p
    s = 4 * x * yy % p
    m = (3 * x * x + curve.A * zz * zz) % p
    nx = (m * m - 2 * s) % p
    ny = (m * (s - nx) - 8 * yyyy) % p
    nz = 2 * y * z % p
    return nx, ny, nz


def _point_add_jacobian(
    curve: EllipticCurve,
    x1: int,
    y1: int,
    z1: int,
    x2: int,
    y2: int,
    z2: int,
) -> tuple[int, int, int]:
    if z1 == 0:
        return x2, y2, z2
    if z2 == 0:
        return x1, y1, z1

    p = curve.P
    z1z1 = z1 * z1 % p
    z2z2 = z2 * z2 % p
    u1 = x1 * z2z2 % p
    u2 = x2 * z1z1 % p
    s1 = y1 * z2 * z2z2 % p
    s2 = y2 * z1 * z1z1 % p

    if u1 == u2:
        if s1 != s2:
            return 0, 1, 0
        return _point_double(curve, x1, y1, z1)

    h = (u2 - u1) % p
    i = 4 * h * h % p
    j = h * i % p
    r = 2 * (s2 - s1) % p
    v = u1 * i % p
    nx = (r * r - j - 2 * v) % p
    ny = (r * (v - nx) - 2 * s1 * j) % p
    nz = ((z1 + z2) ** 2 - z1z1 - z2z2) * h % p
    return nx, ny, nz


def _jacobian_to_affine(curve: EllipticCurve, x: int, y: int, z: int) -> EllipticPoint:
    if z == 0:
        return EllipticPoint(0, 0)
    p = curve.P
    z_inv = pow(z, -1, p)
    z_inv2 = z_inv * z_inv % p
    return EllipticPoint(x * z_inv2 % p, y * z_inv2 * z_inv % p)


def _mod(a: int, b: int) -> int:
    result = a % b
    if result < 0:
        result += b
    return result


def _mod_inverse(a: int, p: int) -> int:
    try:
        return pow(a, -1, p)
    except ValueError:
        raise AssertionError("Inverse does not exist.")
