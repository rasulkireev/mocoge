---
title: API Introduction
description: Learn how to get started with the mocoge API
keywords: mocoge, api, authentication, api key
author: Rasul Kireev
---

Welcome to the mocoge API! This guide will help you get started with making API requests.

## Getting Your API Key

To start using the API, you'll need an API key. Here's how to get one:

1. **Sign up for an account** - If you don't have one already, [sign up](/) for a mocoge account.

2. **Navigate to Settings** - Once logged in, go to your [Settings page](/settings/).

3. **Find Your API Key** - In the Settings page, you'll see an "API Access" section with your unique API key displayed.

4. **Copy Your API Key** - Click the "Copy" button next to your API key, or click directly on the API key field to select and copy it.

**Important:** Keep your API key secure and never share it publicly. Treat it like a password.

## Authentication

All API requests require authentication using your API key. Send it as a request header:

```
X-API-Key: YOUR_API_KEY
```

For example:
```
curl -X POST "{SITE_URL}/api/post/create" \
  -H "X-API-Key: abc123xyz"
```

## Base URL

The base URL for all API endpoints is:

```
{SITE_URL}/api
```

## Making Your First Request

Once you have your API key, you're ready to make your first API request! Check out the [Content Generation Request](/docs/api/content-generation-request/) guide to learn how to create content generation requests.

## Need Help?

- Check out the [Content Generation Request](/docs/api/content-generation-request/) documentation for detailed endpoint information
- Review the example requests and responses
- Make sure your API key is correct and included in all requests
