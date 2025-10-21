#!/usr/bin/env python3
"""
Audio Downloader GUI - Simple GUI for downloading MP3 files from web pages
"""

import sys
import threading
from pathlib import Path
from tkinter import Tk, Frame, Label, Entry, Button, Checkbutton, Scrollbar, Text
from tkinter import StringVar, IntVar, filedialog, messagebox
from tkinter.ttk import Progressbar
import re
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup


class AudioDownloaderGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Audio Downloader")
        self.root.geometry("800x600")

        self.audio_urls = []
        self.checkboxes = []
        self.checkbox_vars = []
        self.output_dir = Path("downloads")

        self.create_widgets()

    def create_widgets(self):
        # URL Input Section
        input_frame = Frame(self.root, padx=10, pady=10)
        input_frame.pack(fill="x")

        Label(input_frame, text="URL:").pack(side="left")

        self.url_var = StringVar()
        self.url_entry = Entry(input_frame, textvariable=self.url_var, width=60)
        self.url_entry.pack(side="left", padx=5, fill="x", expand=True)

        self.scan_button = Button(input_frame, text="Scan", command=self.scan_url)
        self.scan_button.pack(side="left", padx=5)

        # Output Directory Section
        dir_frame = Frame(self.root, padx=10, pady=5)
        dir_frame.pack(fill="x")

        Label(dir_frame, text="Output:").pack(side="left")

        self.dir_var = StringVar(value=str(self.output_dir))
        self.dir_entry = Entry(dir_frame, textvariable=self.dir_var, width=60, state="readonly")
        self.dir_entry.pack(side="left", padx=5, fill="x", expand=True)

        self.browse_button = Button(dir_frame, text="Browse", command=self.browse_directory)
        self.browse_button.pack(side="left", padx=5)

        # MP3 List Section
        list_frame = Frame(self.root, padx=10, pady=10)
        list_frame.pack(fill="both", expand=True)

        Label(list_frame, text="Found MP3 Files:").pack(anchor="w")

        # Scrollable frame for checkboxes
        self.canvas_frame = Frame(list_frame)
        self.canvas_frame.pack(fill="both", expand=True)

        self.scrollbar = Scrollbar(self.canvas_frame)
        self.scrollbar.pack(side="right", fill="y")

        self.mp3_text = Text(self.canvas_frame, height=15, yscrollcommand=self.scrollbar.set)
        self.mp3_text.pack(side="left", fill="both", expand=True)
        self.scrollbar.config(command=self.mp3_text.yview)
        self.mp3_text.config(state="disabled")

        # Buttons Section
        button_frame = Frame(self.root, padx=10, pady=10)
        button_frame.pack(fill="x")

        self.select_all_button = Button(button_frame, text="Select All", command=self.select_all, state="disabled")
        self.select_all_button.pack(side="left", padx=5)

        self.deselect_all_button = Button(button_frame, text="Deselect All", command=self.deselect_all, state="disabled")
        self.deselect_all_button.pack(side="left", padx=5)

        self.download_button = Button(button_frame, text="Download Selected", command=self.download_selected, state="disabled")
        self.download_button.pack(side="right", padx=5)

        # Progress Section
        progress_frame = Frame(self.root, padx=10, pady=5)
        progress_frame.pack(fill="x")

        self.progress_var = StringVar(value="Ready")
        self.progress_label = Label(progress_frame, textvariable=self.progress_var)
        self.progress_label.pack(anchor="w")

        self.progress_bar = Progressbar(progress_frame, mode="determinate")
        self.progress_bar.pack(fill="x", pady=5)

    def browse_directory(self):
        directory = filedialog.askdirectory(initialdir=self.output_dir)
        if directory:
            self.output_dir = Path(directory)
            self.dir_var.set(str(self.output_dir))

    def is_audio_url(self, url):
        """Check if URL points to an audio file based on extension or path."""
        audio_extensions = ['.mp3', '.wav', '.ogg', '.m4a', '.aac', '.flac', '.wma']
        parsed = urlparse(url)
        path = parsed.path.lower()
        return any(ext in path for ext in audio_extensions)

    def find_audio_urls(self, url):
        """Find all audio file URLs on a given page."""
        # Check if the URL itself is a direct audio file
        if self.is_audio_url(url):
            return [url]

        try:
            response = requests.get(url, timeout=10, stream=True)
            response.raise_for_status()

            # Check Content-Type header for audio
            content_type = response.headers.get('Content-Type', '').lower()
            if 'audio' in content_type:
                return [url]

            # Get full content for parsing
            content = b''
            for chunk in response.iter_content(chunk_size=8192):
                content += chunk
                if len(content) > 5_000_000:  # Limit to 5MB for parsing
                    break

        except requests.RequestException as e:
            self.progress_var.set(f"Error: {e}")
            return []

        soup = BeautifulSoup(content, 'html.parser')
        audio_urls = set()

        # Find <audio> tags
        for audio_tag in soup.find_all('audio'):
            if audio_tag.get('src'):
                audio_urls.add(urljoin(url, audio_tag['src']))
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
        for match in audio_pattern.finditer(content.decode('utf-8', errors='ignore')):
            audio_urls.add(match.group(0))

        return list(audio_urls)

    def scan_url(self):
        url = self.url_var.get().strip()
        if not url:
            messagebox.showwarning("No URL", "Please enter a URL to scan")
            return

        self.progress_var.set("Scanning for audio files...")
        self.scan_button.config(state="disabled")

        # Run scan in separate thread
        thread = threading.Thread(target=self._scan_thread, args=(url,))
        thread.daemon = True
        thread.start()

    def _scan_thread(self, url):
        self.audio_urls = self.find_audio_urls(url)
        self.root.after(0, self._update_mp3_list)

    def _update_mp3_list(self):
        self.mp3_text.config(state="normal")
        self.mp3_text.delete(1.0, "end")

        self.checkboxes = []
        self.checkbox_vars = []

        if not self.audio_urls:
            self.mp3_text.insert("end", "No audio files found.")
            self.progress_var.set("No audio files found")
            self.select_all_button.config(state="disabled")
            self.deselect_all_button.config(state="disabled")
            self.download_button.config(state="disabled")
        else:
            for i, audio_url in enumerate(self.audio_urls, 1):
                var = IntVar(value=1)  # Selected by default
                self.checkbox_vars.append(var)

                cb = Checkbutton(self.mp3_text, text=f"{i}. {audio_url}", variable=var)
                self.checkboxes.append(cb)

                self.mp3_text.window_create("end", window=cb)
                self.mp3_text.insert("end", "\n")

            self.progress_var.set(f"Found {len(self.audio_urls)} audio file(s)")
            self.select_all_button.config(state="normal")
            self.deselect_all_button.config(state="normal")
            self.download_button.config(state="normal")

        self.mp3_text.config(state="disabled")
        self.scan_button.config(state="normal")

    def select_all(self):
        for var in self.checkbox_vars:
            var.set(1)

    def deselect_all(self):
        for var in self.checkbox_vars:
            var.set(0)

    def download_selected(self):
        selected_urls = [url for url, var in zip(self.audio_urls, self.checkbox_vars) if var.get() == 1]

        if not selected_urls:
            messagebox.showwarning("No Selection", "Please select at least one file to download")
            return

        self.progress_var.set(f"Downloading {len(selected_urls)} file(s)...")
        self.download_button.config(state="disabled")
        self.scan_button.config(state="disabled")

        # Run download in separate thread
        thread = threading.Thread(target=self._download_thread, args=(selected_urls,))
        thread.daemon = True
        thread.start()

    def _download_thread(self, urls):
        total = len(urls)
        successful = 0

        for i, url in enumerate(urls, 1):
            self.root.after(0, lambda i=i, total=total: self.progress_var.set(f"Downloading {i}/{total}..."))
            self.root.after(0, lambda i=i, total=total: self.progress_bar.config(value=(i-1)/total*100))

            if self._download_audio(url):
                successful += 1

        self.root.after(0, lambda: self.progress_bar.config(value=100))
        self.root.after(0, lambda: self.progress_var.set(f"Downloaded {successful}/{total} file(s) successfully"))
        self.root.after(0, lambda: self.download_button.config(state="normal"))
        self.root.after(0, lambda: self.scan_button.config(state="normal"))
        self.root.after(0, lambda: messagebox.showinfo("Download Complete", f"Downloaded {successful}/{total} file(s) to {self.output_dir}"))

    def _download_audio(self, url):
        """Download an audio file from a URL."""
        try:
            response = requests.get(url, stream=True, timeout=30)
            response.raise_for_status()

            # Get filename from URL
            parsed_url = urlparse(url)
            filename = Path(parsed_url.path).name
            if not filename:
                filename = "audio_file.mp3"

            # Ensure output directory exists
            self.output_dir.mkdir(parents=True, exist_ok=True)

            output_path = self.output_dir / filename

            # Download file
            with open(output_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)

            return True

        except Exception as e:
            print(f"Error downloading {url}: {e}", file=sys.stderr)
            return False


def main():
    root = Tk()
    app = AudioDownloaderGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
