import argparse
from pathlib import Path

from .main import HuffmanCoding
from .image_codec import round_trip_image


def main(argv: list[str] | None = None) -> int:
	parser = argparse.ArgumentParser(description="Compress and decompress files.")
	parser.add_argument(
		"--mode",
		"-m",
		choices=("text", "image"),
		default="text",
		help="Choose text-file or image round-trip processing (default: text)",
	)
	parser.add_argument(
		"--input",
		"-i",
		type=Path,
		help="Input file (defaults to the bundled sample for the selected mode)",
	)
	parser.add_argument(
		"--output",
		"-o",
		type=Path,
		help="Restored image path (defaults beside the input image)",
	)
	parser.add_argument(
		"--compressed-output",
		type=Path,
		help="Compressed binary path (defaults beside the input image)",
	)
	args = parser.parse_args(argv)

	if args.mode == "image":
		path = args.input or Path("src/files/images/photo.jpg")
		compressed_path = args.compressed_output or path.with_suffix(".bin")
		output_path = round_trip_image(path, args.output, compressed_path)
		print(f"Compressed image path: {compressed_path}")
		print(f"Decompressed image path: {output_path}")
		return 0

	if args.output is not None or args.compressed_output is not None:
		parser.error("Image output options can only be used with --mode image")

	path = args.input or Path("src/files/text/sample.txt")
	h = HuffmanCoding(str(path))

	compressed_path = h.compress()
	print("Compressed file path: " + compressed_path)

	decompressed_path = h.decompress(compressed_path)
	print("Decompressed file path: " + decompressed_path)
	return 0