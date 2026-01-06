#!/usr/bin/env python3
"""Debug script to test ScreenScraper API directly."""

import asyncio
import httpx
from romscrape.config import reload_settings

async def test_api():
    # Force reload settings from .env
    settings = reload_settings()

    print("Testing ScreenScraper API...")
    print(f"Dev ID: {settings.screenscraper_dev_id}")
    print(f"Dev Password: {'*' * len(settings.screenscraper_dev_password)}")
    print(f"Soft Name: {settings.screenscraper_soft_name}")
    print()

    # Build request
    base_url = "https://www.screenscraper.fr/api2"
    endpoint = "jeuRecherche.php"

    params = {
        "devid": settings.screenscraper_dev_id,
        "devpassword": settings.screenscraper_dev_password,
        "softname": settings.screenscraper_soft_name,
        "output": "json",
        "recherche": "Super Mario Bros",
        "systemeid": 3,  # NES
    }

    url = f"{base_url}/{endpoint}"

    print(f"Request URL: {url}")
    print(f"Parameters (with masked password): {dict(params, devpassword='***')}")
    print()

    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            response = await client.get(url, params=params)
            print(f"Status Code: {response.status_code}")
            print(f"Content-Type: {response.headers.get('content-type')}")
            print()
            print(f"Response Body (first 1000 chars):")
            print(response.text[:1000])
            print()

            if response.status_code == 200:
                try:
                    data = response.json()
                    print("✓ JSON parsed successfully!")
                    print(f"Keys: {list(data.keys())}")

                    # Check for errors in response
                    if "header" in data and "erreur" in data["header"]:
                        print(f"\n✗ API Error: {data['header']['erreur']}")
                    elif "response" in data:
                        print(f"\n✓ API Success!")
                        jeux = data.get("response", {}).get("jeux", [])
                        if isinstance(jeux, list):
                            print(f"  Found {len(jeux)} games")
                        elif isinstance(jeux, dict):
                            print(f"  Found 1 game: {jeux.get('nom', 'Unknown')}")

                except Exception as e:
                    print(f"✗ Failed to parse JSON: {e}")
            else:
                print(f"✗ HTTP Error: {response.status_code}")

        except Exception as e:
            print(f"✗ Request failed: {e}")

asyncio.run(test_api())
