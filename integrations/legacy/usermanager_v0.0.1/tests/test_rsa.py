import base64
import unittest

from usermanager.rsa import encrypt_password


class RsaTests(unittest.TestCase):
    def test_encrypt_returns_2048_bit_ciphertext(self):
        first = encrypt_password("ExamplePassA1")
        second = encrypt_password("ExamplePassA1")
        self.assertEqual(len(base64.b64decode(first)), 256)
        self.assertEqual(len(base64.b64decode(second)), 256)
        self.assertNotEqual(first, second)


if __name__ == "__main__":
    unittest.main()

