import base64
import tempfile
import unittest
from pathlib import Path

from huffman_coding_python.image_codec import (
	compress_blob_text,
	decompress_image,
	decompress_blob_text,
	image_to_blob_text,
	round_trip_image,
)
from huffman_coding_python import main as cli_main


class ImageCodecTests(unittest.TestCase):
	def test_blob_text_round_trip_handles_single_symbol(self):
		compressed = compress_blob_text("AAAA")

		self.assertEqual(decompress_blob_text(compressed), "AAAA")

	def test_round_trip_image_preserves_all_bytes(self):
		image_bytes = b"\x00\x89PNG\r\n\x1a\n\xff\x00"

		with tempfile.TemporaryDirectory() as temp_dir:
			source_path = Path(temp_dir) / "image.png"
			source_path.write_bytes(image_bytes)

			blob_text = image_to_blob_text(source_path)
			self.assertEqual(
				blob_text,
				base64.b64encode(image_bytes).decode("ascii"),
			)

			output_path = round_trip_image(source_path)

			self.assertEqual(output_path, Path(temp_dir) / "image_decompressed.png")
			compressed_path = Path(temp_dir) / "image.bin"
			self.assertTrue(compressed_path.is_file())
			self.assertEqual(output_path.read_bytes(), image_bytes)

			second_output = Path(temp_dir) / "restored_again.png"
			self.assertEqual(
				decompress_image(compressed_path, second_output),
				second_output,
			)
			self.assertEqual(second_output.read_bytes(), image_bytes)

	def test_cli_selects_image_mode(self):
		image_bytes = b"\x00image\xff"

		with tempfile.TemporaryDirectory() as temp_dir:
			source_path = Path(temp_dir) / "image.jpg"
			output_path = Path(temp_dir) / "restored.jpg"
			compressed_path = Path(temp_dir) / "image.bin"
			source_path.write_bytes(image_bytes)

			self.assertEqual(
				cli_main(
					[
						"--mode",
						"image",
						"--input",
						str(source_path),
						"--output",
						str(output_path),
						"--compressed-output",
						str(compressed_path),
					]
				),
				0,
			)
			self.assertTrue(compressed_path.is_file())
			self.assertEqual(output_path.read_bytes(), image_bytes)

	def test_cli_selects_text_mode(self):
		text = "Huffman coding is lossless."

		with tempfile.TemporaryDirectory() as temp_dir:
			source_path = Path(temp_dir) / "sample.txt"
			source_path.write_text(text, encoding="utf-8")

			self.assertEqual(
				cli_main(["--mode", "text", "--input", str(source_path)]),
				0,
			)
			self.assertEqual(
				source_path.with_name("sample_decompressed.txt").read_text(
					encoding="utf-8"
				),
				text,
			)


if __name__ == "__main__":
	unittest.main()
