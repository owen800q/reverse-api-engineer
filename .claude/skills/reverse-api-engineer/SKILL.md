---
name: reverse-api-engineer
description: Reverse engineer APIs from browser traffic. Use when the user wants to capture browser HTTP traffic, analyze HAR files, generate Python API clients from HAR data, or automate API reverse engineering. Triggers on phrases like "capture traffic", "record HAR", "reverse engineer API", "generate API client from HAR", "analyze browser requests".
---

# Reverse API Engineer

Capture browser traffic and automatically generate production-ready Python API clients.

## Overview

This skill enables you to:
1. **Capture browser traffic** - Launch a browser with HAR recording to capture HTTP requests
2. **Analyze HAR files** - Parse and understand API patterns from HAR data
3. **Generate API clients** - Create production-ready Python code that replicates the captured API calls

## Prerequisites

Ensure Playwright is installed:
```bash
pip install playwright playwright-stealth
playwright install chromium
```

## Workflow

### Step 1: Capture Browser Traffic

When the user wants to capture browser traffic, create and run a capture script:

```python
"""Browser capture script with HAR recording."""
import json
import random
from pathlib import Path
from playwright.sync_api import sync_playwright

# Stealth configuration
USER_AGENTS = [
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
]

STEALTH_JS = """
Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
Object.defineProperty(navigator, 'languages', { get: () => ['en-US', 'en'] });
Object.defineProperty(navigator, 'plugins', {
    get: () => {
        const plugins = [
            { name: 'Chrome PDF Plugin', filename: 'internal-pdf-viewer' },
            { name: 'Chrome PDF Viewer', filename: 'mhjfbmdgcfjbbpaeojofohoefgiehjai' },
        ];
        plugins.item = (i) => plugins[i];
        plugins.namedItem = (n) => plugins.find(p => p.name === n);
        return plugins;
    }
});
"""

def capture_traffic(har_path: str, start_url: str = None):
    """Launch browser with HAR recording."""
    har_file = Path(har_path)
    har_file.parent.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=False,
            args=[
                "--start-maximized",
                "--disable-blink-features=AutomationControlled",
            ]
        )

        context = browser.new_context(
            record_har_path=str(har_file),
            record_har_content="attach",
            no_viewport=True,
            user_agent=random.choice(USER_AGENTS),
        )

        context.add_init_script(STEALTH_JS)
        page = context.new_page()

        if start_url:
            page.goto(start_url, wait_until="domcontentloaded")

        print(f"Browser launched. Navigate and interact to record traffic.")
        print(f"Close the browser when done to save the HAR file.")

        # Wait for browser to close
        try:
            while context.pages:
                context.pages[0].wait_for_timeout(100)
        except:
            pass

        context.close()
        browser.close()

    print(f"HAR saved to: {har_file}")
    return str(har_file)

if __name__ == "__main__":
    import sys
    url = sys.argv[1] if len(sys.argv) > 1 else None
    capture_traffic("./capture/recording.har", url)
```

### Step 2: Analyze HAR File

When analyzing a HAR file, follow this structured approach:

1. **Read the HAR file** using the Read tool
2. **Parse the JSON structure** to extract:
   - All HTTP requests and responses
   - Request methods (GET, POST, PUT, DELETE)
   - URLs and endpoints
   - Headers (especially authentication)
   - Request bodies and parameters
   - Response structures

3. **Identify patterns**:
   - Authentication mechanisms (cookies, tokens, API keys)
   - CSRF tokens or security headers
   - Required vs optional parameters
   - Data formats (JSON, form data, multipart)

### Step 3: Generate Python API Client

Create a production-ready Python script with these requirements:

```python
"""
Generated API Client Template
"""
import logging
import requests
from typing import Any, Dict, Optional

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class APIClient:
    """Client for [Service Name] API."""

    def __init__(self, base_url: str, session: requests.Session = None):
        """Initialize the API client.

        Args:
            base_url: Base URL for the API
            session: Optional requests session for connection pooling
        """
        self.base_url = base_url.rstrip('/')
        self.session = session or requests.Session()

        # Set default headers discovered from HAR
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 ...',
            'Accept': 'application/json',
            # Add other common headers from HAR
        })

    def _make_request(
        self,
        method: str,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None,
        data: Optional[Dict[str, Any]] = None,
        json: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> requests.Response:
        """Make an HTTP request with error handling.

        Args:
            method: HTTP method (GET, POST, etc.)
            endpoint: API endpoint path
            params: Query parameters
            data: Form data
            json: JSON body
            headers: Additional headers

        Returns:
            Response object

        Raises:
            requests.HTTPError: On HTTP errors
        """
        url = f"{self.base_url}{endpoint}"

        try:
            response = self.session.request(
                method=method,
                url=url,
                params=params,
                data=data,
                json=json,
                headers=headers,
            )
            response.raise_for_status()
            return response
        except requests.HTTPError as e:
            logger.error(f"HTTP error: {e}")
            raise
        except requests.RequestException as e:
            logger.error(f"Request failed: {e}")
            raise

    # Add endpoint methods here based on HAR analysis
    def get_resource(self, resource_id: str) -> Dict[str, Any]:
        """Get a resource by ID.

        Args:
            resource_id: The resource identifier

        Returns:
            Resource data as dictionary
        """
        response = self._make_request('GET', f'/api/resource/{resource_id}')
        return response.json()


if __name__ == "__main__":
    # Example usage
    client = APIClient("https://api.example.com")
    result = client.get_resource("123")
    print(result)
```

## HAR Analysis Checklist

When analyzing a HAR file, extract and document:

### Endpoints
- [ ] List all unique API endpoints
- [ ] Document HTTP methods for each
- [ ] Note URL patterns and path parameters

### Authentication
- [ ] Cookie-based sessions
- [ ] Bearer tokens (Authorization header)
- [ ] API keys (header or query param)
- [ ] CSRF tokens
- [ ] OAuth flows

### Request Structure
- [ ] Required headers
- [ ] Query parameters
- [ ] Request body format (JSON, form, multipart)
- [ ] Content-Type requirements

### Response Structure
- [ ] Response format (JSON, XML, etc.)
- [ ] Data structures and types
- [ ] Pagination patterns
- [ ] Error response formats

## Code Quality Standards

Generated code must include:
- Type hints for all parameters and returns
- Comprehensive docstrings
- Error handling with try-except
- Logging for debugging
- Session management for efficiency
- Production-ready patterns

## Handling Bot Detection

If the target site has bot detection:

1. **First try**: Use `requests` with proper headers from HAR
2. **If blocked**: Switch to Playwright with stealth mode
3. **Document**: Note any anti-bot measures discovered

```python
# Playwright approach for bot-protected sites
from playwright.sync_api import sync_playwright

def fetch_with_playwright(url: str) -> str:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        context.add_init_script(STEALTH_JS)  # Use stealth script from above
        page = context.new_page()
        page.goto(url)
        content = page.content()
        browser.close()
        return content
```

## Output Files

Generate these files in the output directory:

1. **api_client.py** - Main API client implementation
2. **README.md** - Documentation including:
   - Discovered APIs
   - Authentication method
   - Usage examples
   - Limitations

## Testing

After generating code:
1. Test each endpoint function
2. Verify authentication works
3. Check error handling
4. Document any issues

You have up to 5 attempts to fix issues before reporting limitations.

## Example Session

User: "Capture traffic from example.com and generate an API client"

Steps:
1. Create capture script and save to `./capture_browser.py`
2. Run: `python capture_browser.py https://example.com`
3. User browses and closes browser
4. Analyze `./capture/recording.har`
5. Generate `./api_client.py` and `./README.md`
6. Test the generated client
7. Report findings to user
