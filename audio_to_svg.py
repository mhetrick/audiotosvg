#!/usr/bin/env python3
"""Convert an audio file to an SVG waveform visualization."""

import wave
import struct
import argparse
from pathlib import Path


def read_wav(filepath: str) -> tuple[list[float], int]:
    """Read a WAV file and return normalized samples and sample rate."""
    with wave.open(filepath, 'rb') as wav:
        n_channels = wav.getnchannels()
        sample_width = wav.getsampwidth()
        sample_rate = wav.getframerate()
        n_frames = wav.getnframes()

        raw_data = wav.readframes(n_frames)

        # Determine format string based on sample width
        if sample_width == 1:
            fmt = f'{n_frames * n_channels}B'  # unsigned char
            max_val = 128.0
            offset = 128
        elif sample_width == 2:
            fmt = f'{n_frames * n_channels}h'  # signed short
            max_val = 32768.0
            offset = 0
        elif sample_width == 4:
            fmt = f'{n_frames * n_channels}i'  # signed int
            max_val = 2147483648.0
            offset = 0
        else:
            raise ValueError(f"Unsupported sample width: {sample_width}")

        samples = struct.unpack(fmt, raw_data)

        # If stereo, mix down to mono
        if n_channels == 2:
            samples = [(samples[i] + samples[i + 1]) / 2 for i in range(0, len(samples), 2)]

        # Normalize to -1.0 to 1.0
        normalized = [(s - offset) / max_val for s in samples]

        return normalized, sample_rate


def downsample(samples: list[float], target_points: int) -> list[tuple[float, float]]:
    """Downsample audio to target number of points, keeping min/max per bucket."""
    if len(samples) <= target_points:
        return [(s, s) for s in samples]

    bucket_size = len(samples) / target_points
    result = []

    for i in range(target_points):
        start = int(i * bucket_size)
        end = int((i + 1) * bucket_size)
        bucket = samples[start:end]
        if bucket:
            result.append((min(bucket), max(bucket)))
        else:
            result.append((0.0, 0.0))

    return result


def generate_svg(samples: list[tuple[float, float]], width: int = 1000, height: int = 200,
                 color: str = "#3498db", background: str = "none") -> str:
    """Generate an SVG waveform from min/max sample pairs."""

    # Calculate dimensions
    mid_y = height / 2
    amplitude = height / 2 * 0.9  # Leave some margin

    # Build the waveform path - draw as filled shape
    points_top = []
    points_bottom = []

    for i, (min_val, max_val) in enumerate(samples):
        x = (i / len(samples)) * width
        y_top = mid_y - (max_val * amplitude)
        y_bottom = mid_y - (min_val * amplitude)
        points_top.append(f"{x:.2f},{y_top:.2f}")
        points_bottom.append(f"{x:.2f},{y_bottom:.2f}")

    # Create closed path: top line forward, bottom line backward
    points_bottom.reverse()
    path_data = "M " + " L ".join(points_top) + " L " + " L ".join(points_bottom) + " Z"

    svg = f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">
  <rect width="100%" height="100%" fill="{background}"/>
  <path d="{path_data}" fill="{color}" stroke="none"/>
</svg>'''

    return svg


def main():
    parser = argparse.ArgumentParser(description="Convert audio file to SVG waveform")
    parser.add_argument("input", help="Input WAV file")
    parser.add_argument("-o", "--output", help="Output SVG file (default: input name with .svg)")
    parser.add_argument("-w", "--width", type=int, default=1000, help="SVG width (default: 1000)")
    parser.add_argument("-H", "--height", type=int, default=200, help="SVG height (default: 200)")
    parser.add_argument("-p", "--points", type=int, default=500, help="Number of sample points (default: 500)")
    parser.add_argument("-c", "--color", default="#000000", help="Waveform color (default: #000000)")
    parser.add_argument("-b", "--background", default="none", help="Background color (default: none)")
    parser.add_argument("-d", "--duration", type=float, help="Duration in seconds to use (default: full audio)")

    args = parser.parse_args()

    # Determine output path
    input_path = Path(args.input)
    if args.output:
        output_path = Path(args.output)
    else:
        output_path = input_path.with_suffix('.svg')

    print(f"Reading {input_path}...")
    samples, sample_rate = read_wav(str(input_path))
    total_duration = len(samples) / sample_rate
    print(f"  Loaded {len(samples)} samples at {sample_rate} Hz ({total_duration:.2f}s)")

    # Trim to specified duration if requested
    if args.duration:
        max_samples = int(args.duration * sample_rate)
        if max_samples < len(samples):
            samples = samples[:max_samples]
            print(f"  Trimmed to {args.duration}s ({len(samples)} samples)")

    print(f"Downsampling to {args.points} points...")
    downsampled = downsample(samples, args.points)

    print(f"Generating SVG...")
    svg = generate_svg(downsampled, args.width, args.height, args.color, args.background)

    print(f"Writing {output_path}...")
    output_path.write_text(svg)

    print("Done!")


if __name__ == "__main__":
    main()
