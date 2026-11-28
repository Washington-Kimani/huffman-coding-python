import base64
from dataclasses import dataclass
import json
from pathlib import Path

from .main import HuffmanCoding


_MAGIC = b"HUFIMG\x01"
_HEADER_LENGTH_SIZE = 4


@dataclass(frozen=True)
class CompressedBlobText:
	encoded_bits: str
	reverse_mapping: dict[str, str]
	original_length: int


def image_to_blob_text(image_path: str | Path) -> str:
	"""Return an image file's bytes as a Base64 text payload."""
	return base64.b64encode(Path(image_path).read_bytes()).decode("ascii")


def compress_blob_text(blob_text: str) -> CompressedBlobText:
	"""Huffman-encode text and retain the mapping needed to decode it."""
	if not blob_text:
		raise ValueError("Cannot compress empty blob text")

	coding = HuffmanCoding("")
	frequency = coding.make_frequency_dict(blob_text)

	if len(frequency) == 1:
		symbol = next(iter(frequency))
		coding.codes[symbol] = "0"
		coding.reverse_mapping["0"] = symbol
	else:
		coding.make_heap(frequency)
		coding.merge_nodes()
		coding.make_codes()

	return CompressedBlobText(
		encoded_bits=coding.get_encoded_text(blob_text),
		reverse_mapping=coding.reverse_mapping.copy(),
		original_length=len(blob_text),
	)


def decompress_blob_text(compressed: CompressedBlobText) -> str:
	"""Decode a value returned by compress_blob_text."""
	coding = HuffmanCoding("")
	coding.reverse_mapping = compressed.reverse_mapping.copy()
	blob_text = coding.decode_text(compressed.encoded_bits)

	if len(blob_text) != compressed.original_length:
		raise ValueError("Compressed blob text is incomplete or invalid")

	return blob_text


def _pack_bits(encoded_bits: str) -> bytes:
	padded_length = (len(encoded_bits) + 7) // 8 * 8
	padded_bits = encoded_bits.ljust(padded_length, "0")
	return bytes(
		int(padded_bits[offset:offset + 8], 2)
		for offset in range(0, padded_length, 8)
	)


def _write_compressed_image(
	compressed: CompressedBlobText,
	source_path: Path,
	compressed_path: Path,
) -> None:
	header = json.dumps(
		{
			"version": 1,
			"image_name": source_path.name,
			"encoded_bit_length": len(compressed.encoded_bits),
			"original_length": compressed.original_length,
			"reverse_mapping": compressed.reverse_mapping,
		}
	).encode("ascii")

	if len(header) >= 2 ** (_HEADER_LENGTH_SIZE * 8):
		raise ValueError("Compressed image header is too large")

	compressed_path.write_bytes(
		_MAGIC
		+ len(header).to_bytes(_HEADER_LENGTH_SIZE, "big")
		+ header
		+ _pack_bits(compressed.encoded_bits)
	)


def _read_compressed_image(
	compressed_path: Path,
) -> tuple[CompressedBlobText, str]:
	data = compressed_path.read_bytes()
	prefix_length = len(_MAGIC) + _HEADER_LENGTH_SIZE
	if len(data) < prefix_length or not data.startswith(_MAGIC):
		raise ValueError("Invalid compressed image file")

	header_length = int.from_bytes(data[len(_MAGIC):prefix_length], "big")
	header_start = prefix_length
	header_end = header_start + header_length
	if header_length == 0 or header_end > len(data):
		raise ValueError("Invalid compressed image header length")

	try:
		header = json.loads(data[header_start:header_end])
	except (UnicodeDecodeError, json.JSONDecodeError) as error:
		raise ValueError("Invalid compressed image header") from error

	if not isinstance(header, dict) or header.get("version") != 1:
		raise ValueError("Unsupported compressed image format")

	image_name = header.get("image_name")
	if (
		not isinstance(image_name, str)
		or not image_name
		or "/" in image_name
		or "\\" in image_name
	):
		raise ValueError("Invalid original image name in compressed file")

	encoded_bit_length = header.get("encoded_bit_length")
	original_length = header.get("original_length")
	reverse_mapping = header.get("reverse_mapping")
	if (
		not isinstance(encoded_bit_length, int)
		or isinstance(encoded_bit_length, bool)
		or encoded_bit_length <= 0
		or not isinstance(original_length, int)
		or isinstance(original_length, bool)
		or original_length <= 0
		or not isinstance(reverse_mapping, dict)
		or not reverse_mapping
	):
		raise ValueError("Invalid compressed image metadata")

	for code, symbol in reverse_mapping.items():
		if (
			not isinstance(code, str)
			or not code
			or any(bit not in "01" for bit in code)
			or not isinstance(symbol, str)
			or len(symbol) != 1
		):
			raise ValueError("Invalid Huffman mapping in compressed image")

	codes = list(reverse_mapping)
	if len(set(reverse_mapping.values())) != len(reverse_mapping) or any(
		other.startswith(code)
		for index, code in enumerate(codes)
		for other in codes[index + 1:]
	) or any(
		code.startswith(other)
		for index, code in enumerate(codes)
		for other in codes[index + 1:]
	):
		raise ValueError("Invalid Huffman mapping in compressed image")

	payload = data[header_end:]
	expected_payload_length = (encoded_bit_length + 7) // 8
	if len(payload) != expected_payload_length:
		raise ValueError("Compressed image payload has an invalid length")

	padding_bits = (-encoded_bit_length) % 8
	if padding_bits and payload[-1] & ((1 << padding_bits) - 1):
		raise ValueError("Compressed image has invalid padding")

	encoded_bits = "".join(f"{byte:08b}" for byte in payload)[:encoded_bit_length]
	return (
		CompressedBlobText(encoded_bits, reverse_mapping, original_length),
		image_name,
	)


def compress_image(
	image_path: str | Path,
	compressed_path: str | Path | None = None,
) -> Path:
	"""Save an image's Huffman-compressed representation and decoding metadata."""
	source_path = Path(image_path)
	if compressed_path is None:
		compressed_path = source_path.with_suffix(".bin")
	else:
		compressed_path = Path(compressed_path)

	if source_path.resolve() == compressed_path.resolve():
		raise ValueError("Compressed path must differ from the source image path")

	compressed = compress_blob_text(image_to_blob_text(source_path))
	_write_compressed_image(compressed, source_path, compressed_path)
	return compressed_path


def decompress_image(
	compressed_path: str | Path,
	output_path: str | Path | None = None,
) -> Path:
	"""Restore an image from a compressed image file and return its path."""
	compressed_path = Path(compressed_path)
	compressed, image_name = _read_compressed_image(compressed_path)

	if output_path is None:
		original_path = Path(image_name)
		output_path = compressed_path.with_name(
			f"{original_path.stem}_decompressed{original_path.suffix}"
		)
	else:
		output_path = Path(output_path)

	if compressed_path.resolve() == output_path.resolve():
		raise ValueError("Output path must differ from the compressed file path")

	blob_text = decompress_blob_text(compressed)
	image_bytes = base64.b64decode(blob_text, validate=True)
	output_path.write_bytes(image_bytes)
	return output_path


def round_trip_image(
	image_path: str | Path,
	output_path: str | Path | None = None,
	compressed_path: str | Path | None = None,
) -> Path:
	"""Save a compressed image and its restored copy, returning the copy's path."""
	source_path = Path(image_path)
	if output_path is None:
		output_path = source_path.with_name(
			f"{source_path.stem}_decompressed{source_path.suffix}"
		)
	else:
		output_path = Path(output_path)

	if compressed_path is None:
		compressed_path = source_path.with_suffix(".bin")
	else:
		compressed_path = Path(compressed_path)

	if (
		source_path.resolve() == output_path.resolve()
		or source_path.resolve() == compressed_path.resolve()
		or output_path.resolve() == compressed_path.resolve()
	):
		raise ValueError("Source, compressed, and restored paths must be different")

	saved_compressed_path = compress_image(source_path, compressed_path)
	return decompress_image(saved_compressed_path, output_path)
