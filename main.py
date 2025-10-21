#!/usr/bin/env python3
"""
Audio Downloader - Downloads audio files/streams from URLs and converts them to MP3
"""

import argparse
import re
import sys
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup


def is_audio_url(url: str) -> bool:
    """Check if URL points to an audio file based on extension or path."""
    audio_extensions = ['.mp3', '.wav', '.ogg', '.m4a', '.aac', '.flac', '.wma']
    parsed = urlparse(url)
    path = parsed.path.lower()
    return any(ext in path for ext in audio_extensions)


def find_audio_urls(url: str) -> list[str]:
    """
    Find all audio file URLs and streaming URLs on a given page.

    Args:
        url: The URL to search for audio files

    Returns:
        List of audio URLs found
    """
    # Check if the URL itself is a direct audio file
    if is_audio_url(url):
        return [url]

    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()

        # Check Content-Type header for audio
        content_type = response.headers.get('Content-Type', '').lower()
        if 'audio' in content_type:
            return [url]

    except requests.RequestException as e:
        print(f"Error fetching URL: {e}", file=sys.stderr)
        return []

    soup = BeautifulSoup(response.content, 'html.parser')
    audio_urls = set()

    # Find <audio> tags
    for audio_tag in soup.find_all('audio'):
        if audio_tag.get('src'):
            audio_urls.add(urljoin(url, audio_tag['src']))
        # Check for <source> tags within <audio>
        for source in audio_tag.find_all('source'):
            if source.get('src'):
                audio_urls.add(urljoin(url, source['src']))

    # Find direct links to audio files
    audio_extensions = ['.mp3', '.wav', '.ogg', '.m4a', '.aac', '.flac', '.wma']
    for link in soup.find_all('a', href=True):
        href = link['href']
        if any(href.lower().endswith(ext) for ext in audio_extensions):
            audio_urls.add(urljoin(url, href))

    # Find audio URLs in the page source using regex
    audio_pattern = re.compile(r'https?://[^\s<>"]+?\.(?:mp3|wav|ogg|m4a|aac|flac|wma)', re.IGNORECASE)
    for match in audio_pattern.finditer(response.text):
        audio_urls.add(match.group(0))

    return list(audio_urls)


def download_audio(url: str, output_dir: Path) -> bool:
    """
    Download an audio file from a URL.

    Args:
        url: URL of the audio file
        output_dir: Directory to save the file

    Returns:
        True if successful, False otherwise
    """
    try:
        response = requests.get(url, stream=True, timeout=30)
        response.raise_for_status()

        # Get filename from URL
        parsed_url = urlparse(url)
        filename = Path(parsed_url.path).name
        if not filename:
            filename = "audio_file"

        # Ensure output directory exists
        output_dir.mkdir(parents=True, exist_ok=True)

        output_path = output_dir / filename

        # Download file
        with open(output_path, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)

        print(f"Downloaded: {filename}")
        return True

    except requests.RequestException as e:
        print(f"Error downloading {url}: {e}", file=sys.stderr)
        return False


def main():
    parser = argparse.ArgumentParser(
        description="Download audio files/streams from a URL and save as MP3"
    )
    parser.add_argument("url", help="URL to search for audio files")
    parser.add_argument(
        "-o", "--output",
        default="downloads",
        help="Output directory (default: downloads)"
    )

    args = parser.parse_args()

    print(f"Searching for audio files at: {args.url}")
    audio_urls = find_audio_urls(args.url)

    if not audio_urls:
        print("No audio files found on the page.")
        sys.exit(1)

    print(f"\nFound {len(audio_urls)} audio file(s):")
    for i, audio_url in enumerate(audio_urls, 1):
        print(f"  {i}. {audio_url}")

    output_dir = Path(args.output)
    print(f"\nDownloading to: {output_dir.absolute()}")

    successful = 0
    for audio_url in audio_urls:
        if download_audio(audio_url, output_dir):
            successful += 1

    print(f"\nDownloaded {successful}/{len(audio_urls)} files successfully.")


if __name__ == "__main__":
    main()
