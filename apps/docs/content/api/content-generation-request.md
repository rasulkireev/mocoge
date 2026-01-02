---
title: Content Generation Request API
description: Learn how to create content generation requests using the mocoge API
keywords: mocoge, api, content generation, blog post
author: Rasul Kireev
---

The Content Generation Request endpoint allows you to submit requests for generating blog post content.

## Endpoint

```
POST /api/post/create
```

## Authentication

Send your API key as a request header:

```
X-API-Key: YOUR_API_KEY
```

## Request Body

The request body should be a JSON object with the following fields:

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `blog_post_idea` | string | Yes | The main idea or topic for the blog post |
| `additional_context` | object | No | Additional context as a JSON object (e.g., product details, competitor info) |
| `goal_description` | string | No | What you're trying to achieve with this post |
| `output_format_name` | string | No | Output format: `SEO`, `ACADEMIC`, or `CUSTOM` (default: `SEO`) |
| `output_format_prompt` | string | No | Required if `output_format_name` is `CUSTOM` |
| `output_format_example` | string | No | Required if `output_format_name` is `CUSTOM` |

### Output Format Options

- **SEO**: Optimized for search engines (default)
- **ACADEMIC**: Academic writing style
- **CUSTOM**: Custom format (requires `output_format_prompt` and `output_format_example`)

## Response

On success, the API returns:

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "scheduled"
}
```

- `id`: The UUID of the created content generation request
- `status`: Always `"scheduled"` for new requests

## Example Requests

### Basic Request

```bash
curl -X POST "{SITE_URL}/api/post/create" \
  -H "X-API-Key: YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "blog_post_idea": "A comprehensive guide to API authentication best practices",
    "goal_description": "Educate developers on secure API authentication methods"
  }'
```

### Request with Additional Context

```bash
curl -X POST "{SITE_URL}/api/post/create" \
  -H "X-API-Key: YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "blog_post_idea": "Introducing our new product features",
    "additional_context": {
      "product_name": "Mocoge",
      "product_description": "AI-powered content generation platform",
      "product_url": "https://mocoge.com",
      "target_audience": "Content creators and marketers"
    },
    "goal_description": "Drive sign-ups by highlighting new features"
  }'
```

### Request with Custom Output Format

```bash
curl -X POST "{SITE_URL}/api/post/create" \
  -H "X-API-Key: YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "blog_post_idea": "Technical deep dive into our architecture",
    "output_format_name": "CUSTOM",
    "output_format_prompt": "Write in a technical blog style with code examples and architecture diagrams",
    "output_format_example": "## Overview\n\n[Technical content here]\n\n### Code Example\n\n```python\n# Example code\n```"
  }'
```

### Python Example

```python
import requests

api_key = "YOUR_API_KEY"
url = f"{SITE_URL}/api/post/create"

payload = {
    "blog_post_idea": "A comprehensive guide to API authentication best practices",
    "additional_context": {
        "product_name": "Mocoge",
        "target_audience": "Developers"
    },
    "goal_description": "Educate developers on secure API authentication methods",
    "output_format_name": "SEO"
}

headers = {"X-API-Key": api_key}
response = requests.post(url, json=payload, headers=headers)

if response.status_code == 200:
    data = response.json()
    print(f"Request created! ID: {data['id']}, Status: {data['status']}")
else:
    print(f"Error: {response.status_code} - {response.text}")
```

### JavaScript Example

```javascript
const apiKey = 'YOUR_API_KEY';
const url = `{SITE_URL}/api/post/create`;

const payload = {
  blog_post_idea: 'A comprehensive guide to API authentication best practices',
  additional_context: {
    product_name: 'Mocoge',
    target_audience: 'Developers'
  },
  goal_description: 'Educate developers on secure API authentication methods',
  output_format_name: 'SEO'
};

fetch(url, {
  method: 'POST',
  headers: {
    'X-API-Key': apiKey,
    'Content-Type': 'application/json',
  },
  body: JSON.stringify(payload)
})
  .then(response => response.json())
  .then(data => {
    console.log(`Request created! ID: ${data.id}, Status: ${data.status}`);
  })
  .catch(error => {
    console.error('Error:', error);
  });
```

## Error Responses

### Invalid API Key (401)

```json
{
  "detail": "Unauthorized"
}
```

### Missing Required Field (400)

```json
{
  "detail": "blog_post_idea is required"
}
```

### Invalid Output Format (400)

```json
{
  "detail": "Invalid output_format_name."
}
```

### Missing Custom Format Fields (400)

If `output_format_name` is `CUSTOM` but required fields are missing:

```json
{
  "detail": "output_format_prompt and output_format_example are required when output_format_name is CUSTOM."
}
```

## Notes

- All requests are processed asynchronously. The `status: "scheduled"` response indicates your request has been queued for processing.
- The `id` field in the response is the UUID of the created request, which you can use to track or reference the request later.
- The `additional_context` field accepts any valid JSON object, allowing you to pass custom data relevant to your content generation needs.
- When using `CUSTOM` output format, make sure to provide both `output_format_prompt` and `output_format_example` to guide the content generation process.
