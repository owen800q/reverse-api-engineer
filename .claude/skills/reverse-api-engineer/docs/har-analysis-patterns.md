# HAR Analysis Patterns Guide

This document provides detailed patterns for analyzing HAR (HTTP Archive) files to reverse engineer APIs.

## HAR File Structure

A HAR file is JSON with this structure:

```json
{
  "log": {
    "version": "1.2",
    "creator": { "name": "...", "version": "..." },
    "pages": [...],
    "entries": [
      {
        "startedDateTime": "2024-01-15T10:30:00.000Z",
        "time": 123.45,
        "request": {
          "method": "POST",
          "url": "https://api.example.com/v1/users",
          "httpVersion": "HTTP/1.1",
          "headers": [...],
          "queryString": [...],
          "postData": {...},
          "cookies": [...]
        },
        "response": {
          "status": 200,
          "statusText": "OK",
          "headers": [...],
          "content": {
            "size": 1234,
            "mimeType": "application/json",
            "text": "{...}"
          },
          "cookies": [...]
        }
      }
    ]
  }
}
```

## Key Elements to Extract

### 1. API Endpoints

Filter entries for API calls (ignore static assets):

```python
def extract_api_endpoints(har_data):
    """Extract API endpoints from HAR data."""
    api_entries = []

    for entry in har_data['log']['entries']:
        url = entry['request']['url']
        content_type = get_response_content_type(entry)

        # Filter for API calls
        if any([
            '/api/' in url,
            '/v1/' in url,
            '/v2/' in url,
            'application/json' in content_type,
            'application/xml' in content_type,
        ]):
            # Skip common non-API patterns
            if not any([
                url.endswith(('.js', '.css', '.png', '.jpg', '.gif', '.svg', '.woff', '.woff2')),
                '/static/' in url,
                '/assets/' in url,
                'analytics' in url.lower(),
                'tracking' in url.lower(),
            ]):
                api_entries.append(entry)

    return api_entries
```

### 2. Authentication Patterns

#### Cookie-Based Sessions
```python
def extract_session_cookies(har_data):
    """Extract session cookies from HAR."""
    cookies = {}

    for entry in har_data['log']['entries']:
        # Check response cookies (Set-Cookie)
        for cookie in entry['response'].get('cookies', []):
            name = cookie['name']
            if any(keyword in name.lower() for keyword in [
                'session', 'sid', 'auth', 'token', 'jwt', 'csrf'
            ]):
                cookies[name] = {
                    'value': cookie.get('value'),
                    'httpOnly': cookie.get('httpOnly', False),
                    'secure': cookie.get('secure', False),
                    'path': cookie.get('path', '/'),
                }

        # Check request cookies (already in use)
        for cookie in entry['request'].get('cookies', []):
            if cookie['name'] not in cookies:
                cookies[cookie['name']] = {'value': cookie.get('value')}

    return cookies
```

#### Authorization Headers
```python
def extract_auth_headers(har_data):
    """Extract authorization headers from HAR."""
    auth_headers = {}

    for entry in har_data['log']['entries']:
        for header in entry['request']['headers']:
            name = header['name'].lower()
            if name in ['authorization', 'x-api-key', 'x-auth-token', 'x-csrf-token']:
                auth_headers[header['name']] = header['value']

    return auth_headers
```

### 3. Request Patterns

#### Query Parameters
```python
def extract_query_params(entry):
    """Extract query parameters from request."""
    params = {}
    for param in entry['request'].get('queryString', []):
        params[param['name']] = param['value']
    return params
```

#### Request Body
```python
def extract_request_body(entry):
    """Extract and parse request body."""
    post_data = entry['request'].get('postData', {})

    if not post_data:
        return None, None

    mime_type = post_data.get('mimeType', '')
    text = post_data.get('text', '')

    if 'application/json' in mime_type:
        try:
            return 'json', json.loads(text)
        except:
            return 'json', text
    elif 'application/x-www-form-urlencoded' in mime_type:
        params = {}
        for param in post_data.get('params', []):
            params[param['name']] = param['value']
        return 'form', params
    elif 'multipart/form-data' in mime_type:
        return 'multipart', post_data.get('params', [])
    else:
        return mime_type, text
```

### 4. Response Analysis

```python
def analyze_response(entry):
    """Analyze response structure."""
    response = entry['response']
    content = response.get('content', {})

    result = {
        'status': response['status'],
        'content_type': content.get('mimeType', ''),
        'size': content.get('size', 0),
    }

    # Parse response body
    text = content.get('text', '')
    if text and 'application/json' in result['content_type']:
        try:
            result['data'] = json.loads(text)
            result['structure'] = analyze_json_structure(result['data'])
        except:
            result['data'] = text

    return result

def analyze_json_structure(data, depth=0, max_depth=3):
    """Analyze JSON structure for documentation."""
    if depth > max_depth:
        return '...'

    if isinstance(data, dict):
        return {k: analyze_json_structure(v, depth+1) for k, v in list(data.items())[:10]}
    elif isinstance(data, list):
        if data:
            return [analyze_json_structure(data[0], depth+1)]
        return []
    elif isinstance(data, str):
        return 'string'
    elif isinstance(data, bool):
        return 'boolean'
    elif isinstance(data, int):
        return 'integer'
    elif isinstance(data, float):
        return 'number'
    elif data is None:
        return 'null'
    return str(type(data).__name__)
```

## Common API Patterns

### REST API Patterns

| Pattern | Example | Description |
|---------|---------|-------------|
| Collection | GET /api/users | List all resources |
| Resource | GET /api/users/123 | Get single resource |
| Create | POST /api/users | Create new resource |
| Update | PUT /api/users/123 | Replace resource |
| Partial Update | PATCH /api/users/123 | Update fields |
| Delete | DELETE /api/users/123 | Delete resource |

### Pagination Patterns

```python
def detect_pagination(entries):
    """Detect pagination patterns in API calls."""
    patterns = {
        'offset_limit': False,  # ?offset=0&limit=10
        'page_size': False,     # ?page=1&size=10
        'cursor': False,        # ?cursor=abc123
        'link_header': False,   # Link: <...>; rel="next"
    }

    for entry in entries:
        query = entry['request'].get('queryString', [])
        param_names = [p['name'].lower() for p in query]

        if 'offset' in param_names or 'limit' in param_names:
            patterns['offset_limit'] = True
        if 'page' in param_names or 'size' in param_names:
            patterns['page_size'] = True
        if 'cursor' in param_names or 'after' in param_names:
            patterns['cursor'] = True

        # Check Link header
        for header in entry['response']['headers']:
            if header['name'].lower() == 'link':
                patterns['link_header'] = True

    return patterns
```

### Rate Limiting Headers

Look for these response headers:
- `X-RateLimit-Limit`
- `X-RateLimit-Remaining`
- `X-RateLimit-Reset`
- `Retry-After`

## Security Patterns

### CSRF Protection
```python
def detect_csrf(entries):
    """Detect CSRF protection patterns."""
    csrf_patterns = {
        'header_token': False,  # X-CSRF-Token header
        'form_token': False,    # _csrf in form data
        'double_submit': False, # Cookie + header match
    }

    for entry in entries:
        # Check headers
        headers = {h['name'].lower(): h['value'] for h in entry['request']['headers']}
        if any('csrf' in h for h in headers):
            csrf_patterns['header_token'] = True

        # Check form data
        post_data = entry['request'].get('postData', {})
        if post_data.get('params'):
            for param in post_data['params']:
                if 'csrf' in param['name'].lower():
                    csrf_patterns['form_token'] = True

    return csrf_patterns
```

### OAuth2 Flows
```python
def detect_oauth(entries):
    """Detect OAuth2 patterns."""
    oauth_indicators = {
        'authorization_code': False,
        'client_credentials': False,
        'refresh_token': False,
    }

    for entry in entries:
        url = entry['request']['url'].lower()
        post_data = entry['request'].get('postData', {}).get('text', '').lower()

        if '/oauth/token' in url or '/token' in url:
            if 'authorization_code' in post_data:
                oauth_indicators['authorization_code'] = True
            if 'client_credentials' in post_data:
                oauth_indicators['client_credentials'] = True
            if 'refresh_token' in post_data:
                oauth_indicators['refresh_token'] = True

    return oauth_indicators
```

## Generating Python Code

### Template for Endpoint Function

```python
def generate_endpoint_function(entry):
    """Generate Python function for an API endpoint."""
    method = entry['request']['method']
    url = entry['request']['url']

    # Parse URL
    from urllib.parse import urlparse, parse_qs
    parsed = urlparse(url)
    path = parsed.path

    # Detect path parameters
    import re
    path_params = re.findall(r'/(\d+)(?=/|$)', path)

    # Generate function
    func_name = path.replace('/', '_').strip('_').lower()
    func_name = re.sub(r'_\d+', '_by_id', func_name)

    template = f'''
def {func_name}(self, {", ".join(f"param_{i}: str" for i in range(len(path_params)))}):
    """
    {method} {path}

    Discovered from HAR capture.
    """
    endpoint = "{path}"
    {f'endpoint = endpoint.format({", ".join(f"param_{i}" for i in range(len(path_params)))})' if path_params else ''}
    return self._make_request("{method}", endpoint)
'''
    return template
```

## Best Practices

1. **Filter out noise**: Ignore analytics, tracking, and static assets
2. **Group by endpoint**: Combine multiple calls to same endpoint to understand variations
3. **Identify authentication flow**: Look for login endpoints and token refreshes
4. **Document error responses**: Include error handling for common status codes
5. **Preserve headers**: Some APIs require specific headers to work
6. **Handle pagination**: Implement pagination helpers for list endpoints
7. **Rate limiting**: Add delays or implement backoff if rate limits detected
