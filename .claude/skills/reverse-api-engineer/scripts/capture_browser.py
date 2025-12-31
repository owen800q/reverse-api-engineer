#!/usr/bin/env python3
"""
Browser Traffic Capture Script for Reverse API Engineering

This script launches a browser with HAR (HTTP Archive) recording enabled.
Navigate to websites, interact with them, and all HTTP traffic will be captured.
Close the browser to save the HAR file.

Usage:
    python capture_browser.py [OPTIONS] [START_URL]

Options:
    --output, -o    Output path for HAR file (default: ./capture/recording.har)
    --headless      Run in headless mode (not recommended for manual capture)
    --no-stealth    Disable stealth mode

Examples:
    python capture_browser.py https://api.example.com
    python capture_browser.py -o ./my_capture.har https://example.com
"""

import argparse
import json
import random
import signal
import sys
from pathlib import Path
from datetime import datetime

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    print("Error: playwright is not installed.")
    print("Install with: pip install playwright && playwright install chromium")
    sys.exit(1)

try:
    from playwright_stealth import Stealth
    HAS_STEALTH = True
except ImportError:
    HAS_STEALTH = False

# Realistic Chrome user agents (late 2024/2025)
USER_AGENTS = [
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
]

# Stealth JavaScript to bypass common detection
STEALTH_JS = """
// Override navigator.webdriver
Object.defineProperty(navigator, 'webdriver', {
    get: () => undefined,
});

// Override navigator.plugins
Object.defineProperty(navigator, 'plugins', {
    get: () => {
        const plugins = [
            { name: 'Chrome PDF Plugin', filename: 'internal-pdf-viewer', description: 'Portable Document Format' },
            { name: 'Chrome PDF Viewer', filename: 'mhjfbmdgcfjbbpaeojofohoefgiehjai', description: '' },
            { name: 'Native Client', filename: 'internal-nacl-plugin', description: '' },
        ];
        plugins.item = (index) => plugins[index];
        plugins.namedItem = (name) => plugins.find(p => p.name === name) || null;
        plugins.refresh = () => {};
        return plugins;
    },
});

// Override navigator.languages
Object.defineProperty(navigator, 'languages', {
    get: () => ['en-US', 'en'],
});

// Remove automation properties
delete window.cdc_adoQpoasnfa76pfcZLmcfl_Array;
delete window.cdc_adoQpoasnfa76pfcZLmcfl_Object;
delete window.cdc_adoQpoasnfa76pfcZLmcfl_Promise;
delete window.cdc_adoQpoasnfa76pfcZLmcfl_Proxy;
delete window.cdc_adoQpoasnfa76pfcZLmcfl_Symbol;

// Setup chrome.runtime
if (!window.chrome) window.chrome = {};
window.chrome.runtime = {
    PlatformOs: { MAC: 'mac', WIN: 'win', ANDROID: 'android', CROS: 'cros', LINUX: 'linux', OPENBSD: 'openbsd' },
    PlatformArch: { ARM: 'arm', X86_32: 'x86-32', X86_64: 'x86-64' },
};

// Override WebGL
const getParameter = WebGLRenderingContext.prototype.getParameter;
WebGLRenderingContext.prototype.getParameter = function(parameter) {
    if (parameter === 37445) return 'Google Inc. (Apple)';
    if (parameter === 37446) return 'ANGLE (Apple, ANGLE Metal Renderer: Apple M1 Pro, Unspecified Version)';
    return getParameter.call(this, parameter);
};

// Spoof hardware
Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => 8 });
Object.defineProperty(navigator, 'deviceMemory', { get: () => 8 });
"""


class BrowserCapture:
    """Browser traffic capture with HAR recording."""

    def __init__(
        self,
        output_path: str = "./capture/recording.har",
        headless: bool = False,
        stealth: bool = True,
    ):
        self.output_path = Path(output_path)
        self.headless = headless
        self.stealth = stealth
        self.metadata_path = self.output_path.parent / "metadata.json"
        self._playwright = None
        self._browser = None
        self._context = None
        self._start_time = None

    def _handle_signal(self, signum, frame):
        """Handle interrupt signals gracefully."""
        print("\n\nTerminating capture...")
        self.close()
        sys.exit(0)

    def _save_metadata(self, start_url: str = None):
        """Save capture metadata."""
        metadata = {
            "capture_time": self._start_time,
            "end_time": datetime.now().isoformat(),
            "har_file": str(self.output_path),
            "start_url": start_url,
            "stealth_mode": self.stealth,
            "user_agent": self._user_agent if hasattr(self, '_user_agent') else None,
        }
        with open(self.metadata_path, "w") as f:
            json.dump(metadata, f, indent=2)

    def start(self, start_url: str = None) -> Path:
        """Start browser with HAR recording. Returns HAR path when done."""
        self._start_time = datetime.now().isoformat()
        self._user_agent = random.choice(USER_AGENTS)

        # Ensure output directory exists
        self.output_path.parent.mkdir(parents=True, exist_ok=True)

        # Setup signal handlers
        signal.signal(signal.SIGINT, self._handle_signal)
        signal.signal(signal.SIGTERM, self._handle_signal)

        print("=" * 60)
        print("BROWSER TRAFFIC CAPTURE")
        print("=" * 60)
        print(f"Output: {self.output_path}")
        print(f"Stealth: {'enabled' if self.stealth else 'disabled'}")
        print()
        print("Instructions:")
        print("  1. Navigate to the target website")
        print("  2. Interact with the site (login, click, etc.)")
        print("  3. Close the browser when done")
        print()
        print("All HTTP traffic will be recorded to the HAR file.")
        print("=" * 60)
        print()

        self._playwright = sync_playwright().start()

        # Chrome arguments for stealth
        chrome_args = [
            "--start-maximized",
            "--disable-blink-features=AutomationControlled",
        ]
        if self.stealth:
            chrome_args.extend([
                "--disable-features=IsolateOrigins,site-per-process",
                "--disable-infobars",
                "--no-first-run",
                "--no-default-browser-check",
            ])

        self._browser = self._playwright.chromium.launch(
            headless=self.headless,
            args=chrome_args,
            ignore_default_args=["--enable-automation"],
        )

        # Create context with HAR recording
        self._context = self._browser.new_context(
            record_har_path=str(self.output_path),
            record_har_content="attach",
            no_viewport=True,
            locale="en-US",
            timezone_id="America/New_York",
            user_agent=self._user_agent,
            extra_http_headers={
                "Accept-Language": "en-US,en;q=0.9",
                "sec-ch-ua": '"Google Chrome";v="131", "Chromium";v="131"',
                "sec-ch-ua-mobile": "?0",
                "sec-ch-ua-platform": '"macOS"',
            },
        )

        # Apply stealth evasions
        if self.stealth:
            if HAS_STEALTH:
                stealth = Stealth()
                stealth.apply_stealth_sync(self._context)
            self._context.add_init_script(STEALTH_JS)

        # Open page
        page = self._context.new_page()

        if start_url:
            print(f"Navigating to: {start_url}")
            page.goto(start_url, wait_until="domcontentloaded")
        else:
            page.goto("about:blank")

        print("Browser launched. Waiting for you to browse...")
        print()

        # Wait for browser to close
        try:
            while self._context.pages:
                self._context.pages[0].wait_for_timeout(100)
        except Exception:
            pass

        return self.close(start_url)

    def close(self, start_url: str = None) -> Path:
        """Close browser and save HAR file."""
        print()
        print("Browser closed. Saving HAR file...")

        if self._context:
            try:
                self._context.close()
                if self.output_path.exists():
                    size = self.output_path.stat().st_size
                    print(f"HAR saved: {size:,} bytes")
            except Exception as e:
                print(f"Warning: Error saving HAR: {e}")
            self._context = None

        if self._browser:
            try:
                self._browser.close()
            except Exception:
                pass
            self._browser = None

        if self._playwright:
            try:
                self._playwright.stop()
            except Exception:
                pass
            self._playwright = None

        # Save metadata
        self._save_metadata(start_url)
        print(f"Metadata saved: {self.metadata_path}")

        print()
        print("=" * 60)
        print("CAPTURE COMPLETE")
        print("=" * 60)
        print(f"HAR file: {self.output_path}")
        print(f"Metadata: {self.metadata_path}")
        print()
        print("Next step: Analyze the HAR file to generate API client")
        print("=" * 60)

        return self.output_path


def main():
    parser = argparse.ArgumentParser(
        description="Capture browser traffic to HAR file for API reverse engineering"
    )
    parser.add_argument(
        "url",
        nargs="?",
        help="Starting URL to navigate to",
    )
    parser.add_argument(
        "-o", "--output",
        default="./capture/recording.har",
        help="Output path for HAR file (default: ./capture/recording.har)",
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Run browser in headless mode",
    )
    parser.add_argument(
        "--no-stealth",
        action="store_true",
        help="Disable stealth mode",
    )

    args = parser.parse_args()

    capture = BrowserCapture(
        output_path=args.output,
        headless=args.headless,
        stealth=not args.no_stealth,
    )

    har_path = capture.start(args.url)
    print(f"\nHAR file saved to: {har_path}")


if __name__ == "__main__":
    main()
