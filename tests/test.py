import os
import tempfile
import unittest
from backend.database import extract_text_from_file


class ExtractionSmokeTest(unittest.TestCase):
    def test_extract_text_from_txt(self):
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as tf:
            tf.write(b"hello mikey")
            path = tf.name
        try:
            self.assertEqual(extract_text_from_file(path, "note.txt"), "hello mikey")
        finally:
            if os.path.exists(path):
                os.remove(path)


if __name__ == "__main__":
    unittest.main()
